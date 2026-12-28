"""A genotype that is only given another name after scoring began keeps the tests planned for it.

"Compare with" is control; the rule's genotype becomes "wild type", with a reason. No test ran, because no image had the genotype
"control" any more. Choosing "wild type" then needed a second reason, and the draft called the test exploratory: because of a name."""
import json

import pytest

from wormscore import analysis as A
from wormscore import config as C
from wormscore import editconfig as E
from wormscore.files import read_csv, recorded_then
from wormscore.pipeline import inventory, prepare
from wormscore.unblind import unblind
from test_analysis_plan import edit_config
from test_answers_left_behind import score_as_seen
from test_not_blind_after_unblind import text
from test_replaced_files import code_of, data, own_files  # noqa: F401

quiet = lambda *a, **k: None


def rules(project, *genotypes, analysis=None, reason="its proper name", exclude=()):
    """Save the rules (pattern, genotype) with a reason, as Project settings does once scoring began."""
    cur = E.current(project)
    sources = [dict(s, **{"from": i}) for i, s in enumerate(cur["sources"])]
    sources[0]["genotypes"] = [{"match": m, "genotype": g} for m, g in genotypes]
    sources[0]["exclude"] = list(exclude)
    return E.save(project, {"project_name": cur["project_name"], "sources": sources, "folders_reason": reason,
                            **({"analysis": analysis} if analysis else {})})


def results(project):
    out = unblind(project, finished=True, log=quiet)
    return [dict(t) for t in read_csv(out / "fisher_tests.csv")], text(out, "summary.txt"), text(out, "methods_text.md")


def plan(project):
    return json.loads((project / "config.json").read_text(encoding="utf-8"))["unblinding"]


@pytest.fixture
def planned(fresh_project):
    """Scored, with control as the genotype to compare with, set before the first score."""
    edit_config(fresh_project, lambda c: c["unblinding"].update(reference_genotype="control"))
    score_as_seen(fresh_project)
    return fresh_project


def test_the_planned_test_runs_under_the_new_name(planned):
    (before,), _, _ = results(planned)
    saved = rules(planned, ("*control*", "wild type"), ("*mutant*", "mutant"))
    assert saved["genotypes_renamed"] == [["control", "wild type"]] and plan(planned)["reference_genotype"] == "wild type"
    assert f'- {A.RENAMED_LOG}{{"control": "wild type"}}' in text(planned, "log.md")
    (test,), summary, draft = results(planned)
    assert test == dict(before, genotype_a="wild type")                   # the same test, with the same numbers
    assert "NOTE: the genotype control was renamed wild type after scoring began. Only the name changed, so the analysis plan " \
           "recorded before scoring is used with the new name." in summary
    assert "NOT RUN" not in summary and "exploratory" not in draft
    assert "(merged.csv, column genotype_changed_after_scoring); control was only given the name wild type, so the tests planned " \
           "before scoring are the same. On " in draft
    # a third name, and the first one again
    rules(planned, ("*control*", "N2"), ("*mutant*", "mutant"))
    (test,), summary, _ = results(planned)
    assert test["genotype_a"] == "N2" and "the genotype control was renamed N2 after" in summary
    rules(planned, ("*control*", "control"), ("*mutant*", "mutant"))
    (test,), summary, _ = results(planned)
    assert test == before and "was renamed" not in summary


def test_a_plan_changed_by_hand_is_still_a_changed_plan(planned):
    rules(planned, ("*control*", "wild type"), ("*mutant*", "mutant"))
    edit_config(planned, lambda c: c["unblinding"].update(reference_genotype="mutant"))
    tests, summary, _ = results(planned)
    assert tests == [{"note": "no comparison possible"}] or all(t.get("p_fisher_two_sided", "") == "" for t in tests), tests
    assert "NOT RUN: the analysis plan or reference genotype in config.json differs from the one recorded" in summary


def test_an_image_moved_to_another_genotype_is_no_renaming(planned):
    """Three controls: one becomes a mutant and two a new genotype. The planned test was about all three."""
    for new in ([("*control_01*", "mutant"), ("*control*", "wild type"), ("*mutant*", "mutant")],        # a control was a mutant
                [("*control_01*", "control"), ("*control*", "wild type"), ("*mutant*", "mutant")],       # two get a name of their own
                [("*control*", "mutant"), ("*mutant*", "control")],                                      # the rules were the wrong way round
                [("*contrl*", "wild type"), ("*mutant*", "mutant")],                                     # misspelt: no image matches
                [("*control*", "mutant"), ("*mutant*", "mutant")]):                                      # two genotypes made one
        assert rules(planned, *new)["genotypes_renamed"] == [], new
        assert plan(planned)["reference_genotype"] == "control" and A.RENAMED_LOG not in text(planned, "log.md")
        rules(planned, ("*control*", "control"), ("*mutant*", "mutant"))


def test_a_genotype_the_plan_does_not_name_is_not_in_the_log(fresh_project):
    score_as_seen(fresh_project)
    assert rules(fresh_project, ("*control*", "wild type"), ("*mutant*", "mutant"))["genotypes_renamed"] == []
    assert A.RENAMED_LOG not in text(fresh_project, "log.md")
    (test,), summary, draft = results(fresh_project)               # every pair is tested, as before; after Unblind the names are said
    assert (test["genotype_a"], test["genotype_b"]) == ("mutant", "wild type")
    assert "NOTE: the genotype control was renamed wild type after scoring began. Only the name changed.\n" in summary
    assert "genotype_changed_after_scoring). Only the name changed: control is now called wild type" in draft


def test_planned_pairs_and_their_direction_follow_too(fresh_project):
    edit_config(fresh_project, lambda c: c["unblinding"].update(comparisons=[["mutant", "control"]], alternative="greater"))
    score_as_seen(fresh_project)
    rules(fresh_project, ("*control*", "wild type"), ("*mutant*", "egl(null)"))
    assert plan(fresh_project)["comparisons"] == [["egl(null)", "wild type"]]
    (test,), summary, draft = results(fresh_project)
    assert (test["genotype_a"], test["genotype_b"], test["set_before_scoring"]) == ("egl(null)", "wild type", "yes")
    assert "the genotype control was renamed wild type, the genotype mutant was renamed egl(null) after scoring began" in summary
    assert "control was only given the name wild type and mutant was only given the name egl(null), so" in draft


def test_a_plan_changed_with_a_reason_stays_exploratory_with_its_reason(planned):
    cur = {"reference_genotype": "", "comparisons": [["mutant", "control"]], "alternative": "greater", "unlock_reason": "one pair is enough"}
    rules(planned, ("*control*", "control"), ("*mutant*", "mutant"), analysis=cur)
    rules(planned, ("*control*", "wild type"), ("*mutant*", "mutant"))
    (test,), summary, draft = results(planned)
    assert test["set_before_scoring"] == A.CHANGED_STATUS and test["genotype_b"] == "wild type"
    assert "because one pair is enough; the tests were therefore not set in advance" in draft
    # both cannot be true: "the tests planned before scoring are the same" stood beside it
    assert "control was only given the name wild type. On " in draft and "are the same" not in draft
    assert "was renamed wild type after scoring began. Only the name changed.\n" in summary
    # and a genotype renamed in the same save as the plan was changed
    rules(planned, ("*control*", "N2"), ("*mutant*", "mutant"), analysis={
        "comparisons": [["wild type", "mutant"]], "alternative": "less", "unlock_reason": "the other way round"})
    (test,), _, draft = results(planned)
    assert (test["genotype_a"], test["set_before_scoring"]) == ("N2", A.CHANGED_STATUS) and "because the other way round" in draft


def test_a_plan_changed_after_the_renaming_is_not_called_the_same(planned):
    rules(planned, ("*control*", "wild type"), ("*mutant*", "mutant"))
    assert "are the same" in results(planned)[2]
    rules(planned, ("*control*", "wild type"), ("*mutant*", "mutant"), analysis={
        "reference_genotype": "", "comparisons": [["mutant", "wild type"]], "alternative": "greater", "unlock_reason": "one-sided"})
    (test,), summary, draft = results(planned)
    assert test["set_before_scoring"] == A.CHANGED_STATUS and "not set in advance" in draft
    assert "are the same" not in draft and "recorded before scoring is used" not in summary


def test_images_that_got_a_name_twice_count_once_and_those_with_their_first_name_not_at_all(planned):
    """Renamed and back, with the same reason: "6 images were assigned another genotype", of the 3 there are, with "control -> control"."""
    marks = lambda: {r.get("genotype_changed_after_scoring") for r in read_csv(planned / "outputs" / "unblinded" / "merged.csv")}
    untouched = results(planned)
    for names in (("wild type", "N2"), ("wild type", "control")):
        for name in names:
            rules(planned, ("*control*", name), ("*mutant*", "mutant"))
        _, summary, draft = results(planned)
        if names[-1] == "N2":
            assert "the genotype of 3 coded images got another name on" in summary and "the genotype of 3 images got another name on" in draft
            assert {m[:13] for m in marks()} == {"", "control -> N2"}
    assert "genotype rules" not in summary + draft and marks() == {None}
    assert results(planned)[0] == untouched[0]


@pytest.fixture
def two_folders(own_files, tmp_path):
    """Images of both genotypes in each of two folders, control the genotype to compare with, scored."""
    second = tmp_path / "day 2"
    second.mkdir()
    for f in data(own_files).glob("*_03*"):
        f.rename(second / f.name)
    f = own_files / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    c["sources"].append(dict(c["sources"][0], name="day 2", path=str(second), original_path=str(second)))
    c["unblinding"]["reference_genotype"] = "control"
    f.write_text(json.dumps(c), encoding="utf-8")
    inventory(own_files, log=quiet)
    prepare(own_files, reassign=True, log=quiet)
    score_as_seen(own_files)
    return own_files


def folder(project, i, name):
    """Save another name for control in one of the folders."""
    cur = E.current(project)
    sources = [dict(s, **{"from": k}) for k, s in enumerate(cur["sources"])]
    sources[i]["genotypes"] = [{"match": "*control*", "genotype": name}, {"match": "*mutant*", "genotype": "mutant"}]
    return E.save(project, {"project_name": cur["project_name"], "sources": sources, "folders_reason": "its proper name"})["genotypes_renamed"]


def test_a_name_given_in_one_folder_after_the_other_is_followed_too(two_folders):
    p = two_folders
    (before,), _, _ = results(p)
    assert folder(p, 0, "wild type") == [] and plan(p)["reference_genotype"] == "control"           # two of the three have it: not yet
    assert folder(p, 1, "wild type") == [["control", "wild type"]] and plan(p)["reference_genotype"] == "wild type"
    (test,), summary, _ = results(p)
    assert test == dict(before, genotype_a="wild type") and "the genotype control was renamed wild type" in summary
    # a third name, one folder at a time, and back; a save that changes no name in between
    assert [folder(p, i, "N2") for i in (1, 1, 0)] == [[], [], [["wild type", "N2"]]]
    assert results(p)[0] == [dict(before, genotype_a="N2")]
    assert [folder(p, i, "control") for i in (0, 1)] == [[], [["N2", "control"]]]
    assert results(p)[0] == [before]


def test_images_moved_to_another_genotype_one_folder_after_the_other_are_no_renaming(two_folders):
    p = two_folders
    assert folder(p, 0, "mutant") == [] == folder(p, 1, "mutant")               # the controls were mutants, in both folders
    summary = results(p)[1]
    assert plan(p)["reference_genotype"] == "control" and "NOTE: the genotype" not in summary
    assert "no counted image has the genotype 'control'" in summary


def test_a_genotype_an_earlier_version_renamed_is_brought_back_by_its_old_name(planned):
    """1.30.1 changed the rule and the key and left the plan: give the old name, save, then the new one again."""
    rules(planned, ("*control*", "wild type"), ("*mutant*", "mutant"))
    edit_config(planned, lambda c: c["unblinding"].update(reference_genotype="control"))
    log = planned / "log.md"
    log.write_text("\n".join(x for x in text(planned, "log.md").splitlines() if A.RENAMED_LOG not in x) + "\n", encoding="utf-8")
    assert "no counted image has the genotype 'control'" in results(planned)[1]
    rules(planned, ("*control*", "control"), ("*mutant*", "mutant"))
    rules(planned, ("*control*", "wild type"), ("*mutant*", "mutant"))
    (test,), summary, _ = results(planned)
    assert test["genotype_a"] == "wild type" and "NOT RUN" not in summary and "no counted image" not in summary


def test_names_in_every_part_of_a_plan():
    names = {"a": "A", "b": "B"}
    un = {"reference_genotype": "a", "comparisons": [["a", "b"], ["c", "a"]], "alternative": "two-sided", "test_secondary": False,
          "interaction": {"single_a": "a", "single_b": "b", "double": "ab", "model": "product"}}
    new = A.with_names(un, names)
    assert new == {**un, "reference_genotype": "A", "comparisons": [["A", "B"], ["c", "A"]],
                   "interaction": {"single_a": "A", "single_b": "B", "double": "ab", "model": "product"}}
    assert A.with_names("a", names) == "A" and A.with_names({}, names) == {} and A.with_names({"interaction": {}}, names) == {"interaction": {}}
    assert A.with_names({"single_a": "a", "outcome": "a"}, names) == {"single_a": "A", "outcome": "a"}      # an outcome is no genotype
    assert A.named(un) == {"a", "b", "c", "ab"} and A.named({}) == set()
    # a new name the plan has for other animals is not followed
    raw = {"unblinding": un}
    assert A.follow_names(raw, {"a": "c"}) == (raw, {}) and A.follow_names({}, {"a": "x"}) == ({}, {})
    assert A.follow_names(raw, {"a": "x"})[0]["unblinding"]["comparisons"] == [["x", "b"], ["c", "x"]] and un["comparisons"][0] == ["a", "b"]


def test_a_line_of_the_log_that_cannot_be_read_changes_nothing(planned):
    log = planned / "log.md"
    log.write_text(text(planned, "log.md") + f"\n## 2099-01-01 10:00 x\n- {A.RENAMED_LOG}not json\n", encoding="utf-8")
    history = read_csv(planned / "scoring" / "score_history.csv")
    assert A.ref_status(planned, C.load(planned), history) == "" and A.renamed_since(planned, C.load(planned), history) == {}
    assert recorded_then(planned, "", "nowhere: ") == (None, [])


def test_the_log_counts_no_genotype_while_the_project_is_scored_blind(planned):
    """How many coded images have a genotype tells it, once images were added one after the other."""
    rules(planned, ("*control*", "wild type"), ("*mutant*", "mutant"))
    line = next(x for x in text(planned, "log.md").splitlines() if x.startswith("- Image folder 'simulated': "))
    assert line == "- Image folder 'simulated': genotype rules changed: the coded images follow (key/changes_after_scoring.csv)."
    results(planned)
    rules(planned, ("*control*", "N2"), ("*mutant*", "mutant"))
    assert "genotype rules changed: 3 coded image(s) now have another genotype" in text(planned, "log.md")
    assert code_of(planned, "demo_control_01.ome.tif") not in line
