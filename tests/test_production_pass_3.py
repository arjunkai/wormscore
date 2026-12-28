"""Production pass of 2026-12-24, third part: what a review of the first part found, how a drawn region is measured,
the Extra bright range, and which neuron is Neuron 1. Each test fails without its change."""
import copy
import json
import math
import shutil

import numpy as np
import pytest

from wormscore import config as C
from wormscore import criteriafile, freshness, methods, scoreform
from wormscore import server
from wormscore.browse import Browse
from wormscore.files import read_csv, write_csv
from wormscore.home import project_status
from wormscore.pipeline import blind_set_marks, inventory, prepare
from wormscore.server import Project
from wormscore.unblind import unblind

from test_home import call, desk  # noqa: F401
from test_production_pass import draft, score
from test_production_pass_2 import chromium, home, put, raw  # noqa: F401

try:
    from test_scoring_page import playwright  # noqa: F401
except pytest.skip.Exception:
    pass

quiet = lambda *a, **k: None
CIRCLE = {"type": "ellipse", "label": "Neuron 1", "cx": 100.3, "cy": 90.6, "rx": 8, "ry": 8, "source": "drawn"}


def metas(project):
    return {f.parent.name: json.loads(f.read_text(encoding="utf-8")) for f in sorted((project / "blind").glob("*/meta.json"))}


def made_before(project):
    """The project as a wormscore without the outline rule and the Extra bright range built it."""
    for code, m in metas(project).items():
        m = {k: v for k, v in m.items() if k not in ("outline_rule", "faint_range", "spot_rule")}
        (project / "blind" / code / "meta.json").write_text(json.dumps(m, indent=1))
    f = project / "outputs" / "display_ranges.csv"
    write_csv(f, [{k: v for k, v in r.items() if not k.startswith("faint")} for r in read_csv(f)])
    return project


# ---------------------------------------------------------------- genotype rules

@pytest.mark.parametrize("rule", ["*Ex[flp-17p::GFP]*", "*ynIs12[flp-17p::GFP]*", "*[flp-17p::GFP + rol-6]*", "*egSi1[GFP]*"])
def test_a_transgenes_brackets_are_not_a_set_of_letters(rule):
    named = rule.strip("*")
    assert C.matches(rule, f"{named}/w1.tif")
    for other in ("Experiment 1/N2/w1.tif", "N2/exp3.tif", "export/N2.tif", "N2/w1.tif", "ynIs12f.tif", "egSi1G.tif"):
        assert not C.matches(rule, other), other


@pytest.mark.parametrize("rule, yes, no", [
    ("*worm[12].tif", "a/worm2.tif", "a/worm3.tif"), ("*Ex[12]_*", "Ex2_a.tif", "Ex3_a.tif"),
    ("*day[0-9]*", "day7/w.tif", "dayX/w.tif"), ("*day[!0-9]*", "dayX/w.tif", "day7/w.tif"),
    ("N2[ _-]*", "N2_1.tif", "N2x1.tif"), ("*plate[a-c]*", "plateb/w.tif", "platex/w.tif"), ("*plate[ab]*", "plateb/w.tif", "platex/w.tif")])
def test_a_set_of_letters_is_still_one(rule, yes, no):
    assert C.matches(rule, yes) and not C.matches(rule, no)


# ---------------------------------------------------------------- what the results say

def test_an_outline_on_an_image_left_out_is_not_denied(fresh_project):
    p = score(fresh_project, unusable=("W0001",))
    p.save_rois("W0001", [CIRCLE])
    unblind(fresh_project, finished=True, log=quiet)
    text = draft(fresh_project)
    assert "No cell was outlined in the images the results rest on" in text and "No cell was outlined, so" not in text


def unblinded(project, **k):
    p = score(project, **k)
    unblind(project, finished=True, log=quiet)
    assert freshness.changed_since(project, C.load(project)) == []
    return p


def test_a_new_setting_of_a_later_version_does_not_make_results_old(fresh_project, monkeypatch):
    unblinded(fresh_project)
    later = copy.deepcopy(C.DEFAULTS)
    later["measurement"]["a_new_setting"] = 3
    later["unblinding"]["another"] = {"on": True}
    monkeypatch.setattr(C, "DEFAULTS", later)
    monkeypatch.setattr(freshness, "DEFAULTS", later, raising=False)
    cfg = C.load(fresh_project)
    assert cfg["measurement"]["a_new_setting"] == 3
    assert freshness.changed_since(fresh_project, cfg) == []
    cfg["measurement"]["median_filter_px"] = 5           # a setting somebody changed still counts
    assert freshness.changed_since(fresh_project, cfg) == ["criteria or analysis settings"]


def test_the_same_answers_saved_again_do_not_make_results_old(fresh_project, monkeypatch):
    p = unblinded(fresh_project)
    f = fresh_project / "scoring" / "scores.csv"
    rows = read_csv(f)
    write_csv(f, [{**r, "saved": "2031-01-01 10:00:00"} for r in rows])
    assert freshness.changed_since(fresh_project, C.load(fresh_project)) == []
    p.save_score("W0001", {"usable": "yes", "count_this_image": "yes", "cells_seen": "2", "n1_call": "missing", "n2_call": "dim",
                           "n1_side": "unknown", "n2_side": "unknown", "confidence": "sure",
                           "display_preset_when_saved": "enhanced", "flag_answers": {}, "notes": ""})
    assert freshness.changed_since(fresh_project, C.load(fresh_project)) == ["scores"]


def test_a_score_saved_while_unblind_runs_makes_its_results_old(fresh_project, monkeypatch):
    p = score(fresh_project)
    real = methods.statement

    def meanwhile(*a, **k):
        p.save_score("W0002", {"usable": "yes", "count_this_image": "yes", "cells_seen": "2", "n1_call": "missing",
                               "n2_call": "missing", "n1_side": "unknown", "n2_side": "unknown", "confidence": "sure",
                               "display_preset_when_saved": "enhanced", "flag_answers": {}, "notes": ""})
        return real(*a, **k)
    monkeypatch.setattr(methods, "statement", meanwhile)
    unblind(fresh_project, finished=True, log=quiet)
    assert freshness.changed_since(fresh_project, C.load(fresh_project)) == ["scores"]


def test_the_card_counts_images_not_usable_as_the_summary_does(fresh_project):
    cfg = raw(fresh_project)
    cfg["reliability"] = {"repeat_fraction": 0.4}
    put(fresh_project, cfg)
    prepare(fresh_project, reassign=True, log=quiet)
    key = read_csv(fresh_project / "key" / "key.csv")
    twice = [r for r in key if r.get("repeat_of")]
    assert twice
    score(fresh_project, unusable={twice[0]["code"], twice[0]["repeat_of"]})
    unblind(fresh_project, finished=True, log=quiet)
    assert project_status(fresh_project)["unusable"] == 1
    assert "Not usable, so left out of every table below: 1 image" in \
        (fresh_project / "outputs" / "unblinded" / "summary.txt").read_text(encoding="utf-8")


# ---------------------------------------------------------------- the size of a drawn region

@pytest.mark.parametrize("r", [3, 5, 8, 12, 25])
def test_a_circle_has_the_area_it_was_drawn_with(r):
    rng = np.random.default_rng(1)
    areas = [server.roi_mask({"type": "ellipse", "cx": 50 + a, "cy": 50 + b, "rx": r, "ry": r}, 100, 100, None, "centre").sum()
             for a, b in rng.random((200, 2))]
    assert abs(np.mean(areas) / (math.pi * r * r) - 1) < 0.01
    old = server.roi_mask({"type": "ellipse", "cx": 50, "cy": 50, "rx": r, "ry": r}, 100, 100, None)
    assert old.sum() > math.pi * r * r * 1.02                    # a blind set built before keeps its own rule


def inside(x, y, pts):
    """Even-odd: how many sides a line from the point to the left crosses."""
    n = 0
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        if min(y1, y2) <= y < max(y1, y2) and x1 + (y - y1) * (x2 - x1) / (y2 - y1) <= x:
            n += 1
    return n % 2 == 1


def test_a_region_holds_exactly_the_pixels_centred_in_it():
    square = {"type": "polygon", "points": [[10, 20], [20, 20], [20, 30], [10, 30]]}
    m = server.roi_mask(square, 50, 50, None, "centre")
    assert m.sum() == 100 and m[20:30, 10:20].all()
    # against each pixel's centre tested by itself, for a shape with a notch and one partly off the image
    for pts in ([[5.2, 4.1], [40.7, 8.3], [22.4, 20.9], [38.8, 41.2], [6.6, 33.3]], [[-8, 10], [30.5, -6], [61, 25.5], [20, 58]]):
        m = server.roi_mask({"type": "polygon", "points": pts}, 50, 50, None, "centre")
        assert m.tolist() == [[inside(x + 0.5, y + 0.5, pts) for x in range(50)] for y in range(50)]
    e = server.roi_mask({"type": "ellipse", "cx": 1.5, "cy": 48.2, "rx": 6, "ry": 3.5}, 50, 50, None, "centre")
    assert e.tolist() == [[((x + .5 - 1.5) / 6) ** 2 + ((y + .5 - 48.2) / 3.5) ** 2 <= 1 for x in range(50)] for y in range(50)]


def test_a_new_blind_set_measures_by_pixel_centres_and_an_older_one_as_before(fresh_project, tmp_path):
    assert all(m["outline_rule"] == "centre" for m in metas(fresh_project).values())
    old = made_before(shutil.copytree(fresh_project, tmp_path / "old"))
    area = {}
    for name, project in (("new", fresh_project), ("old", old)):
        p = score(project)
        p.save_rois("W0001", [CIRCLE])
        (row,) = read_csv(project / "scoring" / "roi_measurements.csv")
        area[name] = float(row["area_um2"]) / metas(project)["W0001"]["pixel_um"] ** 2
        unblind(project, finished=True, log=quiet)
    assert abs(area["new"] / (math.pi * 64) - 1) < 0.03 and area["old"] > area["new"] * 1.05
    assert "A pixel belonged to a drawn region if its centre was inside the line" in draft(fresh_project)
    assert "Pixels under the line of a drawn region were counted as part of it" in draft(old)


def test_a_project_never_mixes_the_two_rules(demo_project, tmp_path):
    old = shutil.copytree(demo_project, tmp_path / "old")
    assert blind_set_marks(old) == {"centre": True, "faint": True, "grainy": True}
    made_before(old)
    prepare(old, log=quiet)                                     # its suggestions as they were then, too (1.29.1)
    before = metas(old)
    assert not any(k in m for m in before.values() for k in ("outline_rule", "faint_range", "spot_rule"))
    prepare(old, log=quiet)                                     # rebuilt with its codes kept
    assert metas(old) == before
    score(old)
    unblind(old, finished=True, log=quiet)
    assert Browse(old).centre is False and Browse(demo_copy(demo_project, tmp_path)).centre is True
    fresh = made_before(shutil.copytree(demo_project, tmp_path / "again"))
    prepare(fresh, reassign=True, log=quiet)                    # new codes: nothing saved to stay comparable with
    assert blind_set_marks(fresh) == {"centre": True, "faint": True, "grainy": True}


def demo_copy(project, tmp_path):
    """A finished copy, which Browse opens."""
    new = shutil.copytree(project, tmp_path / "new")
    score(new)
    unblind(new, finished=True, log=quiet)
    return new


def test_images_added_to_an_older_blind_set_follow_it(fresh_project, tmp_path):
    from pathlib import Path
    made_before(fresh_project)
    key = read_csv(fresh_project / "key" / "key.csv")
    last = key[-1]
    shutil.rmtree(fresh_project / "blind" / last["code"])       # as if this image had not been coded yet
    write_csv(fresh_project / "key" / "key.csv", key[:-1])
    prepare(fresh_project, add=True, log=quiet)
    got = metas(fresh_project)
    assert len(got) == len(key)
    assert not any("outline_rule" in m or "faint_range" in m for m in got.values())
    assert "faint_high" not in Path(fresh_project / "outputs" / "display_ranges.csv").read_text(encoding="utf-8")


# ---------------------------------------------------------------- Extra bright

def test_faint_is_one_range_per_microscope_with_a_lower_top(demo_project):
    from PIL import Image
    from wormscore import measure as M
    mips = [M.unpack16(np.array(Image.open(f))) for f in sorted((demo_project / "blind").glob("*/mip.png"))]
    lo = round(float(np.median([np.median(m) for m in mips])))
    hi = round(float(np.median([np.percentile(m, 99) for m in mips])))
    got = metas(demo_project)
    assert {tuple(m["faint_range"]) for m in got.values()} == {(lo, hi)}
    assert all(m["faint_range"][1] < m["enhanced_range"][1] for m in got.values())
    (row,) = read_csv(demo_project / "outputs" / "display_ranges.csv")
    assert (row["faint_low"], row["faint_high"]) == (str(lo), str(hi))


def test_the_draft_names_faint(fresh_project):
    score(fresh_project, preset=("faint", "enhanced"))
    unblind(fresh_project, finished=True, log=quiet)
    assert "3 scores were saved with Enhanced shown and 3 scores were saved with Extra bright shown" in draft(fresh_project)
    three = [{"score_display_preset_when_saved": k} for k in ("full", "enhanced", "faint")]
    assert methods.shown_range(three).startswith("the same three fixed brightness ranges")


def scoring_page(chromium, project):
    import threading
    srv = server.make_server(project, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    page = chromium.new_page(viewport={"width": 1400, "height": 800})
    page.goto(f"http://127.0.0.1:{srv.server_address[1]}/")
    page.wait_for_function("st.code && !st.loading && st.drawn")
    return srv, page


def test_the_page_shows_faint_and_records_it(chromium, fresh_project):  # noqa: F811
    srv, page = scoring_page(chromium, fresh_project)
    try:
        m = metas(fresh_project)["W0001"]
        page.locator("body").press("e")
        assert page.evaluate("[st.range, st.drawn.lo, st.drawn.hi]") == ["faint", *m["faint_range"]]
        assert page.locator("[data-range=faint]").get_attribute("aria-pressed") == "true"
        page.locator("body").press("e")
        assert page.evaluate("st.range") == "full"
        page.locator("[data-range=faint]").click()
        page.locator("#rangeHelp .tip-btn").click()
        page.wait_for_selector("#rangeHelp .tip-bubble.on")
        assert "Extra bright has a lower top" in page.locator("#rangeHelp .tip-bubble").inner_text()
    finally:
        page.close()
        srv.shutdown()
        srv.server_close()


def test_an_older_blind_set_is_shown_as_it_was(chromium, fresh_project):  # noqa: F811
    srv, page = scoring_page(chromium, made_before(fresh_project))
    try:
        assert not page.locator("[data-range=faint]").is_visible()
        page.locator("body").press("e")
        assert page.evaluate("st.range") == "full"
        page.locator("body").press("e")
        assert page.evaluate("st.range") == "enhanced"
    finally:
        page.close()
        srv.shutdown()
        srv.server_close()


# ---------------------------------------------------------------- which neuron is Neuron 1

RULE = "Neuron 1 is the one nearer the nose."


def test_the_criteria_can_say_which_neuron_is_which(fresh_project, tmp_path):
    cfg = raw(fresh_project)
    before = scoreform.record_text(C.load(fresh_project))
    model = scoreform.to_model_cfg(C.load(fresh_project))
    plain = criteriafile.checksum(model, fresh_project)
    without = {k: v for k, v in model.items() if k != "order"}
    assert plain == criteriafile.checksum(without, fresh_project)            # criteria shared before keep their checksum
    out = scoreform.apply(cfg, {**model, "order": f"  {RULE} "})
    assert out["scoring"]["neuron_order"] == RULE
    assert "neuron_order" not in scoreform.apply(out, {**model, "order": ""})["scoring"]
    assert "neuron_order" not in scoreform.apply(cfg, model)["scoring"]
    put(fresh_project, out)
    new = C.load(fresh_project)
    assert scoreform.record_text(new) == before                               # wording: the planned tests still run
    assert any(RULE in line for line in scoreform.form_log_lines(new, fresh_project))
    name, text = criteriafile.export(fresh_project, scoreform.to_model_cfg(new), "BAG")
    assert criteriafile.load(fresh_project, text)["model"]["order"] == RULE
    name, text = criteriafile.export(fresh_project, model, "No rule")        # imported over criteria with a rule
    assert criteriafile.load(fresh_project, text)["model"]["order"] == ""


def test_the_results_say_who_chose_the_order(fresh_project, tmp_path):
    other = shutil.copytree(fresh_project, tmp_path / "other")
    cfg = raw(other)
    cfg["scoring"]["neuron_order"] = RULE
    put(other, cfg)
    said = {}
    for name, project in (("none", fresh_project), ("rule", other)):
        score(project)
        unblind(project, finished=True, log=quiet)
        said[name] = draft(project), (project / "outputs" / "unblinded" / "summary.txt").read_text(encoding="utf-8")
    assert "did not say which cell was Neuron 1 or Neuron 2" in said["none"][0] and "order the scorer chose" in said["none"][1]
    assert f'told apart by this written rule: "{RULE}"' in said["rule"][0] and "order the scorer chose" not in "".join(said["rule"])
    named = copy.deepcopy(C.load(fresh_project))
    named["scoring"]["neurons"] = ["AWC", "ASE"]                             # names of their own need no rule
    assert not C.only_numbered(named) and methods.neuron_order_sentence(named) == ""


def test_the_rule_is_typed_in_the_settings_and_shown_while_scoring(chromium, desk):  # noqa: F811
    project = desk["project"]
    page = home(chromium, desk)
    page.evaluate("openProjectSettings('form')")
    page.wait_for_selector("#sfOrder")
    assert page.locator("label[for=sfOrder]").inner_text() == "How to tell Neuron 1 from Neuron 2 (optional)"
    page.locator("#sfOrder").fill(RULE)
    page.wait_for_function("document.querySelector('.sf-form .n-order')")
    assert RULE in page.locator(".sf-form .n-order").inner_text()
    page.close()
    cfg = raw(project)
    cfg["scoring"]["neuron_order"] = RULE
    put(project, cfg)
    srv, page = scoring_page(chromium, project)
    try:
        assert page.locator("#neurons .n-order").inner_text() == f"Which is which: {RULE}"
        assert "can be empty background" in page.evaluate("WS_TERMS.suggested")
    finally:
        page.close()
        srv.shutdown()
        srv.server_close()
