"""The first save loaded scipy.stats (2.4 s here, 7.5 s once on a busy laptop): now the window loads it in the background. 28 December 2026."""
import subprocess
import sys
import threading

from wormscore import server
from wormscore.pipeline import prepare


def test_scoring_opened_by_the_command_loads_the_calculation_code_by_itself(monkeypatch):
    loaded, made = threading.Event(), []

    class Srv:
        server_address = ("127.0.0.1", 1)
        serve_forever = staticmethod(lambda: loaded.wait(10))
        server_close = staticmethod(lambda: made.append("closed"))

    monkeypatch.setattr(server, "make_server", lambda *a: Srv)
    monkeypatch.setattr(server, "first_save_imports", loaded.set)
    server.serve("project", open_browser=False, log=lambda *a: None)
    assert loaded.is_set() and made == ["closed"]


def test_after_that_the_first_save_loads_nothing_heavy(fresh_project):
    prepare(fresh_project, log=lambda *a: None)
    said = subprocess.run([sys.executable, "-c", """
import sys
from wormscore.server import Project, first_save_imports
first_save_imports()
before, p = set(sys.modules), Project(sys.argv[1])
p.save_score("W0001", {"usable": "yes", "cells_seen": "2", "n1_call": "normal", "n2_call": "dim", "confidence": "sure", "flag_answers": {}, "count_this_image": "yes"})
print([m for m in set(sys.modules) - before if m.split(".")[0] in ("numpy", "scipy", "PIL", "tifffile", "skimage")])
""", str(fresh_project)], capture_output=True, text=True, check=True).stdout
    assert said.strip() == "[]"
