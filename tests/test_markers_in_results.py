"""The results describe the markers the images were built and shown with, not the ones chosen since.

A marker chosen in Project settings and never built with was described in the Methods draft as shown during scoring; and
after a rebuild with another reporter the outlines' brightness was still the old channel's, without a word."""
import json
import shutil

import pytest

from wormscore import editconfig as E
from wormscore import methods
from wormscore.demo import make_demo
from wormscore.files import read_csv
from wormscore.pipeline import inventory, prepare
from wormscore.server import Project
from wormscore.unblind import unblind
from test_answers_left_behind import score_as_seen
from test_markers import body
from test_not_blind_after_unblind import circle, text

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


def test_outlines_measured_on_the_reporter_before_a_rebuild_are_named(project):
    score_as_seen(project)
    repeat = next(r for r in read_csv(project / "key" / "key.csv") if r.get("repeat_of"))
    other = next(r["code"] for r in read_csv(project / "key" / "key.csv") if r["code"] not in (repeat["code"], repeat["repeat_of"]))
    p = Project(project)
    p.save_rois(repeat["code"], [circle()])
    p.save_rois(other, [circle()])
    before = {r["code"]: r["mean_mip"] for r in read_csv(project / "scoring" / "roi_measurements.csv")}
    E.save(project, body(project, reporter="mCherry", unlock_reason="the reporter is red"))
    inventory(project, log=quiet)
    heard = []
    prepare(project, log=heard.append)
    said = "the outlines of 2 images were measured on GFP, the reporter before this build"
    assert any(said in x for x in heard) and said in text(project, "log.md")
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
