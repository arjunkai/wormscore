"""A question ticked "Test this question at unblinding" was tested, and its result stood in two files only (28 December 2026): the page
shows its table and its tests under the penetrance, with the numbers of question_outcomes.csv and rank_outcomes.csv."""
import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import looks_right, walk_desk  # noqa: E402, F401
from test_analysis_plan import edit_config  # noqa: E402
from test_answers_left_behind import score_as_seen  # noqa: E402
from test_every_control_home import open_home  # noqa: E402
from test_review_part3_page import chromium  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401

from wormscore import home  # noqa: E402
from wormscore.pipeline import prepare, read_csv  # noqa: E402
from wormscore.unblind import unblind  # noqa: E402

quiet = lambda *a, **k: None
ROUND = {"id": "round", "label": "round?", "options": ["yes", "no", "can't tell"]}
LENGTH = {"id": "dl", "label": "Dendrite length", "type": "scale", "options": ["full", "partial", "short", "can't tell"]}


def asked(project):
    def change(c):
        c["scoring"]["neuron_questions"] = [ROUND, LENGTH]
        c["unblinding"].update(question_outcomes=[{"name": "not round", "questions": ["round"], "defect_answers": ["no"]}],
                               rank_outcomes=[{"name": "length", "question": "dl", "rollup": "worst", "cutoff": "short", "unclear_answers": ["can't tell"]}])
    edit_config(project, change)
    prepare(project, log=quiet)
    score_as_seen(project, n1_call=("normal", "dim"), n1_round=("yes", "no"), n2_round=("yes", "yes"), n1_dl=("full", "short"), n2_dl=("full", "partial"))
    return unblind(project, finished=True, log=quiet)


def test_the_page_shows_what_the_tables_say(chromium, walk_desk):  # noqa: F811
    project = walk_desk.project
    out = asked(project)
    share, median = home.project_status(project)["results"]["questions"]
    table = {r["genotype"]: r for r in read_csv(out / "question_outcomes.csv")}
    assert {r["genotype"]: (str(r["affected"]), str(r["animals"])) for r in share["rows"]} == {g: (r["animals_any_affected"], r["animals"]) for g, r in table.items()}
    assert (share["name"], share["questions"], share["answers"], share["asked"], share["left_out"]) == ("not round", ["round?"], ["no"], "neuron", 0)
    (fisher,) = read_csv(out / "question_outcome_tests.csv")
    assert len(share["tests"]) == 1 and float(share["tests"][0]["p"]) == pytest.approx(float(fisher["p_fisher_two_sided"]), rel=0.01)
    ranked = {r["genotype"]: r for r in read_csv(out / "rank_outcomes.csv")}
    assert {r["genotype"]: (r["median"], r["q1"], r["q3"]) for r in median["rows"]} == {g: (r["median"], r["q1"], r["q3"]) for g, r in ranked.items()}
    assert [t["kind"] for t in median["tests"]] == ["Mann-Whitney test", "Fisher's exact test"] and median["cutoff"] == "short or worse"
    page = open_home(chromium, walk_desk)
    page.wait_for_selector(".r-ask")
    first, second = page.locator(".r-ask").all_inner_texts()
    assert "The share of animals where “round?” was answered no for at least one neuron." in first and "Fisher's exact test" in first
    assert "0 is full, 1 is partial, 2 is short." in second and "100%" in second and "Mann-Whitney test" in second and "Fisher's exact test at short or worse" in second
    assert "left out" not in first + second
    looks_right(page, "tested questions with the results", widths=(1440, 960, 420))
    page.close()


def test_without_a_tested_question_there_is_nothing_more(chromium, walk_desk):  # noqa: F811
    score_as_seen(walk_desk.project)
    unblind(walk_desk.project, finished=True, log=quiet)
    assert home.project_status(walk_desk.project)["results"]["questions"] == []
    page = open_home(chromium, walk_desk)
    page.wait_for_selector(".results-card")
    assert page.locator(".r-ask").count() == 0
    page.close()


def test_animals_left_out_are_said(walk_desk):  # noqa: F811
    project = walk_desk.project
    edit_config(project, lambda c: (c["scoring"].update(neuron_questions=[ROUND]), c["unblinding"].update(
        question_outcomes=[{"name": "not round", "questions": ["round"], "defect_answers": ["no"], "unclear_answers": ["can't tell"], "unclear": "exclude_animal"}])))
    prepare(project, log=quiet)
    score_as_seen(project, n1_call=("normal", "dim"), n1_round=("yes", "can't tell"), n2_round=("yes", "yes"))
    unblind(project, finished=True, log=quiet)
    (q,) = home.project_status(project)["results"]["questions"]
    mutants = sum(r["genotype"] == "mutant" for r in read_csv(project / "key" / "key.csv"))
    assert q["left_out"] == mutants and {r["genotype"]: r["animals"] for r in q["rows"]}["mutant"] == 0
