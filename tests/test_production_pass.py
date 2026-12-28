"""Production pass of 2026-12-24: what a person doing the whole job found. Each test fails without its fix."""
import json
import shutil
import sys

import pytest

from wormscore import config as C
from wormscore import freshness, methods, rulecheck
from wormscore.files import read_csv, refuse_if_open, write_csv
from wormscore.home import project_status
from wormscore.pipeline import inventory
from wormscore.server import Project
from wormscore.unblind import unblind

quiet = lambda *a, **k: None
RESCUE = "egl-13(ku194); Ex[egl-13p]"


def score(project, unusable=(), leave=(), preset="enhanced", side="unknown"):
    p = Project(project)
    for i, r in enumerate(read_csv(project / "key" / "key.csv")):
        if r["code"] in leave:
            continue
        bad = r["code"] in unusable
        p.save_score(r["code"], {
            "usable": "no" if bad else "yes", "unusable_reason": "damaged animal" if bad else "",
            "count_this_image": "yes", "cells_seen": "" if bad else "2", "n1_call": "" if bad else "normal",
            "n2_call": "" if bad else "dim", "n1_side": side, "n2_side": "unknown", "confidence": "sure",
            "display_preset_when_saved": preset if isinstance(preset, str) else preset[i % 2], "flag_answers": {}, "notes": ""})
    return p


def draft(project):
    return (project / "outputs" / "unblinded" / "methods_text.md").read_text(encoding="utf-8")


# ---------------------------------------------------------------- genotype rules

def test_a_rule_with_a_transgenes_brackets_matches_its_own_name():
    assert C.matches(f"*{RESCUE}*", f"{RESCUE}/worm1.tif")
    assert C.matches("*ynIs[flp-17p::GFP]*", "ynIs[flp-17p::GFP] 3.lif")
    assert C.matches("*worm[12].tif", "a/worm2.tif") and not C.matches("*worm[12].tif", "a/worm3.tif")    # sets still work


def rows_of(*names):
    return [{"source": "s", "relative_path": n} for n in names]


def rules(*pairs, **more):
    return [{"name": "s", "genotypes": [{"match": m, "genotype": g} for m, g in pairs], **more}]


def test_images_and_rules_with_no_match_are_named():
    got = rulecheck.check(rules(("*control*", "control"), ("*N2*", "N2")), rows_of("N2/1.tif", "egl/2.tif", "egl/3.tif"))
    assert got["genotypes"] == {"N2": 1, "UNKNOWN": 2}
    assert any("2 images" in w and "UNKNOWN" in w for w in got["warnings"])
    assert any("*control* for control matches no image" in w for w in got["warnings"])


def test_a_rule_hidden_by_one_above_it_says_so():
    got = rulecheck.check(rules(("*egl*", "egl"), ("*egl; Ex*", "rescue")), rows_of("egl/1.tif", "egl; Ex/1.tif"))
    assert len(got["warnings"]) == 1 and "rules above it take every image" in got["warnings"][0]


def test_rules_that_fit_and_a_default_the_user_chose_say_nothing():
    assert rulecheck.check(rules(("*egl*", "egl"), default_genotype="N2"), rows_of("egl/1.tif", "x/1.tif"))["warnings"] == []


def test_the_home_page_names_the_counts_before_the_build_and_no_genotype_while_blind(fresh_project):
    cfg = json.loads((fresh_project / "config.json").read_text(encoding="utf-8"))
    cfg["sources"][0]["genotypes"].append({"match": "*rescue*", "genotype": "rescue"})
    (fresh_project / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    said = []
    inventory(fresh_project, log=said.append)
    st = project_status(fresh_project)
    assert st["groups"] == {} and st["rule_warnings"] == []        # not even that a rule matches nothing: test_added_while_blind
    assert not any(g in line for line in said + st["rule_warnings"] for g in ("rescue", "mutant"))
    for d in ("blind", "key"):
        shutil.rmtree(fresh_project / d)
    st = project_status(fresh_project)
    assert st["groups"] == {"control": 3, "mutant": 3} and "rescue" in st["rule_warnings"][0]


# ---------------------------------------------------------------- the Methods draft

def test_the_draft_says_which_included_images_the_results_leave_out(fresh_project):
    mutants = [r["code"] for r in read_csv(fresh_project / "key" / "key.csv") if r["genotype"] == "mutant"]
    score(fresh_project, unusable=mutants[:2], leave=mutants[2:])
    out = unblind(fresh_project, finished=True, anyway=True, log=quiet)
    text = draft(fresh_project)
    assert ("The results rest on 3 of the 6 included images: 2 scored as not usable (damaged animal 2) and "
            "1 not scored.") in text
    assert "| Included | Excluded | In the results |" in text
    assert [line.split("|")[-2].strip() for line in text.splitlines() if line.startswith(("| control", "| mutant"))] == ["3", "0"]
    assert "Not usable, so left out of every table below: 2 images (damaged animal 2)" in (out / "summary.txt").read_text(encoding="utf-8")
    assert project_status(fresh_project)["unusable"] == 2


def test_the_draft_describes_only_what_was_done(fresh_project):
    score(fresh_project)
    unblind(fresh_project, finished=True, log=quiet)
    text = draft(fresh_project)
    assert "gave its side" not in text and "The results rest on" not in text and "In the results" not in text
    assert "No cell was outlined in the images the results rest on" in text and "background was the median" not in text
    assert "the same fixed brightness range (Enhanced when each score was saved)" in text


def test_the_draft_names_sides_outlines_and_both_views_when_they_were_used(fresh_project):
    p = score(fresh_project, preset=("full", "enhanced"), side="left")
    p.save_rois("W0001", [{"type": "ellipse", "label": "Neuron 1", "cx": 100, "cy": 100, "rx": 8, "ry": 8, "source": "drawn"}])
    unblind(fresh_project, finished=True, log=quiet)
    text = draft(fresh_project)
    assert "gave its side (left or right; given for 6 of 12)" in text
    assert "background was the median of a ring" in text and "Regions were outlined for 1 neuron in 1 of the 6 images" in text
    assert "3 scores were saved with Enhanced shown and 3 scores were saved with Standard shown" in text


def test_without_the_rows_the_sentences_read_as_before():
    assert methods.shown_range(None) == "the same fixed brightness range"
    assert methods.results_rest_on(6, None, None, "") == ""
    one = {"score_display_preset_when_saved": "enhanced"}
    assert methods.shown_range([one, {}]) == "the same fixed brightness range"        # one score does not say its view
    # a set with the Extra bright range: three, also when nobody saved a score on Standard
    two = [{"score_display_preset_when_saved": r} for r in ("enhanced", "faint")]
    assert methods.shown_range(two, 3).startswith("the same three fixed brightness ranges") and methods.shown_range(two).startswith("the same two")
    assert methods.shown_range([one], 3) == "the same fixed brightness range (Enhanced when each score was saved)"


# ---------------------------------------------------------------- files another program holds

def test_unblind_changes_nothing_while_a_results_file_is_open(fresh_project, monkeypatch):
    p = score(fresh_project)
    out = unblind(fresh_project, finished=True, log=quiet)
    s = {k: v for k, v in p.load("scores.json", {})["W0001"].items() if k != "saved"}
    p.save_score("W0001", {**s, "n1_call": "missing"})
    before = {f.name: f.read_bytes() for f in out.iterdir()}
    import builtins
    real = builtins.open

    def held(f, mode="r", *a, **k):
        if str(f).endswith("penetrance.csv") and mode != "r":
            raise PermissionError(13, "Permission denied")
        return real(f, mode, *a, **k)
    monkeypatch.setattr(builtins, "open", held)
    with pytest.raises(SystemExit, match="penetrance.csv is open in another program"):
        unblind(fresh_project, finished=True, log=quiet)
    monkeypatch.undo()
    assert {f.name: f.read_bytes() for f in out.iterdir()} == before


@pytest.mark.skipif(sys.platform != "win32", reason="Windows locks a file another program holds")
def test_a_file_held_as_excel_holds_it_is_named(tmp_path):
    import ctypes
    f = tmp_path / "merged.csv"
    write_csv(f, [{"a": 1}])
    k = ctypes.windll.kernel32
    k.CreateFileW.restype = ctypes.c_void_p
    h = k.CreateFileW(str(f), 0x80000000, 1, None, 3, 0, None)       # others may read it, not write it
    try:
        with pytest.raises(SystemExit, match="merged.csv is open"):
            refuse_if_open([f], "try again")
    finally:
        k.CloseHandle(ctypes.c_void_p(h))
    refuse_if_open([f, tmp_path / "not there.csv"], "try again")


# ---------------------------------------------------------------- results older than what they were made from

def test_the_home_page_says_when_results_are_old_and_when_they_are_not_blind(fresh_project):
    p = score(fresh_project)
    unblind(fresh_project, finished=True, log=quiet)
    st = project_status(fresh_project)
    assert st["results_changed"] == [] and st["results"]["not_blind"] == 0
    s = {k: v for k, v in p.load("scores.json", {})["W0001"].items() if k != "saved"}
    p.save_score("W0001", {**s, "n1_call": "missing"})
    cfg = json.loads((fresh_project / "config.json").read_text(encoding="utf-8"))
    cfg.setdefault("unblinding", {})["reference_genotype"] = "control"
    (fresh_project / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    key = read_csv(fresh_project / "key" / "key.csv")
    key[0]["genotype"] = "other"
    write_csv(fresh_project / "key" / "key.csv", key)
    assert project_status(fresh_project)["results_changed"] == ["scores", "genotypes", "criteria or analysis settings"]


def test_results_from_before_the_checksums_and_a_moved_folder_say_nothing(fresh_project, tmp_path):
    score(fresh_project)
    out = unblind(fresh_project, finished=True, log=quiet)
    moved = tmp_path / "moved"
    shutil.copytree(fresh_project, moved)
    assert freshness.changed_since(moved, C.load(moved)) == []
    (out / freshness.MADE_FROM).unlink()
    assert freshness.changed_since(fresh_project, C.load(fresh_project)) == []


def test_images_added_to_an_unblinded_project_are_no_changed_genotypes(fresh_project, tmp_path):
    """The Results card said "the genotypes changed after they were made" when only images had been added."""
    from test_add_images import add_new_worms
    from wormscore.pipeline import prepare
    p = score(fresh_project)
    unblind(fresh_project, finished=True, log=quiet)
    changed = lambda: project_status(fresh_project)["results_changed"]
    add_new_worms(fresh_project, tmp_path)
    prepare(fresh_project, add=True, log=quiet)
    assert changed()[0] == "set of images" and "genotypes" not in changed()          # (a folder was added in the settings too)
    s = {k: v for k, v in p.load("scores.json", {})["W0001"].items() if k != "saved"}
    codes = [r["code"] for r in read_csv(fresh_project / "key" / "key.csv") if r["added_on"]]
    assert len(codes) == 4
    p.save_score(codes[0], s)
    assert changed()[:2] == ["scores", "set of images"]
    unblind(fresh_project, finished=True, log=quiet)
    assert changed() == []
    # a second batch, and a genotype that did change: then it is the genotypes
    key = read_csv(fresh_project / "key" / "key.csv")
    write_csv(fresh_project / "key" / "key.csv", key + [{**key[0], "code": "W0099", "added_on": "20990101_000000"}])
    assert changed() == ["set of images"]
    write_csv(fresh_project / "key" / "key.csv", [{**key[0], "genotype": "other"}, *key[1:], {**key[0], "code": "W0099", "added_on": "20990101_000000"}])
    assert changed() == ["genotypes"]
