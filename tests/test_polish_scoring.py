"""Small repairs to the scoring page, found by using it from the first image to the last."""
import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import looks_right  # noqa: E402
from test_every_control_scoring import fill  # noqa: E402
from test_review_part3_page import chromium, opened, serving  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401


def save_score(page):
    """Save score, as a click on it; the page then opens the Outline tab."""
    page.locator("#scoreForm button[type=submit]").click()
    page.wait_for_function("st.tab === 'mark' && !st.saving && !st.formDirty")


def tab(page, name):
    page.locator(f".tabs button[data-tab={name}]").click()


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
