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
