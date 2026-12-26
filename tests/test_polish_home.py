"""Small repairs to the home page: what it says of genotype rules, and of criteria that were not changed."""
import json
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import Pretend, dialog, looks_right, press, walk_desk  # noqa: E402, F401
from test_analysis_plan import edit_config  # noqa: E402
from test_every_control_home import done, open_home, opened, step  # noqa: E402, F401
from test_review_part3_page import chromium  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401


def rules(project, *more):
    """The two rules that sort the images, and more that match nothing."""
    return edit_config(project, lambda c: c["sources"][0].update(genotypes=[
        {"match": "*control*", "genotype": "control"}, {"match": "*mutant*", "genotype": "mutant"}, *more]))


@pytest.fixture
def scanning(opened):  # noqa: F811
    """The home page on a project that is not scanned or built yet."""
    desk, page = opened
    for d in ("blind", "key", "outputs"):
        shutil.rmtree(desk.project / d)
    page.evaluate("refresh(true)")
    page.wait_for_function("st.data.project.scanned === null")
    return desk, page


def test_every_warning_about_a_rule_can_be_read(scanning):
    """With six rules that match nothing the Scan step showed four, and nothing said that there are more."""
    desk, page = scanning
    rules(desk.project, *({"match": f"*nothing{n}*", "genotype": f"g{n}"} for n in range(1, 7)))
    page.evaluate("refresh(true)")
    page.locator("[data-k=step1]").click()
    page.wait_for_function("st.data.project.scanned === 6 && st.data.project.rule_warnings.length === 6")
    done(page)
    scan = step(page, 1)
    said = lambda: [n for n in range(1, 7) if f"The genotype rule *nothing{n}* for g{n} matches no image" in scan.inner_text()]
    assert said() == [1, 2, 3, 4] and "2 more warnings" in scan.inner_text()
    looks_right(page, "six rules that match nothing", widths=(1280, 960))
    scan.locator("summary").click()
    assert said() == [1, 2, 3, 4, 5, 6]
    page.evaluate("st.pageKey = ''; refresh(true)")                      # drawn again, it stays open
    page.wait_for_timeout(200)
    assert said() == [1, 2, 3, 4, 5, 6]
    scan.locator("summary").click()
    assert said() == [1, 2, 3, 4]
    # the question before Build says it too; with five there is one more, with four none
    page.locator("[data-k=step2]").click()
    assert "2 more warnings" in dialog(page).inner_text()
    looks_right(page, "six rules that match nothing, before the build")
    press(page, "Cancel")
    fake = Pretend(page, page.evaluate("st.data"))
    for n, words in ((5, "1 more warning"), (4, None)):
        fake.show(rule_warnings=[f"The genotype rule *nothing{i}* for g{i} matches no image." for i in range(1, n + 1)])
        assert (words in scan.inner_text()) if words else "more warning" not in scan.inner_text()
