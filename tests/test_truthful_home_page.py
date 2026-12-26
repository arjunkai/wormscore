"""What the home page says about results, when saying nothing would mislead: answers the criteria no longer have, and more."""
import json

import pytest

from wormscore import config as C
from wormscore.unblind import unblind

pytest.importorskip("playwright.sync_api")
from pagewalk import dialog, looks_right, press, toast, walk_desk  # noqa: E402, F401
from test_answers_left_behind import score_as_seen  # noqa: E402
from test_every_control_home import open_home, opened, step  # noqa: E402, F401
from test_review_part3_page import chromium  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401

quiet = lambda *a, **k: None


def card(page):
    return page.locator(".results-card").first


def finish(page, project):
    unblind(project, finished=True, log=quiet)
    page.evaluate("refresh(true)")
    page.wait_for_selector(".results-card")


# ---------------------------------------------------------------- a call renamed after scoring began

def test_a_renamed_call_is_said_before_after_and_on_the_results_card(opened):
    desk, page = opened
    score_as_seen(desk.project)
    page.evaluate("refresh(true)")
    page.locator("[data-k=form]").click()
    page.locator("[data-k=sfUnlock]").click()
    assert "A call or an answer you rename or remove no longer counts for them" in dialog(page).inner_text()
    page.locator("#sfReason").fill("a clearer word")
    press(page, "Unlock the criteria")
    # the third call, "missing"
    page.locator("[aria-label='Call 3']").fill("off")
    page.locator(".ps-foot button", has_text="Save").click()
    toast(page, 'Images were scored with call "missing", which the criteria no longer have.')
    assert json.loads((desk.project / "config.json").read_text(encoding="utf-8"))["scoring"]["calls"] == ["normal", "dim", "off"]
    finish(page, desk.project)
    said = card(page).inner_text()
    assert "3 animals were scored with a call the criteria no longer have (missing), so their genotypes have no percentage." in said
    assert "not counted" in said and "100%" not in said and "0/3" in said           # the controls keep theirs
    looks_right(page, "results with a call that was renamed")
    # one animal reads as one
    page.evaluate("""() => { const r = st.data.project.results.penetrance; r[1].left = 1; document.body.append(resultsCard(st.data.project)); }""")
    assert "1 animal was scored with a call the criteria no longer have (missing), so its genotype has no percentage. " \
           "Change the criteria back, or score it again" in page.locator(".results-card").last.inner_text()
