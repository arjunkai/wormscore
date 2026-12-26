"""1.26.31: the answers to questions besides the calls are counted by genotype (question_answers.csv, summary)
and named in the draft Methods; before, questions not named as an outcome were only in merged.csv."""
import pytest

from wormscore import config as C
from wormscore import editconfig as E
from wormscore import methods, ranks, stats
from wormscore.pipeline import prepare, read_csv
from wormscore.unblind import unblind
from test_analysis_plan import edit_config
from test_results_options import write_scores
from test_scoreform import body_with_form

quiet = lambda *a: None
DENDRITE = {"id": "process", "label": "dendrite to the nose visible?", "options": ["yes", "no", "can't tell"]}
SHAPE = {"id": "shape", "label": "Head shape", "options": ["normal", "notched"]}


def cfg_with(**scoring):
    return C.merge(C.DEFAULTS, {"scoring": {"neurons": ["BAG 1", "BAG 2"], "neuron_questions": [DENDRITE], **scoring}})


def row(geno, p1, p2, conf="sure", system="Zeiss", **extra):
    return {"system": system, "genotype": geno, "score_n1_process": p1, "score_n2_process": p2,
            "score_confidence": conf, **extra}


def test_counts_each_answer_by_genotype_in_the_form_order():
    rows = [row("L1", "can't tell", "can't tell", "fairly sure"), row("L1", "yes", "", "sure"),
            row("L2", "yes", "yes"), row("L2", "no", "yes")]
    got = stats.question_answers(rows, cfg_with())
    mine = lambda g, qid, where: [(a["answer"], a["images"], a["of_images"]) for a in got
                                  if (a["genotype"], a["question_id"], a["asked_for"]) == (g, qid, where)]
    assert mine("L1", "process", "BAG 1") == [("yes", 1, 2), ("can't tell", 1, 2)]   # the form's order
    assert mine("L1", "process", "BAG 2") == [("can't tell", 1, 2), (stats.NOT_ANSWERED, 1, 2)]  # blank last
    assert dict((a, n) for a, n, _ in mine("L2", "process", "BAG 1")) == {"yes": 1, "no": 1}
    assert mine("L1", "_confidence", "image") == [("sure", 1, 2), ("fairly sure", 1, 2)]
    assert mine("L2", "_confidence", "image") == [("sure", 2, 2)]


def test_the_count_and_each_neurons_side_are_counted_too():
    # the defaults ask both (review of 1.26.31): "every question asked" must include them
    rows = [row("wt", "yes", "yes", score_cells_seen="2", score_n1_side="left", score_n2_side="right"),
            row("wt", "yes", "yes", score_cells_seen="3+", score_n1_side="left", score_n2_side="")]
    got = stats.question_answers(rows, cfg_with())
    count = [(a["question"], a["answer"], a["images"]) for a in got if a["question_id"] == "_count"]
    assert count == [("Marker-positive cell bodies seen", "2", 1), ("Marker-positive cell bodies seen", "3+", 1)]
    sides = [(a["asked_for"], a["answer"], a["images"]) for a in got if a["question_id"] == "_side"]
    assert sides == [("BAG 1", "left", 2), ("BAG 2", "right", 1), ("BAG 2", stats.NOT_ANSWERED, 1)]


def test_no_count_or_sides_when_the_form_asks_none():
    cfg = cfg_with(count_question={"label": "Cells", "options": []}, sides=[])
    ids = {q["id"] for q, *_ in stats.answered_questions(cfg)}
    assert ids == {"process", "_confidence"}


def test_count_answers_in_number_order():
    cells = {"id": "cells", "label": "Cells", "type": "count", "options": []}
    rows = [row("wt", "", "", score_a_cells=n) for n in ("10", "2", "3", "10+", "2")]
    got = stats.question_answers(rows, cfg_with(neuron_questions=[], animal_questions=[cells]))
    assert [a["answer"] for a in got if a["question_id"] == "cells"] == ["2", "3", "10", "10+"]


def test_a_question_labelled_confidence_does_not_merge_with_the_built_in_one():
    own = {"id": "confidence", "label": "Confidence", "options": ["high", "low"]}   # what the builder makes
    rows = [row("wt", "yes", "yes", "unsure", score_a_confidence="high")]
    got = stats.question_answers(rows, cfg_with(animal_questions=[own]))
    assert {(a["question_id"], a["asked"], a["answer"]) for a in got if a["question"] == "Confidence"} ==         {("confidence", "animal", "high"), ("_confidence", "image", "unsure")}


def test_side_and_animal_questions_and_answers_not_in_the_form():
    cfg = cfg_with(neuron_questions=[], side_questions=[DENDRITE], animal_questions=[SHAPE])
    rows = [row("wt", "", "", score_left_process="yes", score_right_process="no", score_a_shape="normal"),
            row("wt", "", "", score_left_process="yes", score_right_process="yes", score_a_shape="odd")]
    got = stats.question_answers(rows, cfg)
    assert {(a["asked_for"], a["answer"], a["images"]) for a in got if a["question_id"] == "process"} ==         {("left", "yes", 2), ("right", "no", 1), ("right", "yes", 1)}
    # an answer the form does not list (typed by hand in an old file) is still counted, after the listed ones
    assert [(a["answer"], a["images"]) for a in got if a["question_id"] == "shape"] == [("normal", 1), ("odd", 1)]


def test_groups_are_by_microscope_and_genotype():
    rows = [row("wt", "yes", "yes", system="A"), row("wt", "no", "no", system="B")]
    got = stats.question_answers(rows, cfg_with())
    assert {(a["system"], a["answer"]) for a in got if a["asked_for"] == "BAG 1" and a["question_id"] == "process"}         == {("A", "yes"), ("B", "no")}


def test_no_rows_no_answers():
    assert stats.question_answers([], cfg_with()) == []


def test_methods_names_every_question_and_says_none_was_tested():
    s = methods.questions_sentence(cfg_with(animal_questions=[SHAPE]))
    assert ('For each neuron the scorer also gave its side (left or right) and answered "dendrite to the nose '
            'visible?" (yes, no or ' "can't tell).") in s
    assert 'Once per animal the scorer answered "Head shape" (normal or notched).' in s
    assert ('For each image the scorer counted "Marker-positive cell bodies seen" (0, 1, 2 or 3+) and gave a '
            'confidence (sure, fairly sure or unsure).') in s
    assert s.endswith("All of these answers were counted by genotype (question_answers.csv) and not tested. ")


def test_methods_says_which_questions_were_also_tested():
    cfg = cfg_with(animal_questions=[SHAPE])
    cfg["unblinding"]["question_outcomes"] = [{"name": "dendrite", "questions": ["process"], "defect_answers": ["no"]}]
    s = methods.questions_sentence(cfg)
    assert ('All of these answers were counted by genotype (question_answers.csv); only "dendrite to the nose '
            'visible?" was also tested (see Statistics).') in s


def test_methods_with_no_extra_questions_sides_or_count():
    s = methods.questions_sentence(cfg_with(neuron_questions=[], sides=[], count_question={"label": "C", "options": []}))
    assert s == ("For each image the scorer gave a confidence (sure, fairly sure or unsure). All of these answers "
                 "were counted by genotype (question_answers.csv) and not tested. ")


def test_a_count_with_no_listed_answers_is_a_number():
    count = {"id": "cells", "label": "Cells", "type": "count", "options": []}
    assert '"Cells" (a number)' in methods.questions_sentence(cfg_with(neuron_questions=[count]))


@pytest.mark.parametrize("skip, cant, said", [
    ([], "", 'For round, a neuron was defective if the answer to "round?" was no. An animal was defective if any'),
    ([], "can't tell", 'was no, and an answer of can\'t tell left out the neuron. An animal was defective if any'),
    (["missing"], "", 'was no; neurons called missing were not assessed. An animal was defective if any'),
    (["missing"], "can't tell", 'was no; neurons called missing were not assessed, and an answer of can\'t tell left out the neuron. An animal'),
])
def test_a_question_asked_for_every_call_is_tested_like_another(fresh_project, skip, cant, said):
    """With no call ticked under "Skip when", Unblind stopped with "IndexError: list index out of range" and gave no results at all."""
    m = E.current(fresh_project)["form"]["model"]
    m["questions"] = [{"id": None, "label": "round?", "type": "yesno", "ask": "neuron", "options": [], "count": None, "cant_tell": cant, "defect": ["no"],
                       "required": True, "skip_when": skip, "outcome": "round", "rollup": "", "cutoff": "", "defs": {}}]
    assert E.save(fresh_project, body_with_form(fresh_project, m))["form_changed"]
    prepare(fresh_project, log=quiet)            # the plan is recorded with the question
    write_scores(fresh_project, [{"code": r["code"], "usable": "yes", "count_this_image": "yes", "n1_call": "missing" if r["genotype"] == "mutant" else "normal",
                                  "n2_call": "normal", "n1_round": "no" if r["genotype"] == "mutant" and not skip else "" if skip and r["genotype"] == "mutant"
                                  else "yes", "n2_round": "yes", "confidence": "sure"} for r in read_csv(fresh_project / "key" / "key.csv")])
    out = unblind(fresh_project, finished=True, log=quiet)
    assert said in (out / "methods_text.md").read_text(encoding="utf-8")
    got = {r["genotype"]: (r["animals_any_affected"], r["animals"]) for r in read_csv(out / "question_outcomes.csv")}
    assert got == {"control": ("0", "3"), "mutant": ("0", "3") if skip else ("3", "3")}
    (test,) = read_csv(out / "question_outcome_tests.csv")
    assert test["p_fisher_two_sided"] == ("1.0" if skip else "0.1") and test["set_before_scoring"] == "yes"


def test_a_list_that_is_empty_never_stops_the_draft():
    """config.json can be written by hand: no call counts as a defect. The author is told what to fill in."""
    assert methods._or([]) == methods._and([]) == ranks.stats_or([]) == "[none]" and methods._or(["a", "b"]) == "a or b"
    cfg = C.merge(C.DEFAULTS, {"scoring": {"defect_calls": []}})
    assert "if at least one neuron was called [none]." in methods.definition_sentences(cfg)[0]


def test_unblind_writes_the_table_summary_and_methods(fresh_project):
    edit_config(fresh_project, lambda c: c["scoring"].update(neuron_questions=[DENDRITE]))
    prepare(fresh_project, log=quiet)            # the criteria are recorded with the questions
    key = read_csv(fresh_project / "key" / "key.csv")
    write_scores(fresh_project, [{"code": r["code"], "usable": "yes", "count_this_image": "yes", "n1_call": "normal",
                                  "n2_call": "normal", "n1_process": "yes" if r["genotype"] == "control" else "can't tell",
                                  "n2_process": "yes", "confidence": "sure"} for r in key])
    out = unblind(fresh_project, finished=True, log=quiet)
    table = read_csv(out / "question_answers.csv")
    for g in ("control", "mutant"):
        n = sum(1 for r in key if r["genotype"] == g)
        first = {r["answer"]: int(r["images"]) for r in table
                 if r["genotype"] == g and r["question_id"] == "process" and r["asked_for"] == "Neuron 1"}
        assert first == ({"yes": n} if g == "control" else {"can't tell": n})
        conf = [r for r in table if r["genotype"] == g and r["question_id"] == "_confidence"]
        assert [(r["answer"], int(r["images"]), int(r["of_images"])) for r in conf] == [("sure", n, n)]
    summary = (out / "summary.txt").read_text(encoding="utf-8")
    assert "Answers to the other questions" in summary and "dendrite to the nose visible? (for each neuron):" in summary
    text = (out / "methods_text.md").read_text(encoding="utf-8")
    assert '"dendrite to the nose visible?" (yes, no or can\'t tell)' in text
    assert "question_answers.csv" in (fresh_project / "log.md").read_text(encoding="utf-8")
