"""Small repairs to the scoring page, found by using it from the first image to the last."""
import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import looks_right  # noqa: E402
from test_answers_left_behind import score_as_seen  # noqa: E402
from test_every_control_scoring import fill  # noqa: E402
from test_review_part3_page import chromium, opened, serving  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401


def save_score(page):
    """Save score, as a click on it; the page then opens the Outline tab."""
    page.locator("#scoreForm button[type=submit]").click()
    page.wait_for_function("st.tab === 'mark' && !st.saving && !st.formDirty")


def tab(page, name):
    page.locator(f".tabs button[data-tab={name}]").click()


SAVE, NEXT, OUTLINES = "#scoreForm button[type=submit]", "#nextBtn", "#saveRois"


def green(page):
    """The green buttons in sight."""
    return page.evaluate("""s => s.filter(x => { const b = document.querySelector(x); return b.checkVisibility() && b.classList.contains('primary'); })""",
                         [SAVE, NEXT, OUTLINES])


def unsaved(page):
    """The tabs that say "unsaved"."""
    return page.evaluate("[...document.querySelectorAll('.tab-mark')].filter(x => x.checkVisibility()).map(x => x.closest('button').dataset.tab)")


def test_next_image_is_green_once_both_tabs_are_saved(chromium, fresh_project):  # noqa: F811
    """It was green as soon as the open tab had nothing unsaved: an answer changed on the other one was then left behind."""
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        assert green(page) == [SAVE] and unsaved(page) == []
        fill(page)
        save_score(page)
        assert green(page) == [NEXT] and unsaved(page) == []
        assert "Skip this step; your score is saved." in page.locator("#markIntro").inner_text()
        # an answer changed, then the Outline tab opened
        tab(page, "score")
        page.locator("[name=n1_call][value=dim]").check()
        assert green(page) == [SAVE] and unsaved(page) == []              # here its own button says it
        tab(page, "mark")
        assert green(page) == [] and unsaved(page) == ["score"]
        assert "Nothing to outline? Skip this step." in page.locator("#markIntro").inner_text()
        looks_right(page, "an answer that is not saved, seen from the Outline tab", widths=(1536, 1000))
        tab(page, "score")
        save_score(page)
        assert green(page) == [NEXT] and unsaved(page) == []
        # an outline drawn, then the Score tab opened
        page.evaluate("commitRoi({ type: 'ellipse', label: 'Neuron 1', source: 'drawn', cx: 60, cy: 60, rx: 6, ry: 6 })")
        assert green(page) == [OUTLINES] and unsaved(page) == []
        one_line = page.locator("#markTab").bounding_box()["height"]
        tab(page, "score")
        assert green(page) == [] and unsaved(page) == ["mark"]
        assert page.get_by_role("button", name="2. Outline cells (optional) unsaved").bounding_box()["height"] == one_line
        looks_right(page, "an outline that is not saved, seen from the Score tab", widths=(1536, 1000))
        tab(page, "mark")
        page.locator(OUTLINES).click()
        page.wait_for_function("document.querySelector('#roiMsg').textContent === 'Saved 1 outline'")
        assert green(page) == [NEXT]
        tab(page, "score")
        assert green(page) == [NEXT] and unsaved(page) == []
        page.close()


def test_save_score_stays_on_one_line_after_the_last_image(chromium, fresh_project):  # noqa: F811
    """Beside "Saved ... Every image is scored." it broke into "Save" and "score", 57 px high instead of 34."""
    score_as_seen(fresh_project)
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        button = page.locator(SAVE)
        first = button.bounding_box()
        page.keyboard.press("Control+Enter")
        page.wait_for_function("document.querySelector('#saveMsg').textContent.includes('Every image is scored')")
        now = button.bounding_box()
        assert now["height"] == first["height"] <= 37                     # (it is narrower: no longer the green one, in bold)
        looks_right(page, "the last image saved")
        page.close()


def test_notes_is_a_line_high_after_the_first_image_too(chromium, fresh_project):  # noqa: F811
    """Its height was read while the Outline tab was open: from the second image on it was a strip 10 px high without a word."""
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        notes = page.locator("#scoreForm textarea[name=notes]")
        high = lambda: notes.bounding_box()["height"]
        first = high()
        assert 28 <= first <= 36
        fill(page)
        save_score(page)
        page.locator("#nextBtn").click()
        page.wait_for_function("st.code === 'W0002' && !st.loading")
        assert high() == first
        # a note of three lines, on an image opened again while the Outline tab is open
        notes.fill("one\ntwo\nthree")
        three = high()
        assert three > first + 30
        fill(page)
        save_score(page)
        for code, height in (("W0001", first), ("W0002", three)):
            page.locator("#list button", has_text=code).click()
            page.wait_for_function("c => st.code === c && !st.loading", arg=code)
            assert page.evaluate("st.tab") == "mark"
            tab(page, "score")
            assert high() == height, code
            tab(page, "mark")
        page.close()
