"""A neuron renamed, moved or taken out after scoring began keeps its calls and its outlines, and no neuron ever gets another one's.

Calls are saved by the neuron's place in the list and outlines by its name. A new name left all its outlines out of the results,
and the Methods draft said "No cell was outlined". A neuron moved up or down, or taken out from between others, passed its calls on
to another neuron without a word. Refusing that, with the advice to give both another name first, ended in swapped brightness."""
import datetime as dt
import json
import random

import pytest

from wormscore import editconfig as E
from wormscore import files, neurons as N
from wormscore import older_neurons
from wormscore.files import read_csv
from wormscore.home import project_status
from wormscore.scoreform import AFTER_LOG, FORM_LOG, OUTLINE_FILES
from wormscore.server import Project, score_fields
from wormscore.unblind import unblind
from test_answers_left_behind import score_as_seen
from test_not_blind_after_unblind import circle, text
from test_scoreform import body_with_form

quiet = lambda *a, **k: None
SIGNAL = ("roi_area_um2", "roi_mean_best_minus_bg", "roi_stack_sum_minus_bg", "roi_saturated_px_mip")


@pytest.fixture
def outlined(fresh_project):
    """Scored, with both cells of every image outlined, the second at another place, and a background region on one."""
    score_as_seen(fresh_project)
    p = Project(fresh_project)
    for i, r in enumerate(read_csv(fresh_project / "key" / "key.csv")):
        p.save_rois(r["code"], [circle("Neuron 1", 185 + i), circle("Neuron 2", 215 - i)] + ([circle("background", 260)] if not i else []))
    return fresh_project


def neurons(project, names, places=None):
    """Save the criteria with these neurons. places: where each stood before, as the criteria page sends it."""
    m = E.current(project)["form"]["model"]
    m.update(neurons=names, **({"neurons_from": places} if places is not None else {}))
    return E.save(project, dict(body_with_form(project, m), unlock_reason="their real names"))


def measured(project):
    """{(code, place of the neuron): its brightness} in per_neuron.csv, after an Unblind."""
    out = unblind(project, finished=True, log=quiet)
    order = json.loads((project / "config.json").read_text(encoding="utf-8"))["scoring"]["neurons"]
    return {(r["code"], order.index(r["neuron"]) + 1): [r[k] for k in SIGNAL] for r in read_csv(out / "per_neuron.csv")}


def outline_files(project):
    return {n: (project / "scoring" / n).read_bytes() for n in OUTLINE_FILES}


def test_a_renamed_neuron_keeps_its_outlines_and_their_numbers(outlined):
    before, was = measured(outlined), outline_files(outlined)
    assert all(all(v) for v in before.values()) and len(before) == 12
    saved = neurons(outlined, ["AWA", "AWC"])
    assert saved["neurons_renamed"] == [["Neuron 1", "AWA"], ["Neuron 2", "AWC"]]
    log = text(outlined, "log.md")
    assert '- Neurons renamed: "Neuron 1" is now "AWA", "Neuron 2" is now "AWC". The saved calls and the outlines of 6 images go ' \
           "with the new names." in log
    # only the names changed in the three files: the same bytes with the names put back
    for name, now in outline_files(outlined).items():
        assert now != was[name]
        assert now.replace(b"AWA", b"Neuron 1").replace(b"AWC", b"Neuron 2") == was[name], name
    assert measured(outlined) == before
    out = outlined / "outputs" / "unblinded"
    assert "No cell was outlined" not in text(out, "methods_text.md") and "outlines named" not in text(out, "summary.txt")
    assert "outlines_of_no_neuron" not in read_csv(out / "merged.csv")[0]
    # a renaming after the genotypes were revealed is not an outline changed after they were
    assert not (outlined / "scoring" / "outlined_after_unblinding.json").exists()
    # the first names again: the files are as they were
    neurons(outlined, ["Neuron 1", "Neuron 2"])
    assert outline_files(outlined) == was


def test_names_that_change_places_are_given_all_at_once(outlined):
    before = measured(outlined)
    neurons(outlined, ["a", "b"])
    neurons(outlined, ["Neuron 2", "Neuron 1"])            # they were mixed up: the first neuron is Neuron 2
    assert measured(outlined) == before
    neurons(outlined, ["Neuron 1", "Neuron 2"], [0, 1])    # and typed over each other again
    assert measured(outlined) == before
    first = next(iter(json.loads((outlined / "scoring" / "rois.json").read_text(encoding="utf-8")).values()))
    assert [r["label"] for r in first] == ["Neuron 1", "Neuron 2", "background"]


CALLS = ("normal", "dim", "missing")


def three(project, names=("A", "B", "C")):
    """The project with neurons A, B and C, each with calls and outlines of its own. Returns {(code, neuron): (call, its brightness)}."""
    m = E.current(project)["form"]["model"]
    m["neurons"] = list(names)
    E.save(project, body_with_form(project, m))
    p = Project(project)
    for i, r in enumerate(read_csv(project / "key" / "key.csv")):
        calls = {f"n{j + 1}_{k}": v for j in range(3) for k, v in (("call", CALLS[(i + j) % 3]), ("side", "left"), ("dendrite", ""))}
        p.save_score(r["code"], {"usable": "yes", "count_this_image": "yes", "cells_seen": "2", "confidence": "sure", "flag_answers": {},
                                 "notes": "", **calls})
        p.save_rois(r["code"], [circle(names[0], 185 + i), circle(names[1], 215 - i), circle(names[2], 60)])
    return whose(project)


def whose(project):
    """{(code, neuron): (its call, the brightness beside it)} of per_neuron.csv, after an Unblind."""
    return {(r["code"], r["neuron"]): (r["call"], r["roi_mean_best_minus_bg"])
            for r in read_csv(unblind(project, finished=True, log=quiet) / "per_neuron.csv")}


def only(truth, *names, **renamed):
    return {(c, renamed.get(n, n)): v for (c, n), v in truth.items() if n in names or n in renamed}


@pytest.mark.parametrize("names, places", [(["C", "A", "B"], None), (["C", "A", "B"], [2, 0, 1]), (["B"], None), (["A", "C"], [0, 2])])
def test_a_neuron_that_moves_or_loses_its_neighbour_takes_its_calls_along(fresh_project, names, places):
    truth, scores = three(fresh_project), (fresh_project / "scoring" / "scores.csv").read_bytes()
    was, history = outline_files(fresh_project), (fresh_project / "scoring" / "score_history.csv").read_bytes()
    neurons(fresh_project, names, places)
    assert whose(fresh_project) == only(truth, *names)
    assert outline_files(fresh_project) == was and (fresh_project / "scoring" / "score_history.csv").read_bytes() == history
    assert f"- {N.KEPT_LOG}" in text(fresh_project, "log.md") and "The saved calls went to their neurons' places" in text(fresh_project, "log.md")
    # the first order again: the table of the scores is the one there was, and the planned test runs
    neurons(fresh_project, ["A", "B", "C"])
    assert whose(fresh_project) == truth and (fresh_project / "scoring" / "scores.csv").read_bytes() == scores
    assert "p_fisher_two_sided" in read_csv(fresh_project / "outputs" / "unblinded" / "fisher_tests.csv")[0]


def test_two_names_that_were_mixed_up_are_typed_over_each_other(fresh_project):
    """The page says that no neuron moved: the one called A is B, with the calls and the outlines it has."""
    truth = three(fresh_project)
    assert neurons(fresh_project, ["B", "A", "C"], [0, 1, 2])["neurons_renamed"] == [["A", "B"], ["B", "A"]]
    now = only(truth, "C", A="B", B="A")
    assert whose(fresh_project) == now
    # typed over each other and put in the old order in one save: the list reads as before, and the names have changed places
    neurons(fresh_project, ["B", "A", "C"], [1, 0, 2])
    assert whose(fresh_project) == truth
    neurons(fresh_project, ["B", "A", "C"], [0, 1, 2])                     # nothing changed: nothing is written
    assert whose(fresh_project) == truth


def test_a_neuron_taken_out_comes_back_with_what_it_had(fresh_project):
    truth = three(fresh_project)
    neurons(fresh_project, ["A", "C"])
    assert whose(fresh_project) == only(truth, "A", "C")
    assert 'Taken out: "B". What was saved is kept, and comes back when a neuron gets that name.' in text(fresh_project, "log.md")
    neurons(fresh_project, ["A", "B"])                                       # C goes and B comes back at its place
    assert whose(fresh_project) == only(truth, "A", "B") and 'Back, with its calls and outlines: "B".' in text(fresh_project, "log.md")
    neurons(fresh_project, ["C"])
    assert whose(fresh_project) == only(truth, "C")
    neurons(fresh_project, ["C", "B", "A"], [0, None, None])
    assert whose(fresh_project) == truth


def test_the_name_of_a_neuron_taken_out_is_not_given_to_another_one(fresh_project):
    """A is kept, C taken out and saved, and B called C: C's outlines and B's shared a name, and B's call stood beside C's brightness."""
    truth = three(fresh_project)
    neurons(fresh_project, ["A", "B"], [0, 1])
    before = [(fresh_project / f).read_bytes() for f in ("config.json", "scoring/scores.json", "scoring/scores.csv", "log.md")]
    with pytest.raises(ValueError, match='"C" is the name of a neuron that was taken out, and its calls and outlines are kept under it. Give '
                                         '"B" another name. To have the other one back, use Add neuron and call it "C".'):
        neurons(fresh_project, ["A", "C"], [0, 1])
    assert [(fresh_project / f).read_bytes() for f in ("config.json", "scoring/scores.json", "scoring/scores.csv", "log.md")] == before
    # both ways the message gives
    neurons(fresh_project, ["A", "D"], [0, 1])
    assert whose(fresh_project) == only(truth, "A", B="D")
    neurons(fresh_project, ["A", "C"], [0, None])
    assert whose(fresh_project) == only(truth, "A", "C")
    # without the page's word a name is the neuron it was
    neurons(fresh_project, ["A", "D"])
    neurons(fresh_project, ["A", "C"])
    assert whose(fresh_project) == only(truth, "A", "C")


def test_the_name_of_a_neuron_that_was_never_scored_is_free_once_it_is_out(fresh_project):
    """D is added, no image is scored with it, and it is taken out again: nothing is kept under its name, so another neuron can have it."""
    truth = three(fresh_project)
    neurons(fresh_project, ["A", "B", "C", "D"], [0, 1, 2, None])
    neurons(fresh_project, ["C", "A", "B"], [2, 0, 1])
    neurons(fresh_project, ["C", "A", "D"], [0, 1, 2])
    assert whose(fresh_project) == only(truth, "A", "C", B="D")
    # but it cannot take the name of one that has calls: C goes, and one that was just added is called C
    neurons(fresh_project, ["C", "A", "D", "E"], [0, 1, 2, None])
    with pytest.raises(ValueError, match='"C" is the name of a neuron that was taken out, and its calls and outlines are kept under it. Give "E" another name'):
        neurons(fresh_project, ["A", "D", "C"], [1, 2, 3])
    assert whose(fresh_project) == {**only(truth, "A", "C", B="D"), **{(c, "E"): ("", "") for c, _ in truth}}


@pytest.mark.parametrize("saves", [[(["A", "B"], None), (["A", "B", "D"], None)], [(["A", "B", "D"], [0, 1, None])]])
def test_a_neuron_that_was_never_scored_has_no_calls(fresh_project, saves):
    truth = three(fresh_project)
    for names, places in saves:
        neurons(fresh_project, names, places)
    assert whose(fresh_project) == {**only(truth, "A", "B"), **{(c, "D"): ("", "") for c, _ in truth}}
    assert 'Added, without calls until the images are scored again: "D".' in text(fresh_project, "log.md")
    penetrance = read_csv(fresh_project / "outputs" / "unblinded" / "penetrance.csv")
    assert {(r["animals"], r["animals_incomplete"], r["penetrance_pct"]) for r in penetrance} == {("0", "3", "")}
    code = next(c for c, _ in truth)                                           # scored now, it has its own
    p = Project(fresh_project)
    p.save_score(code, {**p.load("scores.json", {})[code], "n3_call": "dim"})
    assert whose(fresh_project)[(code, "D")] == ("dim", "") and whose(fresh_project)[(code, "B")] == truth[(code, "B")]


def again(project, code, **answers):
    """The image scored once more, as the page does it: with the answers the criteria ask for now."""
    p = Project(project)
    shown = {k: v for k, v in p.load("scores.json", {})[code].items() if k in score_fields(p.cfg) and k != "saved"}
    p.save_score(code, {**shown, **answers})


def test_an_image_scored_while_a_neuron_was_out_leaves_the_others_their_calls(fresh_project):
    """scores.csv lost the neuron's calls for every image, and once it was back the results said 0/0 until another image was saved. The
    image that was scored lost its call for good."""
    truth = three(fresh_project)
    code = next(c for c, _ in truth)
    neurons(fresh_project, ["A", "B"])
    again(fresh_project, code)
    neurons(fresh_project, ["A", "B", "C"])
    assert whose(fresh_project) == truth


@pytest.mark.parametrize("out, back", [(["A", "B"], ["A", "B", "C"]), (["A", "C"], ["A", "B", "C"]), (["C"], ["B", "C", "A"]), (["C", "A"], ["A", "B", "C"])])
@pytest.mark.parametrize("by", ["this version", "1.30.1"])
def test_a_call_saved_for_a_neuron_that_is_out_outlives_every_later_score(fresh_project, out, back, by):
    truth = three(fresh_project)
    code = next(c for c, _ in truth)
    if by == "1.30.1":
        for c in {c for c, _ in truth}:
            saved_at(fresh_project, c, later(-10) + ":00")
        older_change(fresh_project, out, later(-5))
    else:
        neurons(fresh_project, out)
    new = {n: next(x for x in CALLS if x != truth[(code, n)][0]) for n in out}                  # looked at again: other calls for those that are in
    for _ in range(2):
        again(fresh_project, code, **{f"n{i}_call": new[n] for i, n in enumerate(out, 1)})
    neurons(fresh_project, back)
    got = {k: v[0] for k, v in whose(fresh_project).items()}
    assert got == {(c, n): new.get(n, call) if c == code else call for (c, n), (call, _) in truth.items()}


def test_an_answer_to_a_question_that_is_out_is_kept_too(fresh_project):
    three(fresh_project)
    p = Project(fresh_project)
    code = next(iter(p.load("scores.json", {})))
    p.save_score(code, {**{k: v for k, v in p.load("scores.json", {})[code].items() if k != "saved"}, "n1_call": "normal", "n1_dendrite": "yes",
                        "n2_call": "normal", "n2_dendrite": "no"})
    form = E.current(fresh_project)["form"]["model"]
    save = lambda m: E.save(fresh_project, dict(body_with_form(fresh_project, m), unlock_reason="not for this set"))
    assert save({**form, "questions": []})["ok"]
    neurons(fresh_project, ["B", "A", "C"])                                 # and its neuron moves meanwhile
    again(fresh_project, code, usable="no", unusable_reason="out of focus")
    again(fresh_project, code, usable="yes", n1_call="dim", n2_call="normal", n3_call="dim")
    m = E.current(fresh_project)["form"]["model"]
    assert save({**m, "questions": form["questions"]})["ok"]
    row = next(r for r in read_csv(fresh_project / "scoring" / "scores.csv") if r["code"] == code)
    assert [row[f"n{i}_{k}"] for i in (1, 2) for k in ("call", "dendrite")] == ["dim", "no", "normal", "yes"]


def test_a_question_put_back_with_the_same_words_is_the_same_question(fresh_project):
    """It got a new id: its answers stayed away, 0/0, and its planned test could not run again."""
    asked = {"id": None, "label": "Axon reaches the cord?", "type": "yesno", "ask": "neuron", "options": ["yes", "no"], "cant_tell": "", "defect": ["no"],
             "required": True, "skip_when": ["missing"], "outcome": "axon", "defs": {}}

    def save(change):
        m = E.current(fresh_project)["form"]["model"]
        change(m["questions"])
        r = E.save(fresh_project, dict(body_with_form(fresh_project, m), unlock_reason="r"))
        return r["ok"] and [q["id"] for q in E.current(fresh_project)["form"]["model"]["questions"]][-1]

    def results():
        out = unblind(fresh_project, finished=True, log=quiet)
        return (out / "question_outcomes.csv").read_bytes(), (out / "question_outcome_tests.csv").read_bytes()
    qid = save(lambda qs: qs.append(dict(asked)))
    p = Project(fresh_project)
    for i, r in enumerate(read_csv(fresh_project / "key" / "key.csv")):
        p.save_score(r["code"], {"usable": "yes", "count_this_image": "yes", "cells_seen": "2", "confidence": "sure", "flag_answers": {}, "notes": "",
                                 "n1_call": "normal", "n2_call": "normal", f"n1_{qid}": "yes" if i % 2 else "no", f"n2_{qid}": "yes"})
    was = results()
    assert b"p_fisher_two_sided" in was[1]
    save(lambda qs: qs.pop())
    assert save(lambda qs: qs.append(dict(asked, label=" axon reaches  the cord?"))) == qid and results() == was
    # in one save as well
    assert save(lambda qs: (qs.pop(), qs.append(dict(asked)))) == qid and results() == was
    save(lambda qs: qs.pop())
    # other words, or the same words asked otherwise, are another question
    other = save(lambda qs: qs.append(dict(asked, label="Axon reaches the cord twice?", outcome="twice")))
    side = save(lambda qs: qs.append(dict(asked, ask="animal", skip_when=[], outcome="animal")))
    assert len({qid, other, side}) == 3
    save(lambda qs: qs.append(dict(asked)))
    assert {q["id"] for q in E.current(fresh_project)["form"]["model"]["questions"]} >= {qid, other, side}


def older_change(project, names, when):
    """The neurons changed as versions up to 1.30.1 did it: config.json and log.md, and nothing of what was saved."""
    f = project / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    c["scoring"]["neurons"] = names
    f.write_text(json.dumps(c), encoding="utf-8")
    log = project / "log.md"
    record = json.dumps({**json.loads(text(project, "log.md").rsplit(FORM_LOG, 1)[1].splitlines()[0]), "neurons": names}, sort_keys=True)
    log.write_text(text(project, "log.md") + f"\n## {when} score form changed after scoring began\n- Reason given: r\n- {AFTER_LOG}{record}\n",
                   encoding="utf-8")


def saved_at(project, code, when):
    """Give a saved score another time."""
    f = project / "scoring" / "scores.json"
    scores = json.loads(f.read_text(encoding="utf-8"))
    was, scores[code]["saved"] = scores[code]["saved"], when
    f.write_text(json.dumps(scores, indent=1), encoding="utf-8")
    table = project / "scoring" / "scores.csv"
    table.write_bytes(b"\n".join(x.replace(was.encode(), when.encode()) if x.startswith(code.encode()) else x for x in table.read_bytes().split(b"\n")))


def later(minutes):
    return f"{dt.datetime.now() + dt.timedelta(minutes=minutes):%Y-%m-%d %H:%M}"


def in_scoring(project):
    return {f.name: f.read_bytes() for f in (project / "scoring").iterdir()}


def summary(project):
    return text(project / "outputs" / "unblinded", "summary.txt")


def test_what_an_earlier_version_moved_is_read_right_and_put_in_order_once(fresh_project):
    """In 1.30.1 the calls stayed at their places and the outlines at their names: B's call stood beside A's brightness. Unblind reads each
    with its neuron and writes nothing in scoring/. The first thing this version saves puts them there, and log.md says it."""
    truth = three(fresh_project)
    older_change(fresh_project, ["B", "A", "C"], later(5))
    was, codes = in_scoring(fresh_project), sorted({c for c, _ in truth})
    assert whose(fresh_project) == truth and in_scoring(fresh_project) == was
    said = ('6 images were scored or outlined ("A" and "B" changed places): ' + ", ".join(codes) + ". log.md does not tell whether a new name is another "
            "cell, or whether two names were only put right.")
    assert f"WARNING: an earlier version changed the neurons after {said}" in summary(fresh_project)
    assert project_status(fresh_project)["results"]["neurons_changed"] == [6, ['"A" and "B" changed places']]
    log = text(fresh_project, "log.md")
    p = Project(fresh_project)
    assert p.load("scores.json", {})[codes[0]]["n2_call"] == truth[(codes[0], "A")][0]                 # the page shows them so too
    assert in_scoring(fresh_project) == was and text(fresh_project, "log.md") == log
    again(fresh_project, codes[0])
    new = text(fresh_project, "log.md")[len(log):]
    assert new.count(N.KEPT_LOG) == 1 and f'Not certain for 6 images ("A" and "B" changed places): {", ".join(codes)}.' in new
    settled = in_scoring(fresh_project)
    assert whose(fresh_project) == truth and {n for n, b in settled.items() if b != was[n]} == {"scores.json", "scores.csv", "score_history.csv", "rois.json"}
    # from here on it is this version's own work: nothing is looked up in the log any more, and nothing is written again
    again(fresh_project, codes[0])
    assert text(fresh_project, "log.md").count(N.KEPT_LOG) == 1 and older_neurons.settled(fresh_project) == {}
    # the list from before scoring began: the planned test runs
    neurons(fresh_project, ["A", "B", "C"])
    assert whose(fresh_project) == truth
    assert "p_fisher_two_sided" in read_csv(fresh_project / "outputs" / "unblinded" / "fisher_tests.csv")[0]
    # scored and outlined again, an image is not one of them any more
    for c in codes[:3]:
        again(fresh_project, c)
        Project(fresh_project).save_rois(c, [circle(n, 100) for n in "ABC"])
    unblind(fresh_project, finished=True, log=quiet)
    assert f"3 images were scored or outlined (\"A\" and \"B\" changed places): {', '.join(codes[3:])}." in summary(fresh_project)


def test_a_project_whose_list_never_changed_is_left_as_it_is(fresh_project):
    """Nothing to put in order: no file but the ones a save always writes changes, and log.md gets no line."""
    three(fresh_project)
    log, was = text(fresh_project, "log.md"), in_scoring(fresh_project)
    assert older_neurons.settled(fresh_project) == {}
    p = Project(fresh_project)
    code = sorted(p.load("scores.json", {}))[0]
    again(fresh_project, code)
    assert {n for n, b in in_scoring(fresh_project).items() if b != was[n]} <= {"scores.json", "scores.csv", "score_history.csv"}
    assert N.KEPT_LOG not in text(fresh_project, "log.md")[len(log):] and "neurons_changed_since" not in read_csv(
        unblind(fresh_project, finished=True, log=quiet) / "merged.csv")[0]


def test_a_neuron_renamed_and_another_taken_out_by_an_earlier_version(fresh_project):
    """One image saved again in this version, then a neuron added: the renamed one lost its calls and its brightness on every image that was
    scored before its renaming, 4/5 became 0/0, and the old list was refused."""
    truth = three(fresh_project)
    older_change(fresh_project, ["A", "D", "C"], later(5))                    # B is called D
    older_change(fresh_project, ["A", "D"], later(7))                         # and C is taken out
    codes = sorted({c for c, _ in truth})
    want = only(truth, "A", B="D")
    assert whose(fresh_project) == want and '("B" became "D")' in summary(fresh_project)
    again(fresh_project, codes[0])
    neurons(fresh_project, ["A", "D", "C"], [0, 1, None])
    assert whose(fresh_project) == {**want, **only(truth, "C")}
    neurons(fresh_project, ["A", "B", "C"], [0, 1, 2])                         # and the first names
    assert whose(fresh_project) == truth


@pytest.mark.parametrize("back", [["A", "B"], ["A", "D"]])
def test_the_last_neuron_replaced_by_an_earlier_version_is_named_to_score_again(fresh_project, back):
    """B out and D added in one save, or B only called D: the log reads the same. D has B's calls, and the images are named until scored again."""
    truth = three(fresh_project)
    older_change(fresh_project, ["A", "B"], later(3))
    older_change(fresh_project, ["A", "D"], later(5))
    codes = sorted({c for c, _ in truth})
    again(fresh_project, codes[-1], n2_call="dim")
    saved_at(fresh_project, codes[-1], later(9) + ":10")
    assert whose(fresh_project)[(codes[0], "D")] == truth[(codes[0], "B")]
    assert f'("B" became "D"): {", ".join(codes)}. log.md does not tell' in summary(fresh_project)             # the last one for its outline
    for c in codes:                                                                 # the plain way out: score and outline them again
        again(fresh_project, c, n2_call="missing")
        Project(fresh_project).save_rois(c, [circle("A", 185), circle("D", 100)])
    if back == ["A", "D"]:
        got = whose(fresh_project)
        assert "neurons_changed_since" not in read_csv(fresh_project / "outputs" / "unblinded" / "merged.csv")[0]
        assert {got[(c, "D")][0] for c in codes} == {"missing"} and len({got[(c, "D")][1] for c in codes}) > 1


@pytest.mark.parametrize("names", [["A", "B", "C"], ["B", "A", "C", "D"], ["x", "y", "C"], ["C", "B"]])
def test_images_scored_after_an_earlier_version_moved_a_neuron_are_put_right_too(fresh_project, names):
    truth = three(fresh_project)
    older_change(fresh_project, ["B", "A", "C"], later(5))
    code = max(c for c, _ in truth)                                     # scored on the page that asked for B first
    p = Project(fresh_project)
    p.save_score(code, {**p.load("scores.json", {})[code], "n1_call": "dim", "n2_call": "missing", "n3_call": "normal"})
    saved_at(fresh_project, code, later(9) + ":10")
    truth = {**truth, **{(code, n): (call, truth[(code, n)][1]) for n, call in (("A", "missing"), ("B", "dim"), ("C", "normal"))}}
    if names[0] != "A":
        again(fresh_project, min(c for c, _ in truth))                   # saved here before the list is changed, or not
    neurons(fresh_project, names)
    want = {"x": "B", "y": "A"}
    assert whose(fresh_project) == {(c, n): truth.get((c, want.get(n, n)), ("", "")) for c in {c for c, _ in truth} for n in names}


def test_a_score_from_the_minute_of_an_earlier_versions_change_is_named(fresh_project):
    """log.md gives the minute of a change: whether the image was scored before or after it cannot be told."""
    truth = three(fresh_project)
    code, minute = max(c for c, _ in truth), later(5)
    older_change(fresh_project, ["B", "A", "C"], minute)
    saved_at(fresh_project, code, minute + ":30")
    whose(fresh_project)
    said = f"scored in the minute in which the neurons changed ({minute})"
    assert said in summary(fresh_project)
    assert [r["code"] for r in read_csv(fresh_project / "outputs" / "unblinded" / "merged.csv") if said in r["neurons_changed_since"]] == [code]
    for _ in range(2):                                                         # scored again: it is not in doubt any more
        again(fresh_project, code, n1_call="dim", n2_call="missing")
    assert whose(fresh_project)[(code, "B")][0] == "dim" and said not in summary(fresh_project)


def test_unsaved_answers_go_with_their_neuron(fresh_project):
    three(fresh_project)
    p = Project(fresh_project)
    code = p.load("scores.json", {}).popitem()[0]
    mine = {**{k: v for k, v in p.load("scores.json", {})[code].items() if isinstance(v, str) and k != "saved"}, "n1_call": "dim", "n2_call": "normal",
            "n3_call": "missing"}
    assert p.set_draft(code, mine)
    neurons(fresh_project, ["C", "A"])
    kept = Project(fresh_project).drafts()[code]["values"]
    assert (kept["n1_call"], kept["n2_call"]) == ("missing", "dim") and "n3_call" not in kept


@pytest.mark.parametrize("seed", range(6))
def test_any_row_of_changes_leaves_every_neuron_its_own(fresh_project, seed):
    """What the page can do, in any order, against a list of cells kept beside it."""
    rng, truth = random.Random(seed), three(fresh_project)
    cells = {"A": "A", "B": "B", "C": "C"}                                  # name now: the cell it is, None for one never scored
    out = {}                                                              # taken out: the same
    order, new = ["A", "B", "C"], iter("DEFGHIJKLMNOP")
    for _ in range(5):
        rows = [(n, i) for i, n in enumerate(order)]
        for what in rng.sample(["move", "out", "add", "back", "rename", "rename"], 2):
            if what == "move":
                rng.shuffle(rows)
            elif what == "out" and len(rows) > 1:
                n, i = rows.pop(rng.randrange(len(rows)))
                if i is not None:
                    out[n] = cells.pop(n)
            elif what == "add" and len(rows) < 5:
                rows.append((n := next(new), None))
                cells[n] = None
            elif what == "back" and out and len(rows) < 5:
                n = rng.choice(sorted(out))
                cells[n] = out.pop(n)
                rows.append((n, None))
            elif what == "rename":
                k = rng.randrange(len(rows))
                n, i = rows[k]
                if i is not None:                                        # one that was added in this save is only typed
                    rows[k] = (m := next(new), i)
                    cells[m] = cells.pop(n)
        order = [n for n, _ in rows]
        neurons(fresh_project, order, [i for _, i in rows])
        for c in rng.sample(sorted({c for c, _ in truth}), 2):                # looked at again, and saved as it stood
            again(fresh_project, c)
        if rng.random() < .5:
            assert whose(fresh_project) == {(c, n): truth.get((c, cells[n]), ("", "")) for c in {c for c, _ in truth} for n in order}
    assert whose(fresh_project) == {(c, n): truth.get((c, cells[n]), ("", "")) for c in {c for c, _ in truth} for n in order}


def test_before_the_first_score_neurons_can_stand_in_any_order(fresh_project):
    m = E.current(fresh_project)["form"]["model"]
    m["neurons"] = ["Neuron 2", "Neuron 1"]
    assert E.save(fresh_project, body_with_form(fresh_project, m))["neurons_renamed"] == []


def test_a_neuron_added_or_taken_out_at_the_end(outlined):
    before, was = measured(outlined), outline_files(outlined)
    neurons(outlined, ["Neuron 1", "Neuron 2", "Neuron 3"])
    assert {k: v for k, v in measured(outlined).items() if k[1] < 3} == before
    assert neurons(outlined, ["Neuron 1"])["neurons_renamed"] == [] and outline_files(outlined) == was
    assert measured(outlined) == {k: v for k, v in before.items() if k[1] == 1}
    out = outlined / "outputs" / "unblinded"
    assert 'WARNING: 6 images have outlines named "Neuron 2", and the scoring criteria have no such neuron: W0001, W0002, W0003, W0004, ' \
           "W0005, W0006. Their brightness is not in these results. That is as it should be for a neuron that was taken out, or a cell that was " \
           "outlined again under its new name." in text(out, "summary.txt")
    assert {r["outlines_of_no_neuron"] for r in read_csv(out / "merged.csv")} == {"Neuron 2"}       # never the background region
    assert '[6 images have outlines named "Neuron 2", which the scoring criteria do not have, so their brightness is not in these results.' \
        in text(out, "methods_text.md")
    assert '6 images with outlines named "Neuron 2", which the scoring criteria do not have: not in the results' in text(outlined, "log.md")
    results = project_status(outlined)["results"]
    assert (results["outlines_left"], results["outlines_named"]) == (6, ["Neuron 2"])
    neurons(outlined, ["Neuron 1", "Neuron 2"])
    assert measured(outlined) == before
    assert project_status(outlined)["results"]["outlines_left"] == 0


def test_outlines_an_earlier_version_left_behind_go_with_their_neuron(outlined):
    before = measured(outlined)
    f = outlined / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    c["scoring"]["neurons"] = ["AWA", "AWC"]                # as 1.30.1 saved it: the outlines keep the old names
    f.write_text(json.dumps(c), encoding="utf-8")
    assert measured(outlined) == before                     # they go with the new names, and what is not certain is said
    out = outlined / "outputs" / "unblinded"
    said = '"Neuron 1" became "AWA"; "Neuron 2" became "AWC"'
    assert "outlines named" not in text(out, "summary.txt") and f"6 images were scored or outlined ({said}): W0001" in text(out, "summary.txt")
    assert f"[6 images were scored or outlined before the neurons were changed ({said})." in text(out, "methods_text.md")
    neurons(outlined, ["Neuron 1", "Neuron 2"])
    assert measured(outlined) == before


def test_nothing_is_changed_while_a_table_is_open_in_excel(outlined, monkeypatch):
    config, was = (outlined / "config.json").read_bytes(), outline_files(outlined)

    def held(paths, then):
        assert {*OUTLINE_FILES, "log.md"} <= {p.name for p in paths}
        raise SystemExit(f"Nothing was changed: roi_measurements.csv is open in another program (Excel?). Close it, then {then}.")
    monkeypatch.setattr(files, "refuse_if_open", held)
    with pytest.raises(ValueError, match=r"Nothing was changed: .* Close it, then save again\."):
        neurons(outlined, ["AWA", "AWC"])
    assert ((outlined / "config.json").read_bytes(), outline_files(outlined)) == (config, was)


def test_everything_is_as_it_was_when_the_criteria_cannot_be_saved(fresh_project, monkeypatch):
    """A full disk, or scores.csv open in Excel, after some of the files were written: the calls would be at the new places under the old list."""
    three(fresh_project)
    kept = lambda: {f.name: f.read_bytes() for f in [*(fresh_project / "scoring").iterdir(), fresh_project / "config.json", fresh_project / "log.md"]}
    was = kept()

    def full(project, raw):
        assert (fresh_project / "scoring" / "scores.json").read_bytes() != was["scores.json"]
        raise OSError(28, "No space left on device")
    with monkeypatch.context() as m, pytest.raises(OSError):
        m.setattr(E, "write", full)
        neurons(fresh_project, ["D", "C", "A"], [1, 2, 0])
    assert kept() == was

    def held(paths, then):
        assert {"scores.json", "scores.csv", *OUTLINE_FILES, "log.md"} <= {p.name for p in paths}
        raise SystemExit(f"Nothing was changed: scores.csv is open in another program (Excel?). Close it, then {then}.")
    with monkeypatch.context() as m, pytest.raises(ValueError, match="scores.csv is open"):
        m.setattr(files, "refuse_if_open", held)
        neurons(fresh_project, ["D", "C", "A"], [1, 2, 0])
    assert kept() == was


def test_a_project_without_outlines_has_none_to_rename(fresh_project, tmp_path):
    score_as_seen(fresh_project)
    assert neurons(fresh_project, ["AWA", "Neuron 2"])["neurons_renamed"] == [["Neuron 1", "AWA"]]
    assert '"Neuron 1" is now "AWA". The saved calls go with the new names.' in text(fresh_project, "log.md")
    assert not any((fresh_project / "scoring" / n).exists() for n in OUTLINE_FILES)
