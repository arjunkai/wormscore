"""Review of 1.26.31, part 5: the home screen's routes, the updater, the app windows and single start,
and the classic launcher. Each xfail test is a bug found by the review, fixed later."""
import hashlib
import http.client
import json
import queue
import socket
import threading
import time
from pathlib import Path

import pytest

from wormscore import desktop, home, launcher
from wormscore import update as U

from test_home import call, state, wait_for_job  # noqa: F401
from test_update import desk_upd  # noqa: F401  (a fixture)


def cut_server(answer):
    """A server that answers one request with `answer` and closes the connection."""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen(1)

    def serve():
        c, _ = s.accept()
        c.recv(65536)
        c.sendall(answer)
        c.close()
        s.close()
    threading.Thread(target=serve, daemon=True).start()
    return f"http://127.0.0.1:{s.getsockname()[1]}/file"


# a chunked answer that says 1000 bytes follow and stops after 100 (a connection cut short)
CUT_CHUNKED = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n3e8\r\n" + b"x" * 100
# a release answer whose length says 1000 bytes and stops after 20
CUT_LENGTH = b"HTTP/1.1 200 OK\r\nContent-Length: 1000\r\n\r\n" + b'{"tag_name": "v9.0.0"'


def wait_until(test, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        if test():
            return True
        time.sleep(0.05)
    return False


# ------------------------------------------------------------------ a download or check cut short

# review of 1.26.31: a download cut short raised IncompleteRead, not UpdateError, and left the .part file
def test_a_download_cut_short_is_an_update_error_and_leaves_no_part_file(tmp_path):
    asset = {"url": cut_server(CUT_CHUNKED), "size": 1000,
             "digest": "sha256:" + hashlib.sha256(b"x" * 1000).hexdigest()}
    try:
        with pytest.raises(U.UpdateError):
            U.download(asset, tmp_path / "updates" / "wormscore-windows.zip")
    finally:
        assert list((tmp_path / "updates").iterdir()) == []


# review of 1.26.31: a release answer cut short raised IncompleteRead out of check()
def test_a_release_answer_cut_short_is_an_update_error(monkeypatch):
    monkeypatch.setenv("WORMSCORE_UPDATE_URL", cut_server(CUT_LENGTH))
    monkeypatch.delenv("WORMSCORE_UPDATE_FILE", raising=False)
    with pytest.raises(U.UpdateError):
        U.check(timeout=5)


# review of 1.26.31: an install error other than UpdateError/OSError left the update box downloading for good
def test_an_update_cut_short_is_shown_as_failed_not_downloading_for_ever(desk_upd, monkeypatch, tmp_path):
    port = desk_upd["port"]
    asset = {"url": cut_server(CUT_CHUNKED), "size": 1000,
             "digest": "sha256:" + hashlib.sha256(b"x" * 1000).hexdigest()}
    # the real download, as install() would run it, from a connection that is cut short
    monkeypatch.setattr(U, "install", lambda info, say, progress: U.download(asset, tmp_path / "dl" / "w.zip", progress))
    assert call(port, "POST", "/api/update", {"action": "install", "confirmed": True})[0] == 200
    wait_until(lambda: state(port)["update"]["phase"] != "downloading", timeout=5)
    u = state(port)["update"]
    assert u["phase"] == "error" and desk_upd["exits"] == [] and not desk_upd["app"].updating()



def test_any_error_during_an_update_is_shown_as_failed(desk_upd, monkeypatch):
    # review of 1.26.31: only UpdateError and OSError were caught; any other error left the box on "downloading"
    def broken(info, say, progress):
        raise KeyError("assets")
    monkeypatch.setattr(U, "install", broken)
    port = desk_upd["port"]
    assert call(port, "POST", "/api/update", {"action": "install", "confirmed": True})[0] == 200
    wait_until(lambda: state(port)["update"]["phase"] != "downloading", timeout=5)
    u = state(port)["update"]
    assert u["phase"] == "error" and u["message"] == U.TRY_AGAIN and desk_upd["exits"] == []


# ------------------------------------------------------------------ steps and updates at the same time

# review of 1.26.31: a step could start while an update downloaded, and the app closed mid-step
def test_no_step_starts_while_an_update_is_under_way(desk_upd, monkeypatch):
    port, app = desk_upd["port"], desk_upd["app"]
    call(port, "POST", "/api/select", {"path": str(desk_upd["project"])})
    go = threading.Event()
    monkeypatch.setattr(U, "install", lambda info, say, progress: go.wait(30))
    try:
        assert call(port, "POST", "/api/update", {"action": "install", "confirmed": True})[0] == 200
        assert app.updating()
        status, r = call(port, "POST", "/api/run", {"step": "scan"})
        if status == 200:
            wait_for_job(port)
        assert status == 400        # refused, as an update is refused while a step runs
    finally:
        go.set()
        wait_until(lambda: desk_upd["exits"])


# review of 1.26.31: a double click on Install started two installs
def test_a_second_install_request_is_refused_while_the_first_starts(desk_upd, monkeypatch):
    port = desk_upd["port"]
    call(port, "POST", "/api/select", {"path": str(desk_upd["project"])})
    real_status = home.project_status

    def slow_status(p):            # a few projects in the list, each read from disk
        time.sleep(0.4)
        return real_status(p)
    monkeypatch.setattr(home, "project_status", slow_status)
    go, calls = threading.Event(), []
    monkeypatch.setattr(U, "install", lambda info, say, progress: calls.append(1) or go.wait(30))
    answers = []

    def click():
        answers.append(call(port, "POST", "/api/update", {"action": "install", "confirmed": True})[0])
    try:
        clicks = [threading.Thread(target=click) for _ in range(2)]
        for t in clicks:
            t.start()
            time.sleep(0.1)          # a double click
        for t in clicks:
            t.join(30)
        wait_until(lambda: len(calls) >= 2, timeout=2)
        assert sorted(answers) == [200, 400] and calls == [1]
    finally:
        go.set()
        wait_until(lambda: desk_upd["exits"])


# review of 1.26.31: Go back between Build and Unblind asked for no confirmation
def test_go_back_between_build_and_unblind_needs_the_same_confirmation_as_an_update(desk_upd, monkeypatch):
    port = desk_upd["port"]
    call(port, "POST", "/api/select", {"path": str(desk_upd["project"])})   # blind set built, not unblinded
    assert "two wormscore versions" in state(port)["update"]["warning"]
    went = []
    monkeypatch.setattr(U, "previous_version", lambda: "1.26.30")
    monkeypatch.setattr(U, "rollback", lambda: went.append(1) or "1.26.30")
    status, r = call(port, "POST", "/api/update", {"action": "rollback"})
    wait_until(lambda: desk_upd["exits"], timeout=4)
    assert status == 400 and "Confirm" in r["error"] and went == []


# ------------------------------------------------------------------ single start

# review of 1.26.31: a second start while the first copy was still starting started a second copy
def test_a_second_start_while_the_first_is_still_starting_does_not_start_a_second_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(home, "SETTINGS", tmp_path / "settings.json")
    monkeypatch.setattr(U, "data_dir", lambda: tmp_path / "data")
    # the first copy: its server holds the port but does not answer yet (main() serves only after
    # the update check, the link and shortcut setup, unblocking the app files and loading WebView2)
    first = home.make_home_server(home.HomeApp(open_windows=False), 0)
    monkeypatch.setattr(home, "HOME_PORT", first.server_address[1])
    monkeypatch.setattr(desktop, "set_app_id", lambda: None)
    monkeypatch.setattr(desktop, "unblock_app_files", lambda log=None: None)
    monkeypatch.setattr(desktop, "available", lambda: False)
    monkeypatch.setattr(home, "dpi_aware", lambda: None)
    monkeypatch.setattr(home.HomeApp, "start_updates", lambda self: None)
    monkeypatch.setattr(home, "register_launch_link", lambda: False)
    monkeypatch.setattr(home, "fix_shortcuts", lambda: None)
    shown, second = [], []
    monkeypatch.setattr(home, "ask_running_copy_to_show", lambda: shown.append(1) or True)

    def edge(app, srv, url, started):
        second.append(srv.server_address[1])
        srv.server_close()
    monkeypatch.setattr(home, "run_edge_window", edge)
    later = threading.Timer(4, first.serve_forever)      # the first copy answers 4 s after the second start
    later.daemon = True
    later.start()
    try:
        home.main([])
    finally:
        later.cancel()
        if later.is_alive() or first.socket.fileno() != -1:
            threading.Thread(target=first.shutdown, daemon=True).start()
        time.sleep(0.2)
        first.server_close()
    assert second == [] and shown == [1]


# ------------------------------------------------------------------ the classic launcher

class Var:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


# review of 1.26.31: the classic launcher wrote the settings as {project} only, wiping the rest
def test_the_classic_launcher_keeps_the_home_screens_settings(tmp_path, monkeypatch):
    f = tmp_path / "settings.json"
    monkeypatch.setattr(home, "SETTINGS", f)
    monkeypatch.setattr(launcher, "SETTINGS", f)
    a, b = str(tmp_path / "A"), str(tmp_path / "B")
    home.save_settings({"project": a, "recent": [a, b], "theme": "light", "update_check": False,
                        "skip_version": "9.9.9", "windows": {}})
    L = launcher.Launcher.__new__(launcher.Launcher)
    L.project = Var(b)
    L._remember()
    s = home.load_settings()
    assert s["project"] == b
    assert s["update_check"] is False          # the user switched the GitHub check off
    assert s["recent"] == [b, a] or set(s["recent"]) == {a, b}
    assert (s["theme"], s["skip_version"]) == ("light", "9.9.9")


# review of 1.26.31: the classic launcher's 3. Score reopened the previous project's scoring server
def test_the_classic_launcher_scores_the_project_chosen_now(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "SETTINGS", tmp_path / "settings.json")
    a, b = tmp_path / "A", tmp_path / "B"
    for p in (a, b):
        p.mkdir()
        (p / "config.json").write_text("{}", encoding="utf-8")
    served, opened = {}, []

    class FakeServer:
        def __init__(self, project, port):
            self.project_path = Path(project)
            self.server_address = ("127.0.0.1", 50000 + len(served))
            served[self.server_address[1]] = self.project_path

        def serve_forever(self):
            pass

        def shutdown(self):
            pass

        def server_close(self):
            pass
    import wormscore.server
    monkeypatch.setattr(wormscore.server, "make_server", lambda project, port=0: FakeServer(project, port))
    monkeypatch.setattr(launcher.webbrowser, "open", opened.append)
    L = launcher.Launcher.__new__(launcher.Launcher)
    L.project, L.server, L.busy, L.msgs = Var(str(a)), None, False, queue.Queue()
    L._app()
    L.project.set(str(b))          # Open... another project
    L._app()                       # 3. Score
    port = int(opened[-1].rsplit(":", 1)[1])
    assert served[port] == b
