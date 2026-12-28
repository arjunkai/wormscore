"""The results describe the markers the images were built and shown with, not the ones chosen since.

A marker chosen in Project settings and never built with was described in the Methods draft as shown during scoring; and
after a rebuild with another reporter the outlines' brightness was still the old channel's, and the calls had been given on
it, without a word."""
import json
import shutil

import pytest

from wormscore import editconfig as E
from wormscore import methods
from wormscore.demo import make_demo
from wormscore.files import read_csv
from wormscore.home import project_status
from wormscore.pipeline import inventory, prepare
from wormscore.rescan import OTHER_REPORTER, note_other_reporter
from wormscore.server import Project
from wormscore.unblind import unblind
from test_answers_left_behind import score_as_seen
from test_markers import body
from test_not_blind_after_unblind import circle, text
from test_neurons_renamed import saved_at
from test_replaced_files import builds_at, replace

quiet = lambda *a, **k: None


@pytest.fixture(scope="module")
def red_too(tmp_path_factory):
    """Images with GFP and mCherry, built with GFP as the reporter and no identity channel; one shown twice."""
    p = tmp_path_factory.mktemp("red") / "project"
    make_demo(p, n_per_group=3, log=quiet, identity=True)
    f = p / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    c.pop("identity")
    c["reliability"] = {"repeat_fraction": 0.2}
    f.write_text(json.dumps(c), encoding="utf-8")
    inventory(p, log=quiet)
    prepare(p, log=quiet)
    return p


@pytest.fixture
def project(red_too, tmp_path):
    shutil.copytree(red_too, tmp_path / "p")
    return tmp_path / "p"


def test_a_marker_chosen_and_never_built_with_is_not_described(project):
    score_as_seen(project)
    plain = text(unblind(project, finished=True, log=quiet), "methods_text.md")
    E.save(project, body(project, identity="mCherry", unlock_reason="to find the cells"))
    out = unblind(project, finished=True, log=quiet)
    draft, summary = text(out, "methods_text.md"), text(out, "summary.txt")
    assert "A second marker" not in draft and "mCherry" not in draft
    assert "were built and shown with reporter GFP, no identity channel, not with the markers now in Project settings " \
           "(reporter GFP, identity channel mCherry)" in summary
    assert "Images built with reporter GFP, no identity channel; Project settings now say reporter GFP, identity channel mCherry." \
        in text(project, "log.md")
    # built with it, as asked: now it is true, and said
    inventory(project, log=quiet)
    prepare(project, log=quiet)
    out = unblind(project, finished=True, log=quiet)
    assert "A second marker, mCherry, labelled the cells" in text(out, "methods_text.md") and "A second marker" not in plain
    assert "were built and shown with" not in text(out, "summary.txt")
    assert "outlines_measured_on" not in read_csv(out / "merged.csv")[0]          # the reporter is the one it was


def test_when_only_the_place_of_suggested_cells_changed_that_is_what_is_said(project, tmp_path):
    """The warning said "built with reporter GFP, identity channel mCherry, not with (reporter GFP, identity channel mCherry)"."""
    mine = tmp_path / "images"
    f = project / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    shutil.copytree(c["sources"][0]["path"], mine)
    c["sources"][0].update(path=str(mine), original_path=str(mine))
    f.write_text(json.dumps(c), encoding="utf-8")
    E.save(project, body(project, identity="mCherry"))
    inventory(project, log=quiet)
    prepare(project, reassign=True, log=quiet)
    score_as_seen(project)
    E.save(project, body(project, identity="mCherry", spots_from="reporter", unlock_reason="fewer spots"))
    out = unblind(project, finished=True, log=quiet)
    same = "reporter GFP, identity channel mCherry, suggested cells from the "
    assert f"were built and shown with {same}identity channel, not with the markers now in Project settings ({same}reporter)" in text(out, "summary.txt")
    assert f"Images built with {same}identity channel; Project settings now say {same}reporter." in text(project, "log.md")
    # an image added now has its suggested cells from the reporter
    first = sorted(mine.glob("*.tif"))[0]
    new = mine / "demo_control_09.ome.tif"
    shutil.copy(first, new)
    replace(new)
    inventory(project, log=quiet)
    prepare(project, add=True, log=quiet)
    draft = text(unblind(project, finished=True, log=quiet), "methods_text.md")
    assert f"[Images added later were coded with other markers ({same}reporter): say which images were shown with which.]" in draft


def test_outlines_measured_on_the_reporter_before_a_rebuild_are_named(project):
    score_as_seen(project)
    repeat = next(r for r in read_csv(project / "key" / "key.csv") if r.get("repeat_of"))
    other = next(r["code"] for r in read_csv(project / "key" / "key.csv") if not r.get("repeat_of") and r["code"] != repeat["repeat_of"])
    p = Project(project)
    p.save_rois(repeat["code"], [circle()])
    p.save_rois(other, [circle()])
    before = {r["code"]: r["mean_mip"] for r in read_csv(project / "scoring" / "roi_measurements.csv")}
    E.save(project, body(project, reporter="mCherry", unlock_reason="the reporter is red"))
    inventory(project, log=quiet)
    heard = []
    prepare(project, log=heard.append)
    said = "Warning: what was already scored or outlined stays on the reporter it was made on until it is scored, or its outlines saved, again; " \
           "unblinding says which images these are."
    assert said in heard and said in text(project, "log.md") and "GFP, the reporter before" not in text(project, "log.md")     # it is scored blind
    out = unblind(project, finished=True, log=quiet)
    marked = {r["code"]: r["outlines_measured_on"] for r in read_csv(out / "merged.csv") if r["outlines_measured_on"]}
    assert marked == {repeat["code"]: "GFP", other: "GFP"}
    assert "Their brightness in these tables is GFP's, not mCherry's" in text(out, "summary.txt")
    assert "[The cells of 1 image and 1 hidden repeat were measured on the GFP channel, before the reporter was changed" in text(out, "methods_text.md")
    # saved again: measured on the new reporter, and no longer named
    p = Project(project)
    p.save_rois(other, [circle()])
    assert {r["code"]: r["mean_mip"] for r in read_csv(project / "scoring" / "roi_measurements.csv")}[other] != before[other]
    out = unblind(project, finished=True, log=quiet)
    assert {r["code"] for r in read_csv(out / "merged.csv") if r["outlines_measured_on"]} == {repeat["code"]}
    p.save_rois(repeat["code"], [circle()])
    assert "outlines_measured_on" not in read_csv(unblind(project, finished=True, log=quiet) / "merged.csv")[0]


def reporter(project, name, heard=quiet):
    """Another reporter, scanned and built with, keeping the codes."""
    E.save(project, body(project, reporter=name, unlock_reason="the other channel"))
    inventory(project, log=quiet)
    prepare(project, log=heard)


def score_again(project, codes):
    p = Project(project)
    for c in codes:
        p.save_score(c, dict(p.load("scores.json", {})[c]))


def given_on(out):
    """{code: the reporter its calls were given on}, as merged.csv marks them."""
    return {r["code"]: r["calls_given_on"] for r in read_csv(out / "merged.csv") if r.get("calls_given_on")}


def test_calls_given_while_another_reporter_was_shown_are_named(project):
    """All images scored on GFP, then half of them again on mCherry: both halves stood in one table and one test, and nothing said so."""
    score_as_seen(project)
    before = unblind(project, finished=True, log=quiet)
    shares, codes = (before / "penetrance.csv").read_bytes(), [r["code"] for r in read_csv(project / "key" / "key.csv")]
    assert not given_on(before)
    heard, scoring = [], {f.name for f in (project / "scoring").iterdir()}
    reporter(project, "mCherry", heard.append)
    assert {f.name for f in (project / "scoring").iterdir()} == scoring             # which ones is kept from the scorer
    assert [r["code"] for r in read_csv(project / "key" / OTHER_REPORTER)] == codes
    said = f"Warning: {len(codes)} images were scored while GFP was shown, the reporter before this build."
    assert any(x.startswith(said) for x in heard) and said in text(project, "log.md")
    again, left = codes[:4], codes[4:]
    score_again(project, again)
    out = unblind(project, finished=True, log=quiet)
    assert given_on(out) == {c: "GFP" for c in left} and (out / "penetrance.csv").read_bytes() == shares
    repeats = [c for c in left if next(r for r in read_csv(project / "key" / "key.csv") if r["code"] == c).get("repeat_of")]
    images = len(left) - len(repeats)
    who = f"{images} image{'s' if images != 1 else ''}" + (f" and {len(repeats)} hidden repeat{'s' if len(repeats) != 1 else ''}" if repeats else "")
    assert f"WARNING: {who} {'were' if len(left) != 1 else 'was'} scored while GFP was shown, the reporter before the blind set was built again: " \
           f"{', '.join(left)}." in text(out, "summary.txt")
    assert f"[{who} {'were' if len(left) != 1 else 'was'} scored while the GFP channel was shown, before the reporter was changed" in text(out, "methods_text.md")
    assert f"{who} scored while another reporter was shown (merged.csv, calls_given_on)." in text(project, "log.md")
    assert project_status(project)["results"]["scored_on"] == [["GFP", images]] and project_status(project)["results_changed"] == []
    score_again(project, left)                       # looked at on the reporter there is now, with the same answers
    assert project_status(project)["results_changed"] == ["scores"]
    out = unblind(project, finished=True, log=quiet)
    assert "calls_given_on" not in read_csv(out / "merged.csv")[0] and "was shown" not in text(out, "summary.txt") + text(out, "methods_text.md")
    assert project_status(project)["results"]["scored_on"] == []


def test_a_reporter_that_was_changed_and_changed_back(project):
    """What was made on GFP is on the reporter there is: it said that the brightness is "GFP's, not GFP's"."""
    score_as_seen(project)
    p, codes = Project(project), [r["code"] for r in read_csv(project / "key" / "key.csv")]
    for c in codes[:3]:
        p.save_rois(c, [circle()])
    reporter(project, "mCherry")
    score_again(project, codes[:2])                  # one image scored, and one outlined, on mCherry
    Project(project).save_rois(codes[2], [circle()])
    unblind(project, finished=True, log=quiet)                                  # while it is scored blind the Build log gives no numbers
    heard = []
    reporter(project, "GFP", heard.append)
    assert [x for x in heard if "the reporter before this build" in x] == [
        "Warning: 2 images were scored while mCherry was shown, the reporter before this build. That stays so until they are scored again; unblinding says which.",
        "Warning: the outlines of 1 image were measured on mCherry, the reporter before this build. They stay so until they are saved again; "
        "unblinding says which."]
    out = unblind(project, finished=True, log=quiet)
    marked = read_csv(out / "merged.csv")
    assert given_on(out) == {c: "mCherry" for c in codes[:2]} and {r["code"]: r["outlines_measured_on"] for r in marked if r["outlines_measured_on"]} \
        == {codes[2]: "mCherry"}
    assert "GFP's, not GFP's" not in text(out, "summary.txt") and "measured on the GFP channel" not in text(out, "methods_text.md")
    # nothing was made while mCherry was shown: nothing to say
    score_again(project, codes[:2])
    Project(project).save_rois(codes[2], [circle()])
    reporter(project, "mCherry")
    reporter(project, "GFP")
    first = read_csv(unblind(project, finished=True, log=quiet) / "merged.csv")[0]
    assert not {"calls_given_on", "outlines_measured_on"} & set(first)


def test_scored_in_the_same_minute_as_the_next_build(project):
    """log.md has the minute of a build. Images scored on GFP, and mCherry built within that minute: once GFP was back and two more builds were
    made, the scores counted as made on mCherry (27 December 2026, seen on a slow computer of GitHub's)."""
    score_as_seen(project)
    codes, day = [r["code"] for r in read_csv(project / "key" / "key.csv")], "2020-01-01"
    Project(project).save_rois(codes[0], [circle()])
    for c in codes:
        saved_at(project, c, f"{day} 10:00:20")
    built = [f"{day} 09:00"]
    for name in ("mCherry", "GFP", "mCherry", "GFP"):
        builds_at(project, *built)
        reporter(project, name)
        built.append(f"{day} 10:0{len(built) - 1}")
        marked = read_csv(unblind(project, finished=True, log=quiet) / "merged.csv")
        for column in ("calls_given_on", "outlines_measured_on"):
            told = {r["code"]: r[column] for r in marked if r.get(column)}
            assert told == ({} if name == "GFP" else {c: "GFP" for c in (codes if column == "calls_given_on" else codes[:1])}), (name, column)


def test_after_a_rebuild_by_an_earlier_version_only_what_was_made_on_the_other_reporter_is_named(project):
    """Scored on GFP, rebuilt on mCherry by 1.30.1, which kept no note of it, some more scored, and back to GFP: all of them were said to be
    scored on mCherry. log.md has the time and the reporter of each build; outlines have no time, but the numbers of their channel."""
    codes = [r["code"] for r in read_csv(project / "key" / "key.csv")]
    score_as_seen(project)
    Project(project).save_rois(codes[0], [circle()])
    reporter(project, "mCherry")
    (project / "key" / OTHER_REPORTER).unlink()
    Project(project).save_rois(codes[4], [circle()])
    builds_at(project, "2020-01-01 10:00", "2020-01-02 10:00")
    for i, c in enumerate(codes):
        saved_at(project, c, f"2020-01-0{1 if i < 4 else 2} 11:00:00")
    note_other_reporter(project, codes, "mCherry", {"Cy5"})                       # to a third one: which outline is on which is not told
    asked = {(r["code"], r["made"]): r["reporter"] for r in read_csv(project / "key" / OTHER_REPORTER)}
    assert asked[(codes[0], "score")] == "GFP" and asked[(codes[4], "score")] == "mCherry" and asked[(codes[0], "outlines")] == "GFP or mCherry"
    said = text(unblind(project, finished=True, log=quiet), "summary.txt")
    assert f"measured on GFP or mCherry, the reporter before the blind set was built again (log.md does not tell which): {codes[0]}." in said
    (project / "key" / OTHER_REPORTER).unlink()
    heard = []                                                                  # unblinded by now
    reporter(project, "GFP", heard.append)
    n = len(codes) - 4
    assert [x.split(", the reporter")[0] for x in heard if "the reporter before this build" in x] == [
        f"Warning: {n} image{'s were' if n != 1 else ' was'} scored while mCherry was shown", "Warning: the outlines of 1 image were measured on mCherry"]
    out = unblind(project, finished=True, log=quiet)
    assert given_on(out) == {c: "mCherry" for c in codes[4:]}
    assert {r["code"]: r["outlines_measured_on"] for r in read_csv(out / "merged.csv") if r["outlines_measured_on"]} == {codes[4]: "mCherry"}


def test_a_neuron_renamed_since_leaves_the_outlines_on_the_channel_they_were_measured_on(project):
    from test_neurons_renamed import neurons
    score_as_seen(project)
    codes = [r["code"] for r in read_csv(project / "key" / "key.csv")][:2]
    for c in codes:
        Project(project).save_rois(c, [circle()])
    reporter(project, "mCherry")
    neurons(project, ["AWA", "Neuron 2"])
    marked = read_csv(unblind(project, finished=True, log=quiet) / "merged.csv")
    assert {r["code"]: r["outlines_measured_on"] for r in marked if r["outlines_measured_on"]} == {c: "GFP" for c in codes}
    assert {r["calls_given_on"] for r in marked} == {"GFP"}
    Project(project).save_rois(codes[0], [])                  # removed: nothing of it is on another channel
    marked = read_csv(unblind(project, finished=True, log=quiet) / "merged.csv")
    assert {r["code"] for r in marked if r["outlines_measured_on"]} == {codes[1]}


def test_a_newer_reading_of_some_images_does_not_tell_which_was_scored(project):
    """A reading changes for the images of one microscope. How many of them are scored would tell that the one just scored is one."""
    from test_channel_record import swap_reporter_and_identity
    codes = [r["code"] for r in read_csv(project / "key" / "key.csv") if not r.get("repeat_of")]
    f = project / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    f.write_text(json.dumps({**c, "identity": {"preset": "mCherry"}}), encoding="utf-8")
    inventory(project, log=quiet)
    prepare(project, log=quiet)
    said = []
    for i, scored in enumerate((codes[0], codes[1])):          # the same rebuild after one image was scored: a changed one, or another
        shutil.copytree(project, there := project.with_name(f"p{i}"))
        Project(there).save_score(scored, {"usable": "yes", "count_this_image": "yes", "cells_seen": "2", "confidence": "sure", "n1_call": "normal",
                                           "n2_call": "normal", "flag_answers": {}, "notes": ""})
        swap_reporter_and_identity(there, codes[0])
        heard = []
        prepare(there, log=heard.append)
        said.append([x for x in heard if x.startswith("Warning")])
        out = unblind(there, finished=True, anyway=True, log=quiet)
        assert given_on(out) == ({codes[0]: "GFP"} if i == 0 else {})
        listed = [f for f in there.rglob("*") if f.is_file() and f.suffix in (".json", ".csv", ".md") and "outputs" not in f.parts
                  and f.name != "meta.json" and "GFP" in (x := f.read_text(encoding="utf-8")) and codes[0] in x]
        assert {f.parent.name for f in listed} <= {"key"}, listed          # nothing outside the key folder names the image and the channel
    assert said[0] == said[1] and any("other channels than before" in x for x in said[0])


@pytest.mark.parametrize("by", ["an earlier version", "this one"])
@pytest.mark.parametrize("work", ["one outlined", "all scored, one outlined", "one scored again"])
def test_no_line_of_a_blind_project_depends_on_which_image_was_scored_or_outlined(project, by, work):
    """Twins: two images of one microscope, controls or mutants, were read with the other channel at first, and right by a later build. The scorer
    does the same in both. When the reporter was changed then, "the outlines of 1 image were measured on GFP" came up only if the outlined image
    was not one of the two: whoever knows which microscope had the mutants knew what it is."""
    from test_channel_record import swap_reporter_and_identity
    key = read_csv(project / "key" / "key.csv")
    mine = {g: [r["code"] for r in key if r["genotype"] == g and not r.get("repeat_of")][:2] for g in ("control", "mutant")}
    f = project / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    f.write_text(json.dumps({**c, "identity": {"preset": "mCherry"}}), encoding="utf-8")
    inventory(project, log=quiet)
    seen = []
    for g, two in mine.items():
        shutil.copytree(project, there := project.with_name(g) / "p")
        for code in two:
            swap_reporter_and_identity(there, code)
        prepare(there, log=quiet)
        if work != "one outlined":
            score_as_seen(there)
        Project(there).save_rois(mine["control"][0], [circle()])
        for code in two:                                                        # read right, and built again
            swap_reporter_and_identity(there, code)
        heard = []
        prepare(there, log=heard.append)
        if by == "an earlier version":
            (there / "key" / OTHER_REPORTER).unlink(missing_ok=True)
        if work == "one scored again":
            score_again(there, mine["control"][:1])
        for name, other in (("mCherry", "GFP"), ("GFP", "mCherry")):
            E.save(there, body(there, reporter=name, identity=other, unlock_reason="the other channel"))
            inventory(there, log=quiet)
            prepare(there, log=heard.append)
        log = text(there, "log.md").split("prepare")[-1]
        status = {k: v for k, v in project_status(there).items() if k not in ("path", "name")}
        seen.append(([x for x in heard if x.startswith("Warning")], [x for x in log.splitlines() if x.startswith("- Warning")], json.dumps(status, default=str)))
        told = {r["code"] for r in read_csv(there / "key" / OTHER_REPORTER)} if (there / "key" / OTHER_REPORTER).is_file() else set()
        if work != "one outlined":                                              # and Unblind says it
            assert set(given_on(unblind(there, finished=True, log=quiet))) <= told
    assert seen[0] == seen[1]


def build(title, reporter="GFP", identity=None):
    cfg = {"marker": {"label": reporter}, "identity": {"label": identity, "spots_from": "identity"} if identity else None}
    return f"\n## 2026-12-25 10:00 {title}\n- Software: x\n- Parameters\n\n```json\n{json.dumps(cfg)}\n```\n"


@pytest.mark.parametrize("log, built, later", [
    ("", None, []),
    (build("prepare"), None, []),
    (build("prepare") + build("prepare", identity="mCherry"), ("GFP", "mCherry", "identity"), []),       # the last build counts
    (build("prepare", "RFP") + build("prepare: images added"), ("RFP", None, None), [("GFP", None, None)]),
    (build("prepare") + build("prepare: images added", "GFP"), None, []),
    (build("inventory", "RFP") + "\n## 2026-12-25 11:00 prepare\n\n```json\nnot json\n```\n", None, []),
])
def test_which_markers_the_images_were_built_with(tmp_path, log, built, later):
    (tmp_path / "log.md").write_text("# log\n" + log, encoding="utf-8")
    now = {"marker": {"label": "GFP"}, "identity": None}
    shown, other, added = methods.built_markers(tmp_path, now)
    assert (other, added) == (built, later) and shown["marker"]["label"] == (built or ("GFP",))[0]
