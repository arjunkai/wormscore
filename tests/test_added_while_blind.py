"""Images added while a project is scored blind (27 December 2026). A check that thought of nothing but blinding added one image to
twins of the same project, once of one genotype and once of another, and compared everything the app said. With a folder for each
genotype the number of images in a folder told it; a warning about the genotype rules went when the image was the first of its
genotype, whose name then stood under Analysis; a rule typed and not saved, or a saved exclusion rule, answered yes or no.
Now the twins get the same words. The added codes are the last ones, so whatever is told of the added images is told of a code."""
import json
import re
import shutil

import pytest

from wormscore import analysis
from wormscore import config as C
from wormscore import editconfig as E
from wormscore import flatfield as FF
from wormscore import rescan
from wormscore.demo import make_demo
from wormscore.home import project_status
from wormscore.pipeline import inventory, prepare, read_csv, write_csv
from wormscore.unblind import unblind

quiet = lambda *a, **k: None
GROUPS = ("control", "mutant")


@pytest.fixture(scope="module")
def study(tmp_path_factory):
    """A folder for each genotype, rules for a third one that no image has, built. And one more picture, not yet in a folder."""
    root = tmp_path_factory.mktemp("study")
    project = make_demo(root / "project", n_per_group=3, seed=5, log=quiet)
    more = make_demo(root / "more", n_per_group=1, seed=71, log=quiet)
    images = root / "images"
    for g in GROUPS:
        (images / g).mkdir(parents=True)
        for f in (project / "data").glob(f"demo_{g}_*"):
            shutil.move(f, images / g / f.name)
    cfg = json.loads((project / "config.json").read_text(encoding="utf-8"))
    rules = [{"match": f"*{g}*", "genotype": g} for g in (*GROUPS, "double")]
    cfg["sources"] = [{"name": f"folder {i}", "path": str(images / g), "original_path": str(images / g), "genotypes": rules}
                      for i, g in enumerate(GROUPS, 1)]
    cfg["unblinding"]["comparisons"] = [["mutant", "control"], ["double", "control"]]
    (project / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    inventory(project, log=quiet)
    prepare(project, log=quiet)
    return project, images, next((more / "data").glob("demo_control_*"))


def body_of(project, rule=None):
    raw = json.loads((project / "config.json").read_text(encoding="utf-8"))
    out = {"project_name": raw["project_name"], "sources": [{**s, "from": i, "exclude": s.get("exclude", [])} for i, s in enumerate(raw["sources"])]}
    for s in out["sources"]:
        s["genotypes"] = [{"match": rule, "genotype": "control"}, {"match": "*", "genotype": "mutant"}] if rule else s["genotypes"]
    return out


def said_after_adding(study, here, folder, name, system=None):
    """Everything the app says once the picture is in that folder under that name, scanned and added, and after a rebuild. system: as
    if its file named that microscope."""
    built, images, picture = study
    project, new = here / "project", images / folder / name
    shutil.copytree(built, project)
    shutil.copy(picture, new)
    said = []
    try:
        inventory(project, log=lambda *a: said.append(" ".join(map(str, a))))
        before = project_status(project)
        if system:
            f = project / "outputs" / "inventory.csv"
            write_csv(f, [{**r, "system": system} if r["relative_path"] == name else r for r in read_csv(f)])
        prepare(project, add=True, log=lambda *a: said.append(" ".join(map(str, a))))
        prepare(project, log=lambda *a: said.append(" ".join(map(str, a))))                # one that keeps the codes
        assert [r["code"] for r in read_csv(project / "key" / "key.csv") if r["added_on"]] == ["W0007"]
        cfg = C.load(project)
        log = re.sub(r"\d{4}-\d\d-\d\d( \d\d:\d\d(:\d\d)?)?", "", (project / "log.md").read_text(encoding="utf-8"))
        return {"logs": [re.sub(r"\d+(\.\d+)? s\b", "", x) for x in said], "home": [before, project_status(project)], "log.md": log,
                "settings": E.preview(project, body_of(project)), "analysis": analysis.current(project, cfg)}
    finally:
        new.unlink()
        shutil.rmtree(project)


def test_an_added_image_is_told_apart_nowhere(study, tmp_path):
    asked = {who: said_after_adding(study, tmp_path, folder, name) for who, folder, name in (
        ("control", "control", "img_control_9.ome.tif"), ("mutant", "mutant", "img_mutant__9.ome.tif"),
        ("the first of its genotype", "mutant", "img_double__9.ome.tif"), ("one no rule fits", "control", "img_xxxxxx__9.ome.tif"))}
    first = asked.pop("control")
    for who, said in asked.items():
        for place, words in said.items():
            assert words == first[place], f"{place} tells {who} from a control"
    # and in the open: nothing by folder, no rule's warning, and only the genotypes the rules name
    assert first["home"][1]["rule_warnings"] == [] and first["home"][1]["groups"] == {} and first["home"][1]["scanned"] == 7
    assert first["analysis"]["genotypes"] == ["control", "double", "mutant"]
    assert first["settings"]["sources"] == [{"name": f"folder {i}", "folder_found": True, "images": None, "genotypes": {}, "left_out": 0,
                                             "warnings": [], "blind": True} for i in (1, 2)]
    assert "Scanning image folder 2" in first["logs"] and not any("OME-TIFF" in x for x in first["logs"] if x.startswith("Added"))
    assert "Added 1 image; 7 images in blind/ in total." in first["logs"]


def test_the_microscope_of_an_added_image_is_not_told(study, tmp_path):
    """"Added 1 images (SP8: 1)", and after a rebuild "LSM 980: 6, SP8: 1", where one genotype was imaged on the SP8."""
    same, other = (said_after_adding(study, tmp_path, "control", "img_control_9.ome.tif", system) for system in (None, "Leica SP8"))
    assert same["logs"] == other["logs"] and same["log.md"] == other["log.md"] and same["home"] == other["home"]
    assert not any("SP8" in x for x in other["logs"]) and "SP8" not in other["log.md"] and "Display ranges: {\"OME-TIFF" in other["log.md"]


def test_a_rule_typed_and_not_saved_answers_nothing_while_blind(study):
    project, _, _ = study
    # is there an image of this name? "Some images match no rule, or a rule matches no image" came up only if not
    there, not_there = (E.preview(project, body_of(project, rule)) for rule in ("demo_control_02*", "demo_control_07*"))
    assert there == not_there


def test_an_exclusion_rule_saved_while_blind_gives_no_number(study, tmp_path):
    built, _, _ = study
    lines = []
    for i, match in enumerate(("demo_mutant_01*", "*mutant*")):       # one image, or three
        project = tmp_path / f"p{i}"
        shutil.copytree(built, project)
        cfg = json.loads((project / "config.json").read_text(encoding="utf-8"))
        cfg["sources"][1]["exclude"] = [{"match": match, "reason": "test"}]
        (project / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
        said = rescan.scan_change_lines(project, rescan.scan_changes(project))
        prepare(project, log=lambda *a: said.append(" ".join(map(str, a))))
        lines.append([x for x in said if "exclusion rule" in x])
        assert len(lines[-1]) == 2 and all("ome coded images match an exclusion rule" in x and "leaves them out and lists them" in x for x in lines[-1])
    assert lines[0] == lines[1]


def test_after_unblind_the_rules_are_told_again(study, tmp_path):
    from test_answers_left_behind import score_as_seen
    project = tmp_path / "project"
    shutil.copytree(study[0], project)
    score_as_seen(project)
    unblind(project, finished=True, log=quiet)
    status = project_status(project)
    assert status["groups"] == {"control": 3, "mutant": 3} and any("double" in w for w in status["rule_warnings"])
    assert [s["images"] for s in E.preview(project, body_of(project))["sources"]] == [3, 3]


def test_the_day_of_an_added_image_is_not_told(monkeypatch):
    """Slide images are missing for one imaging day: the log named the day and the microscope of the image just added."""
    corr = object.__new__(FF.Correction)
    corr.ff, corr.kept_changed = {"between_sessions": True}, 0
    how = {"a": {"how": "nearest day, 2026-03-01"}, "b": None}
    monkeypatch.setattr(FF.Correction, "_as_recorded", lambda self, s: s)
    monkeypatch.setattr(FF.Correction, "resolve", lambda self, s, sessions=None: how[s["file"]])
    monkeypatch.setattr(FF.Correction, "not_corrected", lambda self, s, sessions=None: "no slide images")
    monkeypatch.setattr(FF, "session_key", lambda s: (s["system"], "", s["acquired"]))
    monkeypatch.setattr(FF, "_label", lambda k: f"{k[0]}, {k[2]}")
    images = [{"file": f, "system": "SP8", "acquired": "2026-03-06"} for f in "ab"]
    first = corr.warnings(images)
    assert len(first) == 2 and all("SP8, 2026-03-06" in x for x in first)
    # of added images one sentence, whether they had slide images or not; the number stands in the Methods draft
    said = [corr.warnings(some, named=False) for some in ([], images[:1], images)]
    assert said[0] == said[1] == said[2] and len(said[0]) == 1 and not re.search(r"\d|SP8", said[0][0])
    assert FF.keep_lines(0, 0, named=False) == FF.keep_lines(3, 0, named=False) != [] and FF.keep_lines(0, 0, named=False, on=False) == []


def test_the_page_counts_the_corrected_images_of_the_first_build_while_blind(study, tmp_path, monkeypatch):
    """"1 image used another day's slide images" became 2 when the added image was of a day without its own."""
    from wormscore import home
    project = tmp_path / "project"
    shutil.copytree(study[0], project)
    (project / "outputs" / FF.FOLDER).mkdir(parents=True, exist_ok=True)
    rows = [{"code": f"W{i}", "repeat_of": "", "added_on": "", "flat_field": FF.SAME if i else "nearest day, 2026-03-01"} for i in range(3)]
    FF.record_build(project, rows)
    assert FF.build_note(project) == {"same": 2, "other": 1, "none": 0, "first": {"same": 2, "other": 1, "none": 0}}
    FF.record_build(project, [*rows, {"code": "W3", "repeat_of": "", "added_on": "2026-12-27", "flat_field": "not corrected: no date"}])
    assert FF.build_note(project) == {"same": 2, "other": 1, "none": 1, "first": {"same": 2, "other": 1, "none": 0}}
    assert home.project_status(project)["flat_field"]["build"] == {"same": 2, "other": 1, "none": 0}
    monkeypatch.setattr(rescan, "scored_blind", lambda p: False)           # after Unblind: all of them
    assert home.project_status(project)["flat_field"]["build"] == {"same": 2, "other": 1, "none": 1}
    # the record of an earlier version does not say whether images were added: nothing while blind, all of it after
    (project / "outputs" / FF.FOLDER / "build.json").write_text(json.dumps({"same": 2, "other": 1, "none": 1}), encoding="utf-8")
    assert home.project_status(project)["flat_field"]["build"] == {"same": 2, "other": 1, "none": 1}
    monkeypatch.undo()
    assert home.project_status(project)["flat_field"]["build"] is None
