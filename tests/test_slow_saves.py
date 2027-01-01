"""A save that takes seconds (a network drive, a busy disk) holds nothing up and loses nothing.

The page took one save at a time: Save on the next image did nothing while the image before it was on its way to the file, and
Next image then left those answers behind. The saves are held back here, and let go one by one.
"""
import pytest

pytest.importorskip("playwright.sync_api")
from test_every_control_scoring import fill  # noqa: E402
from test_production_pass import score  # noqa: E402
from test_review_part3_page import chromium, opened, serving  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401

SAVE, NEXT = "#scoreForm button[type=submit]", "#nextBtn"
FULL = {"ok": False, "error": "The disk is full."}


def at(page, code):
    page.wait_for_function("c => st.code === c && !st.loading && st.drawn", arg=code)


def says(page, words):
    page.wait_for_function("w => document.querySelector('#saveMsg').textContent.includes(w)", arg=words)


def holding(page):
    """The saves the page sends from now on, by image; none is through until it is let go."""
    held = {}
    page.route("**/score", lambda r: held.__setitem__(r.request.url.split("/")[-2], r))
    return held


def came(page, held, code):
    for _ in range(100):
        if code in held:
            return held.pop(code)
        page.wait_for_timeout(20)
    raise AssertionError(f"no save of {code} was sent")


def test_save_works_while_the_image_before_is_still_being_saved(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        held, scores = holding(page), lambda: sorted(srv.project.load("scores.json", {}))
        fill(page)
        page.locator(SAVE).click()
        first = came(page, held, "W0001")
        page.locator(NEXT).click()
        at(page, "W0002")
        fill(page)
        page.locator(SAVE).click()
        second = came(page, held, "W0002")                       # it was not sent, and nothing said so
        page.locator(NEXT).click()                               # and these answers were gone after this
        at(page, "W0003")
        assert scores() == []
        second.continue_()                                       # in any order
        page.wait_for_function("st.worms.find(w => w.code === 'W0002').scored")
        first.continue_()
        page.wait_for_function("st.worms.find(w => w.code === 'W0001').scored")
        assert scores() == ["W0001", "W0002"] and srv.project.read_drafts() == {}
        assert page.evaluate("[st.code, st.tab, st.formDirty, st.score]") == ["W0003", "score", False, None]
        page.close()


def test_ctrl_enter_goes_on_while_the_image_before_is_still_being_saved(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        held = holding(page)
        fill(page)
        page.locator(SAVE).click()
        first = came(page, held, "W0001")
        page.locator(NEXT).click()
        at(page, "W0002")
        fill(page)
        page.keyboard.press("Control+Enter")
        second = came(page, held, "W0002")
        first.continue_()                                        # it took back that the next image should open
        page.wait_for_function("st.worms.find(w => w.code === 'W0001').scored")
        assert page.evaluate("st.code") == "W0002"
        second.continue_()
        at(page, "W0003")
        page.close()


def test_the_last_image_waits_for_the_others_before_it_says_that_all_are_scored(chromium, fresh_project):  # noqa: F811
    score(fresh_project, leave=("W0001", "W0002", "W0003"))
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        held, sent = holding(page), []
        for code in ("W0001", "W0002", "W0003"):
            at(page, code)
            fill(page)
            page.locator(SAVE).click()
            sent.append(came(page, held, code))
            if code != "W0003":
                page.locator(NEXT).click()
        page.keyboard.press("Control+Enter")                     # the last one: go on once it is saved
        sent[2].continue_()
        says(page, "Saved ")
        sent[0].continue_()
        page.wait_for_function("st.worms.find(w => w.code === 'W0001').scored")
        page.wait_for_timeout(150)
        assert "Every image is scored" not in page.locator("#saveMsg").inner_text() and page.evaluate("st.code") == "W0003"
        sent[1].fulfill(status=500, json=FULL)
        at(page, "W0002")                                        # the one that failed is what is left
        says(page, "Restored answers you had not saved")
        page.unroute("**/score")
        page.keyboard.press("Control+Enter")
        says(page, "Every image is scored.")
        assert {"W0001", "W0002", "W0003"} <= set(srv.project.load("scores.json", {}))
        page.close()


def test_an_answer_changed_during_its_save_is_asked_about_when_another_image_opens(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        held = holding(page)
        fill(page)
        page.locator(SAVE).click()
        first = came(page, held, "W0001")
        page.locator("[name=confidence][value=unsure]").check()
        page.locator(NEXT).click()
        says(page, "W0001 is still being saved.")
        page.evaluate("void openWorm('W0003')")                  # the image picked last is the one that opens
        first.continue_()
        page.wait_for_selector("#leaveDlg:not(.hidden)")
        assert page.locator("#leaveTitle").inner_text() == "Save your changes first?"
        page.locator("#leaveStay").click()                       # "Save and continue"
        came(page, held, "W0001").continue_()
        at(page, "W0003")
        assert srv.project.load("scores.json", {})["W0001"]["confidence"] == "unsure" and page.evaluate("st.dialogOpen") is False
        page.close()


def test_an_image_opened_again_while_it_is_being_saved_shows_its_answers(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        held = holding(page)
        fill(page)
        page.locator(SAVE).click()
        first = came(page, held, "W0001")
        page.locator(NEXT).click()
        at(page, "W0002")
        page.locator("#prevBtn").click()
        says(page, "W0001 is still being saved.")
        first.continue_()
        at(page, "W0001")                                        # it opened empty, as an image nobody had scored
        assert page.locator("[name=n2_call][value=dim]").is_checked()
        assert page.evaluate("[!!st.score, st.formDirty]") == [True, False]
        # the image on screen, picked in the list while it is saved
        page.evaluate("setTab('score')")
        page.locator("[name=n2_call][value=normal]").check()
        page.locator(SAVE).click()
        again = came(page, held, "W0001")
        page.evaluate("void openWorm('W0001')")
        page.wait_for_timeout(100)
        again.continue_()
        page.wait_for_function("!st.saving && !st.formDirty && !st.loading")
        assert page.locator("[name=n2_call][value=normal]").is_checked()
        page.close()


def test_answers_whose_save_failed_after_the_image_was_left_are_kept(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        held = holding(page)
        fill(page)
        page.locator(SAVE).click()
        first = came(page, held, "W0001")
        page.locator(NEXT).click()
        at(page, "W0002")
        first.fulfill(status=500, json=FULL)
        says(page, "W0001 not saved: The disk is full.")
        for _ in range(100):
            if "W0001" in srv.project.read_drafts():
                break
            page.wait_for_timeout(20)
        assert srv.project.read_drafts()["W0001"]["values"]["n2_call"] == "dim"
        page.wait_for_function("st.worms.find(w => w.code === 'W0001').draft")
        page.close(run_before_unload=False)


def test_answers_no_copy_could_be_kept_of_stay_in_the_window(chromium, fresh_project):  # noqa: F811
    stopped = "() => !dispatchEvent(new Event('beforeunload', { cancelable: true }))"
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        assert page.evaluate(stopped) is False
        held = holding(page)
        fill(page)
        page.locator(SAVE).click()
        first = came(page, held, "W0001")
        page.locator(NEXT).click()
        at(page, "W0002")
        assert page.evaluate(stopped) is True                     # its save is not through yet
        page.wait_for_timeout(100)
        assert srv.project.unsaved["answers"] is True             # and wormscore's own window asks too
        page.route("**/draft", lambda r: r.fulfill(status=500, json=FULL))
        first.fulfill(status=500, json=FULL)
        says(page, "W0001 not saved: The disk is full.")
        page.wait_for_timeout(100)
        assert page.evaluate(stopped) is True and srv.project.read_drafts() == {}
        page.unroute("**/draft")
        page.locator("#prevBtn").click()
        at(page, "W0001")
        says(page, "Restored answers you had not saved")
        assert page.locator("[name=n2_call][value=dim]").is_checked()
        page.wait_for_timeout(300)
        assert "W0001" in srv.project.read_drafts()               # tried again, now that it can be
        page.unroute("**/score")
        page.locator(SAVE).click()
        says(page, "Saved ")
        page.wait_for_function("!st.formDirty")
        page.wait_for_timeout(100)
        assert page.evaluate(stopped) is False and srv.project.unsaved["answers"] is False
        page.close()


def test_a_slow_save_says_that_it_is_saving(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        held = holding(page)
        fill(page)
        assert page.locator("#toGo").inner_text() == "Ready to save"
        page.locator(SAVE).click()
        first = came(page, held, "W0001")
        says(page, "Saving...")
        assert page.locator("#toGo").inner_text() == ""            # "Ready to save" stood under it
        first.continue_()
        says(page, "Saved ")
        page.close()
