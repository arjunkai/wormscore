"""A call or an answer renamed or removed after images were scored with it is never read as "not affected".

It used to be: in a project scored with normal, dim and missing, renaming "missing" to "off" with a reason took every
animal called missing out of the affected ones, and the Results card showed the lower penetrance without a word."""
import json

import pytest

from wormscore import config as C
from wormscore import editconfig as E
from wormscore import interim, ranks, scorers, stats
from wormscore.files import read_csv
from wormscore.home import project_status
from wormscore.pipeline import prepare
from wormscore.server import Project
from wormscore.unblind import unblind
from test_analysis_plan import edit_config
from test_scoreform import body_with_form

quiet = lambda *a, **k: None


def score_as_seen(project, **more):
    """Every control normal and normal, every mutant missing and normal, saved as the scoring page saves them."""
    p = Project(project)
    for r in read_csv(project / "key" / "key.csv"):
        mutant = r["genotype"] == "mutant"
        p.save_score(r["code"], {"usable": "yes", "count_this_image": "yes", "cells_seen": "2", "confidence": "sure",
                                 "n1_call": "missing" if mutant else "normal", "n2_call": "normal", "flag_answers": {},
                                 "notes": "", **{k: v[mutant] for k, v in more.items()}})


def rename(project, old, new, reason="a clearer word"):
    m = E.current(project)["form"]["model"]
    m["calls"] = [dict(c, text=new) if c["text"] == old else c for c in m["calls"]]
    return E.save(project, dict(body_with_form(project, m), unlock_reason=reason))


def penetrance(project):
    return {r["genotype"]: r for r in read_csv(project / "outputs" / "unblinded" / "penetrance.csv")}


def test_a_renamed_call_gives_no_percentage_and_says_so_everywhere(fresh_project):
    score_as_seen(fresh_project)
    out = unblind(fresh_project, finished=True, log=quiet)
    first = (out / "penetrance.csv").read_bytes()
    assert penetrance(fresh_project)["mutant"]["penetrance_pct"] == "100.0"

    saved = rename(fresh_project, "missing", "off")
    assert saved["answers_left"] == ['call "missing"']
    log = (fresh_project / "log.md").read_text(encoding="utf-8")
    said = next(line for line in log.splitlines() if "these criteria do not have" in line)
    assert 'call "missing"' in said and "3" not in said           # which, never how many: that is an interim look
    unblind(fresh_project, finished=True, log=quiet)
    mutant, control = penetrance(fresh_project)["mutant"], penetrance(fresh_project)["control"]
    assert (mutant["penetrance_pct"], mutant["ci95_low_pct"], mutant["Neuron 1_affected_pct"]) == ("", "", "")
    assert (mutant[ranks.LEFT_BEHIND], mutant[ranks.WHICH_LEFT]) == ("3", "missing 3")
    assert (control["penetrance_pct"], control[ranks.LEFT_BEHIND]) == ("0.0", "0")
    neurons = [r for r in read_csv(out / "per_neuron.csv") if r["call"] == "missing"]
    assert len(neurons) == 3 and {r["affected"] for r in neurons} == {""}
    summary = (out / "summary.txt").read_text(encoding="utf-8")
    assert '3 counted images have saved answers that the scoring criteria no longer have: the call "missing" (3 times)' in summary
    assert "mutant: no percentage: 3 animals with an answer the criteria no longer have (missing 3)" in summary
    assert "No share of affected animals is given for the genotypes of such images" in (out / "methods_text.md").read_text(encoding="utf-8")
    assert '3 images with saved answers the scoring criteria no longer have (the call "missing" (3 times))' in \
        (fresh_project / "log.md").read_text(encoding="utf-8")
    card = project_status(fresh_project)["results"]["penetrance"]
    assert [(x["genotype"], x["left"], x["which"], x["share"][:4]) for x in card] == [("control", 0, "", "0%, "), ("mutant", 3, "missing 3", "")]
    totals = interim.report(fresh_project)
    assert totals["calls"] == {"normal": 9, "dim": 0, "off": 0, "missing (no longer in the criteria)": 3}
    assert (totals["affected"], totals["judged"]) == (0, 3)

    # the criteria changed back: every number, and the test, as they were
    assert rename(fresh_project, "off", "missing", "back to what was asked")["answers_left"] == []
    unblind(fresh_project, finished=True, log=quiet)
    assert (out / "penetrance.csv").read_bytes() == first
    assert "p_fisher_two_sided" in read_csv(out / "fisher_tests.csv")[0]


def agreement(out, name, measure="neuron call"):
    return next((r["same_answer"], r["pairs"]) for r in read_csv(out / name) if r["measure"] == measure)


def test_a_pair_that_is_left_out_of_an_agreement_is_said(fresh_project, tmp_path):
    """One hidden repeat had a call that was renamed since. Its pair was left out, "3/3 same" where it was 3 of 4, without a word: only the
    images in the results were looked at, and a repeat is none of them. With a second scorer the same."""
    p = fresh_project
    edit_config(p, lambda c: c.update(reliability={"repeat_fraction": 0.2}))
    prepare(p, reassign=True, log=quiet)
    key = {r["code"]: r for r in read_csv(p / "key" / "key.csv")}
    repeat = next(c for c, r in key.items() if r["repeat_of"])
    win = Project(p)
    for c in key:
        win.save_score(c, {"usable": "yes", "count_this_image": "yes", "cells_seen": "2", "confidence": "sure", "n1_call": "normal",
                           "n2_call": "missing" if c == repeat else "normal", "flag_answers": {}, "notes": ""})
    out = unblind(p, finished=True, log=quiet)
    text = lambda name: (out / name).read_text(encoding="utf-8")
    assert agreement(out, "reliability.csv") == ("3", "4") and "no longer have" not in text("summary.txt") + text("methods_text.md")
    assert rename(p, "missing", "off")["answers_left"] == ['call "missing"']
    unblind(p, finished=True, log=quiet)
    assert agreement(out, "reliability.csv") == ("3", "3")
    said = f"WARNING: 1 of the 2 pairs ({repeat}) has an answer that the scoring criteria no longer have: the call \"missing\" (1 time). It is " \
           "left out of the figures that need that answer. Change the criteria back, or score the image again, then unblind again."
    assert said in text("summary.txt")
    assert "[1 of the 2 pairs is left out where it has an answer the criteria no longer have: the call \"missing\" (1 time).]" in text("methods_text.md")
    # a second scorer's package made now, and the other scorer's own image with the old call
    original = key[repeat]["repeat_of"]
    rename(p, "off", "missing", "back")
    win = Project(p)
    win.save_score(original, dict(win.load("scores.json", {})[original], n2_call="missing"))
    rename(p, "missing", "off")
    pkg = tmp_path / "for_sam"
    scorers.export_package(p, "Sam", pkg, fraction=1, log=quiet)
    sam = Project(pkg)
    for c in sam.cfg["scorer_package"]["order"]:
        sam.save_score(c, {"usable": "yes", "count_this_image": "yes", "cells_seen": "2", "confidence": "sure", "n1_call": "normal",
                           "n2_call": "normal", "flag_answers": {}, "notes": ""})
    scorers.import_scores(p, pkg, log=quiet)
    unblind(p, finished=True, log=quiet)
    assert agreement(out, "between_scorers.csv") == ("11", "11")
    assert f"WARNING: 1 of the 6 pairs ({original}) has an answer that the scoring criteria no longer have: the call \"missing\" (1 time). It is" in text("summary.txt")
    assert "[1 of the 6 pairs is left out where it has an answer the criteria no longer have: the call \"missing\" (1 time).]" in text("methods_text.md")


def test_the_results_card_tells_the_two_definitions_of_affected_apart(fresh_project):
    """With a second definition the card listed every genotype twice, and two p values, without saying which is which."""
    edit_config(fresh_project, lambda c: c["unblinding"].update(secondary_defect_calls=["dim"], test_secondary=True))
    prepare(fresh_project, log=quiet)
    score_as_seen(fresh_project, n2_call=("dim", "normal"))           # every control dim, every mutant missing
    unblind(fresh_project, finished=True, log=quiet)
    card = project_status(fresh_project)["results"]
    assert [(x["definition"], x["genotype"], x["affected"], x["again"]) for x in card["penetrance"]] == [
        ("first", "control", 3, False), ("first", "mutant", 3, False), ("second", "control", 3, True), ("second", "mutant", 0, True)]
    assert [(t["definition"], t["a"], t["b"], t["p"]) for t in card["tests"]] == [
        ("first", "control 3/3", "mutant 3/3", "1"), ("second", "control 3/3", "mutant 0/3", "0.1")]
    # a genotype pooled over microscopes has rows of its own too, told apart by the microscope beside them
    edit_config(fresh_project, lambda c: c["unblinding"].update(secondary_defect_calls=[], test_secondary=False, allow_cross_microscope=["calls"]))
    unblind(fresh_project, finished=True, log=quiet)
    card = project_status(fresh_project)["results"]
    assert [(x["definition"], x["system"] == "all microscopes", x["again"]) for x in card["penetrance"]] == [("", False, False)] * 2 + [("", True, True)] * 2


def test_an_answer_renamed_by_hand_in_an_old_project_is_not_tested_either(fresh_project):
    """A project whose log never recorded its criteria runs its tests with a warning; not on answers like these."""
    outcome = {"name": "no dendrite", "questions": ["dendrite"], "defect_answers": ["no"], "unclear_answers": ["can't tell"]}
    edit_config(fresh_project, lambda c: c["unblinding"].update(question_outcomes=[outcome]))
    prepare(fresh_project, log=quiet)
    score_as_seen(fresh_project, n2_dendrite=("yes", "no"), n1_dendrite=("yes", ""))
    (fresh_project / "log.md").write_text("# log\n", encoding="utf-8")
    out = unblind(fresh_project, finished=True, log=quiet)
    assert {r["genotype"]: r["penetrance_pct"] for r in read_csv(out / "question_outcomes.csv")} == {"control": "0.0", "mutant": "100.0"}
    assert "p_fisher_two_sided" in read_csv(out / "question_outcome_tests.csv")[0]

    def absent(c):
        c["scoring"]["neuron_questions"][0]["options"] = ["yes", "absent", "can't tell"]
        c["unblinding"]["question_outcomes"][0]["defect_answers"] = ["absent"]
    edit_config(fresh_project, absent)
    (fresh_project / "log.md").write_text("# log\n", encoding="utf-8")
    unblind(fresh_project, finished=True, log=quiet)
    rows = {r["genotype"]: r for r in read_csv(out / "question_outcomes.csv")}
    assert (rows["mutant"]["penetrance_pct"], rows["mutant"][ranks.WHICH_LEFT]) == ("", "no 3")
    assert "NOT RUN: saved answers are no longer in the scoring criteria (\"dendrite visible?\" \"no\" (3 times))" in \
        read_csv(out / "question_outcome_tests.csv")[0]["note"]
    assert penetrance(fresh_project)["mutant"]["penetrance_pct"] == "100.0"       # the calls are as they were


def test_a_scale_answer_that_was_renamed_gives_no_median():
    q = {"id": "bend", "label": "bend?", "type": "scale", "options": ["none", "slight", "strong"]}
    ro = {"name": "bend score", "question": "bend"}
    cfg = C.merge(C.DEFAULTS, {"scoring": {"neuron_questions": [q]}, "unblinding": {"rank_outcomes": [ro]}})
    row = lambda g, a: {"code": g + a, "system": "A", "genotype": g, "score_n1_call": "normal", "score_n2_call": "normal",
                        "score_n1_bend": a, "score_n2_bend": "none"}
    rows = [row("control", "none"), row("control", "slight"), row("mutant", "strong"), row("mutant", "bent")]
    table, _ = ranks.outcome_table(rows, cfg, ro)
    mutant = next(r for r in table if r["genotype"] == "mutant")
    assert (mutant["median"], mutant[ranks.LEFT_BEHIND], mutant[ranks.WHICH_LEFT]) == ("", 1, "bent 1")
    assert ranks.tests(table, {("A", "control"): [0, 1], ("A", "mutant"): [2]}, ro) == []       # nothing to compare it with
    plain, _ = ranks.outcome_table(rows[:3], cfg, ro)
    assert ranks.LEFT_BEHIND not in plain[0] and plain[1]["median"] == 2                     # other tables stay as they were


@pytest.mark.parametrize("calls", [["normal", "dim"], ["normal", "off"], ["off", "off"]])
def test_which_saved_calls_are_named(calls):
    cfg = C.merge(C.DEFAULTS, {})
    row = {f"score_n{i}_call": c for i, c in enumerate(calls, 1)}
    got = [a for _, a in ranks.unlisted_answers(row, cfg)]
    assert got == [c for c in calls if c == "off"]
    assert stats.penetrance([{**row, "system": "A", "genotype": "g"}], cfg)[0]["penetrance_pct"] == (100.0 if "off" not in calls else "")
