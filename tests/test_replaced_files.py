"""Image files that swapped names, were replaced or were renamed after the blind set was built are noticed.

Two mislabelled files that swapped names after scoring kept their old genotypes, and a rebuild that keeps the codes put
each other's picture under the saved scores. No step said a word."""
import hashlib
import json
import re

import pytest
import tifffile

from wormscore import editconfig as E
from wormscore.files import read_csv
from wormscore.home import project_status
from wormscore.pipeline import inventory, prepare
from wormscore.rescan import CODED_FILE, REPLACED_FILE, made_on_another_image, note_replaced, replaced_images, scan_changes
from wormscore.server import Project
from wormscore.unblind import unblind
from test_answers_left_behind import penetrance, score_as_seen

quiet = lambda *a, **k: None


def data(project):
    from wormscore import config as C
    from pathlib import Path
    return Path(C.load(project)["sources"][0]["path"])


@pytest.fixture
def own_files(fresh_project, tmp_path):
    """The project with image files of its own (the session's demo files are shared), scanned and built on them."""
    import shutil
    mine = tmp_path / "images"
    shutil.copytree(data(fresh_project), mine)
    f = fresh_project / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    c["sources"][0].update(path=str(mine), original_path=str(mine))
    f.write_text(json.dumps(c), encoding="utf-8")
    inventory(fresh_project, log=quiet)
    prepare(fresh_project, reassign=True, log=quiet)
    return fresh_project


def swap(a, b):
    t = a.with_name("t.tif")
    a.rename(t)
    b.rename(a)
    t.rename(b)


def picture(project, code):
    return hashlib.sha256((project / "blind" / code / "mip.png").read_bytes()).hexdigest()


def code_of(project, name):
    return next(r["code"] for r in read_csv(project / "key" / "key.csv") if r["file"] == name)


def test_two_files_that_swapped_names_after_scoring(own_files):
    p = own_files
    score_as_seen(p)
    unblind(p, finished=True, log=quiet)
    a, b = data(p) / "demo_control_01.ome.tif", data(p) / "demo_mutant_01.ome.tif"
    codes = {code_of(p, a.name), code_of(p, b.name)}
    pictures, key = {c: picture(p, c) for c in codes}, (p / "key" / "key.csv").read_bytes()
    before = (p / "log.md").read_text(encoding="utf-8")
    swap(a, b)
    heard = []
    inventory(p, log=heard.append)
    assert any("the files of 2 coded images hold another image now" in x for x in heard)
    (line,) = project_status(p)["scan_changes"]
    assert line.endswith("2 of them are already scored or outlined, so a rebuild stops: it could put another picture under a saved score or outline. Put the files back as they were, "
                         "with their old names, and Scan data again. If the old names were wrong, change the genotype rules after that "
                         "(Project settings, with a reason).")
    said = line + "".join(heard) + (p / "log.md").read_text(encoding="utf-8")[len(before):]
    assert not any(x in said for x in (*codes, "demo_control_01", "demo_mutant_01"))       # which ones would tell their genotype
    with pytest.raises(SystemExit, match="Nothing was changed. The files of 2 coded images hold other images now"):
        prepare(p, log=quiet)
    assert {c: picture(p, c) for c in codes} == pictures and (p / "key" / "key.csv").read_bytes() == key
    out = unblind(p, finished=True, log=quiet)
    summary = (out / "summary.txt").read_text(encoding="utf-8")
    assert f"{code_of(p, a.name)} was made from {a.name}, and that image is now {b.name}" in summary
    assert {r["code"] for r in read_csv(out / "merged.csv") if r["file_holds_another_image_now"] == "yes"} == codes
    assert "[The files of 2 coded images hold another image now" in (out / "methods_text.md").read_text(encoding="utf-8")
    assert project_status(p)["results"]["files_changed"] == 2

    assert "do not follow the names the files have now. If the old names were wrong, put the files back as they were, with their old names, " \
           "Scan data again, change the genotype rules (Project settings, with a reason) and unblind again." in summary
    # the way out both messages give: the old names back, a scan, and the right genotypes in the rules, with a reason
    swap(a, b)
    inventory(p, log=quiet)
    assert project_status(p)["scan_changes"] == [] and not (p / "key" / REPLACED_FILE).exists()
    cur = E.current(p)
    sources = [dict(s, **{"from": i}) for i, s in enumerate(cur["sources"])]
    sources[0]["genotypes"] = [{"match": "*control_01*", "genotype": "mutant"}, {"match": "*mutant_01*", "genotype": "control"},
                               *sources[0]["genotypes"]]
    E.save(p, {"project_name": cur["project_name"], "sources": sources, "folders_reason": "two files were mislabelled"})
    unblind(p, finished=True, log=quiet)
    got = {g: (r["animals_any_affected"], r["animals"]) for g, r in penetrance(p).items()}
    assert got == {"control": ("1", "3"), "mutant": ("2", "3")}
    assert "file_holds_another_image_now" not in read_csv(out / "merged.csv")[0]


@pytest.mark.parametrize("state", ["not scored", "blind", "unblinded"])
def test_a_rebuild_looks_at_the_files_itself(own_files, state):
    """Two files swapped names and the set was built again at once, without Scan data. The pictures come from the files as they are, all
    else from the last scan: each other's picture stood under the saved scores, and no step said a word."""
    p = own_files
    if state != "not scored":
        score_as_seen(p)
    if state == "unblinded":
        unblind(p, finished=True, log=quiet)
    a, b = data(p) / "demo_control_01.ome.tif", data(p) / "demo_mutant_01.ome.tif"
    codes = [r["code"] for r in read_csv(p / "key" / "key.csv")]
    pictures = {c: picture(p, c) for c in codes}
    heard = []
    prepare(p, log=heard.append)                                    # the files are the ones that were scanned: said, and built
    assert re.fullmatch(r"Checking 6 image files \(\d+ MB\) against the last Scan data\.\.\.", heard[0])
    assert {c: picture(p, c) for c in codes} == pictures
    swap(a, b)
    key, log, heard = (p / "key" / "key.csv").read_bytes(), (p / "log.md").read_bytes(), []
    with pytest.raises(SystemExit) as stopped:
        prepare(p, log=heard.append)
    assert str(stopped.value) == "No build was made: image files were changed, or swapped names, since the last Scan data. Scan data again, then " \
                                 "read the Build step."
    assert {c: picture(p, c) for c in codes} == pictures and ((p / "key" / "key.csv").read_bytes(), (p / "log.md").read_bytes()) == (key, log)
    assert not any(x in "".join(heard) for x in (*codes, a.name, b.name))         # nor which, nor how many
    inventory(p, log=quiet)
    (line,) = project_status(p)["scan_changes"]
    assert line.startswith("The files of 2 coded images hold another image now")
    if state == "not scored":
        prepare(p, log=quiet)
        assert picture(p, code_of(p, a.name)) == pictures[code_of(p, b.name)]
    # the old names back, without a scan: the scan is still the one of the other names
    swap(a, b)
    with pytest.raises(SystemExit, match="No build was made" if state == "not scored" else "The files of 2 coded images hold other images now"):
        prepare(p, log=quiet)
    inventory(p, log=quiet)
    prepare(p, log=quiet)
    assert {c: picture(p, c) for c in codes} == pictures


@pytest.mark.parametrize("how", ["dates", "one date", "copied", "copied, one date", "scanned by 1.30.1"])
def test_the_first_build_looks_whether_the_files_are_the_ones_that_were_scanned(own_files, tmp_path, how):
    """Two files swapped names between Scan data and the first build: the pictures came from the new files, all else from the scan (with another
    order of channels the mCherry was shown as GFP), and no step said a word."""
    import os
    import shutil
    p, there = own_files, data(own_files)
    shutil.rmtree(p / "key")
    shutil.rmtree(p / "blind")
    a, b = there / "demo_control_01.ome.tif", there / "demo_mutant_01.ome.tif"
    if "one date" in how:                                      # as Windows gives files it unpacks from a zip
        for f in there.iterdir():
            os.utime(f, ns=(1_700_000_000_000_000_000,) * 2)
    b.write_bytes(b.read_bytes().ljust(a.stat().st_size, b"\0")) if b.stat().st_size < a.stat().st_size else None
    os.utime(b, ns=(a.stat().st_mtime_ns if "one date" in how else 1_600_000_000_000_000_000,) * 2)
    inventory(p, log=quiet)
    if how.startswith("copied"):                               # the whole folder, to another place and back
        shutil.copytree(there, tmp_path / "copy")
        shutil.rmtree(there)
        shutil.copytree(tmp_path / "copy", there)
        prepare(p, log=quiet)
        return
    if how == "scanned by 1.30.1":
        (p / "outputs" / "scanned_files.csv").unlink()
    swap(a, b)
    heard = []
    with pytest.raises(SystemExit) as stopped:
        prepare(p, log=heard.append)
    assert str(stopped.value) == "No build was made: image files were changed, or swapped names, since the last Scan data. Scan data again, then build."
    assert not (p / "key" / "key.csv").exists() and not (p / "blind").exists()
    assert [x for x in heard if x.startswith("Checking 6 image files")] == heard[:len(heard)] if how == "scanned by 1.30.1" else heard == []
    swap(a, b)                                                 # the old names back, or another scan
    prepare(p, log=quiet)
    shutil.rmtree(p / "key")
    shutil.rmtree(p / "blind")
    swap(a, b)
    inventory(p, log=quiet)
    prepare(p, log=quiet)
    assert project_status(p)["scan_changes"] == []


def test_new_codes_and_added_images_come_from_the_files_that_were_scanned_too(own_files, tmp_path):
    """Built from files that had swapped names since the scan, the pictures were right, and the next scan said that they were not: with
    the old names back, as it advised, two images had each other's genotype."""
    p = own_files
    a, b = data(p) / "demo_control_01.ome.tif", data(p) / "demo_mutant_01.ome.tif"
    swap(a, b)
    with pytest.raises(SystemExit, match="No build was made: image files were changed, or swapped names, since the last Scan data."):
        prepare(p, reassign=True, log=quiet)
    for f in (a, b):
        f.rename(tmp_path / f.name)
    inventory(p, log=quiet)
    prepare(p, reassign=True, log=quiet)
    score_as_seen(p)
    for f in (a, b):
        (tmp_path / f.name).rename(f)
    inventory(p, log=quiet)
    swap(a, b)
    with pytest.raises(SystemExit, match="No build was made"):
        prepare(p, add=True, log=quiet)
    inventory(p, log=quiet)
    heard = []
    prepare(p, add=True, log=heard.append)
    assert any(x.startswith("Checking 2 image files (") for x in heard) and len(read_csv(p / "key" / "key.csv")) == 6       # only the new ones are read
    inventory(p, log=quiet)
    assert project_status(p)["scan_changes"] == []


def test_before_the_first_score_a_rebuild_uses_the_files_as_they_are(own_files):
    p = own_files
    a, b = data(p) / "demo_control_01.ome.tif", data(p) / "demo_mutant_01.ome.tif"
    ca, cb = code_of(p, a.name), code_of(p, b.name)
    was = picture(p, ca), picture(p, cb)
    swap(a, b)
    inventory(p, log=quiet)
    (line,) = project_status(p)["scan_changes"]
    assert line.endswith("Rebuild, keeping the current codes, to use it.")
    heard = []
    prepare(p, log=heard.append)
    assert any("2 coded images are built from the image that is in their files now" in x for x in heard)
    assert not any("another picture now" in x for x in heard)              # the last build was right when it was made
    assert (picture(p, cb), picture(p, ca)) == was and not (p / "key" / REPLACED_FILE).exists()


@pytest.mark.parametrize("work", ["outlines", "answers not saved"])
def test_an_outline_or_an_unsaved_answer_belongs_to_its_picture_as_a_score_does(own_files, work):
    """Nothing was scored, so the card recommended a rebuild and it said "None was scored". The code then showed the other animal, and its
    outlines and answers stayed: a brightness of 1893.99 in the results where that picture gives 1.84."""
    p = own_files
    a, b = data(p) / "demo_control_01.ome.tif", data(p) / "demo_mutant_01.ome.tif"
    code, codes = code_of(p, a.name), [r["code"] for r in read_csv(p / "key" / "key.csv")]
    pictures = {c: picture(p, c) for c in codes}
    if work == "outlines":
        Project(p).save_rois(code, [{"type": "ellipse", "label": "Neuron 1", "cx": 60, "cy": 60, "rx": 8, "ry": 8, "source": "drawn"}])
    else:
        assert Project(p).set_draft(code, {"usable": "yes", "n1_call": "dim"})
    swap(a, b)
    inventory(p, log=quiet)
    (line,) = project_status(p)["scan_changes"]
    assert "Scoring has begun, so a rebuild stops: it could put another picture under a saved score or outline. Put the files back" in line
    with pytest.raises(SystemExit, match="other images now than when they were coded, or have other names, and scoring has begun. A rebuild could put another "
                                         "picture under a saved score or outline."):
        prepare(p, log=quiet)
    assert {c: picture(p, c) for c in codes} == pictures


def as_before(monkeypatch, project, **build):
    """A build as versions up to 1.30.1 made it: whatever the files hold now goes under the codes."""
    from wormscore import pipeline
    with monkeypatch.context() as m:
        for look in ("as_scanned", "unmoved"):
            m.setattr(pipeline, look, lambda *a: True)
        m.setattr(pipeline, "other_pictures", lambda *a: [])
        prepare(project, log=quiet, **build)


def test_what_was_scored_on_another_picture_is_named_after_the_rebuild_that_puts_it_right(own_files, monkeypatch):
    """Names swapped, and built again at once by an earlier version. The changelog says: old names back, Scan data, rebuild. The scores given
    since the wrong build then stood on the other animal without a word: 1/5 and 2/5 where 0/5 and 3/5 was right."""
    p, call = own_files, {"usable": "yes", "count_this_image": "yes", "cells_seen": "2", "confidence": "sure", "n1_call": "dim", "n2_call": "normal",
                          "flag_answers": {}, "notes": ""}
    a, b = data(p) / "demo_control_01.ome.tif", data(p) / "demo_mutant_01.ome.tif"
    two, codes = sorted((code_of(p, a.name), code_of(p, b.name))), [r["code"] for r in read_csv(p / "key" / "key.csv")]
    right = {c: picture(p, c) for c in codes}
    server, outline = Project(p), lambda x: [{"type": "ellipse", "label": "Neuron 1", "cx": x, "cy": 60, "rx": 8, "ry": 8, "source": "drawn"}]
    for c in codes:
        server.save_score(c, call)
    log = (p / "log.md").read_text(encoding="utf-8")                    # the builds before were hours ago
    (p / "log.md").write_text(re.sub(r"(?m)^## \d{4}(?=.* prepare$)", "## 2020", log), encoding="utf-8")
    swap(a, b)
    as_before(monkeypatch, p)
    assert picture(p, two[0]) != right[two[0]]
    for c in codes:
        Project(p).save_score(c, call)
    spot = {"type": "candidate", "rank": 1, "label": "Neuron 2", "source": "suggestion S1"}
    Project(p).save_rois(two[0], outline(60) + [spot])
    assert Project(p).set_draft(two[1], {"usable": "yes", "n1_call": "missing"})
    swap(a, b)
    inventory(p, log=quiet)
    heard = []
    prepare(p, log=heard.append)
    assert {c: picture(p, c) for c in codes} == right
    (line,) = [x for x in heard if "another picture now" in x]
    assert line.startswith("Warning: 2 coded images show another picture now. The last build (") and "Score and outline every image again that was " \
           "scored or outlined since the first build from such files, also one with answers that were not saved. Unblinding names only what was scored " \
           "since the last build, and outlines made on another picture: if there were more such builds, compare the times" in line
    assert line in (p / "log.md").read_text(encoding="utf-8") and not any(c in line for c in codes)       # which ones would tell their genotype
    assert Project(p).drafts() == {}                                    # of no image, so that this does not tell it either
    said = lambda: (unblind(p, finished=True, log=quiet) / "summary.txt").read_text(encoding="utf-8")
    assert f"2 images were scored or outlined while their codes showed another image than now: {two[0]}, {two[1]}. " in said()
    assert project_status(p)["results"]["other_image"] == 2
    assert "2 images were scored or outlined while another image was shown." in (p / "outputs" / "unblinded" / "methods_text.md").read_text(encoding="utf-8")
    for c in two:
        Project(p).save_score(c, call)
    assert f"1 image was scored or outlined while its code showed another image than now: {two[0]}." in said()
    monkeypatch.setattr("wormscore.server.Project.note_outlined_late", quiet)
    Project(p).save_rois(two[0], Project(p).load("rois.json", {})[two[0]])           # looked at again and saved as they are: made on this picture now
    assert "another image than now" not in said() and "made_on_another_image" not in read_csv(p / "outputs" / "unblinded" / "merged.csv")[0]
    prepare(p, log=heard.append)                                        # and once more: nothing to say
    assert "another picture now" not in heard[-1] and [x for x in heard if "another picture now" in x] == [line]


def builds_at(project, *times):
    """log.md says that the builds were made at these times."""
    f, at = project / "log.md", iter(times)
    f.write_text(re.sub(r"(?m)^## \S+ \S+(?= prepare$)", lambda m: f"## {next(at)}", f.read_text(encoding="utf-8")), encoding="utf-8")


def test_outlines_made_on_the_right_picture_all_along_are_not_named(own_files, monkeypatch):
    """Drawn before the wrong rebuild, on the picture the code has again. They were named, and the same spot saved once more changed nothing:
    a warning that nobody could answer."""
    p = own_files
    a, b = data(p) / "demo_control_01.ome.tif", data(p) / "demo_mutant_01.ome.tif"
    one, two = code_of(p, a.name), code_of(p, b.name)
    circle = lambda x: {"type": "ellipse", "label": "Neuron 1", "cx": x, "cy": 60, "rx": 8, "ry": 8, "source": "drawn"}
    spot = {"type": "candidate", "rank": 1, "label": "Neuron 2", "source": "suggestion S1"}
    for c in (one, two):
        Project(p).save_rois(c, [circle(60), spot])
    swap(a, b)
    as_before(monkeypatch, p)
    Project(p).save_rois(two, [circle(60), spot])                       # the same again, on the other animal
    swap(a, b)
    inventory(p, log=quiet)
    prepare(p, log=quiet)
    assert made_on_another_image(p) == {two: ["outlines"]}
    Project(p).save_rois(two, [circle(60), spot])
    assert made_on_another_image(p) == {}


def test_a_rebuild_finds_what_a_first_build_after_a_swap_put_under_the_codes(own_files, monkeypatch):
    """Two files swapped names between the scan and the first build of an earlier version, and got them back. The files are those of the scan again,
    so neither Scan data nor Unblind can say anything; a rebuild compares the pictures. The changelog gives that advice."""
    import shutil
    p = own_files
    a, b = data(p) / "demo_control_01.ome.tif", data(p) / "demo_mutant_01.ome.tif"
    shutil.rmtree(p / "key")
    shutil.rmtree(p / "blind")
    swap(a, b)
    as_before(monkeypatch, p)
    score_as_seen(p)
    swap(a, b)
    inventory(p, log=quiet)
    said = lambda: (unblind(p, finished=True, log=quiet) / "summary.txt").read_text(encoding="utf-8")
    assert project_status(p)["scan_changes"] == [] and "another image" not in said()
    heard = []
    prepare(p, log=heard.append)
    two = sorted((code_of(p, a.name), code_of(p, b.name)))
    assert any(x.startswith("Warning: 2 coded images show another picture now.") for x in heard)
    assert f"2 images were scored or outlined while their codes showed another image than now: {', '.join(two)}. " in said()


def test_of_two_wrong_rebuilds_only_what_came_after_the_last_is_named(own_files, monkeypatch):
    """What was scored between them is not: whether the first one changed a picture is not known. The changelog says what to do."""
    p = own_files
    a, b = data(p) / "demo_control_01.ome.tif", data(p) / "demo_mutant_01.ome.tif"
    one, two = code_of(p, a.name), code_of(p, b.name)
    score_as_seen(p)
    swap(a, b)
    as_before(monkeypatch, p)
    as_before(monkeypatch, p)
    builds = len(re.findall(r"(?m)^## .* prepare$", (p / "log.md").read_text(encoding="utf-8")))
    builds_at(p, *["2020-01-01 10:00"] * (builds - 2), "2020-01-02 10:00", "2020-01-02 12:00")
    from test_neurons_renamed import saved_at
    for c, at in ((one, "2020-01-02 11:00:00"), (two, "2020-01-02 13:00:00")):
        saved_at(p, c, at)
    swap(a, b)
    inventory(p, log=quiet)
    prepare(p, log=quiet)
    assert made_on_another_image(p) == {two: ["score"]}


def test_files_that_swapped_names_before_a_first_build_by_an_earlier_version(own_files, monkeypatch):
    """The pictures are those of the files as they are named now. The next scan said that they were not, and what it advised gave two images
    each other's genotype."""
    import shutil
    p = own_files
    a, b = data(p) / "demo_control_01.ome.tif", data(p) / "demo_mutant_01.ome.tif"
    shutil.rmtree(p / "key")
    shutil.rmtree(p / "blind")
    log = (p / "log.md").read_text(encoding="utf-8")
    (p / "log.md").write_text(re.sub(r"(?m)^## \d{4}(?=.* prepare$)", "## 2020", log), encoding="utf-8")
    swap(a, b)
    as_before(monkeypatch, p)
    log = (p / "log.md").read_text(encoding="utf-8")
    (p / "log.md").write_text(re.sub(r"(?m)^## \d{4}(?=.* prepare$)", "## 2020", log), encoding="utf-8")
    score_as_seen(p)
    for _ in range(2):
        inventory(p, log=quiet)
        assert project_status(p)["scan_changes"] == [] and replaced_images(p) == []
    swap(a, b)                                                          # now they do hold another image than the one coded
    inventory(p, log=quiet)
    assert "The files of 2 coded images hold another image now" in project_status(p)["scan_changes"][0]
    swap(a, b)
    inventory(p, log=quiet)
    assert project_status(p)["scan_changes"] == []


def test_one_file_that_got_another_name_is_noticed_and_said_in_the_singular(own_files):
    p = own_files
    score_as_seen(p)
    f = data(p) / "demo_control_02.ome.tif"
    f.rename(f.with_name("demo_mutant_09.ome.tif"))
    inventory(p, log=quiet)
    (one,) = replaced_images(p)
    assert one["place_is"] == "empty" and one["coded_image_is_now"].startswith("demo_mutant_09.ome.tif")
    assert any(x.startswith("The file of 1 coded image holds another image now than when it was coded, or has another name")
               and "Scoring has begun, so a rebuild stops" in x for x in project_status(p)["scan_changes"])
    summary = (unblind(p, finished=True, log=quiet) / "summary.txt").read_text(encoding="utf-8")
    assert "the file of 1 coded image holds another image now" in summary and "that image is now demo_mutant_09.ome.tif" in summary
    # and with its old name back nothing is said of it any more
    f.with_name("demo_mutant_09.ome.tif").rename(f)
    inventory(p, log=quiet)
    summary = (unblind(p, finished=True, log=quiet) / "summary.txt").read_text(encoding="utf-8")
    assert project_status(p)["scan_changes"] == [] and "another image now" not in summary


def replace(f):
    """Another picture in the file, with the same details."""
    with tifffile.TiffFile(f) as t:
        stack, meta = t.asarray(), t.ome_metadata
    tifffile.imwrite(f, stack + 2, photometric="minisblack", description=meta.encode(), metadata=None)


def test_the_card_never_says_which_image_was_just_scored(own_files):
    """One file was replaced after the build. "1 of them is already scored" came up on the card the moment that image was saved, so its
    code, and with the file its genotype, was known. Every word is the same now after each save, and so is what a rebuild answers."""
    p = own_files
    replace(data(p) / "demo_mutant_02.ome.tif")
    inventory(p, log=quiet)
    heard, server = [], Project(p)
    for r in read_csv(p / "key" / "key.csv"):
        server.save_score(r["code"], {"usable": "yes", "count_this_image": "yes", "cells_seen": "2", "confidence": "sure", "n1_call": "normal",
                                      "n2_call": "normal", "flag_answers": {}, "notes": ""})
        with pytest.raises(SystemExit) as e:
            prepare(p, log=quiet)
        heard.append((project_status(p)["scan_changes"], str(e.value)))
    assert len(heard) == 6 and all(x == heard[0] for x in heard)
    (line,), stopped = heard[0]
    assert "Scoring has begun, so a rebuild stops" in line and "already scored" not in line + stopped
    assert "coded image hold" in stopped and stopped.endswith("Until then you can go on scoring: the coded images are as they were.")
    # once the genotypes are known the numbers may be: here none was left to score
    unblind(p, finished=True, log=quiet)
    (line,) = project_status(p)["scan_changes"]
    assert "1 of them is already scored or outlined, so a rebuild stops" in line


def test_a_package_stops_a_rebuild_in_the_same_words(own_files, tmp_path):
    from wormscore import scorers
    p = own_files
    scorers.export_package(p, "Sam", tmp_path / "pack", fraction=.3, log=quiet)
    replace(data(p) / "demo_mutant_02.ome.tif")
    inventory(p, log=quiet)
    assert "A second scorer has a package, so a rebuild stops: it could put another picture under a saved score or outline." in project_status(p)["scan_changes"][0]
    with pytest.raises(SystemExit, match="and a second scorer has a package. A rebuild could"):
        prepare(p, log=quiet)


def test_the_old_copy_of_a_replaced_file_gets_no_code_of_its_own(own_files):
    """The file was replaced and its old one kept beside it. Add new images gave the same picture a second code: one animal counted twice."""
    p = own_files
    score_as_seen(p)
    f = data(p) / "demo_mutant_01.ome.tif"
    f.with_name("demo_mutant_01 first.ome.tif").write_bytes(f.read_bytes())
    replace(f)
    new = f.with_name("demo_control_09.ome.tif")
    new.write_bytes((data(p) / "demo_control_01.ome.tif").read_bytes())
    replace(new)
    replace(new)
    inventory(p, log=quiet)
    codes, heard, log = {r["code"] for r in read_csv(p / "key" / "key.csv")}, [], (p / "log.md").read_text(encoding="utf-8")
    prepare(p, add=True, log=heard.append)
    added = [r for r in read_csv(p / "key" / "key.csv") if r["code"] not in codes]
    assert [r["file"] for r in added] == [new.name]                     # an image that is new still comes in
    (left,) = read_csv(p / "outputs" / "excluded.csv")
    assert left["local_path"].endswith("demo_mutant_01 first.ome.tif")
    assert left["reason"] == "identical pixels to an image that has a code (its file was replaced since)"
    said = "".join(heard) + (p / "log.md").read_text(encoding="utf-8")[len(log):] + str(left)
    assert code_of(p, f.name) not in said                               # which code it has would tell that image's genotype
    with pytest.raises(SystemExit, match="No new images: every included image already has a code."):
        prepare(p, add=True, log=quiet)


@pytest.mark.parametrize("same", ["file", "pixels"])
def test_a_copy_of_a_coded_file_is_passed_over(own_files, same):
    """Beside a coded file lay a copy with a shorter path. The scan kept the copy, so the coded one was missing: Add new images stopped, and
    the card said that its file "has another name"."""
    p = own_files
    score_as_seen(p)
    f = data(p) / "demo_mutant_01.ome.tif"
    copy = f.with_name("a.ome.tif")
    copy.write_bytes(f.read_bytes())
    if same == "pixels":                                    # saved once more: other bytes, the same picture
        with tifffile.TiffFile(f) as t:
            stack, meta = t.asarray(), t.ome_metadata.replace("<Image ", "<!-- again --><Image ", 1)
        tifffile.imwrite(copy, stack, photometric="minisblack", description=meta.encode(), metadata=None)
    new = f.with_name("demo_control_09.ome.tif")
    new.write_bytes((data(p) / "demo_control_01.ome.tif").read_bytes())
    replace(new)
    codes = {r["code"] for r in read_csv(p / "key" / "key.csv")}
    inventory(p, log=quiet)
    assert project_status(p)["scan_changes"] == [] and replaced_images(p) == []
    prepare(p, add=True, log=quiet)
    assert [r["file"] for r in read_csv(p / "key" / "key.csv") if r["code"] not in codes] == [new.name]
    # the copy is named where a scan and a build name what they leave out
    if same == "file":
        said = {r["relative_path"]: (r["role"], r["note"]) for r in read_csv(p / "outputs" / "manifest.csv")}
        assert said["a.ome.tif"] == ("duplicate (byte-identical copy of another file)", "same file as demo_mutant_01.ome.tif")
    else:
        (left,) = read_csv(p / "outputs" / "excluded.csv")
        assert left["local_path"] == str(copy) and left["reason"].startswith("identical pixels to demo_mutant_01.ome.tif")
    assert "file_holds_another_image_now" not in read_csv(unblind(p, finished=True, log=quiet) / "merged.csv")[0]


def test_among_copies_the_preferred_one_still_comes_first(own_files):
    """A folder named in duplicate_preference is the lab's own choice; it holds for the next build with new codes."""
    p = own_files
    f = data(p) / "demo_mutant_01.ome.tif"
    (data(p) / "best").mkdir()
    (data(p) / "best" / f.name).write_bytes(f.read_bytes())
    inventory(p, log=quiet)
    assert not any("best" in r["relative_path"] for r in read_csv(p / "outputs" / "inventory.csv"))
    c = json.loads((p / "config.json").read_text(encoding="utf-8"))
    (p / "config.json").write_text(json.dumps({**c, "duplicate_preference": ["best"]}), encoding="utf-8")
    inventory(p, log=quiet)
    prepare(p, reassign=True, log=quiet)
    assert [r["local_path"] for r in read_csv(p / "key" / "key.csv") if r["file"] == f.name] == [str(data(p) / "best" / f.name)]


def test_the_same_image_saved_again_is_not_another_image(own_files):
    f = data(own_files) / "demo_control_01.ome.tif"
    with tifffile.TiffFile(f) as t:
        stack, meta = t.asarray(), t.ome_metadata
    before = f.read_bytes()
    tifffile.imwrite(f, stack, photometric="minisblack", description=meta.encode(), compression="zlib", metadata=None)
    assert f.read_bytes() != before
    inventory(own_files, log=quiet)
    assert replaced_images(own_files) == [] and scan_changes(own_files)["replaced"] == []


def many(path, stacks):
    """A file with several images, as a .lif has."""
    with tifffile.TiffWriter(path, ome=True) as t:
        for i, x in enumerate(stacks):
            t.write(x, photometric="minisblack", metadata={"axes": "CZYX", "Name": f"image {i}", "PhysicalSizeX": .2, "PhysicalSizeY": .2,
                                                          "PhysicalSizeZ": 1.0, "SignificantBits": 16, "Channel": {"Name": ["GFP", "Brightfield"]}})


def test_files_of_several_images_that_grew_and_then_swapped_names(own_files):
    """Two files of three images, scored. Each got a fourth, which was added, and the scan then forgot what the first three were made
    from: with the names swapped, a rebuild put other pictures under all six scores and said that none was scored."""
    p, there = own_files, data(own_files)
    stacks = {g: [tifffile.imread(f) for f in sorted(there.glob(f"*{g}*"))] for g in ("control", "mutant")}
    for f in there.glob("*.tif"):
        f.unlink()
    plates = {g: there / f"plate_{g}.ome.tif" for g in stacks}
    for g, f in plates.items():
        many(f, stacks[g])
    inventory(p, log=quiet)
    prepare(p, reassign=True, log=quiet)
    assert not (p / "key" / CODED_FILE).exists()
    score_as_seen(p)
    scored = [r["code"] for r in read_csv(p / "key" / "key.csv")]
    for g, f in plates.items():
        many(f, [*stacks[g], stacks[g][0] + 1])
    inventory(p, log=quiet)
    assert replaced_images(p) == [] and [r["code"] for r in read_csv(p / "key" / CODED_FILE)] == scored
    prepare(p, add=True, log=quiet)
    codes = [r["code"] for r in read_csv(p / "key" / "key.csv")]
    pictures = {c: picture(p, c) for c in codes}
    assert len(codes) == 8
    for _ in range(2):                                    # nothing is forgotten by one more scan
        inventory(p, log=quiet)
        assert replaced_images(p) == []
    swap(*plates.values())
    away = there.with_name("away")
    away.mkdir()
    for gone in (False, True, False):                     # nor by one while the files are not there
        for f in plates.values() if gone else ():
            f.rename(away / f.name)
        inventory(p, log=quiet)
        for f in away.iterdir():
            f.rename(there / f.name)
        assert [r["code"] for r in replaced_images(p)] == ([] if gone else codes)
    with pytest.raises(SystemExit, match="Nothing was changed. The files of 8 coded images hold"):
        prepare(p, log=quiet)
    assert {c: picture(p, c) for c in codes} == pictures
    out = unblind(p, finished=True, log=quiet)
    assert {r["code"] for r in read_csv(out / "merged.csv") if r["file_holds_another_image_now"] == "yes"} == set(codes)
    assert "[The files of 8 coded images hold another image now" in (out / "methods_text.md").read_text(encoding="utf-8")
    # the names back: every image is the one that was coded, and a rebuild keeps every picture and its record
    swap(*plates.values())
    inventory(p, log=quiet)
    assert replaced_images(p) == []
    prepare(p, log=quiet)
    assert {c: picture(p, c) for c in codes} == pictures and not (p / "key" / CODED_FILE).exists()
    assert "file_holds_another_image_now" not in read_csv(unblind(p, finished=True, log=quiet) / "merged.csv")[0]


def row(**more):
    return {"local_path": "a.lif", "location_in_file": "Series001", "relative_path": "a.lif", "file_sha256": "one",
            "pixel_sha256": "p1", **more}


@pytest.mark.parametrize("before, rows, found", [
    # a .lif that got more images: another file checksum, the same pixels at each place
    ([row()], [row(file_sha256="two"), row(file_sha256="two", location_in_file="Series002", pixel_sha256="p2")], 0),
    # the images of a .lif in another order: another image at the place
    ([row()], [row(file_sha256="two", pixel_sha256="p2"), row(file_sha256="two", location_in_file="Series002")], 1),
    # the coded pixels are not known (an earlier scan is gone): told by the file's checksum only for a file of one image
    ([], [row(file_sha256="two", pixel_sha256="p2")], 1),
    ([], [row(file_sha256="two", pixel_sha256="p2"), row(file_sha256="two", location_in_file="Series002", pixel_sha256="p3")], 0),
    # not there, and not found under another name (a drive that is not connected): not this message's business
    ([row()], [], 0),
    # pixels that cannot be read now
    ([row()], [row(file_sha256="two", pixel_sha256="")], 0),
])
def test_what_counts_as_another_image(tmp_path, before, rows, found):
    (tmp_path / "key").mkdir()
    (tmp_path / "key" / "key.csv").write_text("code,local_path,location_in_file,file_sha256,repeat_of\n"
                                              "W0001,a.lif,Series001,one,\nW0002,a.lif,Series001,one,W0001\n", encoding="utf-8")
    assert len(note_replaced(tmp_path, before, rows)) == found == len(replaced_images(tmp_path))
    if before:                  # the next scans still know what was coded, and forget it once the file is back
        for then in (rows, [], rows):
            assert len(note_replaced(tmp_path, then, rows)) == found
            note_replaced(tmp_path, rows, [])
            assert (tmp_path / "key" / CODED_FILE).read_text(encoding="utf-8").split() == ["code,pixel_sha256", "W0001,p1"]
        assert len(note_replaced(tmp_path, [], [row(file_sha256="three", pixel_sha256="p9"), row(file_sha256="three", location_in_file="S2")])) == 1
        assert note_replaced(tmp_path, rows, [row()]) == [] and not any((tmp_path / "key" / f).exists() for f in (REPLACED_FILE, CODED_FILE))


def test_a_project_without_a_key_has_none(tmp_path):
    assert note_replaced(tmp_path, [], [row()]) == [] and replaced_images(tmp_path) == []
