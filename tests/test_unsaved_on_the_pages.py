"""The scoring page and the home page say which images have answers that were changed and never saved."""
import json
import time

import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import dialog, looks_right, press, walk_desk  # noqa: E402, F401
from test_answers_left_behind import score_as_seen  # noqa: E402
from test_every_control_home import open_home, opened as home_page, step  # noqa: E402, F401
from test_review_part3_page import chromium, opened, serving, show  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401
from test_unsaved_changes import form_of  # noqa: E402
from wormscore.server import Project  # noqa: E402


def test_the_list_marks_an_image_with_changes_that_were_not_saved(chromium, fresh_project):  # noqa: F811
    score_as_seen(fresh_project)
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        row = page.locator("#list button", has_text="W0001")
        assert row.get_attribute("aria-label") == "W0001, scored" and row.inner_text().split() == ["W0001"]
        assert "not saved" not in page.locator("#progText").inner_text()
        was = page.evaluate("document.querySelector('#scoreForm').elements.n1_call.value")
        page.locator("[name=n1_call][value=dim]").check()
        show(page, "W0002")
        assert row.get_attribute("aria-label") == "W0001, scored, but changes not saved" == "W0001, " + row.get_attribute("title")
        assert row.inner_text().split() == ["W0001", "unsaved"]
        others = page.locator("#list button", has_text="W0003").bounding_box()["height"]
        assert abs(row.bounding_box()["height"] - others) < 1                                # on one line, as every other row
        assert "6 of 6 scored · 1 with changes not saved · cells outlined on 0" == page.locator("#progText").inner_text()
        looks_right(page, "an image with changes that were not saved")
        for width in (1000, 760):                           # under the code where both do not fit; the list never scrolls sideways
            page.set_viewport_size({"width": width, "height": 700})
            assert page.evaluate("(() => { const n = document.querySelector('#list'); return n.scrollWidth - n.clientWidth; })()") <= 0, width
            assert row.locator(".flagmark").bounding_box()["y"] > row.locator(".dot").bounding_box()["y"] + 8
        page.set_viewport_size({"width": 1536, "height": 785})
        page.reload()                                       # the same after a reload, from the server's list
        page.wait_for_function("typeof st !== 'undefined' && st.code && st.drawn && !st.loading")
        assert row.inner_text().split() == ["W0001", "unsaved"]
        # put back as it was saved: nothing is unsaved, and opened again it says nothing of restored answers
        show(page, "W0001")
        assert page.locator("#saveMsg").inner_text().startswith("Restored answers you had not saved (")
        page.locator(f"[name=n1_call][value={was}]").check()
        show(page, "W0002")
        assert row.get_attribute("aria-label") == "W0001, scored" and "not saved" not in page.locator("#progText").inner_text()
        show(page, "W0001")
        assert page.locator("#saveMsg").inner_text().startswith("Saved ")
        page.close()


def test_the_page_tells_the_app_what_is_not_saved(chromium, fresh_project):  # noqa: F811
    """wormscore's own window closes without asking the page: it asks only when it knows (test_desktop.py)."""
    score_as_seen(fresh_project)
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)

        def knows(answers, outlines):
            end = time.time() + 10
            while srv.project.unsaved != {"answers": answers, "outlines": outlines} and time.time() < end:
                page.wait_for_timeout(30)
            assert srv.project.unsaved == {"answers": answers, "outlines": outlines}
            asks = "() => { const e = new Event('beforeunload', { cancelable: true }); dispatchEvent(e); return e.defaultPrevented; }"
            assert page.evaluate(asks) == (answers or outlines)             # and a browser asks in the same cases
        knows(False, False)
        page.locator("#markTab").click()
        page.evaluate("commitRoi({ type: 'ellipse', label: 'Neuron 1', cx: 60, cy: 60, rx: 7, ry: 7, source: 'drawn' })")
        knows(False, True)
        page.locator(".tabs button[data-tab=score]").click()
        page.locator("[name=confidence][value=unsure]").check()
        knows(True, True)
        page.locator("#scoreForm button[type=submit]").click()
        knows(False, True)
        page.locator("#saveRois").click()
        knows(False, False)
        # an app that was started again hears it once the page is connected
        page.locator("#roiList button").first.click()
        knows(False, True)
        srv.project.unsaved = {}
        page.evaluate("() => { st.downSince = Date.now(); return checkIn(); }")
        knows(False, True)
        page.close(run_before_unload=False)


def test_the_home_page_says_it_at_the_score_step_and_before_unblind(home_page):  # noqa: F811
    desk, page = home_page
    score_as_seen(desk.project)
    page.evaluate("refresh(true)")
    page.wait_for_function("st.data.project.scored === 6")
    assert "never saved" not in step(page, 4).inner_text()
    codes = [f"W{i:04d}" for i in range(1, 7)]
    ask_to_unblind = "() => { unblind(); }"
    said = {}
    for n in (1, 2, 6):
        for c in codes[:n]:
            Project(desk.project).set_draft(c, form_of(desk.project, c, notes="look again"))
        page.evaluate("refresh(true)")
        page.wait_for_function("n => st.data.project.unsaved.length === n", arg=n)
        assert f"Scored 6 of 6. {n} image{'s' if n > 1 else ''} with changes that were never saved." in step(page, 4).inner_text()
        page.evaluate(ask_to_unblind)
        said[n] = dialog(page).inner_text()
        assert "Unblind now?" in said[n] and "6 of 6 images are scored." in said[n]
        looks_right(page, "unblind with changes that were not saved")
        press(page, "Cancel")
    assert "1 image has answers that were changed after its last Save and never saved (W0001). The results use the saved answers. " \
           "To use the changed ones, open it and click Save score first." in said[1]
    assert "2 images have answers that were changed after their last Save and never saved (W0001, W0002). " in said[2]
    assert "open each and click Save score first." in said[2]
    assert "never saved (W0001, W0002, W0003, W0004, W0005 and 1 more). " in said[6]
    # answered and never saved at all: such an image is left out of the results
    f = desk.project / "scoring" / "scores.json"
    scores = json.loads(f.read_text(encoding="utf-8"))
    for n in (1, 2, 6):
        f.write_text(json.dumps({c: s for c, s in scores.items() if c not in codes[:n]}), encoding="utf-8")
        page.evaluate("refresh(true)")
        page.wait_for_function("n => st.data.project.begun.length === n", arg=n)
        assert f" {n} image{'s' if n > 1 else ''} with answers that were never saved." in step(page, 4).inner_text()
        page.evaluate(ask_to_unblind)
        said[n] = dialog(page).inner_text()
        looks_right(page, "unblind with answers that were never saved")
        press(page, "Cancel")
    assert "1 image was answered and never saved (W0001), so it is left out. To use the answers, open it and click Save score first." in said[1]
    assert "2 images were answered and never saved (W0001, W0002), so they are left out. To use the answers, open each and click Save score first." in said[2]
    assert "6 images were answered and never saved (W0001, W0002, W0003, W0004, W0005 and 1 more), so they are left out." in said[6]
    f.write_text(json.dumps(scores), encoding="utf-8")
    page.evaluate("refresh(true)")
    page.wait_for_function("st.data.project.scored === 6")
    # so are images scored before an earlier version changed the neurons: scored again after Unblind they are not blind any more
    page.evaluate("() => { st.data.project.listed_otherwise = ['6 images were scored when the neurons were listed differently.']; unblind(); }")
    assert "6 images were scored when the neurons were listed differently." in dialog(page).inner_text()
    looks_right(page, "unblind with images scored under another list of neurons")
    press(page, "Cancel")
    # the question that comes with fewer images scored than the minimum says both too
    page.evaluate("() => { const p = st.data.project; p.scored = 5; p.min_scored = 6; unblind(); }")
    few = dialog(page).inner_text()
    assert "Fewer images scored than the minimum" in few and "6 images have answers that were changed after their last Save" in few
    assert "listed differently" in few
    press(page, "Cancel")
