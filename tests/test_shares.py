"""Every share of affected animals has its 95% interval, and percentages are rounded as published tables are."""
import re

import pytest

from wormscore import home, stats
from wormscore.pipeline import read_csv
from wormscore.server import Project
from wormscore.shares import percent, share, wilson_bounds
from wormscore.unblind import unblind

from test_home import _score_all, call, desk, state  # noqa: F401  (desk: a fixture)


def test_percentages_follow_cole_2015_table_1():
    # "Integers, or one decimal place for values under 10%. Values over 90% may need one decimal place"
    assert [percent(v) for v in (1.3, 27, 89, 99.6)] == ["1.3", "27", "89", "99.6"]      # its own examples
    assert [percent(v) for v in (0, 100, 50, 66.6667, 9.94, 9.96, 90.4, 90.6)] \
        == ["0", "100", "50", "67", "9.9", "10", "90.4", "90.6"]
    # rounded once, from the unrounded value: 44.46 is 44, though 44.5 would round up
    assert percent(44.46) == "44"


def test_a_share_is_given_with_its_wilson_interval():
    assert share(3, 4) == "75%, 95% CI 30 to 95.4"
    assert share(0, 5) == "0%, 95% CI 0 to 43"
    assert share(5, 5) == "100%, 95% CI 57 to 100"
    assert share(0, 0) == ""
    low, high = wilson_bounds(3, 4)
    assert stats.wilson(3, 4) == (round(low, 1), round(high, 1)) and stats.wilson(0, 0) == ("", "")


def test_the_main_penetrance_has_an_interval_with_no_second_definition(desk):  # noqa: F811
    port, project = desk["port"], desk["project"]
    call(port, "POST", "/api/select", {"path": str(project)})
    _score_all(project)
    unblind(project, finished=True, anyway=True, log=lambda *a: None)
    out = project / "outputs" / "unblinded"
    rows = [r for r in read_csv(out / "penetrance.csv") if r.get("genotype")]
    assert rows and all("definition" not in r for r in rows)
    for r in rows:
        k, n = int(r["animals_any_affected"]), int(r["animals"])
        assert (float(r["ci95_low_pct"]), float(r["ci95_high_pct"])) == stats.wilson(k, n)
    summary = (out / "summary.txt").read_text(encoding="utf-8")
    block = summary.split("Penetrance (animals with")[1].split("Fisher's exact")[0]
    for r in rows:
        k, n = int(r["animals_any_affected"]), int(r["animals"])
        assert f"{r['genotype']}: {k}/{n} ({share(k, n)})" in block
    assert not re.search(r"\d\.0%", block)
    methods = (out / "methods_text.md").read_text(encoding="utf-8")
    assert "is given with its 95% Wilson score interval (Wilson 1927)." in methods and methods.count("Wilson 1927") == 1
    # the home screen works it out from the counts, so results from before the change show it too
    for x in state(port)["project"]["results"]["penetrance"]:
        assert x["share"] == share(x["affected"], x["animals"])


def test_after_unblind_the_score_step_does_not_say_genotypes_stay_hidden(desk):  # noqa: F811
    """The scores saved then are marked as not blind (merged.csv, the Methods draft), so the page must not
    promise blindness nor offer more scoring as the next step. Holman et al. 2015; ARRIVE 2.0."""
    pw = pytest.importorskip("playwright.sync_api")
    port, project = desk["port"], desk["project"]
    call(port, "POST", "/api/select", {"path": str(project)})
    p5 = Project(project)
    for d in sorted(project.joinpath("blind").iterdir())[:-1]:         # one image left to score
        p5.save_score(d.name, {"usable": "yes", "cells_seen": "2", "n1_call": "normal", "n2_call": "dim",
                               "confidence": "sure", "flag_answers": {}, "count_this_image": "yes"})
    with pw.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as e:
            pytest.skip(f"no browser for Playwright: {e}")
        page = browser.new_page()
        page.goto(f"http://127.0.0.1:{port}/")
        step = page.locator(".steps > li").nth(3)
        step.wait_for()
        assert "stay hidden" in step.inner_text() and "next" in step.get_attribute("class")
        unblind(project, finished=True, anyway=True, log=lambda *a: None)
        page.reload()
        page.locator("details:has(.steps) > summary").click()          # once the genotypes are known the five steps are one line that opens
        step.wait_for()
        text = step.inner_text()
        assert "stay hidden" not in text and "marked as not blind" in text
        assert "Continue scoring" in text                              # still possible
        assert "next" not in step.get_attribute("class").split()
        assert "primary" not in step.locator("button").first.get_attribute("class")
        browser.close()
    assert home.results_summary(project, 5, 6)
