"""A neuron renamed after scoring began keeps its calls and its outlines, and no neuron ever gets another one's.

Calls are saved by the neuron's place in the list and outlines by its name. A new name left all its outlines out of the results,
and the Methods draft said "No cell was outlined". A neuron moved up or down, or taken out from between others, passed its calls on
to another neuron without a word."""
import json

import pytest

from wormscore import editconfig as E
from wormscore import files
from wormscore.files import read_csv
from wormscore.home import project_status
from wormscore.scoreform import OUTLINE_FILES, neurons_moved, rename_outlines
from wormscore.server import Project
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


def neurons(project, names):
    m = E.current(project)["form"]["model"]
    m["neurons"] = names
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
    assert rename_outlines(outlined, {"Neuron 1": "Neuron 2", "Neuron 2": "Neuron 1"}) == 6
    first = next(iter(json.loads((outlined / "scoring" / "rois.json").read_text(encoding="utf-8")).values()))
    assert [r["label"] for r in first] == ["Neuron 1", "Neuron 2", "background"]


@pytest.mark.parametrize("names, said", [
    (["Neuron 2", "Neuron 1"], '"Neuron 2" would be neuron 1 instead of neuron 2.'),
    (["Neuron 2"], '"Neuron 2" would be neuron 1 instead of neuron 2.'),
    (["AWA", "Neuron 1"], '"Neuron 1" would be neuron 2 instead of neuron 1.'),
    (["AWA", "Neuron 1", "Neuron 2"], '"Neuron 1" would be neuron 2 instead of neuron 1.'),
    (["neuron 2", "AWA"], '"neuron 2" would be neuron 1 instead of neuron 2.'),
])
def test_a_neuron_cannot_take_another_ones_calls(outlined, names, said):
    config, was, log = (outlined / "config.json").read_bytes(), outline_files(outlined), text(outlined, "log.md")
    with pytest.raises(ValueError) as e:
        neurons(outlined, names)
    assert str(e.value).startswith(said) and "The saved calls stay in their places" in str(e.value)
    assert ((outlined / "config.json").read_bytes(), outline_files(outlined), text(outlined, "log.md")) == (config, was, log)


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
           "W0005, W0006. Their brightness is not in these results. That is as it should be for a neuron that was taken out." in text(out, "summary.txt")
    assert {r["outlines_of_no_neuron"] for r in read_csv(out / "merged.csv")} == {"Neuron 2"}       # never the background region
    assert '[6 images have outlines named "Neuron 2", which the scoring criteria do not have, so their brightness is not in these results.' \
        in text(out, "methods_text.md")
    assert '6 images with outlines named "Neuron 2", which the scoring criteria do not have: not in the results' in text(outlined, "log.md")
    results = project_status(outlined)["results"]
    assert (results["outlines_left"], results["outlines_named"]) == (6, ["Neuron 2"])
    neurons(outlined, ["Neuron 1", "Neuron 2"])
    assert measured(outlined) == before
    assert project_status(outlined)["results"]["outlines_left"] == 0


def test_outlines_an_earlier_version_left_behind_are_named_and_can_be_brought_back(outlined):
    before = measured(outlined)
    f = outlined / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    c["scoring"]["neurons"] = ["AWA", "AWC"]                # as 1.30.1 saved it: the outlines keep the old names
    f.write_text(json.dumps(c), encoding="utf-8")
    assert not any(any(v) for v in measured(outlined).values())
    out = outlined / "outputs" / "unblinded"
    assert 'WARNING: 6 images have outlines named "Neuron 1" and "Neuron 2", and the scoring criteria have no such neuron' in text(out, "summary.txt")
    assert '[6 images have outlines named "Neuron 1" and "Neuron 2"' in text(out, "methods_text.md")
    neurons(outlined, ["Neuron 1", "Neuron 2"])             # the way out that summary.txt gives
    neurons(outlined, ["AWA", "AWC"])
    assert measured(outlined) == before
    assert "outlines named" not in text(out, "summary.txt")


def test_nothing_is_changed_while_a_table_is_open_in_excel(outlined, monkeypatch):
    config, was = (outlined / "config.json").read_bytes(), outline_files(outlined)

    def held(paths, then):
        assert [p.name for p in paths] == list(OUTLINE_FILES)
        raise SystemExit(f"Nothing was changed: roi_measurements.csv is open in another program (Excel?). Close it, then {then}.")
    monkeypatch.setattr(files, "refuse_if_open", held)
    with pytest.raises(ValueError, match=r"Nothing was changed: .* Close it, then save again\."):
        neurons(outlined, ["AWA", "AWC"])
    assert ((outlined / "config.json").read_bytes(), outline_files(outlined)) == (config, was)


def test_a_project_without_outlines_has_none_to_rename(fresh_project, tmp_path):
    score_as_seen(fresh_project)
    assert neurons(fresh_project, ["AWA", "Neuron 2"])["neurons_renamed"] == [["Neuron 1", "AWA"]]
    assert '"Neuron 1" is now "AWA". The saved calls go with the new names.' in text(fresh_project, "log.md")
    assert not any((fresh_project / "scoring" / n).exists() for n in OUTLINE_FILES)
    assert neurons_moved(["A", "B"], ["A", "C", "D"]) is None and neurons_moved(["A", "B"], ["A"]) is None
