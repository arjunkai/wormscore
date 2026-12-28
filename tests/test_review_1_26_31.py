"""Fixes for the independent review of 1.26.31, one section per review item ("review #N")."""
import json

import pytest

from wormscore import analysis as A
from wormscore import editconfig as E
from wormscore.pipeline import PLAN_LOG, prepare, read_csv
from wormscore.unblind import unblind

from test_analysis_settings import body_of, full, log
from test_results_options import edit_config, write_scores
from test_warnings import first_score_now, later
from test_home import desk  # noqa: F401  (the home server, for review #25)

QUIET = {"log": lambda *a: None}


def score_split(project, saved="2099-01-01 12:00:00"):
    """Every coded image scored: mutants with neuron 1 missing, controls normal."""
    rows = [{"code": r["code"], "usable": "yes", "count_this_image": "yes",
             "n1_call": "missing" if r["genotype"] == "mutant" else "normal", "n2_call": "normal"}
            for r in read_csv(project / "key" / "key.csv")]
    write_scores(project, rows, saved=saved)


# ------------------------------------------------------------------ review #1: a deleted plan is a changed plan

IA = {"single_a": "control", "single_b": "mutant", "double": "mutant"}
PLANS = {
    "comparisons and direction": {"comparisons": [["mutant", "control"]], "alternative": "less"},
    "interaction": {"interaction": IA},
    "secondary definition": {"secondary_defect_calls": ["dim", "missing"], "test_secondary": True},
    "pooling over microscopes": {"allow_cross_microscope": ["calls"]},
    "dim cutoff": {"dim_cutoff_sd": 2},
}


@pytest.mark.parametrize("plan", PLANS.values(), ids=PLANS.keys())
def test_a_plan_deleted_by_hand_after_scoring_runs_no_planned_test(fresh_project, plan):
    edit_config(fresh_project, lambda c: c["unblinding"].update(plan))
    prepare(fresh_project, **QUIET)
    assert PLAN_LOG in log(fresh_project)
    score_split(fresh_project)
    edit_config(fresh_project, lambda c: [c["unblinding"].pop(k) for k in plan])
    out = unblind(fresh_project, finished=True, **QUIET)
    tests = read_csv(out / "fisher_tests.csv")
    assert len(tests) == 1 and tests[0]["note"].startswith("NOT RUN: the analysis plan")
    assert "NOT RUN: the analysis plan" in (out / "summary.txt").read_text(encoding="utf-8")


def test_the_whole_plan_removed_in_the_app_with_a_reason_is_marked_exploratory(fresh_project):
    edit_config(fresh_project, lambda c: c["unblinding"].update(PLANS["comparisons and direction"], interaction=IA))
    prepare(fresh_project, **QUIET)
    score_split(fresh_project)
    first_score_now(fresh_project)
    E.save(fresh_project, full(fresh_project, comparisons=[], alternative="two-sided", interaction={},
                               unlock_reason="the reviewer asked for two-sided tests"))
    assert A.PLAN_AFTER_LOG + "{}" in log(fresh_project)
    later(fresh_project, A.CHANGE_TITLE)
    out = unblind(fresh_project, finished=True, anyway=True, **QUIET)
    (t,) = read_csv(out / "fisher_tests.csv")          # two genotypes, every pair: one test
    assert t["set_before_scoring"] == A.CHANGED_STATUS and "p_fisher_two_sided" in t
    assert "The tests were run on the new plan" in (out / "summary.txt").read_text(encoding="utf-8")
    text = (out / "methods_text.md").read_text(encoding="utf-8")
    assert "because the reviewer asked for two-sided tests; the tests were therefore not set in advance" in text


def test_a_plan_cleared_before_scoring_is_no_plan(fresh_project):
    edit_config(fresh_project, lambda c: c["unblinding"].update(PLANS["comparisons and direction"]))
    prepare(fresh_project, **QUIET)
    edit_config(fresh_project, lambda c: [c["unblinding"].pop(k) for k in ("comparisons", "alternative")])
    prepare(fresh_project, **QUIET)                    # rebuilt before scoring with no plan
    assert log(fresh_project).rstrip().count(PLAN_LOG + "{}") == 1
    score_split(fresh_project)
    out = unblind(fresh_project, finished=True, **QUIET)
    (t,) = read_csv(out / "fisher_tests.csv")
    assert "set_before_scoring" not in t and "p_fisher_two_sided" in t


def test_a_project_that_never_had_a_plan_records_none(fresh_project):
    assert PLAN_LOG not in log(fresh_project)
    prepare(fresh_project, **QUIET)
    assert PLAN_LOG not in log(fresh_project)
    score_split(fresh_project)
    out = unblind(fresh_project, finished=True, **QUIET)
    (t,) = read_csv(out / "fisher_tests.csv")
    assert "set_before_scoring" not in t


# ------------------------------------------------------------------ review #2: genotype rules changed after scoring

def rename_control(project, reason):
    """Change the control rule's genotype in the app after scoring began, with a reason."""
    body = body_of(project)
    body["sources"][0]["genotypes"][0]["genotype"] = "wild type"
    body["folders_reason"] = reason
    E.save(project, body)


def test_a_genotype_rule_changed_after_scoring_is_reported_with_count_date_and_reason(fresh_project):
    import datetime as dt
    score_split(fresh_project)
    n_control = sum(1 for r in read_csv(fresh_project / "key" / "key.csv") if r["genotype"] == "control")
    assert n_control == 3
    rename_control(fresh_project, "the control strain was N2, not a mutant background")
    out = unblind(fresh_project, finished=True, **QUIET)
    today = f"{dt.date.today():%Y-%m-%d}"
    merged = read_csv(out / "merged.csv")
    marked = [r for r in merged if r.get("genotype_changed_after_scoring")]
    assert len(marked) == 3 and all(r["genotype"] == "wild type" for r in marked)
    assert {r["genotype_changed_after_scoring"] for r in marked} == {f"control -> wild type ({today})"}
    summary = (out / "summary.txt").read_text(encoding="utf-8")
    assert (f"NOTE: the genotype rules were changed in the app after scoring began: the genotype of 3 coded images got another "
            f"name on {today} (reason: the control strain was N2, not a mutant background), before the first "
            "unblinding.") in summary
    text = (out / "methods_text.md").read_text(encoding="utf-8")
    assert (f"After scoring began, the genotype rules were changed and the genotype of 3 images got another name on "
            f"{today} because the control strain was N2, not a mutant background, before the genotypes were first "
            "revealed (merged.csv, column genotype_changed_after_scoring).") in text


def test_a_genotype_rule_changed_after_unblinding_says_so(fresh_project):
    score_split(fresh_project)
    first = unblind(fresh_project, finished=True, **QUIET)
    assert "genotype_changed_after_scoring" not in read_csv(first / "merged.csv")[0]
    assert "genotype rules were changed" not in (first / "methods_text.md").read_text(encoding="utf-8")
    rename_control(fresh_project, "renamed for the paper")
    out = unblind(fresh_project, finished=True, **QUIET)
    summary = (out / "summary.txt").read_text(encoding="utf-8")
    assert "(reason: renamed for the paper), after the first unblinding" in summary
    text = (out / "methods_text.md").read_text(encoding="utf-8")
    assert "because renamed for the paper, after the genotypes had first been revealed on " in text


def test_old_change_rows_take_the_reason_from_the_log(fresh_project):
    score_split(fresh_project)
    rename_control(fresh_project, "typed in an earlier version")
    path = fresh_project / "key" / "changes_after_scoring.csv"
    rows = read_csv(path)
    from wormscore.files import write_csv
    write_csv(path, [{k: r[k] for k in ("code", "field", "before", "after", "changed")} for r in rows])
    out = unblind(fresh_project, finished=True, **QUIET)
    assert "(reason: typed in an earlier version), before the first unblinding" in \
        (out / "summary.txt").read_text(encoding="utf-8")


# ------------------------------------------------------------------ review #3: when a late exclusion rule was added

DAMAGED = {"match": "*mutant_01*", "reason": "the animal was damaged"}


def exclude_in_app(project, reason="found on re-reading the notes"):
    body = body_of(project)
    body["sources"][0]["exclude"] = [DAMAGED]
    body["folders_reason"] = reason
    E.save(project, body)


def lock_first_score(project):
    """What the scoring page writes to log.md just before the first score is saved."""
    from wormscore import config as C
    from wormscore.scoreform import record_first_score
    record_first_score(project, C.load(project))


def all_tests(out):
    return read_csv(out / "fisher_tests.csv")


def at(monkeypatch, when):
    """Write the next log.md sections at this time."""
    from wormscore import files
    monkeypatch.setattr(files, "now", lambda: when)


def test_an_exclusion_added_after_the_first_unblinding_is_dated_and_marks_the_tests(fresh_project, monkeypatch):
    at(monkeypatch, "2026-01-01 10:00")
    lock_first_score(fresh_project)
    score_split(fresh_project, saved="2026-01-01 10:05:00")
    at(monkeypatch, "2026-01-02 09:00")
    first = unblind(fresh_project, finished=True, **QUIET)
    assert "late_exclusion" not in all_tests(first)[0]
    at(monkeypatch, "2026-01-03 09:00")
    exclude_in_app(fresh_project)
    out = unblind(fresh_project, finished=True, **QUIET)
    text = (out / "methods_text.md").read_text(encoding="utf-8")
    assert "Inclusion rules were set before scoring" not in text
    assert "Inclusion rules were set before the images were coded and applied without regard to genotype: 6 of 6" in text
    assert ("After the images were coded, 1 image was left out because the animal was damaged, by an exclusion rule "
            "added after the genotypes were first revealed on 2026-01-02, so not blind to genotype.") in text
    (t,) = all_tests(out)
    assert t["late_exclusion"] == "1 image left out by an exclusion rule added after the first unblinding"
    assert "(added after the first unblinding)" in (out / "summary.txt").read_text(encoding="utf-8")


def test_an_exclusion_added_after_scoring_began_but_before_unblinding(fresh_project, monkeypatch):
    at(monkeypatch, "2026-01-01 10:00")
    lock_first_score(fresh_project)
    score_split(fresh_project, saved="2026-01-01 10:05:00")
    at(monkeypatch, "2026-01-01 11:00")
    exclude_in_app(fresh_project)
    at(monkeypatch, "2026-01-02 09:00")
    out = unblind(fresh_project, finished=True, **QUIET)
    text = (out / "methods_text.md").read_text(encoding="utf-8")
    assert ("1 image was left out because the animal was damaged, by an exclusion rule added after scoring began, "
            "before the genotypes were first revealed.") in text
    assert "Inclusion rules were set before the images were coded" in text
    (t,) = all_tests(out)
    assert t["late_exclusion"] == "1 image left out by an exclusion rule added after scoring began"


def test_an_exclusion_added_by_hand_before_scoring_reads_as_set_before_scoring(fresh_project):
    edit_config(fresh_project, lambda c: c["sources"][0].update(exclude=[DAMAGED]))
    lock_first_score(fresh_project)
    score_split(fresh_project)
    out = unblind(fresh_project, finished=True, **QUIET)
    text = (out / "methods_text.md").read_text(encoding="utf-8")
    assert "Inclusion rules were set before scoring and applied without regard to genotype: 6 of 6" in text
    assert ("1 image was left out because the animal was damaged, by an exclusion rule added after coding, "
            "before scoring began") in text
    assert "late_exclusion" not in all_tests(out)[0]


def test_an_exclusion_with_no_record_of_when_it_was_added_is_bracketed(fresh_project):
    score_split(fresh_project)
    edit_config(fresh_project, lambda c: c["sources"][0].update(exclude=[DAMAGED]))
    out = unblind(fresh_project, finished=True, **QUIET)
    text = (out / "methods_text.md").read_text(encoding="utf-8")
    assert ("1 image was left out because the animal was damaged, by an exclusion rule added after coding [state "
            "whether before or after scoring began]") in text
    (t,) = all_tests(out)
    assert t["late_exclusion"] == "1 image left out by an exclusion rule added at a time not recorded"


# ------------------------------------------------------------------ review #4: no Methods sentence for a test not run

def full_plan(c):
    from test_ranks import SCALE_Q
    c["scoring"]["neuron_questions"] = [dict(SCALE_Q)]
    c["unblinding"].update(
        comparisons=[["mutant", "control"]], alternative="greater", interaction=IA, dim_cutoff_sd=3,
        question_outcomes=[{"name": "short dendrite", "questions": ["dl"], "defect_answers": ["short"]}],
        rank_outcomes=[{"name": "dendrite length", "question": "dl", "cutoff": "short"}])


def score_dl(project):
    rows = [{"code": r["code"], "usable": "yes", "count_this_image": "yes", "n1_call": "normal", "n2_call": "normal",
             "n1_dl": "short" if r["genotype"] == "mutant" else "full", "n2_dl": "full"}
            for r in read_csv(project / "key" / "key.csv")]
    write_scores(project, rows)


TEST_WORDS = ("Fisher's exact", "Bonferroni", "Mann-Whitney", "Genetic interaction was tested",
              "The hypothesis counted as supported", "set before scoring, was compared")


def statistics(out):
    text = (out / "methods_text.md").read_text(encoding="utf-8")
    return text[text.index("**Statistics.**"):text.index("## Images per genotype")]


def test_a_plan_changed_by_hand_leaves_no_test_in_the_methods_draft(fresh_project):
    edit_config(fresh_project, full_plan)
    prepare(fresh_project, **QUIET)
    score_dl(fresh_project)
    ran = statistics(unblind(fresh_project, finished=True, **QUIET))
    assert all(w in ran for w in TEST_WORDS[:4])            # the planned tests ran and are described
    edit_config(fresh_project, lambda c: c["unblinding"].update(alternative="less"))
    out = unblind(fresh_project, finished=True, **QUIET)
    text = statistics(out)
    assert not [w for w in TEST_WORDS if w in text], text
    assert ("No statistical test was run: the analysis plan in config.json differs from the one recorded in the "
            "project log before scoring began, so only descriptive results are reported.") in text
    assert "A genetic interaction test (product model) was planned but not run." in text
    measurement = (out / "methods_text.md").read_text(encoding="utf-8")
    assert "Before scoring, a measured cutoff was recorded" not in measurement
    assert "cutoff 3 set before scoring" not in (out / "summary.txt").read_text(encoding="utf-8")


def test_a_comparison_that_could_not_be_made_is_not_described_as_a_test(fresh_project):
    edit_config(fresh_project, lambda c: c["unblinding"].update(comparisons=[["wild type", "control"]]))
    prepare(fresh_project, **QUIET)
    score_split(fresh_project)
    out = unblind(fresh_project, finished=True, **QUIET)
    assert read_csv(out / "fisher_tests.csv")[0]["note"] == "no comparison possible"
    text = statistics(out)
    assert "Bonferroni correction for 0 tests" not in text
    assert ("The share of affected animals could not be compared: no planned pair of genotypes had counted "
            "animals to compare (summary.txt).") in text


# ------------------------------------------------------------------ review #5: a count is "higher", not "worse"

CELLS_Q = {"id": "cells", "label": "Cells seen", "type": "count", "options": ["0", "1", "2"]}


def test_a_count_outcome_reports_higher_counts_not_worse_scores(fresh_project):
    def change(c):
        c["scoring"]["animal_questions"] = [dict(CELLS_Q)]
        c["unblinding"].update(rank_outcomes=[{"name": "cell count", "question": "cells"}],
                               comparisons=[["mutant", "control"]])
    edit_config(fresh_project, change)
    prepare(fresh_project, **QUIET)
    key = read_csv(fresh_project / "key" / "key.csv")
    mutant_counts = iter(["0", "1", "0"])
    write_scores(fresh_project, [{"code": r["code"], "usable": "yes", "count_this_image": "yes", "n1_call": "normal",
                                  "n2_call": "normal",
                                  "a_cells": next(mutant_counts) if r["genotype"] == "mutant" else "2"} for r in key])
    out = unblind(fresh_project, finished=True, **QUIET)
    (t,) = read_csv(out / "rank_outcome_tests.csv")
    # by hand: no mutant animal (0, 1, 0) has more cells than any control (2, 2, 2), so U = 0 and A = 0 / 9
    assert "prob_a_worse" not in t and float(t["prob_a_higher"]) == 0 and float(t["cliffs_delta"]) == -1
    summary = (out / "summary.txt").read_text(encoding="utf-8")
    assert "scores worse" not in summary
    assert "mutant (n=3) vs control (n=3): mutant has the higher count in 0% of animal pairs (ties half)" in summary
    text = statistics(out)
    assert "scores worse" not in text
    assert ("The effect size is the probability that an animal of the first genotype has a higher count than one of "
            "the second (ties counted half)") in text


def test_a_scale_outcome_still_reports_worse_scores(fresh_project):
    edit_config(fresh_project, full_plan)
    prepare(fresh_project, **QUIET)
    score_dl(fresh_project)
    out = unblind(fresh_project, finished=True, **QUIET)
    mw = next(t for t in read_csv(out / "rank_outcome_tests.csv") if t["test"].startswith("Mann"))
    assert float(mw["prob_a_worse"]) == 1 and "prob_a_higher" not in mw        # every mutant is short, every control full
    assert "mutant scores worse in 100% of animal pairs" in (out / "summary.txt").read_text(encoding="utf-8")


# ------------------------------------------------------------------ review #6: the date genotypes were first revealed

def test_unblinding_again_keeps_the_date_the_codes_were_first_linked_back(fresh_project, monkeypatch):
    import datetime as dt
    score_split(fresh_project, saved="2026-01-01 10:05:00")
    at(monkeypatch, "2026-01-02 09:00")
    first = unblind(fresh_project, finished=True, **QUIET)
    assert "Codes were linked back to genotypes on " in (first / "methods_text.md").read_text(encoding="utf-8")
    at(monkeypatch, "2026-02-10 09:00")
    out = unblind(fresh_project, finished=True, **QUIET)
    text = (out / "methods_text.md").read_text(encoding="utf-8")
    today = f"{dt.date.today():%Y-%m-%d}"
    assert (f"Codes were first linked back to genotypes on 2026-01-02; these results were computed again on {today}, "
            "after 6 images had been scored.") in text


# ------------------------------------------------------------------ review #7: one-sided tests are named as one-sided

def test_one_sided_tests_are_named_as_one_sided_in_the_methods_draft(fresh_project):
    edit_config(fresh_project, full_plan)
    prepare(fresh_project, **QUIET)
    score_dl(fresh_project)
    text = statistics(unblind(fresh_project, finished=True, **QUIET))
    assert ("compared by one-sided Fisher's exact test (whether the first genotype of each pair is more often "
            "affected; mutant vs control)") in text
    assert ("Genotypes were compared with the one-sided Mann-Whitney test (whether the first genotype scores worse) "
            "on one value per animal") in text
    assert ("a cutoff set before scoring, was compared with one-sided Fisher's exact test (whether the first "
            "genotype is more often at or past it).") in text
    assert ("compared with this value by a one-sided one-sample binomial test (whether the observed share is "
            "above the expected one)") in text
    assert "greater" not in text


# ------------------------------------------------------------------ review #8: a question cannot take a neuron's own column

@pytest.mark.parametrize("label", ["Side", "Call", "call"])
def test_a_neuron_question_named_side_or_call_gets_its_own_id(label):
    from wormscore import scoreform as S
    from wormscore import config as C
    model = S.to_model_cfg(C.merge(C.DEFAULTS, {}))
    for given in (None, label.lower()):          # a new question, and one sent with that id
        model["questions"] = [{"label": label, "type": "yesno", "ask": "neuron", **({"id": given} if given else {})}]
        (q,) = S.clean(model)["questions"]
        assert q["id"] not in ("side", "call") and q["id"].startswith(label.lower())


@pytest.mark.parametrize("qid", ["side", "call"])
def test_config_check_refuses_a_neuron_question_with_a_neuron_column_id(qid):
    from wormscore import config as C
    cfg = C.merge(C.DEFAULTS, {"scoring": {"neuron_questions": [{"id": qid, "label": "x", "options": ["yes", "no"]}]}})
    with pytest.raises(SystemExit, match="is used for each neuron's own"):
        C.check(cfg)


def test_one_sided_less_and_the_likelihood_ratio_test_are_named():
    from wormscore import config as C
    from wormscore import methods
    cfg = C.merge(C.DEFAULTS, {"unblinding": {"alternative": "less", "comparisons": [["a", "b"]],
                                              "interaction": dict(IA, test="likelihood_ratio")}})
    t = {"system": "A", "set_before_scoring": "yes", "observed_vs_expected": "lower"}
    (ia,) = methods.interaction_sentence(cfg, [t])
    assert ("tested by a one-sided likelihood-ratio test (whether the observed share is below the expected one), "
            "with 1 degree of freedom, that fits") in ia
    assert ("one-sided Fisher's exact test (whether the first genotype of each pair is less often affected; a vs b)"
            in methods.fisher_sentence(cfg, [{"definition": "primary"}]))
    two = C.merge(C.DEFAULTS, {"unblinding": {"interaction": dict(IA, test="likelihood_ratio")}})
    assert "tested by a two-sided likelihood-ratio test, with 1 degree of freedom" in methods.interaction_sentence(two, [t])[0]


# ------------------------------------------------------------------ review #9: the "worst" roll-up keeps only worst animals

def test_animals_kept_at_the_worst_level_with_a_neuron_unseen_are_counted_and_warned(fresh_project):
    from test_ranks import SCALE_Q

    def change(c):
        c["scoring"]["neuron_questions"] = [dict(SCALE_Q)]
        c["unblinding"].update(rank_outcomes=[{"name": "dendrite length", "question": "dl"}],
                               comparisons=[["mutant", "control"]])
    edit_config(fresh_project, change)
    prepare(fresh_project, **QUIET)
    # mutants: unseen + short (kept at the worst level), unseen + full (left out), full + partial (value 1)
    mutants = iter([("missing", "", "normal", "short"), ("missing", "", "normal", "full"),
                    ("normal", "full", "normal", "partial")])
    rows = []
    for r in read_csv(fresh_project / "key" / "key.csv"):
        c1, d1, c2, d2 = next(mutants) if r["genotype"] == "mutant" else ("normal", "full", "normal", "full")
        rows.append({"code": r["code"], "usable": "yes", "count_this_image": "yes",
                     "n1_call": c1, "n1_dl": d1, "n2_call": c2, "n2_dl": d2})
    write_scores(fresh_project, rows)
    out = unblind(fresh_project, finished=True, **QUIET)
    table = {r["genotype"]: r for r in read_csv(out / "rank_outcomes.csv")}
    assert (table["mutant"]["animals"], table["mutant"]["left_out_not_assessed"]) == ("2", "1")
    assert (table["mutant"]["kept_at_worst_with_neuron_unassessed"],
            table["control"]["kept_at_worst_with_neuron_unassessed"]) == ("1", "0")
    summary = (out / "summary.txt").read_text(encoding="utf-8")
    assert ("WARNING: 1 animal with a neuron not assessed was kept only because another neuron was at the worst "
            "level (OME-TIFF (instrument not named) | mutant 1)") in summary
    text = statistics(out)
    assert ("1 animal was kept this way (mutant 1). Because an animal with a neuron not assessed is kept only at the "
            "worst level, a genotype with more neurons not assessed is shifted toward the worst level, which can make "
            "this comparison significant with no real difference") in text


def test_the_worst_roll_up_adds_no_column_when_every_neuron_was_assessed(fresh_project):
    edit_config(fresh_project, full_plan)
    prepare(fresh_project, **QUIET)
    score_dl(fresh_project)
    out = unblind(fresh_project, finished=True, **QUIET)
    assert "kept_at_worst_with_neuron_unassessed" not in read_csv(out / "rank_outcomes.csv")[0]
    assert "kept this way" not in statistics(out)


# ------------------------------------------------------------------ review #10: penetrance depends on neurons assessed

def test_penetrance_from_two_neurons_and_from_one_differs_as_by_hand():
    # by hand: 30% of neurons defective. Both neurons seen: 1 - 0.7^2 = 51%. With each neuron unseen 40% of the
    # time: (0.36 x 0.51 + 0.48 x 0.30) / 0.84 = 39.0% of assessed animals.
    from wormscore import config as C
    from wormscore import stats
    from test_ranks import SCALE_Q
    oc = {"name": "short", "questions": ["dl"], "defect_answers": ["short"]}
    cfg = C.merge(C.DEFAULTS, {"scoring": {"neuron_questions": [SCALE_Q]}, "unblinding": {"question_outcomes": [oc]}})
    import random
    rng = random.Random(1)
    rows = []
    for g, unseen in (("seen", 0.0), ("unseen", 0.4)):
        for _ in range(20000):
            n = [("missing", "") if rng.random() < unseen else ("normal", "short" if rng.random() < 0.3 else "full")
                 for _ in range(2)]
            rows.append({"system": "A", "genotype": g, "score_n1_call": n[0][0], "score_n1_dl": n[0][1],
                         "score_n2_call": n[1][0], "score_n2_dl": n[1][1]})
    t = {r["genotype"]: r for r in stats.outcome_table(rows, cfg, oc)}
    assert abs(t["seen"]["penetrance_pct"] - 51.0) < 1.5 and abs(t["unseen"]["penetrance_pct"] - 39.0) < 1.5
    assert t["seen"]["animals_with_neuron_not_assessed"] == 0 and t["unseen"]["animals_with_neuron_not_assessed"] > 0


def test_unequal_neurons_assessed_are_counted_and_warned(fresh_project):
    from test_ranks import SCALE_Q

    def change(c):
        c["scoring"]["neuron_questions"] = [dict(SCALE_Q)]
        c["unblinding"]["question_outcomes"] = [{"name": "short dendrite", "questions": ["dl"],
                                                 "defect_answers": ["short"]}]
    edit_config(fresh_project, change)
    prepare(fresh_project, **QUIET)
    mutants = iter([("missing", "", "normal", "short"), ("missing", "", "normal", "full"),
                    ("normal", "full", "normal", "full")])
    rows = []
    for r in read_csv(fresh_project / "key" / "key.csv"):
        c1, d1, c2, d2 = next(mutants) if r["genotype"] == "mutant" else ("normal", "full", "normal", "full")
        rows.append({"code": r["code"], "usable": "yes", "count_this_image": "yes",
                     "n1_call": c1, "n1_dl": d1, "n2_call": c2, "n2_dl": d2})
    write_scores(fresh_project, rows)
    out = unblind(fresh_project, finished=True, **QUIET)
    t = {r["genotype"]: r for r in read_csv(out / "question_outcomes.csv")}
    assert (t["mutant"]["animals"], t["mutant"]["animals_with_neuron_not_assessed"]) == ("3", "2")
    assert t["control"]["animals_with_neuron_not_assessed"] == "0"
    summary = (out / "summary.txt").read_text(encoding="utf-8")
    assert ("WARNING: the share of animals with a neuron not assessed differs by more than 20 points between groups "
            "(control 0 of 3, mutant 2 of 3)") in summary
    assert ("2 of 6 animals had a neuron not assessed (control 0 of 3, mutant 2 of 3). An animal with fewer neurons "
            "assessed has fewer chances to be counted defective, so this share depends on how many neurons were "
            "assessed") in statistics(out)


# ------------------------------------------------------------------ review #11: exclude_animal, as the code applies it

@pytest.mark.parametrize("scope", ["neuron", "side"])
def test_exclude_animal_is_described_as_applied(scope):
    from wormscore import config as C
    from wormscore import methods, stats
    q = {"id": "dl", "label": "Dendrite", "options": ["full", "short", "can't tell"]}
    oc = {"name": "short", "questions": ["dl"], "defect_answers": ["short"], "unclear_answers": ["can't tell"],
          "unclear": "exclude_animal"}
    key = "neuron_questions" if scope == "neuron" else "side_questions"
    cfg = C.merge(C.DEFAULTS, {"scoring": {key: [q]}, "unblinding": {"question_outcomes": [oc]}})
    if scope == "neuron":
        row = {"score_n1_call": "normal", "score_n1_dl": "can't tell", "score_n2_call": "normal", "score_n2_dl": "short"}
        clean = dict(row, score_n2_dl="full")
    else:
        row = {"score_left_dl": "can't tell", "score_right_dl": "short"}
        clean = dict(row, score_right_dl="full")
    # what the code does: another defective neuron (side) counts the animal; otherwise it is left out
    assert stats.outcome_state(row, cfg, oc) == "defect" and stats.outcome_state(clean, cfg, oc) == "unclear"
    (s,) = methods.outcome_sentences(cfg, [])
    assert f"an answer of can't tell left out the animal unless another {scope} was defective" in s


def test_an_animal_outcome_of_two_questions_says_a_defect_answer_wins():
    from wormscore import config as C
    from wormscore import methods, stats
    qs = [{"id": i, "label": i, "options": ["yes", "no", "can't tell"]} for i in ("a1", "a2")]
    oc = {"name": "x", "questions": ["a1", "a2"], "defect_answers": ["no"], "unclear_answers": ["can't tell"]}
    cfg = C.merge(C.DEFAULTS, {"scoring": {"animal_questions": qs}, "unblinding": {"question_outcomes": [oc]}})
    assert stats.outcome_state({"score_a_a1": "can't tell", "score_a_a2": "no"}, cfg, oc) == "defect"
    (s,) = methods.outcome_sentences(cfg, [])
    assert "left the animal out unless another of these questions had a defect answer" in s


# ------------------------------------------------------------------ review #12: the interaction test's limits

IA3 = {"single_a": "a", "single_b": "b", "double": "ab", "expected_direction": "higher", "test": "likelihood_ratio"}


def pen(system, genotype, k, n):
    return {"system": system, "genotype": genotype, "animals": n, "animals_any_affected": k}


def test_the_interaction_draft_names_its_assumption_its_correction_and_every_verdict():
    from wormscore import config as C
    from wormscore import methods, stats
    from wormscore.unblind import verdict
    cfg = C.merge(C.DEFAULTS, {"unblinding": {"interaction": IA3, "reference_genotype": "wt"}})
    ia = C.interaction(cfg)
    rows = [pen(s, g, k, 20) for s in ("A", "B") for g, k in (("a", 4), ("b", 6), ("ab", 19), ("wt", 2 if s == "A" else 0))]
    tests = stats.interaction_tests(rows, ia)
    for t in tests:
        t["set_before_scoring"], t["hypothesis"] = "yes", verdict(t, ia)
    assert [t["n_tests"] for t in tests] == [2, 2]
    # product model by hand: 1 - 0.8 x 0.7 = 0.44 expected, 19/20 observed: higher on both microscopes
    assert [t["expected_double_pct"] for t in tests] == [44.0, 44.0]
    text = " ".join(methods.interaction_sentence(cfg, tests, wild_type={"A": "2/20"}))
    assert ("Mani et al. define the models for fitness relative to the wild type; here they were applied to the share "
            "of unaffected animals (1 - P), taking the wild type as never affected [wt: 2/20 affected on A, so the "
            "expected value there is not Mani et al.'s; discuss].") in text
    assert "Bonferroni-corrected for 2 tests" in text
    assert ("it was higher on A (supported) and higher on B (supported)") in text
    assert ("a large-sample approximation: with few affected animals it rejects a true model more often than 5% (9% of "
            "2,000 simulated runs with 5% of each single mutant affected and 20 animals per genotype)") in text
    assert stats.wild_type_affected(rows, ia, "wt") == {"A": "2/20"}
    assert stats.wild_type_affected(rows, ia, "a") == {}          # a reference inside the test is not a wild type


# ------------------------------------------------------------------ review #13: the cutoff test is corrected on its own

def test_the_cutoff_test_is_said_to_be_corrected_apart_from_the_mann_whitney_test(fresh_project):
    edit_config(fresh_project, full_plan)
    prepare(fresh_project, **QUIET)
    score_dl(fresh_project)
    out = unblind(fresh_project, finished=True, **QUIET)
    tests = read_csv(out / "rank_outcome_tests.csv")
    mw = next(t for t in tests if t["test"].startswith("Mann"))
    cut = next(t for t in tests if t["test"].startswith("Fisher"))
    assert (mw["n_tests"], cut["n_tests"]) == ("1", "1")       # one planned pair; each kind corrected on its own
    # by hand: 3 of 3 mutants short, 0 of 3 controls; one-sided Fisher p = 1 / C(6, 3) = 0.05, times 1 test
    assert float(cut["p_bonferroni"]) == pytest.approx(0.05, abs=1e-4)
    assert ("It was Bonferroni-corrected for its own 1 test, separately from the Mann-Whitney test of the same "
            "outcome.") in statistics(out)


# ------------------------------------------------------------------ review #14: the neuron-call interval resamples images

def test_the_neuron_call_interval_by_image_matches_one_pair_per_image():
    from wormscore import stats
    cats = ["normal", "dim", "missing"]
    one = ([("normal", "normal")] * 9 + [("dim", "dim")] * 4 + [("dim", "normal")] * 2 + [("missing", "missing")] * 3
           + [("missing", "dim")] * 2)
    twice = [p for p in one for _ in range(2)]                 # each image's two neurons scored alike
    groups = [k for k in range(len(one)) for _ in range(2)]
    row = stats.agreement_row("neuron call", twice, cats, weighted=True, extra=True, groups=groups)
    single = stats.extra_agreement(one, cats, weighted=True)
    # resampling images of identical neuron pairs draws the same kappas as resampling the single pairs
    assert (row["kappa_ci95_low_by_image"], row["kappa_ci95_high_by_image"]) == \
        (single["kappa_ci95_low"], single["kappa_ci95_high"])
    # resampling neurons one by one treats the copies as independent: a narrower interval
    assert row["kappa_ci95_high"] - row["kappa_ci95_low"] < single["kappa_ci95_high"] - single["kappa_ci95_low"]
    assert row["kappa"] == stats.kappa(one, cats, True)


def test_only_the_neuron_call_row_gets_the_interval_by_image():
    from wormscore import config as C
    from wormscore import stats
    cfg = C.merge(C.DEFAULTS, {"reliability": {"extra_statistics": True}})
    a = {"score_usable": "yes", "score_n1_call": "normal", "score_n2_call": "dim", "score_cells_seen": "2"}
    rows = stats.reliability([(a, dict(a)), (a, dict(a, score_n2_call="normal"))], cfg)
    by = {r["measure"]: r for r in rows}
    assert "kappa_ci95_low_by_image" in by["neuron call"] and "kappa_ci95_low_by_image" not in by["usable"]


# ------------------------------------------------------------------ review #15: bleed-through controls and their limits

def write_bleed(project, **kinds):
    (project / "outputs").mkdir(parents=True, exist_ok=True)
    base = {"from": "mCherry", "into": "GFP", "folder": "c", "images": 4, "median_pct": 2.0, "min_pct": 1.0,
            "max_pct": 3.0, "skipped": 0, "measured": "2026-01-01 10:00"}
    (project / "outputs" / "bleed_through.json").write_text(
        json.dumps({k: dict(base, kind=k, **v) for k, v in kinds.items()}), encoding="utf-8")


@pytest.mark.parametrize("check, signal, said", [
    (None, None, "control images [state whether they were taken at the project's settings], as the"),
    ({"same": 4, "different": 0, "not recorded": 0}, 500.0,
     "control images taken at the same settings as the project's images (the settings each file records match), as"),
    ({"same": 3, "different": 1, "not recorded": 0}, 500.0,
     "control images [1 of 4 control images were recorded at settings that match none of the project's images; "
     "state why], as"),
    ({"same": 0, "different": 0, "not recorded": 4}, 40.0,
     "[The labelled channel's signal was low (median 40 grey levels above background), where this slope is "
     "unreliable"),
])
def test_the_bleed_through_sentence_says_what_was_checked(tmp_path, check, signal, said):
    from wormscore import bleed
    extra = {} if check is None else {"settings_check": check, "median_signal": signal}
    write_bleed(tmp_path, **{"identity-only": extra})
    text = bleed.methods_sentence(tmp_path)
    assert said in text
    assert "taken at the same settings, as" not in text
    assert "(pixels at either channel's highest value in the image left out: saturated pixels, or the brightest" in text
    assert ("signal was low" in text) == (signal is not None and signal < 100)


def test_the_slope_reports_the_labelled_signal_and_settings_are_compared():
    import numpy as np
    from wormscore import bleed
    src = np.full((1, 40, 40), 10.0)
    src[0, :10, :10] = 60.0                 # 100 signal pixels, 50 above the background of 10
    src[0, 0, 0] = 61.0                     # the image's highest value: left out
    tgt = 5.0 + 0.04 * (src - 10.0)         # 4% bleed-through
    pct, n, signal = bleed.slope(src, tgt, level=True)
    assert (round(pct, 6), n, signal) == (4.0, 99, 50.0)
    known = {("Leica", "HyD gain 100")}
    assert bleed.settings_status({"system": "Leica", "settings": "HyD gain 100"}, known) == "same"
    assert bleed.settings_status({"system": "Leica", "settings": "HyD gain 120"}, known) == "different"
    assert bleed.settings_status({"system": "Leica", "settings": ""}, known) == "not recorded"
    assert bleed.settings_status({"system": "Leica", "settings": "x"}, None) == "not recorded"


# ------------------------------------------------------------------ review #16: the autofluorescence paragraph

def test_the_autofluorescence_paragraph_says_how_the_channel_and_plane_were_chosen(tmp_path):
    from wormscore import autofluor
    d = tmp_path / "outputs" / "unblinded"
    d.mkdir(parents=True)
    (d / autofluor.SUMMARY).write_text(json.dumps({
        "channel": "CFP", "regions": 10, "flagged": 2, "cutoff_sd": 3.0,
        "by_genotype": {"control": {"regions": 5, "flagged": 0}, "mutant": {"regions": 5, "flagged": 2}},
        "skipped": {}, "checked": "2026-01-01 10:00"}), encoding="utf-8")
    text = autofluor.methods_sentence(tmp_path)
    assert "which carries no label" not in text
    assert ("the CFP channel, which wormscore does not use as the reporter, an identity channel or brightfield "
            "[confirm that it carries no label in these animals]") in text
    assert ("in the plane where the region's unfiltered reporter mean is highest and the planes either side of it "
            "(the measurements' sharpest plane uses the median-filtered mean, so the two can differ by a plane)") in text
    assert "(2 of 10 regions; control, 0 of 5; mutant, 2 of 5)" in text


# ------------------------------------------------------------------ review #17: dark images, per session

def ff_session(i, dark):
    return {"index": i, "system": "Zeiss", "settings": f"s{i}", "day": "2026-01-0" + str(i + 1), "images": 3,
            "width": 64, "height": 64, "brightness": 1000.0, "dark": dark, "dark_level": 100.0 if dark else 0.0,
            "light_min_pct": 80.0, "light_max_pct": 110.0, "factor": 1.0}


@pytest.mark.parametrize("darks, folder, said", [
    ((True, True), "dark", "dark images taken with the light off were subtracted"),
    ((True, False), "dark", "dark images taken with the light off were subtracted for 1 of 2 sessions; the "
                            "other had none at its settings, so its camera offset was taken as zero"),
    ((False, False), "dark", "dark images were given but matched no session's settings, so the camera offset was "
                             "taken as zero"),
    ((False, False), "", "no dark images were taken, so the camera offset was taken as zero"),
])
def test_the_flat_field_sentence_says_which_sessions_had_dark_images(tmp_path, darks, folder, said):
    from wormscore import config as C
    from wormscore import flatfield as FF
    d = tmp_path / "outputs" / FF.FOLDER
    d.mkdir(parents=True)
    (d / "sessions.json").write_text(json.dumps({"sessions": [ff_session(i, x) for i, x in enumerate(darks)],
                                                 "reference_images": 6, "dark_folder": folder}), encoding="utf-8")
    cfg = C.merge(C.DEFAULTS, {FF.KEY: {"across_field": True, "between_sessions": False}})
    text = FF.methods_sentence(tmp_path, cfg)
    assert f"(2 sessions, 6 reference images; {said})." in text


# ------------------------------------------------------------------ review #18: images wider than the display frame

def test_images_wider_than_the_display_frame_are_counted_in_the_methods_draft(fresh_project):
    from wormscore import methods
    from wormscore import config as C
    from wormscore.files import write_csv
    inv_path = fresh_project / "outputs" / "inventory.csv"
    inv = read_csv(inv_path)
    key = read_csv(fresh_project / "key" / "key.csv")
    cfg = C.load(fresh_project)
    frame_um = cfg["display"]["frame_px"] * cfg["display"]["display_um_per_px"]      # 940 x 0.20 = 188 um
    assert frame_um == pytest.approx(188)
    assert methods.wider_than_frame(fresh_project, cfg, key) == 0
    first = (key[0]["local_path"], key[0]["location_in_file"])
    for r in inv:          # one image 1024 px x 0.6 um = 614 um wide
        if (r["local_path"], r["location_in_file"]) == first:
            r["width"], r["pixel_um"] = "1024", "0.6"
    write_csv(inv_path, inv)
    assert methods.wider_than_frame(fresh_project, cfg, key) == 1
    score_split(fresh_project)
    text = (unblind(fresh_project, finished=True, **QUIET) / "methods_text.md").read_text(encoding="utf-8")
    assert ("Images were drawn at a common scale of 0.2 um per screen pixel in a frame 188 um wide; 1 image wider "
            "than the frame was scaled down to fit it, so it was shown smaller than the others.") in text


# ------------------------------------------------------------------ review #19: two images of one animal both counted

def test_two_counted_images_of_one_animal_are_named_in_the_methods_draft(fresh_project):
    from wormscore.files import write_csv
    path = fresh_project / "key" / "key.csv"
    key = read_csv(path)
    mutants = [r for r in key if r["genotype"] == "mutant"]
    mutants[1]["local_path"], mutants[1]["same_field_group"] = mutants[0]["local_path"], mutants[0]["same_field_group"]
    write_csv(path, key)
    score_split(fresh_project)          # both counted ("count this image: yes")
    out = unblind(fresh_project, finished=True, **QUIET)
    assert "WARNING: 1 animals have more than one image counted (same stage position)." in \
        (out / "summary.txt").read_text(encoding="utf-8")
    text = statistics(out)
    assert "Each animal was one image and the unit of analysis." not in text
    assert ("Each animal was meant to be one image and the unit of analysis, but 1 animal had more than one image "
            "counted (2 images at the same stage position in one file), so it counted more than once [say why, or "
            "count one image per animal].") in text


def test_one_image_per_animal_reads_as_before(fresh_project):
    score_split(fresh_project)
    assert "Each animal was one image and the unit of analysis." in statistics(unblind(fresh_project, finished=True, **QUIET))


# ------------------------------------------------------------------ review #20: results no longer written are removed

def test_results_unblinding_no_longer_writes_are_removed(fresh_project):
    edit_config(fresh_project, lambda c: c["unblinding"].update(interaction=IA, dim_cutoff_sd=3))
    prepare(fresh_project, **QUIET)
    score_split(fresh_project)
    out = unblind(fresh_project, finished=True, **QUIET)
    assert (out / "interaction_test.csv").is_file() and (out / "dim_check.csv").is_file()
    (out / "autofluorescence.csv").write_text("code\n", encoding="utf-8")      # another step's file: kept
    edit_config(fresh_project, lambda c: [c["unblinding"].pop(k) for k in ("interaction", "dim_cutoff_sd")])
    out = unblind(fresh_project, finished=True, **QUIET)
    assert not (out / "interaction_test.csv").exists() and not (out / "dim_check.csv").exists()
    assert (out / "autofluorescence.csv").is_file()
    note = "Removed results this unblinding no longer writes: dim_check.csv, interaction_test.csv."
    assert note in (out / "summary.txt").read_text(encoding="utf-8") and note in log(fresh_project)


# ------------------------------------------------------------------ review #21: the second scorer's count and criteria

def second_scorer(fresh_project, tmp_path):
    from wormscore import scorers
    pkg = tmp_path / "for_sam"
    scorers.export_package(fresh_project, "Sam K", pkg, fraction=0.5, log=lambda *a: None)
    return pkg


def test_the_draft_gives_the_number_the_second_scorer_scored(fresh_project, tmp_path):
    from wormscore import scorers
    from test_scorers import score_package
    pkg = second_scorer(fresh_project, tmp_path)
    sid = scorers.scorer_ids(fresh_project)[0]
    n_package = len(json.loads((fresh_project / "scorers" / sid / scorers.PACKAGE_FILE).read_text())["originals"])
    assert n_package >= 2
    score_package(pkg, lambda rows: rows.__delitem__(slice(1, None)))        # only the first image scored
    scorers.import_scores(fresh_project, pkg, log=lambda *a: None)
    score_split(fresh_project)
    text = (unblind(fresh_project, finished=True, **QUIET) / "methods_text.md").read_text(encoding="utf-8")
    assert (f"A second scorer (Sam K) was given {n_package} of the included images (50% of each genotype, chosen at "
            "random) and scored 1 of them") in text


def test_import_compares_the_packages_own_criteria_not_its_stored_fingerprint(fresh_project, tmp_path):
    from wormscore import scorers
    from test_scorers import score_package
    pkg = second_scorer(fresh_project, tmp_path)
    score_package(pkg)
    raw = json.loads((pkg / "config.json").read_text(encoding="utf-8"))
    from wormscore import config as C
    raw.setdefault("scoring", {})["calls"] = C.load(pkg)["scoring"]["calls"] + ["faint"]   # fingerprint string kept
    (pkg / "config.json").write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(SystemExit, match="scoring criteria in the package differ"):
        scorers.import_scores(fresh_project, pkg, log=lambda *a: None)


# ------------------------------------------------------------------ review #22: scores are checked; skipped answers cleared

def dl_project(project):
    from test_ranks import SCALE_Q
    edit_config(project, lambda c: c["scoring"].update(neuron_questions=[dict(SCALE_Q)]))


GOOD = {"usable": "yes", "count_this_image": "yes", "cells_seen": "2", "n1_call": "normal", "n2_call": "normal",
        "n1_dl": "full", "n2_dl": "full", "confidence": "sure", "flag_answers": {}}


@pytest.mark.parametrize("bad", [{"n1_call": "purple"}, {"n1_dl": "very short"}, {"usable": ["yes"]},
                                 {"confidence": "certain"}, {"flag_answers": "x"}, {"notes": 5}])
def test_the_server_refuses_answers_the_form_does_not_have(fresh_project, bad):
    from test_save_outlines import post, running
    dl_project(fresh_project)
    srv, port = running(fresh_project)
    try:
        status, data = post(port, "/api/worm/W0001/score", {**GOOD, **bad})
        assert status == 400 and "not an answer the scoring criteria allow" in json.loads(data)["error"]
        assert not (fresh_project / "scoring" / "scores.json").exists()
        assert post(port, "/api/worm/W0001/score", GOOD)[0] == 200
        assert post(port, "/api/worm/W0001/score", {**GOOD, "n1_side": "unknown"})[0] == 200    # the page's "side ?"
        assert post(port, "/api/worm/W0001/score", {**GOOD, "n1_side": "top"})[0] == 400
    finally:
        srv.shutdown()
        srv.server_close()


def test_the_server_clears_an_answer_to_a_question_the_call_skips(fresh_project):
    from test_save_outlines import post, running
    dl_project(fresh_project)
    srv, port = running(fresh_project)
    try:
        assert post(port, "/api/worm/W0001/score", {**GOOD, "n1_call": "missing", "n1_dl": "short"})[0] == 200
    finally:
        srv.shutdown()
        srv.server_close()
    stored = json.loads((fresh_project / "scoring" / "scores.json").read_text(encoding="utf-8"))["W0001"]
    assert (stored["n1_call"], stored["n1_dl"], stored["n2_dl"]) == ("missing", "", "full")


def test_a_stale_answer_to_a_skipped_question_is_not_counted():
    from wormscore import config as C
    from wormscore import ranks, stats
    from test_ranks import SCALE_Q
    ro = {"name": "dendrite length", "question": "dl"}
    cfg = C.merge(C.DEFAULTS, {"scoring": {"neuron_questions": [SCALE_Q]}, "unblinding": {"rank_outcomes": [ro]}})
    row = {"system": "A", "genotype": "g", "score_n1_call": "missing", "score_n1_dl": "short",
           "score_n2_call": "normal", "score_n2_dl": "full"}
    # neuron 1 is missing, so its dendrite was not assessed: worst roll-up leaves the animal out
    assert ranks.animal_value(row, cfg, ro) == (None, "not_assessed")
    got = {(a["asked_for"], a["answer"]): a["images"] for a in stats.question_answers([row], cfg)
           if a["question_id"] == "dl"}
    first = cfg["scoring"]["neurons"][0]
    assert got.get((first, "(not answered)")) == 1 and (first, "short") not in got


def test_a_restored_draft_hides_and_clears_skipped_questions():
    from pathlib import Path
    import wormscore
    src = (Path(wormscore.__file__).parent / "static" / "app.js").read_text(encoding="utf-8")
    body = src[src.index("function applyDraft(draft) {"):]
    body = body[:body.index("\n}\n")]
    assert "wsForm.syncSkips(f, st.cfg.scoring);" in body


# ------------------------------------------------------------------ review #23: the Browse lock follows the key's content

def test_browse_opens_after_unblinding_only_while_the_key_is_unchanged(fresh_project):
    import os
    from wormscore.browse import browse_state
    score_split(fresh_project)
    out = unblind(fresh_project, finished=True, **QUIET)
    assert browse_state(fresh_project)[0] == "after"
    key = fresh_project / "key" / "key.csv"
    # a copy that gave the key a later time than the summary: the key is the same, so browsing stays open
    later_ns = (out / "summary.txt").stat().st_mtime_ns + 10 ** 10
    os.utime(key, ns=(later_ns, later_ns))
    assert browse_state(fresh_project)[0] == "after"
    # the key rewritten (a rebuild or added images), then the summary touched: still a new blind set, so locked
    key.write_text(key.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    os.utime(out / "summary.txt", ns=(later_ns * 2, later_ns * 2))
    assert browse_state(fresh_project)[0] == "locked"


# ------------------------------------------------------------------ review #24: small items

def test_a_record_written_after_the_first_score_lock_in_the_same_minute_is_after_scoring(tmp_path):
    from wormscore.files import recorded
    (tmp_path / "log.md").write_text(
        "\n## 2026-01-01 10:00 prepare\n- Analysis plan set before scoring: {\"a\": 1}\n"
        "\n## 2026-01-01 10:00 first score: score form locked\n- Analysis plan set before scoring: {\"a\": 2}\n"
        "\n## 2026-01-01 10:00 analysis settings saved in Project settings\n- Analysis plan set before scoring: {\"a\": 3}\n",
        encoding="utf-8")
    # the first score was saved at 10:00:30; the third section, in the same minute, came after the lock
    assert recorded(tmp_path, "2026-01-01 10:00:30", "Analysis plan set before scoring: ") == '{"a": 2}'
    # a log without the lock section (scored before it existed) is read by the minute, as before
    (tmp_path / "log.md").write_text("\n## 2026-01-01 10:00 prepare\n- X: 1\n\n## 2026-01-01 10:01 later\n- X: 2\n",
                                     encoding="utf-8")
    assert recorded(tmp_path, "2026-01-01 10:00:30", "X: ") == "1"


@pytest.mark.parametrize("objective, below", [("10X", True), ("10x", True), ("HC PL APO 10X/0.40", True),
                                              ("63X", False), ("Plan-Apochromat 20x/0.8", False), ("", False)])
def test_the_minimum_magnification_reads_a_capital_x(objective, below):
    from wormscore import config as C
    from wormscore.inclusion import below_minimum
    cfg = C.merge(C.DEFAULTS, {"inclusion": {"min_objective_magnification": 20}})
    assert below_minimum(objective, cfg) is below


def test_regions_outlined_before_the_dim_cutoff_are_not_called_zero_noise():
    from wormscore import config as C
    from wormscore import stats
    cfg = C.merge(C.DEFAULTS, {"unblinding": {"dim_cutoff_sd": 3}})
    rows = [{"n1_roi_mean_best_minus_bg": "50", "n1_roi_background_sd_best_plane": "",       # before the cutoff
             "n2_roi_mean_best_minus_bg": "40", "n2_roi_background_sd_best_plane": "0"}]     # a flat ring
    assert stats.dim_check_skipped(rows, cfg) == 1 and stats.dim_check_unmeasured(rows, cfg) == 1


def test_the_draft_counts_scored_images_without_repeats_and_reads_the_build_share(fresh_project):
    edit_config(fresh_project, lambda c: c.setdefault("reliability", {}).update(repeat_fraction=0.25))
    prepare(fresh_project, reassign=True, **QUIET)          # new codes, with hidden repeats
    key = read_csv(fresh_project / "key" / "key.csv")
    n_rep = sum(1 for r in key if r.get("repeat_of"))
    assert n_rep == 2                      # 25% of 3 per genotype, at least one each
    rows = [{"code": r["code"], "usable": "yes", "count_this_image": "yes", "n1_call": "normal", "n2_call": "normal"}
            for r in key]
    write_scores(fresh_project, rows)
    edit_config(fresh_project, lambda c: c.setdefault("reliability", {}).update(repeat_fraction=0.1))    # changed by hand since
    text = (unblind(fresh_project, finished=True, **QUIET) / "methods_text.md").read_text(encoding="utf-8")
    assert "after 6 images (and 2 hidden repeats) had been scored." in text
    assert "(25% of each genotype's images, at least one, chosen at random)" in text


def test_summary_by_genotype_counts_animals_with_a_neuron_uncalled(fresh_project):
    rows = [{"code": r["code"], "usable": "yes", "count_this_image": "yes", "n1_call": "normal",
             "n2_call": "" if r["genotype"] == "mutant" and r["code"] == min(
                 x["code"] for x in read_csv(fresh_project / "key" / "key.csv") if x["genotype"] == "mutant") else "normal"}
            for r in read_csv(fresh_project / "key" / "key.csv")]
    write_scores(fresh_project, rows)
    out = unblind(fresh_project, finished=True, **QUIET)
    by = {r["genotype"]: r for r in read_csv(out / "summary_by_genotype.csv")}
    assert (by["mutant"]["animals"], by["mutant"]["animals_with_a_neuron_uncalled"]) == ("3", "1")
    assert by["control"]["animals_with_a_neuron_uncalled"] == "0"
    pen = {r["genotype"]: r for r in read_csv(out / "penetrance.csv")}
    assert (pen["mutant"]["animals"], pen["mutant"]["animals_incomplete"]) == ("2", "1")
    assert "3 animals, 0 with a defect, 1 with a neuron uncalled (left out of penetrance)" in \
        (out / "summary.txt").read_text(encoding="utf-8")


# ------------------------------------------------------------------ review #25: audit findings, reproduced

def test_a_junction_as_a_packages_scoring_folder_is_refused(fresh_project, tmp_path):
    import os
    import shutil
    import subprocess
    from wormscore import scorers
    from test_scorers import score_package
    if os.name != "nt":
        pytest.skip("junctions are a Windows feature")
    pkg = second_scorer(fresh_project, tmp_path)
    score_package(pkg)
    elsewhere = tmp_path / "elsewhere"
    shutil.move(str(pkg / "scoring"), str(elsewhere))
    subprocess.run(["cmd", "/c", "mklink", "/J", str(pkg / "scoring"), str(elsewhere)], check=True, capture_output=True)
    assert not (pkg / "scoring").is_symlink() and (pkg / "scoring").is_dir()
    with pytest.raises(SystemExit, match="not a plain folder"):
        scorers.import_scores(fresh_project, pkg, log=lambda *a: None)


def test_a_save_that_names_no_project_is_refused(fresh_project):
    import http.client
    from test_save_outlines import running
    srv, port = running(fresh_project)
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        conn.request("POST", "/api/worm/W0001/score", body=json.dumps({"usable": "no", "unusable_reason": "x"}),
                     headers={"Content-Type": "application/json"})
        assert conn.getresponse().status == 409
        conn.close()
    finally:
        srv.shutdown()
        srv.server_close()
    assert not (fresh_project / "scoring" / "scores.json").exists()


def test_browse_gives_the_extra_identity_channels_their_colours(tmp_path):
    import threading
    from wormscore import browse as B
    from wormscore.demo import make_demo
    from wormscore.pipeline import inventory
    from test_save_outlines import get
    p = tmp_path / "p"
    make_demo(p, n_per_group=1, identity=True, **QUIET)
    edit_config(p, lambda c: c.update(identity=[{"preset": "mCherry"}, {"preset": "BFP"}]))
    inventory(p, **QUIET)
    assert B.browse_state(p)[0] == "before"
    srv = B.make_server(p, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        cfg = get(srv.server_address[1], "/api/config")[1]
    finally:
        srv.shutdown()
        srv.server_close()
    from wormscore import config as C
    colour = C.load(p)["identity_extra"][0]["color"]
    assert colour != [1, 1, 1]
    assert cfg["identity_extra"] == [{"label": "BFP", "color": list(colour)}]     # the page drew them white without


def test_scan_and_build_keep_the_same_copy_of_a_duplicate():
    from wormscore import config as C
    from wormscore.pipeline import drop_identical
    cfg = C.merge(C.DEFAULTS, {"duplicate_preference": ["raw", "final"]})
    paths = ["final/x.lif", "raw/sub/longer/x.lif", "o/x.lif"]
    # Scan data's choice among byte-identical files (readers.inventory_files): the same rule
    import inspect
    from wormscore import readers
    assert "C.duplicate_rank(cfg, r[\"relative_path\"]" in inspect.getsource(readers)
    assert min(paths, key=lambda p: C.duplicate_rank(cfg, p)) == "raw/sub/longer/x.lif"       # earliest text first
    images = [{"pixel_sha256": "same", "relative_path": p, "local_path": "D:/data/" + p, "location_in_file": "",
               "system": "s", "genotype": "g", "original_path": p} for p in paths]
    kept, copies = drop_identical(images, cfg)
    assert [k["relative_path"] for k in kept] == ["raw/sub/longer/x.lif"] and len(copies) == 2
    none = C.merge(C.DEFAULTS, {})
    assert min(paths, key=lambda p: C.duplicate_rank(none, p)) == "o/x.lif"     # no text: the shortest path


def test_flat_field_values_above_the_png_range_are_counted_as_saturated():
    import numpy as np
    from wormscore import flatfield as FF
    c = FF.Correction.__new__(FF.Correction)
    c.ff = {"across_field": True, "between_sessions": False}
    c.arrays = {"flat_0": np.full((2, 2), 0.5, np.float32), "dark_0": np.zeros((2, 2), np.float32)}
    c.resolve = lambda img: {"index": 0, "factor": 1.0, "how": FF.SAME, "dark_level": 0.0}
    raw = np.array([[[40000, 100], [100, 30000]]], np.uint16)          # / 0.5: 80000 (clipped), 200, 200, 60000
    out, clipped = c.apply_with_clipped(raw, {})
    assert out.tolist() == [[[65535, 200], [200, 60000]]]
    assert clipped.tolist() == [[True, False], [False, False]]


def test_an_interim_look_with_a_broken_config_says_why(desk):
    from test_home import call
    port = desk["port"]
    assert call(port, "POST", "/api/select", {"path": str(desk["project"])})[0] == 200
    edit_config(desk["project"], lambda c: c.update(identity=[{"preset": "BFP"}] * 5))     # load stops (SystemExit)
    status, body = call(port, "POST", "/api/interim", {})          # the connection used to drop
    assert status == 400 and "1 to 4" in body["error"]


# ------------------------------------------------------------------ review #28: when no bootstrap interval is given

def test_no_interval_when_kappa_is_undefined_in_over_a_tenth_of_resamples():
    from wormscore import config as C
    from wormscore import methods, stats
    # 19 pairs "no/no" and 1 "yes/yes": a resample of 20 misses the one "yes" pair with probability
    # (19/20)^20 = 0.358, and kappa is then undefined (every answer the same), so no interval
    pairs = [("no", "no")] * 19 + [("yes", "yes")]
    assert (19 / 20) ** 20 > 0.1
    got = stats.extra_agreement(pairs, ["no", "yes"])
    assert (got["kappa_ci95_low"], got["kappa_ci95_high"]) == ("", "")
    cfg = C.merge(C.DEFAULTS, {"reliability": {"extra_statistics": True}})
    rel = [{"measure": "usable", "pairs": 20, "same_answer": 20, "percent_agreement": 100.0, "kappa": 1.0,
            "kappa_type": "unweighted"}]
    _, (stat,) = methods.reliability_sentences(cfg, 2, rel)
    assert ("an interval is left blank where kappa was undefined (every answer the same) in more than 10% of the "
            "2,000 resamples") in stat


# ------------------------------------------------------------------ Part 4: citations in the Methods draft

def test_the_draft_says_the_additive_cap_is_wormscores_and_cites_wilson(fresh_project):
    """Review of 1.26.31, Part 4. Mani et al. 2008 define the additive model as Wx + Wy - 1, which can predict a
    negative fitness; the cap at 1 (as a share affected) is the app's own. The Wilson interval is Wilson 1927."""
    edit_config(fresh_project, lambda c: c["unblinding"].update(
        interaction={**IA, "model": "additive"}, secondary_defect_calls=["dim", "missing"]))
    prepare(fresh_project, **QUIET)
    score_split(fresh_project)
    text = (unblind(fresh_project, finished=True, **QUIET) / "methods_text.md").read_text(encoding="utf-8")
    assert "was P1 + P2 (capped at 1, a cap of wormscore's own), where P1 and P2 are the" in text
    # since the interval is given for every definition, it is said and cited once, with the primary one
    assert "(penetrance) is given with its 95% Wilson score interval (Wilson 1927)." in text
    assert "it was reported within each microscope only" in text and text.count("Wilson 1927") == 1


def test_scores_with_iso_times_before_unblinding_are_not_marked_as_after(fresh_project):
    """Review of 1.26.31 (found on a real project): a scores file repaired outside the app held ISO times
    ("...T13:23:15-04:00", "...T20:30:45Z"). Compared as text with log.md's "YYYY-MM-DD HH:MM", every score of
    the unblinding day read as saved after it, and a UTC time was hours off."""
    import datetime as dt
    prepare(fresh_project, **QUIET)
    before = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=3)
    key = read_csv(fresh_project / "key" / "key.csv")
    rows = [{"code": r["code"], "usable": "yes", "count_this_image": "yes", "n1_call": "normal", "n2_call": "normal",
             "saved": (before.strftime("%Y-%m-%dT%H:%M:%SZ") if i % 2 else
                       before.astimezone().isoformat(timespec="seconds"))} for i, r in enumerate(key)]
    import csv
    from wormscore import config as C
    from wormscore.server import score_fields
    (fresh_project / "scoring").mkdir(exist_ok=True)
    for name in ("scores.csv", "score_history.csv"):        # each row keeps its own time
        with open(fresh_project / "scoring" / name, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=score_fields(C.load(fresh_project)), extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
    unblind(fresh_project, finished=True, **QUIET)
    out = unblind(fresh_project, finished=True, **QUIET)          # a second run compares with the first unblinding
    assert "after this project was first unblinded" not in (out / "summary.txt").read_text(encoding="utf-8")
    assert "score_saved_after_unblinding" not in read_csv(out / "merged.csv")[0]
