"""A scoring page that was open while its project changed on the home page. A browser tab stays open then, and connects again by itself:
it asked the old questions, gave outlines a neuron's old name, and saved answers under a code that had another picture by then. Nothing
is saved from such a page any more. It loads the new ones, after offering to keep what is not saved (test_tab_left_open_page.py)."""
import json
import socket
import urllib.error
import urllib.request

import pytest

from wormscore import editconfig as E
from wormscore import home
from wormscore.pipeline import prepare
from test_answers_left_behind import score_as_seen
from test_neurons_renamed import three
from test_not_blind_after_unblind import circle, text
from test_scoreform import body_with_form

quiet = lambda *a, **k: None


@pytest.fixture
def app(fresh_project, monkeypatch):
    """The app as a person has it: the scoring page keeps its address when its server starts again."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        monkeypatch.setattr(home, "SCORE_PORT", s.getsockname()[1])
    a = started(fresh_project)
    yield a
    a.stop_scoring()


def started(project):
    """wormscore, just started, with this project open."""
    a = home.HomeApp(open_windows=True)
    a.show_scoring_window, a.need_project = quiet, lambda: project
    return a


def criteria(app, change=quiet, places=None):
    """Save the criteria on the home page, changed by `change`. places: where each neuron stood, as the page sends it."""
    p = app.need_project()
    m = E.current(p)["form"]["model"]
    change(m)
    if places is not None:
        m["neurons_from"] = places
    return app.post("project-settings", {"action": "save", **body_with_form(p, m), "unlock_reason": "a better question"})


class Page:
    """What a page sends, by what it knew when it was opened."""

    def __init__(self, app):
        self.url, self.cfg = app.start_scoring()["url"], {}
        self.cfg = self.ask("config")

    def ask(self, what, body=None, edition=None):
        r = urllib.request.Request(f"{self.url}/api/{what}", None if body is None else json.dumps(body).encode(),
                                   {"Content-Type": "application/json", "X-Wormscore-Project": self.cfg.get("project_id", ""),
                                    "X-Wormscore-Edition": edition or self.cfg.get("edition", "")})
        try:
            return json.loads(urllib.request.urlopen(r).read())
        except urllib.error.HTTPError as exc:
            assert exc.code == 409
            return json.loads(exc.read())["error"]

    def current(self):
        return self.ask("ping")["edition"] == self.cfg["edition"]


def saved(project):
    return {f.name: f.read_bytes() for d in ("scoring", "scoring_drafts") for f in (project / d).glob("*.*")}


ANSWERS = {"usable": "yes", "n1_call": "normal", "n2_call": "dim"}


def test_nothing_is_saved_from_a_page_with_old_criteria_or_old_images(app, fresh_project):
    score_as_seen(fresh_project)
    axon = {"label": "axon reaches the cord?", "type": "yesno", "ask": "neuron", "options": ["yes", "no"], "cant_tell": "", "defect": ["no"],
            "required": True, "skip_when": ["missing"], "outcome": "axon defect", "defs": {}}
    changes = {"a new question": lambda: criteria(app, lambda m: m["questions"].append(axon)),
               "built again": lambda: (app.stop_scoring(), prepare(fresh_project, log=quiet))}
    for name, change in changes.items():
        old = Page(app)
        assert old.current(), name
        app.stop_scoring()
        (fresh_project / "blind" / ".DS_Store").write_bytes(name.encode())       # a Mac leaves one in a folder somebody looks at
        app.start_scoring()                              # the same project, only started again: the page goes on
        assert old.current() and old.ask("worm/W0001/draft", {"values": ANSWERS})["ok"], name
        change()
        app.start_scoring()
        assert not old.current(), name
        was = saved(fresh_project)
        for what, body in (("score", ANSWERS), ("draft", {"values": {"usable": "no"}}), ("rois", {"rois": [circle("Neuron 1", 60)]})):
            assert old.ask(f"worm/W0001/{what}", body) == "changed", (name, what)
        assert saved(fresh_project) == was, name
        new = Page(app)
        assert new.current() and new.ask("worm/W0001/draft", {"values": {"usable": "no"}})["ok"], name


@pytest.mark.parametrize("again", [False, True])
def test_what_was_not_saved_goes_with_its_neuron(app, fresh_project, again):
    """again: wormscore was closed and started again after each change. It then took a page's list for the one there is: calls went to the
    neurons that stood at their places."""
    three(fresh_project)
    old = Page(app)
    loaded = {c: old.ask(f"worm/{c}")["rois_v"] for c in ("W0001", "W0002")}
    was = {r["label"]: r["cx"] for r in old.ask("worm/W0002")["rois"]}
    # two saves while the page was open: A is called D, and stands last; then B is called A
    for names, places in ((["B", "C", "D"], [1, 2, 0]), (["A", "C", "D"], [0, 1, 2])):
        criteria(app, lambda m: m.update(neurons=names), places)
        if again:
            app.stop_scoring()
            app = started(fresh_project)
    now = Page(app).cfg["edition"]
    page = {"neurons_id": old.cfg["neurons_id"]}
    mine = [circle("A", 70), circle("B", 80), circle("background", 260)]
    assert old.ask("worm/W0001/rois", {"rois": mine, "loaded": loaded["W0001"], **page}, now)["ok"]
    rois = json.loads(text(fresh_project, "scoring/rois.json"))
    assert [(r["label"], r["cx"]) for r in rois["W0001"]] == [("D", 70), ("A", 80), ("background", 260)]
    values = {"usable": "yes", "n1_call": "normal", "n2_call": "dim", "n3_call": "missing", "notes": "look again"}
    assert old.ask("worm/W0001/draft", {"values": values, **page}, now)["kept"]
    kept = json.loads(text(fresh_project, "scoring_drafts/drafts.json"))["W0001"]["values"]
    assert kept == {"usable": "yes", "n3_call": "normal", "n1_call": "dim", "n2_call": "missing", "notes": "look again"}
    # the names in the file are others now, and it is the same work: only another window's outlines are asked about
    assert {r["label"]: r["cx"] for r in rois["W0002"]} == {"D": was["A"], "A": was["B"], "C": was["C"]}
    app.stop_scoring()


def test_nothing_is_taken_from_a_page_whose_neurons_are_not_known(app, fresh_project):
    """The list was changed by hand (or by an earlier version) while a page was open: its answers could go to another neuron. And a page of a
    version up to 1.30.1 does not say which list it has."""
    three(fresh_project)
    old = Page(app)
    app.stop_scoring()
    f = fresh_project / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    c["scoring"]["neurons"] = ["B", "A", "C"]
    f.write_text(json.dumps(c), encoding="utf-8")
    new = Page(app)
    was = saved(fresh_project)
    assert old.cfg["neurons_id"] not in (new.cfg["neurons_id"], *new.cfg["neurons_known"])
    for what, body in (("draft", {"values": ANSWERS}), ("rois", {"rois": [circle("A", 60)]}), ("score", ANSWERS)):
        assert old.ask(f"worm/W0001/{what}", {**body, "neurons_id": old.cfg["neurons_id"]}, new.cfg["edition"]) == "changed", what
        r = urllib.request.Request(f"{old.url}/api/worm/W0001/{what}", json.dumps(body).encode(),
                                   {"Content-Type": "application/json", "X-Wormscore-Project": old.cfg["project_id"]})
        with pytest.raises(urllib.error.HTTPError) as refused:              # that page says: close it, then click Continue scoring
            urllib.request.urlopen(r)
        assert refused.value.code == 409, what
    assert saved(fresh_project) == was


def test_outlines_another_window_saved_meanwhile_are_asked_about(app, fresh_project):
    three(fresh_project)
    old, other = Page(app), Page(app)
    loaded = {c: old.ask(f"worm/{c}")["rois_v"] for c in ("W0001", "W0002")}
    assert other.ask("worm/W0002/rois", {"rois": [circle("B", 90)]})["ok"]
    criteria(app, lambda m: m.update(neurons=["D", "B", "C"]))
    now = Page(app).cfg["edition"]
    mine = {"rois": [circle("A", 70)], "neurons_id": old.cfg["neurons_id"]}
    assert old.ask("worm/W0001/rois", {**mine, "loaded": loaded["W0001"]}, now)["ok"]
    assert old.ask("worm/W0002/rois", {**mine, "loaded": loaded["W0002"]}, now) == {"ok": False, "conflict": True}
    assert old.ask("worm/W0002/rois", {**mine, "loaded": loaded["W0002"], "replace": True}, now)["ok"]
    rois = json.loads(text(fresh_project, "scoring/rois.json"))
    assert [[(r["label"], r["cx"]) for r in rois[c]] for c in loaded] == [[("D", 70)]] * 2


def test_two_names_that_changed_places_are_new_to_the_page_though_the_list_reads_the_same(app, fresh_project):
    three(fresh_project)
    old = Page(app)
    assert criteria(app, quiet, [1, 0, 2])["neurons_renamed"] == [["A", "B"], ["B", "A"]]
    new = Page(app)
    assert not old.current() and new.current() and new.cfg["scoring"] == old.cfg["scoring"]
    criteria(app, quiet, [1, 0, 2])                       # and back
    app.start_scoring()
    assert old.current() and not new.current()


def test_answers_not_saved_yet_go_with_their_neuron_before_the_first_score_too(app, fresh_project):
    """The first image is answered and not saved, and the neurons get their real names, in another order. Twice."""
    assert Page(app).ask("worm/W0001/draft", {"values": ANSWERS})["kept"]
    r = criteria(app, lambda m: m.update(neurons=["AWC", "AWA"]), [1, 0])
    assert r["neurons_renamed"] == [["Neuron 1", "AWA"], ["Neuron 2", "AWC"]] and not r["after_lock"]
    assert Page(app).ask("worm/W0001")["draft"]["values"] == {"usable": "yes", "n2_call": "normal", "n1_call": "dim"}
    criteria(app, lambda m: m.update(neurons=["AWA", "ASE", "AWC"]), [1, None, 0])
    assert Page(app).ask("worm/W0001")["draft"]["values"] == {"usable": "yes", "n1_call": "normal", "n3_call": "dim"}
    assert "after scoring began" not in text(fresh_project, "log.md")


def test_the_log_says_nothing_of_calls_and_outlines_where_there_are_none(app, fresh_project):
    log = text(fresh_project, "log.md")
    r = criteria(app, lambda m: m.update(neurons=["AWC", "AWA", "ASE"]), [1, 0, None])
    assert r["ok"] and r["neurons_renamed"] == [] and "neurons_called" not in r
    assert "keeps its saved" not in text(fresh_project, "log.md")[len(log):]
