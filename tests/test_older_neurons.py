"""A project whose neurons an earlier version changed after scoring began gives the numbers that version gave, and says which images it concerns.

Up to 1.30.1 a call stayed at its place in the list and an outline under its name. Working out from log.md whose a call was gave another wrong
number each time, because the log cannot tell a name that was put right from a neuron that was moved."""
import json
import re

import pytest

from wormscore import neurons as N
from wormscore import older_neurons
from wormscore.files import read_csv
from wormscore.home import project_status
from wormscore.scoreform import AFTER_LOG, FORM_LOG
from wormscore.server import Project
from wormscore.unblind import unblind
from test_neurons_renamed import again, in_scoring, later, neurons, older_change, only, saved_at, summary, three, whose
from test_not_blind_after_unblind import circle, text

quiet = lambda *a, **k: None


def stands(project):
    """{(code, neuron): (its call, its brightness)} as 1.30.1 reads the files: the call at the neuron's place, the outline of its name."""
    names = json.loads(text(project, "config.json"))["scoring"]["neurons"]
    scores = json.loads(text(project / "scoring", "scores.json"))
    at = {(r["code"], r["region"]): r["mean_best_minus_bg"] for r in read_csv(project / "scoring" / "roi_measurements.csv")}
    return {(c, n): (s.get(f"n{i}_call", ""), at.get((c, n), "")) for c, s in scores.items() for i, n in enumerate(names, 1)}


def said(project, about="Calls given for"):
    """The sentence of summary.txt, "" when there is none."""
    return next((x for x in summary(project).splitlines() if about in x and "listed differently" in x), "")


def codes_of(sentence):
    return {x.strip(".,:") for x in sentence.split() if x.startswith("W0")}


def draft(project):
    return text(project / "outputs" / "unblinded", "methods_text.md")


def outline_again(project, code, names):
    Project(project).save_rois(code, [circle(n, 100) for n in names])


@pytest.mark.parametrize("names, given, count", [
    (["A", "N", "B"], "A, B, C", "A, N, B"),                                # C called N and moved up, in one save
    (["B", "A", "C"], "A, B, C", "B, A, C"),                                # two names typed over each other, or a neuron moved
    (["A", "B", "N"], "A, B, C", "A, B, N"),                                # another cell, or another name
    (["A", "C"], "A, B", "A, C"),                                           # one from between taken out
    (["N", "A", "B", "C"], "A, B, C", "N, A, B")])                          # one put in front
def test_it_keeps_the_numbers_it_had_and_names_the_images(fresh_project, names, given, count):
    codes = sorted({c for c, _ in three(fresh_project)})
    older_change(fresh_project, names, later(5))
    was, log = in_scoring(fresh_project), text(fresh_project, "log.md")
    (fresh_project / "outputs" / "unblinded" / "summary.txt").unlink()                    # as before the first Unblind
    core = f"6 images were scored when the neurons were listed differently. Calls given for {given} now count for {count}"
    end = "If you only put a name right, they are right. If not, score these images again"
    assert project_status(fresh_project)["listed_otherwise"][0] == f"{core}: W0001 to W0006. {end} before you unblind."
    assert text(fresh_project, "log.md") == log
    assert whose(fresh_project) == stands(fresh_project) and in_scoring(fresh_project) == was
    assert said(fresh_project) == f"WARNING: {core}: {', '.join(codes)}. {end}, then unblind again."
    assert f"[{core}. {end}, or say so (summary.txt names them).]" in draft(fresh_project)
    status = project_status(fresh_project)
    assert status["results"]["listed_otherwise"][0] == f"{core}: W0001 to W0006. {end}, then Unblind again." and status["listed_otherwise"] == []
    assert {r["neurons_changed_since"].split("; ")[0] for r in read_csv(fresh_project / "outputs" / "unblinded" / "merged.csv")} \
        == {f"Calls given for {given} now count for {count}"}
    assert "6 images scored or outlined when the neurons were, or may have been, listed differently" in text(fresh_project, "log.md")


def test_nothing_is_said_under_the_list_the_images_were_scored_with(fresh_project):
    three(fresh_project)
    for k, names in enumerate((["A", "N", "C"], ["A", "B", "C"]), 1):              # changed there, and changed back
        older_change(fresh_project, names, later(5 * k))
    assert whose(fresh_project) == stands(fresh_project) and "listed differently" not in summary(fresh_project) + draft(fresh_project)
    assert "neurons_changed_since" not in read_csv(fresh_project / "outputs" / "unblinded" / "merged.csv")[0]
    assert project_status(fresh_project)["results"]["listed_otherwise"] == []


@pytest.mark.parametrize("lists", [[["A", "B", "C", "D"]], [["A", "B"]], [["B", "A", "C"], ["A", "C"]]])
def test_an_image_scored_under_another_list_is_named_also_where_the_names_are_the_same(fresh_project, lists):
    """Two names put right, typed over each other, and then the first neuron taken out: the call under A was given for A, and is another cell's. It
    was said to count for the neuron it was given for. Which it is cannot be told, so there is one sentence for all, with both readings."""
    three(fresh_project)
    for k, names in enumerate(lists, 1):
        older_change(fresh_project, names, later(5 * k))
    assert whose(fresh_project) == stands(fresh_project) and "it was given for" not in summary(fresh_project) + draft(fresh_project)
    now = ", ".join(lists[-1])
    core = "6 images were scored when the neurons were listed differently. Calls given " + (
        f"under the list A, B, C now count under the list {now}" if len(lists) == 1 else "for A, B now count for A, C")
    end = f"If you only {'added or took out the last neuron' if len(lists) == 1 else 'put a name right'}, they are right. If not, score these images again"
    assert f"WARNING: {core}: W0001, W0002, W0003, W0004, W0005, W0006. {end}, then unblind again." in summary(fresh_project).splitlines()
    assert f"[{core}. {end}, or say so" in draft(fresh_project)
    assert project_status(fresh_project)["results"]["listed_otherwise"][0] == f"{core}: W0001 to W0006. {end}, then Unblind again."
    (fresh_project / "outputs" / "unblinded" / "summary.txt").unlink()
    assert project_status(fresh_project)["listed_otherwise"][0] == f"{core}: W0001 to W0006. {end} before you unblind."


def test_a_call_under_the_same_name_that_is_another_cells_is_not_said_to_be_right(fresh_project):
    """The finder's case, with two neurons: one is left, and every call under it was given for that name."""
    three(fresh_project, ("A", "B", "C"))
    for k, names in enumerate((["B", "A", "C"], ["A", "C"], ["A"]), 1):
        older_change(fresh_project, names, later(5 * k))
    whose(fresh_project)
    assert "Calls given under the list A, B, C now count under the list A: W0001" in said(fresh_project, "Calls given under")


@pytest.mark.parametrize("how", [[0, 1, 2], [1, 0, 2]])
def test_images_scored_under_the_last_list_there_was_are_never_named(fresh_project, how):
    """This version follows every change exactly, so from there on it is known which cell each call is of. Once the first images had been scored
    again nothing was named, and one move here named all the others."""
    codes = sorted({c for c, _ in three(fresh_project)})
    for c in codes:
        saved_at(fresh_project, c, later(-60) + ":10")
    older_change(fresh_project, ["B", "A", "C"], later(-50))
    for c in codes[3:]:
        scored_there(fresh_project, c, ("dim", "missing", "normal"), later(-40) + ":10")
    whose(fresh_project)
    assert codes_of(said(fresh_project)) == {*codes[:3]}
    neurons(fresh_project, ["A", "B", "C"], how)                                 # the list of the first three is back
    whose(fresh_project)
    assert "scored when" not in summary(fresh_project)
    neurons(fresh_project, ["A", "X", "C"], [0, 1, 2])
    whose(fresh_project)
    assert codes_of(said(fresh_project, "Calls given")) == {*codes[:3]}
    for c in codes[:3]:
        again(fresh_project, c)
    neurons(fresh_project, ["C", "X", "A"], [2, 1, 0])
    whose(fresh_project)
    scores = json.loads(text(fresh_project / "scoring", "scores.json"))
    assert "scored when" not in summary(fresh_project) and not any(older_neurons.AS_SAVED in s for s in scores.values())


def test_an_outline_left_under_a_name_no_neuron_has_is_named_when_one_gets_it(fresh_project):
    """B was called N there, and the cell is outlined again under N here, as asked. Then another neuron is added and called B: the first outline of N
    counted as its brightness, and no image was named."""
    truth = three(fresh_project)
    codes = sorted({c for c, _ in truth})
    older_change(fresh_project, ["A", "N", "C"], later(-3))
    for c in codes[:4]:
        page = Project(fresh_project)
        page.save_rois(c, [*older_neurons.plain(page.load("rois.json", {})[c]), circle("N", 100)])
    noted = lambda: older_neurons.noted(fresh_project, Project(fresh_project).cfg)
    assert not {*codes[:4]} & {*noted()[1]}                                     # silent while no neuron has the name
    neurons(fresh_project, ["A", "N", "C", "B"], [0, 1, 2, None])
    now = whose(fresh_project)
    assert now[(codes[0], "B")][1] == truth[(codes[0], "B")][1] and {*codes} == codes_of(said(fresh_project, "outlined when"))
    Project(fresh_project).save_rois(codes[0], [circle(n, 90) for n in "ANCB"])           # its own cell now: one save ends it
    assert codes[0] not in noted()[1] and codes[1] in noted()[1]


def test_the_outlines_are_named_too_and_what_makes_them_right(fresh_project):
    """A name put right leaves the calls right and the outlines wrong; a neuron that moved the other way round. So each has its own sentence."""
    codes = sorted({c for c, _ in three(fresh_project)})
    older_change(fresh_project, ["B", "A", "N"], later(5))
    whose(fresh_project)
    assert said(fresh_project, "outlined when") == f"WARNING: 6 images may have been outlined when the neurons were listed differently: {', '.join(codes)}. If you " \
        "only moved, added or took out a neuron, the outlines of B, A are right. If you put names right, outline the cells again, then unblind again."
    assert "[6 images may have been outlined when the neurons were listed differently. If you only moved" in draft(fresh_project)
    results = project_status(fresh_project)["results"]
    assert len(results["listed_otherwise"]) == 2 and results["outlines_renamed"] is True
    # C is called N now, or is another cell: its outlines have no neuron, and what helps is said
    tail = "outlined again under its new name. If it only got another name, outline the cell again under that name, then unblind again."
    assert '6 images have outlines named "C", and the scoring criteria have no such neuron' in summary(fresh_project) and tail in summary(fresh_project)
    assert 'their brightness is not in these results. If it only got another name, outline the cell again under that name.]' in draft(fresh_project)


def test_the_advice_for_a_renamed_neurons_outline_ends_once_it_is_followed(fresh_project):
    """Outlined, and B only named N there. The cell is outlined again under N as asked, and the first outline stays in the image: it asked again."""
    codes = sorted({c for c, _ in three(fresh_project)})
    older_change(fresh_project, ["A", "N", "C"], later(-3))
    ask = "If it only got another name, outline the cell again under that name"
    whose(fresh_project)
    assert ask in summary(fresh_project) and ask in draft(fresh_project)
    for c in codes:
        page = Project(fresh_project)
        page.save_rois(c, [*older_neurons.plain(page.load("rois.json", {})[c]), circle("N", 100)])
    whose(fresh_project)
    assert ask not in summary(fresh_project) + draft(fresh_project) and '6 images have outlines named "B"' in summary(fresh_project)
    assert project_status(fresh_project)["results"]["outlines_renamed"] is False


def test_an_image_scored_or_outlined_again_is_not_one_of_them_any_more(fresh_project):
    codes = sorted({c for c, _ in three(fresh_project)})
    older_change(fresh_project, ["B", "A", "C"], later(-3))
    for c in codes:
        saved_at(fresh_project, c, later(-9) + ":10")
    before = stands(fresh_project)
    for c in codes[:2]:                                                       # looked at again, and the same calls saved
        again(fresh_project, c)
    outline_again(fresh_project, codes[1], "BAC")
    assert whose(fresh_project) == {**before, **{k: v for k, v in stands(fresh_project).items() if k[0] == codes[1]}}
    assert f": {', '.join(codes[2:])}." in said(fresh_project) and f": {codes[0]}, {', '.join(codes[2:])}." in said(fresh_project, "outlined when")
    assert set(json.loads(text(fresh_project / "scoring", "rois.json"))[codes[1]][0]) == {"type", "label", "cx", "cy", "rx", "ry", "source", "neurons"}
    page = Project(fresh_project)
    assert page.rois_version(codes[1]) == page.rois_version(codes[1], [circle(n, 100) for n in "BAC"])     # a page never hears of that list
    # whatever is changed in them, one save of an image's outlines ends it: they were all on screen
    named = lambda: older_neurons.noted(fresh_project, page.cfg)[1]
    there = older_neurons.plain(page.load("rois.json", {})[codes[2]])
    for c, rois in ((codes[2], there), (codes[3], there[::-1]), (codes[4], there[1:]), (codes[5], [*there[1:], circle(there[0]["label"], 100)])):
        assert named()[c] == ["B", "A"]
        page.save_rois(c, rois)
        assert c not in named()
    for c in codes:
        again(fresh_project, c)
        outline_again(fresh_project, c, "BAC")
    assert whose(fresh_project) == stands(fresh_project) and "listed differently" not in summary(fresh_project) + draft(fresh_project)


def test_this_version_moves_what_it_found_with_its_neuron_and_goes_on_saying_it(fresh_project):
    codes = sorted({c for c, _ in three(fresh_project)})
    older_change(fresh_project, ["B", "A", "C"], later(5))
    there = whose(fresh_project)
    neurons(fresh_project, ["C", "B", "D"], [2, 0, None])                    # A is taken out, D added, B and C moved
    assert whose(fresh_project) == {**only(there, "B", "C"), **{(c, "D"): ("", "") for c in codes}}
    assert "Calls given for C, A now count for C, B: W0001" in said(fresh_project) and "the outlines of B are right" in said(fresh_project, "outlined when")
    neurons(fresh_project, ["X", "C", "A"], [1, 0, None])                    # B gets another name, A comes back
    assert whose(fresh_project) == only(there, "C", "A", B="X")
    assert "Calls given for A, C, B now count for X, C, A: W0001" in said(fresh_project) and "the outlines of X, A are right" in said(fresh_project, "outlined when")
    again(fresh_project, codes[0])
    outline_again(fresh_project, codes[0], "XCA")
    whose(fresh_project)
    assert codes[0] not in said(fresh_project) + said(fresh_project, "outlined when") and codes[1] in said(fresh_project)


def test_the_name_the_calls_were_given_for_typed_back_ends_it(fresh_project):
    """B was called N there: the outlines named B stayed behind. Its first name again, and everything is as it was."""
    truth = three(fresh_project)
    older_change(fresh_project, ["A", "N", "C"], later(5))
    assert whose(fresh_project) == {**only(truth, "A", "C"), **{(c, "N"): (truth[(c, "B")][0], "") for c, _ in truth}}
    page, code = Project(fresh_project), min(c for c, _ in truth)
    page.save_rois(code, older_neurons.plain(page.load("rois.json", {})[code]))              # looked at and saved as they are: B's is no neuron's still
    assert neurons(fresh_project, ["A", "B", "C"], [0, 1, 2])["ok"]
    assert whose(fresh_project) == truth and "listed differently" not in summary(fresh_project)


def scored_there(project, code, calls, when):
    """An image scored by an earlier version, which stores the score whole and nothing beside it."""
    Project(project).save_score(code, {"usable": "yes", "count_this_image": "yes", "cells_seen": "2", "confidence": "sure", "flag_answers": {}, "notes": "",
                                       **{f"n{i}_call": x for i, x in enumerate(calls, 1)}})
    f = project / "scoring" / "scores.json"
    scores = json.loads(f.read_text(encoding="utf-8"))
    scores[code] = {k: v for k, v in scores[code].items() if k in ("n1_call", "n2_call", "n3_call") or not k.startswith("n") or k == "notes"}
    f.write_text(json.dumps(scores, indent=1), encoding="utf-8")
    saved_at(project, code, when)


@pytest.mark.parametrize("ways", [[(["A", "B", "C"], [0, None, 1])],                        # Add neuron, then the arrow
                                  [(["A", "B", "C"], [0, 1, None])],                        # typed over, the last one added
                                  [(["A", "B", "C"], None)],                                # the page did not say how
                                  [(["C", "A", "X"], [1, 0, None]), (["X", "C"], [2, 0]), (["A", "B", "C"], [None, None, 1])],
                                  [(["Z", "C"], [0, 1]), (["Z", "B", "C"], [0, None, 1]), (["A", "B", "C"], [None, 1, 2])]])
def test_the_list_the_images_were_scored_with_put_back_brings_back_what_was_there(fresh_project, ways):
    """1.30.1 took B out from between. In that version putting it back made everything right again; here B had no calls and C had B's."""
    truth = three(fresh_project)
    older_change(fresh_project, ["A", "C"], later(5))
    there = whose(fresh_project)
    for names, places in ways:
        assert neurons(fresh_project, names, places)["ok"]
        whose(fresh_project)
        assert bool(said(fresh_project)) == (names != ["A", "B", "C"])
    assert whose(fresh_project) == truth and "scored when" not in summary(fresh_project) + draft(fresh_project)
    assert "6 images scored under exactly this list by an earlier version are as they were saved." in text(fresh_project, "log.md")
    assert "p_fisher_two_sided" in read_csv(fresh_project / "outputs" / "unblinded" / "fisher_tests.csv")[0]            # the planned test runs again
    neurons(fresh_project, ["A", "C"], [0, 2])                              # and B out once more: as that version left it, and named
    now = {k: v[0] for k, v in whose(fresh_project).items()}
    assert now == {k: v[0] for k, v in there.items()} or ways[0][1] != [0, None, 1]
    assert {c for (c, n), v in now.items() if v not in ("", truth[(c, n)][0])} <= {c for c, _ in truth if c in said(fresh_project)}


def test_images_scored_under_two_lists_are_right_under_their_own(fresh_project):
    truth = three(fresh_project)
    codes = sorted({c for c, _ in truth})
    for c in codes:
        saved_at(fresh_project, c, later(-60) + ":10")
    older_change(fresh_project, ["B", "A", "C"], later(-50))
    for i, c in enumerate(codes[3:]):
        scored_there(fresh_project, c, ("dim", "missing", "normal") if i % 2 else ("normal", "dim", "missing"), later(-40) + ":10")
    calls = lambda: {k: v[0] for k, v in whose(fresh_project).items()}
    there, first = calls(), {k: v[0] for k, v in truth.items() if k[0] in codes[:3]}
    assert f": {', '.join(codes[:3])}." in said(fresh_project)
    for how in ([1, 0, 2], [0, 1, 2]):                                     # by the arrow, and typed over each other
        neurons(fresh_project, ["A", "B", "C"], how)
        assert {k: v for k, v in calls().items() if k[0] in codes[:3]} == first and not any(c in said(fresh_project) for c in codes[:3])
        neurons(fresh_project, ["B", "A", "C"], how)
        assert calls() == there and f": {', '.join(codes[:3])}." in said(fresh_project)
    # one of them scored again here: it is this version's own, and goes with its neurons
    again(fresh_project, codes[0], n1_call="dim", n2_call="dim", n3_call="normal")
    neurons(fresh_project, ["A", "B", "C"], [1, 0, 2])
    now = calls()
    assert [now[(codes[0], n)] for n in "ABC"] == ["dim", "dim", "normal"]
    assert {k: v for k, v in now.items() if k[0] in codes[1:3]} == {k: v for k, v in first.items() if k[0] in codes[1:3]} and not said(fresh_project)


@pytest.mark.parametrize("last", ["here", "there"])
def test_back_to_the_earlier_version_after_that_and_forward_again(fresh_project, last):
    """The list is put back by the earlier version this time, in files this one had changed."""
    truth = three(fresh_project)
    codes = sorted({c for c, _ in truth})
    older_change(fresh_project, ["A", "C"], later(1))
    neurons(fresh_project, ["C", "X", "A"], [1, None, 0])
    if last == "here":
        neurons(fresh_project, ["A", "B", "C"], [2, None, 0])
        assert whose(fresh_project) == truth == stands(fresh_project)            # what that version reads is right too
        older_change(fresh_project, ["C", "B", "A"], later(20))                  # and it moves them again
        assert {c for c in codes if c in said(fresh_project) or whose(fresh_project) and c in said(fresh_project)} == {*codes}
    older_change(fresh_project, ["A", "B", "C"], later(30))
    assert whose(fresh_project) == truth and not said(fresh_project)
    again(fresh_project, codes[0])                                                    # and stays so once something is saved
    assert whose(fresh_project) == truth and not said(fresh_project)
    neurons(fresh_project, ["B", "A", "C"], [1, 0, 2])
    neurons(fresh_project, ["A", "B", "C"], [1, 0, 2])
    assert whose(fresh_project) == truth and not said(fresh_project)


def test_outlines_saved_here_stay_unnamed_after_a_change_here_and_not_after_one_there(fresh_project):
    codes = sorted({c for c, _ in three(fresh_project)})
    older_change(fresh_project, ["B", "A", "C"], later(-9))
    for c in codes[:2]:
        outline_again(fresh_project, c, "BAC")
    neurons(fresh_project, ["C", "B", "A"], [2, 0, 1])
    named = lambda: older_neurons.noted(fresh_project, Project(fresh_project).cfg)[1]
    assert set(named()) == {*codes[2:]}
    older_change(fresh_project, ["B", "C", "A"], later(9))
    neurons(fresh_project, ["A", "B", "C"], [2, 0, 1])
    assert named()[codes[0]] == ["B", "C"] and set(named()) == {*codes}


def test_two_outlines_of_one_image_never_get_one_name(fresh_project):
    codes = sorted({c for c, _ in three(fresh_project)})
    older_change(fresh_project, ["A", "N", "C"], later(-3))
    Project(fresh_project).save_rois(codes[0], [circle("N", 100), circle("B", 60)])
    with pytest.raises(ValueError, match='"B" is the name of a neuron that was taken out'):
        neurons(fresh_project, ["A", "B", "C"], [0, 1, 2])


def test_a_neuron_replaced_there_and_taken_out_here_is_named_again_when_it_comes_back(fresh_project):
    """While it was out the images were scored again. Its old calls came back with it, given for the cell before it, and no image was named."""
    codes = sorted({c for c, _ in three(fresh_project)})
    older_change(fresh_project, ["A", "B", "D"], later(-3))                    # C is replaced by D
    for c in codes:
        saved_at(fresh_project, c, later(-9) + ":10")
    before = whose(fresh_project)
    neurons(fresh_project, ["A", "B"], [0, 1])
    whose(fresh_project)
    assert not said(fresh_project)
    for c in codes[:4]:
        again(fresh_project, c, n1_call="dim")
    neurons(fresh_project, ["A", "B", "D"], [0, 1, None])
    now = whose(fresh_project)
    assert {k: v for k, v in now.items() if k[1] == "D"} == {k: v for k, v in before.items() if k[1] == "D"}
    assert f"Calls given for A, B, C now count for A, B, D: {', '.join(codes)}." in said(fresh_project)
    for c in codes:
        again(fresh_project, c, n3_call="normal")
    assert whose(fresh_project)[(codes[0], "D")][0] == "normal" and not said(fresh_project)


def test_a_call_of_a_neuron_that_is_out_comes_back_with_it_from_an_earlier_version_too(fresh_project):
    truth = three(fresh_project)
    older_change(fresh_project, ["A", "B"], later(-3))
    codes = sorted({c for c, _ in truth})
    for c in codes:
        saved_at(fresh_project, c, later(-9) + ":10")
    again(fresh_project, codes[0])
    assert json.loads(text(fresh_project / "scoring", "scores.json"))[codes[0]][N.WHOSE] == ["A", "B", "C"]
    neurons(fresh_project, ["A", "B", "D"], [0, 1, None])                      # it was D's in 1.30.1, only for its place
    assert whose(fresh_project) == {**only(truth, "A", "B"), **{(c, "D"): ("", "") for c in codes}}
    neurons(fresh_project, ["C", "A", "B"], [None, 0, 1])
    assert whose(fresh_project) == truth and not said(fresh_project)


def test_a_last_neuron_replaced_is_not_called_right():
    """Taking out the last neuron and adding another is what "added or took out the last neuron" describes, and the calls are the other cell's."""
    one = {"W1": "Calls given for A, B now count for A, C"}
    end = "they are right. If not, score {} again."
    images = lambda cs: f"{len(cs)} image{'s' if len(cs) != 1 else ''}"
    assert older_neurons.sentences(one, {}, images)[0].endswith("now count for A, C. If you only put a name right, " + end.format("this image"))
    same = {"W2": "Calls given under the list A, B, C now count under the list A, B"}
    assert older_neurons.sentences(same, {}, images)[0].endswith("the list A, B. If you only added or took out the last neuron, " + end.format("this image"))
    both = older_neurons.sentences(same | one, {}, images)[0]
    assert both.endswith("now count for A, C. If you only put a name right, they are right. Calls given under the list A, B, C now count under the list "
                         "A, B. If you only added or took out the last neuron, " + end.format("these images"))


def test_where_log_md_does_not_tell_the_time_that_is_said(fresh_project):
    """It gives the minute of a change: whether an image saved in it was scored before or after cannot be told. The same for a list changed by hand."""
    codes, minute = sorted({c for c, _ in three(fresh_project)}), later(5)
    older_change(fresh_project, ["B", "A", "C"], minute)
    for c in codes[1:]:
        saved_at(fresh_project, c, later(9) + ":10")
    saved_at(fresh_project, codes[0], minute + ":30")
    whose(fresh_project)
    assert said(fresh_project).startswith("WARNING: 1 image was scored when the neurons were listed differently, or may have been. Calls given for A or B, B or A, C "
                                          f"now count for B, A, C: {codes[0]}. If you only put a name right, they are right. If not, score this image again")
    f = fresh_project / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    c["scoring"]["neurons"] = ["B", "A", "X"]
    f.write_text(json.dumps(c), encoding="utf-8")
    whose(fresh_project)
    assert "6 images were scored when the neurons were listed differently, or may have been." in said(fresh_project)
    assert f"Calls given for B, A, C or X now count for B, A, X: {', '.join(codes[1:])}." in said(fresh_project)
    for c in codes[1:]:                                                       # what is saved here is known to be from now
        again(fresh_project, c)
        outline_again(fresh_project, c, "BAX")
    whose(fresh_project)
    assert "1 image was scored when" in said(fresh_project) and f": {codes[0]}. " in said(fresh_project, "outlined when") and codes[1] not in said(fresh_project, "outlined when")


def test_answers_that_were_not_saved_say_it_when_they_come_back(fresh_project):
    """They stand at their places as well. Saved from there, they are this version's own calls, so it is said before."""
    codes = sorted({c for c, _ in three(fresh_project)})
    p = Project(fresh_project)
    mine = {k: v for k, v in p.load("scores.json", {})[codes[0]].items() if isinstance(v, str) and k != "saved"}
    assert p.set_draft(codes[0], {**mine, "n1_call": "dim", "n2_call": "missing", "n3_call": "normal", "notes": "look again"})
    names = lambda: Project(fresh_project).cfg["scoring"]["neurons"]
    of = lambda c: older_neurons.said_of(older_neurons.as_score(Project(fresh_project).drafts()[c]), older_neurons.lists(fresh_project, names(), True))
    said = lambda: of(codes[0])
    assert said() == ""
    older_change(fresh_project, ["B", "A", "C"], later(5))
    assert said() == "Calls given for A, B, C now count for B, A, C"
    assert Project(fresh_project).set_draft(codes[1], {**mine, "n1_call": "dim"})                  # typed here: under the list there is
    assert of(codes[1]) == ""
    neurons(fresh_project, ["C", "B"], [2, 0])
    assert of(codes[1]) == ""
    kept = Project(fresh_project).drafts()[codes[0]]["values"]
    assert said() == "Calls given for C, A now count for C, B" and (kept["n1_call"], kept["n2_call"]) == ("normal", "dim")


def before_the_first_score(project, names, when):
    """The neurons changed by an earlier version while nothing was saved yet."""
    older_change(project, names, when)
    log = text(project, "log.md")
    at = log.rindex(f"## {when} ")
    changed = log[at:].replace("score form changed after scoring began", "score form saved in Project settings").replace(AFTER_LOG, FORM_LOG)
    (project / "log.md").write_text(log[:at] + changed, encoding="utf-8")


def test_unsaved_answers_from_before_the_first_score_say_it_too(fresh_project):
    """Answered, not saved, one neuron moved before anything was scored: the page gave each answer to the other cell without a word."""
    code = read_csv(fresh_project / "key" / "key.csv")[0]["code"]
    (fresh_project / "scoring_drafts").mkdir(exist_ok=True)
    answers = {"usable": "yes", "n1_call": "dim", "n2_call": "normal", "notes": ""}
    (fresh_project / "scoring_drafts" / "drafts.json").write_text(json.dumps({code: {"values": answers, "at": later(-50) + ":10"}}), encoding="utf-8")
    log = text(fresh_project, "log.md")
    (fresh_project / "log.md").write_text(re.sub(r"(?m)^## \S+ \S+", "## 2020-01-01 10:00", log), encoding="utf-8")
    first = Project(fresh_project).cfg["scoring"]["neurons"]
    before_the_first_score(fresh_project, first[::-1], later(-40))

    def said_of(code):
        p = Project(fresh_project)
        d = p.drafts()[code]
        return older_neurons.said_of(older_neurons.as_score(d), older_neurons.lists(fresh_project, p.cfg["scoring"]["neurons"], True))
    assert said_of(code) == f"Calls given for {', '.join(first)} now count for {', '.join(first[::-1])}"
    other = read_csv(fresh_project / "key" / "key.csv")[1]["code"]
    assert Project(fresh_project).set_draft(other, answers) and said_of(other) == ""                 # typed here: under the list there is
    neurons(fresh_project, first, [1, 0])                                                             # its own list again: as it was typed
    assert said_of(code) == "" and Project(fresh_project).drafts()[code]["values"]["n1_call"] == "dim" and said_of(other) == ""


def test_results_an_earlier_version_made_are_not_old_and_the_card_says_it_at_once(fresh_project):
    three(fresh_project)                                                      # unblinded
    older_change(fresh_project, ["B", "A", "C"], later(5))
    unblind(fresh_project, finished=True, log=quiet)
    f = fresh_project / "outputs" / "unblinded" / "summary.txt"
    f.write_text("\n".join(x for x in text(f.parent, f.name).splitlines() if "listed differently" not in x), encoding="utf-8")
    status = project_status(fresh_project)
    assert status["results_changed"] == [] and "6 images were scored when the neurons were listed differently." in status["results"]["listed_otherwise"][0]


def test_codes_are_said_in_few_words():
    from wormscore.files import codes_said
    assert codes_said(["W0007", "W0001", "W0003", "W0002", "W0010", "W0009"]) == "W0001 to W0003, W0007, W0009, W0010" and codes_said([]) == ""
    forty = [f"W{i:04d}" for i in range(1, 81, 2)]
    assert codes_said(forty) == "W0001, W0003, W0005 and 37 more"
    out = [f"A: {codes_said(forty)}. B: {codes_said(forty)}.", f"C: {codes_said(forty)}."]
    assert older_neurons.on_page_said(out, True) == [f"A: {codes_said(forty)} (all in summary.txt after Unblind). B: {codes_said(forty)}.", out[1]]
    assert older_neurons.on_page_said(["A: W0001."], False) == ["A: W0001."]


def test_a_project_whose_list_never_changed_keeps_no_list_with_a_score_or_an_outline(fresh_project):
    three(fresh_project)
    assert all(set(r) == {"type", "label", "cx", "cy", "rx", "ry", "source"} for got in json.loads(text(fresh_project / "scoring", "rois.json")).values() for r in got)
    assert not any(N.WHOSE in s for s in json.loads(text(fresh_project / "scoring", "scores.json")).values())
    assert older_neurons.noted(fresh_project, Project(fresh_project).cfg) == ({}, {}, set())
