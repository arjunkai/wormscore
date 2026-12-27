"""Answers changed after an image was saved, and never saved again, are said: in the list, before Unblind and in what it writes.

They were left out of the results without a word: the image kept its green tick, the top said that every image was
scored, and so did the question before Unblind. The change was only mentioned to somebody who opened that image again."""
import json
import threading
from http.client import HTTPConnection

import pytest

from wormscore.files import differs_from_saved, unsaved_changes
from wormscore.home import project_status
from wormscore.server import Project, make_server
from wormscore.unblind import unblind
from test_answers_left_behind import penetrance, score_as_seen
from test_replaced_files import code_of

quiet = lambda *a, **k: None


def form_of(project, code, **changed):
    """What the scoring page sends as the copy of an image's answers: the form's values, not the saved score."""
    s = Project(project).load("scores.json", {})[code]
    values = {k: v for k, v in s.items() if k not in ("saved", "flag_answers", "count_this_image", "display_preset_when_saved")}
    return {**values, **{f"flag_{k}": v for k, v in s.get("flag_answers", {}).items()}, **changed}


def test_unblind_says_which_answers_were_changed_and_never_saved(fresh_project):
    p = fresh_project
    score_as_seen(p)
    a, b = code_of(p, "demo_control_01.ome.tif"), code_of(p, "demo_control_02.ome.tif")
    assert project_status(p)["unsaved"] == []
    Project(p).set_draft(a, form_of(p, a, n1_call="missing"))
    assert project_status(p)["unsaved"] == [a]
    out = unblind(p, finished=True, log=quiet)
    assert penetrance(p)["control"]["animals_any_affected"] == "0"            # the saved answers are the results
    said = (out / "summary.txt").read_text(encoding="utf-8")
    assert f"WARNING: 1 image has answers that were changed after its last Save and never saved: {a}. These results use the " \
           "saved answers. To use the changed ones, open the image in the scoring window and click Save score" in said
    assert "1 image with answers changed after the last Save and never saved: the saved ones were used." \
        in (p / "log.md").read_text(encoding="utf-8")
    # two of them, then one of the two saved as it was changed
    Project(p).set_draft(b, form_of(p, b, n2_call="dim"))
    unblind(p, finished=True, log=quiet)
    assert "WARNING: 2 images have answers that were changed after their last Save and never saved: " + ", ".join(sorted((a, b))) \
        in (out / "summary.txt").read_text(encoding="utf-8")
    changed = dict(Project(p).load("scores.json", {})[a], n1_call="missing")
    changed.pop("saved")
    Project(p).save_score(a, changed)
    assert unsaved_changes(p) == [b]
    unblind(p, finished=True, log=quiet)
    assert penetrance(p)["control"]["animals_any_affected"] == "1"


def test_a_project_without_such_answers_is_not_warned(fresh_project):
    score_as_seen(fresh_project)
    out = unblind(fresh_project, finished=True, log=quiet)
    assert "never saved" not in (out / "summary.txt").read_text(encoding="utf-8") + (fresh_project / "log.md").read_text(encoding="utf-8")


@pytest.fixture
def ask(fresh_project):
    """fresh_project scored, behind its scoring server: (project, ask(method, path, body))."""
    score_as_seen(fresh_project)
    srv = make_server(fresh_project, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def ask(method, path, body=None):
        c = HTTPConnection("127.0.0.1", srv.server_address[1], timeout=30)
        c.request(method, path, json.dumps(body) if body is not None else None,
                  {"Content-Type": "application/json", "X-Wormscore-Project": srv.project.id, "X-Wormscore-Edition": srv.project.edition})
        r = c.getresponse()
        got = json.loads(r.read())
        c.close()
        assert r.status == 200, got
        return got
    yield fresh_project, ask
    srv.shutdown()
    srv.server_close()


def test_a_copy_that_says_what_is_saved_is_not_kept(ask):
    """A copy written while a slow first Save ran stayed behind, and the image then said it was never saved."""
    p, ask = ask
    code = code_of(p, "demo_mutant_01.ome.tif")
    drafts = p / "scoring_drafts" / "drafts.json"
    shown = lambda: next(w["draft"] for w in ask("GET", "/api/worms")["worms"] if w["code"] == code)
    assert ask("POST", f"/api/worm/{code}/draft", {"values": form_of(p, code)}) == {"ok": True, "kept": False}
    assert not drafts.exists() and not shown()
    # one that an earlier version left behind says nothing either
    drafts.parent.mkdir(exist_ok=True)
    drafts.write_text(json.dumps({code: {"values": form_of(p, code), "at": "2026-12-25 10:00:00"}}), encoding="utf-8")
    assert not shown() and ask("GET", f"/api/worm/{code}")["draft"] is None and unsaved_changes(p) == []
    # a changed answer is kept, shown, and gone again once it is put back
    assert ask("POST", f"/api/worm/{code}/draft", {"values": form_of(p, code, notes="look again")})["kept"] is True
    assert shown() and ask("GET", f"/api/worm/{code}")["draft"]["values"]["notes"] == "look again" and unsaved_changes(p) == [code]
    assert ask("POST", f"/api/worm/{code}/draft", {"values": form_of(p, code)})["kept"] is False
    assert not shown() and json.loads(drafts.read_text(encoding="utf-8")) == {}


@pytest.mark.parametrize("values, score, differs", [
    ({"usable": "yes", "n1_call": "dim", "notes": ""}, {"usable": "yes", "n1_call": "dim", "notes": ""}, False),
    ({"usable": "yes", "n1_call": "dim"}, {"usable": "yes", "n1_call": "missing"}, True),
    ({"usable": "yes", "n1_call": ""}, {"usable": "yes", "n1_call": "missing"}, True),              # an answer taken away
    ({"usable": "yes", "n1_reason": ""}, {"usable": "yes"}, False),                                 # never answered, in either
    ({"usable": "yes", "n1_side": "unknown"}, {"usable": "yes"}, False),                            # the form's own word for that
    ({"usable": "yes", "n1_side": "left"}, {"usable": "yes", "n1_side": "unknown"}, True),
    ({"flag_repeat": "count"}, {"flag_answers": {"repeat": "count"}}, False),
    ({"flag_repeat": "skip"}, {"flag_answers": {"repeat": "count"}}, True),
    # an image that is not usable is saved without its answers about cells, which the form still holds
    ({"usable": "no", "unusable_reason": "too dim", "cells_seen": "2", "n1_call": "dim", "a_side": "left"},
     {"usable": "no", "unusable_reason": "too dim"}, False),
    ({"usable": "no", "unusable_reason": "too dim", "notes": "again"}, {"usable": "no", "unusable_reason": "too dim"}, True),
])
def test_when_a_copy_says_something_else_than_the_saved_score(values, score, differs):
    assert differs_from_saved(values, score) is differs


@pytest.mark.parametrize("drafts, scores", [("", "{}"), ("[]", "{}"), ('{"W0001": 5}', '{"W0001": {}}'), ('{"W0001": {}}', '{"W0001": {}}'),
                                           ('{"W0002": {"values": {"usable": "no"}}}', '{"W0001": {}}')])
def test_files_that_hold_no_such_copy(tmp_path, drafts, scores):
    for folder, name, text in (("scoring_drafts", "drafts.json", drafts), ("scoring", "scores.json", scores)):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / name).write_text(text, encoding="utf-8")
    assert unsaved_changes(tmp_path) == [] == unsaved_changes(tmp_path / "nowhere")
