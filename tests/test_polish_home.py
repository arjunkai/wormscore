"""Small repairs to the home page: what it says of genotype rules, and of criteria that were not changed."""
import json
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import Pretend, dialog, looks_right, press, walk_desk  # noqa: E402, F401
from test_analysis_plan import edit_config  # noqa: E402
from test_answers_left_behind import score_as_seen  # noqa: E402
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


def test_a_rule_that_was_put_right_is_not_called_wrong(scanning):
    """The Scan step counted well, and "Last step" above it went on saying "matches no image. Check its spelling"."""
    desk, page = scanning
    f = desk.project / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    right = c["sources"][0]["genotypes"]
    c["sources"][0]["genotypes"] = [dict(right[0], match="*contrl*"), right[1]]
    f.write_text(json.dumps(c), encoding="utf-8")
    page.evaluate("refresh(true)")
    page.locator("[data-k=step1]").click()
    page.wait_for_function("st.data.project.scanned === 6 && st.data.project.rule_warnings.length === 2")
    done(page)
    said = lambda: page.locator("#main").inner_text()
    assert said().count("*contrl* for control matches no image") == 1 and said().count("3 images in") == 1       # each once, on the step
    # put right in Project settings
    page.evaluate("openProjectSettings()")
    page.locator("[aria-label='Pattern, e.g. *ctrl*, rule 1']").fill("*control*")
    page.locator(".ps-foot button", has_text="Save").click()
    page.wait_for_selector(".steps")
    page.wait_for_function("st.data.project.rule_warnings.length === 0")
    page.wait_for_timeout(200)
    assert "matches no image" not in said() and "UNKNOWN" not in said()
    assert "Last step: Scan data" in said() and "The image folders or rules changed. Scan again to use them." in said()
    looks_right(page, "a rule that was put right")
    page.locator("[data-k=step1]").click()
    assert "The image folders or rules changed, so every file is checked again with the new ones. This takes a while" in dialog(page).inner_text()
    press(page, "Cancel")
    # the other reasons
    fake = Pretend(page, page.evaluate("st.data"))
    for state, why in (({"folders_stale": None, "markers_stale": {"scan": True, "build": False}}, "The markers changed, so every file is checked again to find their channels."),
                       ({"markers_stale": None}, "Scanning checks every file again. Do it if you added or removed files.")):
        fake.show(**state)
        page.locator("[data-k=step1]").click()
        assert f"{why} This takes a while on large data." in dialog(page).inner_text()
        press(page, "Cancel")


def test_unlocked_and_not_changed_is_no_change(opened):  # noqa: F811
    """Cancel then said that you changed the scoring criteria, and that the changes are not saved yet."""
    desk, page = opened
    score_as_seen(desk.project)
    page.evaluate("refresh(true)")
    page.wait_for_function("st.data.project.scored === 6")
    log = (desk.project / "log.md").read_text(encoding="utf-8")
    cancel = lambda: page.locator(".ps-foot button", has_text="Cancel").click()

    def unlock_criteria():
        page.locator("[data-k=form]").click()
        page.locator("[data-k=sfUnlock]").click()
        page.locator("#sfReason").fill("a clearer word")
        press(page, "Unlock the criteria")
        page.wait_for_selector(".sf .banner")
    unlock_criteria()
    assert page.evaluate("st.settingsDirty()") is False                  # (closing the window asks nothing either)
    cancel()
    page.wait_for_selector(".steps")
    # changed after that, it asks; changed back, it does not
    unlock_criteria()
    name = page.locator("[aria-label='Neuron 1 name']")
    name.fill("AWA")
    assert page.evaluate("st.settingsDirty()") is True
    cancel()
    assert "You changed the scoring criteria, and the changes are not saved yet." in dialog(page).inner_text()
    press(page, "Keep editing")
    name.fill("Neuron 1")
    cancel()
    page.wait_for_selector(".steps")
    # the folders, the markers and the analysis settings of Project settings
    page.evaluate("openProjectSettings()")
    for key, box, button in (("srcUnlock0", "srcReason", "Unlock the image folders"), ("mkUnlock", "mkReason", "Unlock the markers"),
                             ("anUnlock", "anReason", "Unlock the analysis settings")):
        page.locator(f"[data-k={key}]").click()
        page.locator(f"#{box}").fill("the drive moved")
        press(page, button)
        assert page.evaluate("st.settingsDirty()") is False, key
    page.locator("#psRef").select_option("control")
    cancel()
    assert "You changed these settings, and the changes are not saved yet." in dialog(page).inner_text()
    press(page, "Keep editing")
    page.locator("#psRef").select_option("")
    cancel()
    page.wait_for_selector(".steps")
    assert (desk.project / "log.md").read_text(encoding="utf-8") == log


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
    dialog(page).locator("summary").click()
    assert "*nothing6* for g6" in dialog(page).inner_text()
    dialog(page).locator("summary").click()
    press(page, "Cancel")
    fake = Pretend(page, page.evaluate("st.data"))
    for n, words in ((5, "1 more warning"), (4, None)):
        fake.show(rule_warnings=[f"The genotype rule *nothing{i}* for g{i} matches no image." for i in range(1, n + 1)])
        assert (words in scan.inner_text()) if words else "more warning" not in scan.inner_text()
        if words:
            scan.locator("summary").click()
            assert "*nothing5* for g5" in scan.inner_text()
