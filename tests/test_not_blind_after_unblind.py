"""What was scored, outlined or left out after the genotypes were revealed is said to be not blind, to the second."""
import time

import pytest

from wormscore import editconfig as E
from wormscore import files, scorers
from wormscore.files import read_csv
from wormscore.server import Project
from wormscore.unblind import first_unblinded, unblind
from test_answers_left_behind import penetrance, score_as_seen

quiet = lambda *a, **k: None


def control_changed(project):
    """A control's call changed to a defect, as somebody who has just seen the genotypes could."""
    code = next(r["code"] for r in read_csv(project / "key" / "key.csv") if r["genotype"] == "control")
    p = Project(project)
    score = dict(p.load("scores.json", {})[code], n1_call="missing")
    score.pop("saved")
    p.save_score(code, score)
    return code


def text(out, name):
    return (out / name).read_text(encoding="utf-8")


def test_a_call_changed_in_the_minute_after_unblind_is_not_blind(fresh_project):
    score_as_seen(fresh_project)
    out = unblind(fresh_project, finished=True, log=quiet)
    minute = first_unblinded(fresh_project)
    time.sleep(1.1)                       # within the same minute nearly always; right in either case
    code = control_changed(fresh_project)
    unblind(fresh_project, finished=True, log=quiet)
    assert penetrance(fresh_project)["control"]["animals_any_affected"] == "1"
    assert [r["code"] for r in read_csv(out / "merged.csv") if r["score_saved_after_unblinding"] == "yes"] == [code]
    assert f"WARNING: 1 image was scored, or had its score changed, after this project was first unblinded ({minute}): {code}." \
        in text(out, "summary.txt")
    assert "1 image was scored, or had its score changed, after the genotypes were first revealed" in text(out, "methods_text.md")
    at = files.first_revealed(fresh_project)
    assert len(at) == 19 and at[:16] == minute               # the first time counts, however often it is unblinded


def test_scores_saved_just_before_unblind_stay_blind(fresh_project):
    score_as_seen(fresh_project)
    unblind(fresh_project, finished=True, log=quiet)
    out = unblind(fresh_project, finished=True, log=quiet)
    assert "score_saved_after_unblinding" not in read_csv(out / "merged.csv")[0]


def test_a_rule_added_in_the_minute_after_unblind_was_added_after_it(fresh_project, monkeypatch):
    score_as_seen(fresh_project)
    monkeypatch.setattr(files, "now", lambda: "2099-01-01 12:00")        # both in one minute, whatever the clock says
    unblind(fresh_project, finished=True, log=quiet)
    cur = E.current(fresh_project)
    sources = [dict(s, **{"from": i}) for i, s in enumerate(cur["sources"])]
    sources[0]["exclude"] = [{"match": "*control_01*", "reason": "damaged"}]
    E.save(fresh_project, {"project_name": cur["project_name"], "sources": sources, "folders_reason": "a damaged worm"})
    out = unblind(fresh_project, finished=True, log=quiet)
    assert "added after the first unblinding" in text(out, "summary.txt")
    assert "so not blind to genotype" in text(out, "methods_text.md")
    assert "before the genotypes were first revealed" not in text(out, "methods_text.md")


@pytest.mark.parametrize("log, at", [
    ("## 2026-12-25 20:15 unblinded\n- 6 images scored at unblinding\n", "2026-12-25 20:15"),        # by an earlier version
    ("## 2026-12-25 20:15 unblinded\n- Genotypes revealed at 2026-12-25 20:15:41. A score saved later is not blind.\n\n"
     "## 2026-12-25 20:50 unblinded\n- Genotypes revealed at 2026-12-25 20:50:02. x\n", "2026-12-25 20:15:41"),
    ("## 2026-12-25 20:15 unblinded\n\n## 2026-12-25 20:16 inventory\n- Genotypes revealed at 2026-12-25 20:15:41. x\n", "2026-12-25 20:15"),
    ("## 2026-12-25 20:15 inventory\n", "")])
def test_when_the_genotypes_were_first_revealed(tmp_path, log, at):
    (tmp_path / "log.md").write_text(log, encoding="utf-8")
    assert files.first_revealed(tmp_path) == at
    assert files.first_revealed(tmp_path / "none") == ""
    saved_after = files.saved_after
    if at:
        minute = len(at) == 16
        assert saved_after("2026-12-25 20:15:55", at) is not minute       # known only to the minute: as before
        assert saved_after("2026-12-25 20:16:00", at) and not saved_after("2026-12-25 20:15:41", at)
        assert not saved_after("2026-12-25 20:14:59", at)
    assert not saved_after("2099-01-01 00:00:00", "")


def test_a_second_scorer_who_began_in_that_minute_is_said_to_be_later(fresh_project, tmp_path):
    score_as_seen(fresh_project)
    pack = scorers.export_package(fresh_project, "Sam", tmp_path / "pack", fraction=1.0, log=quiet)
    unblind(fresh_project, finished=True, log=quiet)
    time.sleep(1.1)
    p = Project(pack)
    for d in sorted((pack / "blind").iterdir()):
        p.save_score(d.name, {"usable": "yes", "count_this_image": "yes", "cells_seen": "2", "confidence": "sure",
                              "n1_call": "normal", "n2_call": "normal", "flag_answers": {}, "notes": ""})
    scorers.import_scores(fresh_project, pack, log=quiet)
    out = unblind(fresh_project, finished=True, log=quiet)
    assert "after the primary analysis had been unblinded" in text(out, "methods_text.md")


# ---------------------------------------------------------------- outlines

def circle(neuron="Neuron 1", x=190):
    return {"label": neuron, "source": "drawn", "type": "ellipse", "cx": x, "cy": 190, "rx": 8, "ry": 8}


def test_outlines_drawn_after_unblind_are_marked_as_scores_are(fresh_project):
    from wormscore.home import project_status
    score_as_seen(fresh_project)
    codes = [r["code"] for r in read_csv(fresh_project / "key" / "key.csv")]
    p = Project(fresh_project)
    p.save_rois(codes[0], [circle()])
    out = unblind(fresh_project, finished=True, log=quiet)
    first = text(out, "methods_text.md")
    late = fresh_project / "scoring" / "outlined_after_unblinding.json"
    assert "joined to genotypes only at unblinding |" in first and not late.exists()
    # looking at them again and saving them as they are changes nothing
    p.save_rois(codes[0], [circle()])
    assert not late.exists()
    p.save_rois(codes[1], [circle()])                 # drawn
    p.save_rois(codes[0], [circle(x=170)])            # moved
    p.save_rois(codes[2], [circle()])
    p.save_rois(codes[2], [])                         # drawn and taken away again: it was looked at
    unblind(fresh_project, finished=True, log=quiet)
    marked = {r["code"] for r in read_csv(out / "merged.csv") if r["outlined_after_unblinding"] == "yes"}
    assert marked == set(codes[:3])
    assert {r["code"] for r in read_csv(out / "per_neuron.csv") if r["outlined_after_unblinding"] == "yes"} == marked
    summary, draft = text(out, "summary.txt"), text(out, "methods_text.md")
    assert "WARNING: 3 images had cells outlined, or outlines changed or removed, after this project was first unblinded" in summary
    assert "[Cells of 3 images were outlined, or their outlines changed or removed, after the genotypes were first revealed on" in draft
    assert "joined to genotypes only at unblinding; the cells of 3 images were outlined, or their outlines changed, after the " \
           "genotypes were revealed, so not blind |" in draft
    assert "3 images with cells outlined, or outlines changed, after the first unblinding" in text(fresh_project, "log.md")
    assert project_status(fresh_project)["results"]["outlined_late"] == 3
    assert "score_saved_after_unblinding" not in read_csv(out / "merged.csv")[0]      # the calls were blind
    assert "saw coded images only |" in draft


def test_the_table_of_who_knew_the_genotype_names_the_scores_saved_late(fresh_project):
    score_as_seen(fresh_project)
    unblind(fresh_project, finished=True, log=quiet)
    time.sleep(1.1)
    control_changed(fresh_project)
    draft = text(unblind(fresh_project, finished=True, log=quiet), "methods_text.md")
    assert "saw coded images only, except 1 image scored or changed after the genotypes were revealed |" in draft


def test_a_second_scorers_package_keeps_no_such_list(fresh_project, tmp_path):
    pack = scorers.export_package(fresh_project, "Sam", tmp_path / "pack", fraction=1.0, log=quiet)
    p = Project(pack)
    p.save_rois(next((pack / "blind").iterdir()).name, [circle()])
    assert not (pack / "scoring" / "outlined_after_unblinding.json").exists()
