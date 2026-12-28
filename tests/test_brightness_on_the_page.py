"""The brightness of the outlined cells beside the results (27 December 2026): it was in the tables only, and a tester found it by luck."""
import json
from statistics import median

import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import looks_right, walk_desk  # noqa: E402, F401
from test_answers_left_behind import score_as_seen  # noqa: E402
from test_every_control_home import open_home  # noqa: E402
from test_review_part3_page import chromium  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401
from test_truthful_home_page import shown_with  # noqa: E402

from wormscore import config as C  # noqa: E402
from wormscore import home  # noqa: E402
from wormscore.pipeline import read_csv  # noqa: E402
from wormscore.scoreform import PRESETS, preset_model  # noqa: E402
from wormscore.server import Project  # noqa: E402
from wormscore.unblind import unblind  # noqa: E402

quiet = lambda *a, **k: None


def outlined(project, codes):
    p, spots = Project(project), {}
    for r in read_csv(project / "outputs" / "auto_measurements.csv"):
        spots.setdefault(r["code"], r)
    for code in codes:
        r = spots[code]
        p.save_rois(code, [{"type": "ellipse", "label": "Neuron 1", "cx": float(r["x_px"]), "cy": float(r["y_px"]), "rx": 7, "ry": 6, "source": "drawn"}])


def test_every_outlined_cell_is_a_dot_and_the_median_is_right(chromium, walk_desk):  # noqa: F811
    project = walk_desk.project
    score_as_seen(project)
    outlined(project, ["W0001", "W0002", "W0003", "W0004"])
    unblind(project, finished=True, log=quiet)
    table, own = read_csv(project / "outputs" / "unblinded" / "per_neuron.csv"), {}
    for r in table:
        own.setdefault(r["genotype"], []).extend([float(r["roi_mean_best_minus_bg"])] if r["roi_mean_best_minus_bg"] else [])
    res = home.project_status(project)["results"]
    (group,) = res["brightness"]["groups"]
    assert [r["genotype"] for r in group["rows"]] == list(dict.fromkeys(x["genotype"] for x in res["penetrance"]))          # the order of the other figures
    assert {r["genotype"]: ([c[0] for c in r["cells"]], r["median"], r["all"]) for r in group["rows"]} == {
        g: (sorted(v), median(v) if v else None, sum(r["genotype"] == g for r in table)) for g, v in own.items()}
    page = open_home(chromium, walk_desk)
    page.wait_for_selector(".r-bri")
    assert page.locator(".b-dots i").count() == 4 and "Not tested." in page.locator(".r-bri").inner_text()
    for r in group["rows"]:
        if r["cells"]:
            assert f"{round(r['median']):,}" in page.locator(".r-bri").inner_text()
    who = page.locator(".b-dots i").evaluate_all("xs => xs.map(x => x.title.split(':')[0]).sort()")
    assert who == [f"W000{i}, Neuron 1" for i in range(1, 5)]
    looks_right(page, "brightness with the results", widths=(1440, 960, 420))
    page.get_by_label("What is brightness?").click()
    page.wait_for_selector(".tip-bubble.on")
    assert "above the background around it" in page.locator(".tip-bubble.on").inner_text()
    page.keyboard.press("Escape")
    # two settings groups are never on one scale; a cell at the detector's maximum is said; many dots stay apart
    cells = [[1000 + i % 7, i % 3, f"W{i:04d}, Neuron 1", i == 0] for i in range(40)]
    two = {"calls": 3, "groups": [{"group": g, "system": s, "rows": [{"genotype": "control", "all": 40, "cells": sorted(cells), "median": 1003},
                                                                      {"genotype": "mutant", "all": 2, "cells": [], "median": None}]} for g, s in (("A", "LSM 980"), ("B", "SP8"))]}
    said = shown_with(page, brightness=two)
    assert "Settings group A, LSM 980" in said and "Settings group B, SP8" in said and "0 of 2 outlined" in said
    assert "2 cells reached the detector's maximum and are brighter than shown." in said
    one = {"calls": 3, "groups": [{"group": "A", "system": "x", "rows": [{"genotype": "control", "all": 1, "cells": [[-5, -1, "W1, N", True]], "median": -5}]}]}
    assert "1 cell reached the detector's maximum and is brighter than shown." in shown_with(page, brightness=one)
    page.close()


def test_without_outlines_nothing_is_said_of_brightness(chromium, walk_desk):  # noqa: F811
    score_as_seen(walk_desk.project)
    unblind(walk_desk.project, finished=True, log=quiet)
    assert home.project_status(walk_desk.project)["results"]["brightness"] is None
    page = open_home(chromium, walk_desk)
    page.wait_for_selector(".results-card")
    assert page.locator(".r-bri").count() == 0
    page.close()


def test_a_new_project_asks_only_what_the_results_use(tmp_path):
    """Its criteria asked for a count of cells that no percentage uses, and named a paper whose categories somebody may not use."""
    s = C.template()["scoring"]
    assert s["count_question"]["options"] == [] and s["rules"] == ["Score each neuron separately. The animal is the unit for statistics."]
    f = tmp_path / "config.json"
    f.write_text(json.dumps(C.template()), encoding="utf-8")
    C.check(C.load(tmp_path))
    assert all(preset_model(k)["count"]["options"] == [] for k in PRESETS) and "Reilly" in preset_model("fate")["rules"][-1]
    assert C.DEFAULTS["scoring"]["count_question"]["options"] == ["0", "1", "2", "3+"]          # projects made before are read as they were
