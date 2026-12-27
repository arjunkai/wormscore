"""1.30.0: a file of the project held for a moment by another program. A virus scanner and a sync program (OneDrive) do that
to files just written. Browse then failed to show an image, or said that the project was being scored blind."""
import http.client
import shutil
import sys
import threading
from pathlib import Path

import pytest

from test_production_pass import score
from wormscore import browse, files, server
from wormscore.unblind import unblind

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="only Windows refuses a file another program holds")
quiet = lambda *a, **k: None


def hold(path, seconds):
    """Opened as such a program may: nobody else can open it meanwhile."""
    import ctypes
    from ctypes import wintypes as w
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = w.HANDLE
    k32.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
    k32.CloseHandle.argtypes = [w.HANDLE]
    handle = k32.CreateFileW(str(Path(path).resolve()), 0x80000000, 0, None, 3, 0x80, None)
    assert handle not in (None, w.HANDLE(-1).value), ctypes.get_last_error()
    t = threading.Timer(seconds, lambda: k32.CloseHandle(handle))
    t.start()
    return t


@pytest.fixture(scope="module")
def unblinded(demo_project, tmp_path_factory):
    p = shutil.copytree(demo_project, tmp_path_factory.mktemp("held") / "p")
    score(p)
    unblind(p, finished=True, log=quiet)
    return p


def ask(srv, path, method="GET", body=None):
    c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=60)
    c.request(method, path, body=body, headers={"X-Wormscore-Project": srv.project.id, "X-Wormscore-Edition": getattr(srv.project, "edition", ""),
                                               "Content-Type": "application/json"})
    r = c.getresponse()
    out = r.status, r.read()
    c.close()
    return out


HELD = ("log.md", "config.json", "key/key.csv", "outputs/unblinded/key_sha256.txt", "outputs/unblinded/summary.txt", "scoring/scores.json",
        "scoring/scores.csv", "blind/W0001/meta.json", "blind/W0001/mip.png", "blind/W0001/planes/z03.png", "blind/W0001/candidates.npz")
CLICK = b'{"x": 60, "y": 60, "view": "mip", "z": 0}'


@pytest.mark.parametrize("make", (browse.make_server, server.make_server))
def test_a_file_held_for_a_moment_is_waited_for(unblinded, make):
    srv = make(unblinded, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        asked = [("GET", "/api/worm/W0001", None), ("GET", "/img/W0001/mip.png", None), ("POST", "/api/worm/W0001/cell", CLICK), ("GET", "/api/worms", None)]
        if make is browse.make_server:
            asked.append(("GET", "/metadata/W0001", None))
        wrong = []
        for name in HELD:
            for method, path, body in asked:
                t = hold(unblinded / name, 0.15)
                status, said = ask(srv, path, method, body)
                t.join()
                if status != 200:
                    wrong.append((name, path, status, said[:120]))
        assert wrong == []
    finally:
        srv.shutdown()
        srv.server_close()


def test_a_file_that_stays_held_is_named_and_browsing_stays_off(unblinded, monkeypatch):
    """Never "scored blind" when it is not, and never open while it cannot be told."""
    real = files.patiently
    monkeypatch.setattr(files, "patiently", lambda do, **k: real(do, tries=2, wait=0.01))
    for name in ("key/key.csv", "outputs/unblinded/key_sha256.txt", "log.md"):
        t = hold(unblinded / name, 0.5)
        state, why = browse.browse_state(unblinded)
        t.join()
        assert state == "locked" and Path(name).name in why and "scored blind" not in why, why
    assert browse.browse_state(unblinded) == ("after", "")
    srv = browse.make_server(unblinded, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    t = hold(unblinded / "blind" / "W0001" / "meta.json", 0.8)
    status, said = ask(srv, "/api/worm/W0001")
    t.join()
    srv.shutdown()
    srv.server_close()
    assert status == 500 and b"meta.json" in said, said
