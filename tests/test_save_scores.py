"""Two scoring windows that save one image's score one after the other (as 2a98f93 did for outlines).
The later save still wins; the window that saves learns that it replaced a score saved elsewhere since it
loaded the image, and the other window can ask which score is saved now."""
import csv
import datetime as real_dt
import json
import shutil

from wormscore import editconfig as E
from wormscore import scorers, server
from wormscore.files import read_csv
from wormscore.unblind import unblind

from test_answers_left_behind import score_as_seen
from test_neurons_renamed import again, neurons
from test_not_blind_after_unblind import text
from test_save_outlines import get, post, running
from test_scoreform import body_with_form

A = {"usable": "no", "unusable_reason": "out of focus", "flag_answers": {}}
B = {"usable": "no", "unusable_reason": "damaged", "notes": "second window", "flag_answers": {}}
quiet = lambda *a, **k: None
STORED = ("scores.json", "scores.csv", "score_history.csv")


def test_a_score_save_says_when_it_replaced_a_score_another_window_saved_meanwhile(fresh_project):
    srv, port = running(fresh_project)
    save = lambda body, loaded: json.loads(post(port, "/api/worm/W0001/score", {**body, "loaded": loaded})[1])
    try:
        opened = get(port, "/api/worm/W0001")[1]["score_v"]             # both windows open the image: no score yet
        assert get(port, "/api/worm/W0001/score-version")[1] == {"version": opened}
        a = save(A, opened)                                               # window A
        assert set(a) == {"ok", "saved", "version"} and a["version"] != opened
        assert get(port, "/api/worm/W0001/score-version")[1] == {"version": a["version"]}   # A looks again: its own
        b = save(B, opened)                                               # window B, which never saw A's score
        assert b["replaced"] is True and b["version"] != a["version"]
        stored = json.loads((fresh_project / "scoring" / "scores.json").read_text(encoding="utf-8"))["W0001"]
        assert stored["notes"] == "second window" and "loaded" not in stored
        assert get(port, "/api/worm/W0001/score-version")[1]["version"] == b["version"]  # A looks again: replaced
        assert get(port, "/api/worm/W0001")[1]["score_v"] == b["version"]
        again = save(A, a["version"])                                     # A saves anyway: it wins, and is told
        assert again["replaced"] is True
        assert "replaced" not in save(B, again["version"])               # a window that saw the saved score
        assert get(port, "/api/worm/W0002/score-version")[1] == {"version": opened}       # another image: none saved
        assert get(port, "/api/worm/W9999/score-version")[0] == 404
    finally:
        srv.shutdown()
        srv.server_close()


class FixedTime(real_dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 11, 19, 10, 0, 0)


def test_what_is_stored_is_the_same_with_and_without_the_version(fresh_project, tmp_path, monkeypatch):
    """One scoring window: the same scores.json, scores.csv and score_history.csv byte for byte, and a page
    that sends no version (an earlier one left open) gets the answer it always got. Drafts as before."""
    monkeypatch.setattr(server.dt, "datetime", FixedTime)
    other = tmp_path / "other"
    shutil.copytree(fresh_project, other)
    stored = []
    for project, with_version in ((fresh_project, True), (other, False)):
        srv, port = running(project)
        try:
            for code, body in (("W0001", A), ("W0002", B), ("W0001", B)):
                assert post(port, f"/api/worm/{code}/draft", {"values": {"notes": "half done"}})[0] == 200
                loaded = get(port, f"/api/worm/{code}")[1]
                assert loaded["draft"]["values"] == {"notes": "half done"}
                answer = json.loads(post(port, f"/api/worm/{code}/score",
                                         {**body, **({"loaded": loaded["score_v"]} if with_version else {})})[1])
                assert "replaced" not in answer
                if not with_version:
                    assert answer == {"ok": True, "saved": "2026-11-19 10:00:00"}
                assert get(port, f"/api/worm/{code}")[1]["draft"] is None      # a saved score drops the draft, as before
            assert post(port, "/api/worm/W0003/draft", {"values": {"notes": "kept"}})[0] == 200
        finally:
            srv.shutdown()
            srv.server_close()
        stored.append({n: (project / "scoring" / n).read_bytes() for n in STORED})
        assert json.loads((project / "scoring_drafts" / "drafts.json").read_text(encoding="utf-8"))["W0003"]["values"] == {"notes": "kept"}
    assert stored[0] == stored[1]


def test_the_version_sent_with_an_image_names_the_score_sent_with_it(fresh_project):
    """Found by review: the score and its version were read from scores.json one after the other, so a save
    from another window landing between the two reads paired the old score with the new version, and the
    window that showed the old score was never warned."""
    srv, port = running(fresh_project)
    pr, real, landed = srv.project, srv.project.load, []

    def load(name, default):
        got = real(name, default)
        if name == "scores.json" and not landed:        # another window saves right after the first read
            landed.append(1)
            pr.save_score("W0001", dict(B))
        return got
    pr.load = load
    try:
        sent = get(port, "/api/worm/W0001")[1]
        assert sent["score"] is None                                    # read before the other save landed
        pr.load = real
        now = get(port, "/api/worm/W0001/score-version")[1]["version"]
        assert sent["score_v"] != now                                   # so this window learns of the other save
    finally:
        srv.shutdown()
        srv.server_close()


def history(project):
    """{file of the score history: (its columns, its rows as lists)}, in the order of their names."""
    out = {}
    for f in sorted((project / "scoring").glob("score_history*.csv")):
        with open(f, newline="", encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
        out[f.name] = (rows[0], rows[1:])
    return out


def test_rows_of_the_score_history_fit_their_columns(fresh_project):
    """Once the criteria asked for other answers, each save was added under the columns of the old criteria: "sure" stood under a call."""
    p = fresh_project
    score_as_seen(p)
    f = p / "scoring" / "score_history.csv"
    f.write_text(text(p, "scoring/score_history.csv").replace(read_csv(f)[0]["saved"][:10], "2026-01-05"), encoding="utf-8", newline="")
    old, log = f.read_bytes(), text(p, "log.md")
    m = E.current(p)["form"]["model"]
    save = lambda m: E.save(p, dict(body_with_form(p, m), unlock_reason="one more question"))
    axon = {"label": "axon?", "type": "yesno", "ask": "neuron", "options": ["yes", "no"], "cant_tell": "", "defect": ["no"], "required": True,
            "skip_when": ["missing"], "outcome": "axon defect", "defs": {}}
    assert save({**m, "questions": [axon, *m["questions"]]})["ok"]
    again(p, "W0001", n1_call="dim", n1_axon="no", confidence="sure")
    again(p, "W0002", n1_call="normal", n1_axon="yes")
    named = "scoring/score_history_2.csv: every save of a score from here on. The criteria ask for other answers than the columns of " \
            "score_history.csv, which stays as it is."
    assert text(p, "log.md")[len(log):].count(named) == 1
    neurons(p, ["Neuron 2", "Neuron 1"])                                    # other places, the same columns: it goes on in the same file
    again(p, "W0003")
    assert f.read_bytes() == old and [len(rows) for _, rows in history(p).values()] == [6, 3]
    assert save(m)["ok"]                                                    # the first criteria again: a third file, so the order stays that of time
    again(p, "W0001", n1_call="normal")
    got = history(p)
    assert [len(rows) for _, rows in got.values()] == [6, 3, 1] and "score_history_3.csv: every save" in text(p, "log.md")
    for name, (columns, rows) in got.items():
        assert all(len(r) == len(columns) for r in rows), name
        assert all(dict(zip(columns, r))["confidence"] in ("sure", "unsure") for r in rows), name
    first = dict(zip(got["score_history_2.csv"][0], got["score_history_2.csv"][1][0]))
    assert (first["code"], first["n1_call"], first["n1_axon"]) == ("W0001", "dim", "no") and "n1_axon" not in got["score_history.csv"][0]
    # Unblind reads them all: the days of scoring are those of the first save and the last
    draft = text(unblind(p, finished=True, log=quiet), "methods_text.md")
    assert f"between 2026-01-05 and {real_dt.date.today():%Y-%m-%d}" in draft


def test_only_the_file_that_is_written_has_to_be_free(fresh_project, monkeypatch):
    p = fresh_project
    score_as_seen(p)
    m = E.current(p)["form"]["model"]
    E.save(p, dict(body_with_form(p, {**m, "questions": []}), unlock_reason="fewer"))
    again(p, "W0001")
    looked = []
    monkeypatch.setattr(server, "check_writable", lambda *paths: looked.extend(f.name for f in paths))
    again(p, "W0001")
    assert looked == ["scores.json", "scores.csv", "score_history_2.csv"]


def test_a_second_scorers_history_comes_back_whole(fresh_project, tmp_path):
    from test_scorers import score_package
    pkg = tmp_path / "for_sam"
    scorers.export_package(fresh_project, "Sam", pkg, log=quiet)
    score_package(pkg)
    hist = pkg / "scoring" / "score_history.csv"
    hist.write_text("code,saved,an_older_column\nW0001,2026-01-05 10:00:00,x\n", encoding="utf-8")            # begun with an earlier version
    code = json.loads((pkg / "config.json").read_text(encoding="utf-8"))["scorer_package"]["order"][0]
    server.Project(pkg).save_score(code, {"usable": "yes", "count_this_image": "yes", "cells_seen": "2", "confidence": "sure", "n1_call": "normal",
                                          "n2_call": "normal", "flag_answers": {}})
    assert [len(rows) for _, rows in history(pkg).values()] == [1, 1] and not (pkg / "log.md").exists()
    own = scorers.import_scores(fresh_project, pkg, log=quiet)
    assert history(own) == history(pkg)
