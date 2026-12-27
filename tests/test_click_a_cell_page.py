"""Click a cell (1.30.0) on the pages: one click, two, one followed at once by Save, one taken back, in every view."""
import json
import threading

import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import looks_right, open_from_list  # noqa: E402
from test_every_control_scoring import DARK, fill, message  # noqa: E402
from test_production_pass import score  # noqa: E402
from test_review_part3_page import chromium, make_project, opened, serving  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401

from wormscore.unblind import unblind  # noqa: E402

quiet = lambda *a, **k: None
SPOT = """rank => { const c = st.meta.candidates.find(c => c.rank === rank), r = cv.getBoundingClientRect(), [x, y] = toScreen(c.x + .5, c.y + .5);
  return [r.left + x * r.width / cv.width, r.top + y * r.height / cv.height]; }"""


def ready(page):
    page.wait_for_function("st.code && !st.loading && st.drawn")


def marking(page):
    fill(page)
    page.locator("#scoreForm button[type=submit]").click()
    message(page, "#saveMsg", "Saved")
    page.locator("#markTab").click()
    page.locator("[data-tool=cell]").click()


def rois(page):
    return page.evaluate("st.rois.map(r => [r.label, r.source, r.type, r.points ? r.points.length : 0])")


def saved(project, code):
    f = project / "scoring" / "rois.json"
    return json.loads(f.read_text(encoding="utf-8")).get(code, []) if f.exists() else []


def test_one_click_outlines_a_cell_and_save_keeps_it(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        ready(page)
        marking(page)
        assert page.locator("[data-tool=cell]").get_attribute("aria-pressed") == "true"
        looks_right(page, "click a cell", DARK)
        page.mouse.click(*page.evaluate(SPOT, 1))
        message(page, "#roiMsg", "Unsaved changes")
        (one,) = rois(page)
        assert one[:3] == ["Neuron 1", "click", "polygon"] and one[3] >= 8
        # the next neuron, and Save pressed before the answer is there: it is saved too
        page.locator("[data-label='Neuron 2']").click()
        held, go = [], threading.Event()
        page.route("**/cell", lambda r: held.append(r))
        page.mouse.click(*page.evaluate(SPOT, 2))
        message(page, "#roiMsg", "Finding its edge...")
        page.locator("#saveRois").click()
        page.wait_for_timeout(150)
        assert saved(fresh_project, "W0001") == [] and len(held) == 1
        held.pop().continue_()
        page.unroute("**/cell")
        message(page, "#roiMsg", "Saved 2 outlines")
        kept = saved(fresh_project, "W0001")
        assert [r["label"] for r in kept] == ["Neuron 1", "Neuron 2"] and all(r["clicked"]["view"] == "mip" for r in kept)
        # opened again, it is drawn as it was, and says where it came from
        page.reload()
        ready(page)
        open_from_list(page, "W0001")
        page.wait_for_function("st.code === 'W0001' && !st.loading && st.rois.length === 2")
        page.locator("#markTab").click()
        assert "click" in page.locator("#roiList").inner_text()
        looks_right(page, "two cells clicked", DARK)
        page.close()


def test_a_double_click_finds_one_cell_and_leaves_the_view(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        ready(page)
        marking(page)
        page.wait_for_function("st.planesDone")          # the hint knows the plane once all are there, and comes with a move of the mouse
        x, y = page.evaluate(SPOT, 1)
        page.mouse.move(x - 2, y)
        page.mouse.move(x, y)
        page.wait_for_function("!document.querySelector('#depthTip').hidden")
        assert "double-click" not in page.locator("#depthTip").inner_text()
        page.mouse.dblclick(x, y)
        message(page, "#roiMsg", "Unsaved changes")
        page.wait_for_function("!st.finding")
        assert page.evaluate("st.view") == "mip" and len(rois(page)) == 1
        # with another tool a double-click opens the plane, as before
        page.locator("[data-tool=ellipse]").click()
        page.mouse.move(x + 1, y)
        assert "double-click to open it" in page.locator("#depthTip").inner_text()
        page.mouse.dblclick(x, y)
        page.wait_for_function("st.view === 'plane'")
        page.close()


def test_what_is_not_a_cell_is_said(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        ready(page)
        marking(page)
        x, y = page.evaluate(SPOT, 1)
        page.route("**/cell", lambda r: r.fulfill(json={"ok": True, "region": None}))
        page.mouse.click(x, y)
        message(page, "#roiMsg", "No cell stands out there. Click the middle of a cell, or draw it with Circle or Outline.")
        looks_right(page, "no cell there", DARK)
        page.unroute("**/cell")
        page.route("**/cell", lambda r: r.fulfill(status=500, json={"ok": False, "error": "wormscore could not do that."}))
        page.mouse.click(x, y)
        message(page, "#roiMsg", "Could not find its edge: wormscore could not do that.")
        page.unroute("**/cell")
        asked = []
        page.on("request", lambda r: asked.append(r.url) if r.url.endswith("/cell") else None)
        page.mouse.move(x, y)                                          # a drag, as with Circle
        page.mouse.down()
        page.mouse.move(x + 25, y, steps=3)
        page.mouse.up()
        message(page, "#roiMsg", "Click once on the cell, without dragging. To draw it yourself, choose Circle.")
        page.locator("[data-label=background]").click()
        page.mouse.click(x, y)
        message(page, "#roiMsg", "Click a cell finds cells. Draw the background with Circle or Outline.")
        page.locator("[data-label='Neuron 1']").click()
        page.evaluate("findCell({ clientX: cv.getBoundingClientRect().left - 400, clientY: 5 })")
        message(page, "#roiMsg", "That is outside the image. Click on a cell.")
        assert asked == [] and rois(page) == []
        page.close()


def test_only_the_newest_click_counts(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        ready(page)
        marking(page)
        held = []
        page.route("**/cell", lambda r: held.append(r))
        x, y = page.evaluate(SPOT, 1)
        # Esc takes it back; so does another tool
        page.mouse.click(x, y)
        page.keyboard.press("Escape")
        page.wait_for_function("document.querySelector('#roiMsg').textContent === ''")
        page.mouse.click(x, y)
        page.locator("[data-tool=polygon]").click()
        page.locator("[data-tool=cell]").click()
        assert len(held) == 2
        # the neuron chosen at the click is the one outlined, whatever is chosen before the answer
        page.mouse.click(x, y)
        page.locator("[data-label='Neuron 2']").click()
        for r in held:
            r.continue_()
        message(page, "#roiMsg", "Unsaved changes")
        assert [r[0] for r in rois(page)] == ["Neuron 1"]
        page.mouse.click(x, y)                                         # taken back, with an outline still to save
        message(page, "#roiMsg", "Finding its edge...")
        page.keyboard.press("Escape")
        message(page, "#roiMsg", "Unsaved changes")
        page.locator("[data-label='Neuron 1']").click()
        page.close()


def green(page):
    return page.evaluate("['#nextBtn', '#saveRois'].filter(b => document.querySelector(b).classList.contains('primary'))")


def test_next_image_waits_for_a_cell_that_was_clicked(chromium, fresh_project):  # noqa: F811
    """Next image pressed while it said "Finding its edge...": the outline was lost, and nothing asked."""
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        ready(page)
        marking(page)
        held = []
        page.route("**/cell", lambda r: held.append(r))
        x, y = page.evaluate(SPOT, 1)
        asks = "!document.querySelector('#leaveDlg').classList.contains('hidden')"
        assert green(page) == ["#nextBtn"]
        page.mouse.click(x, y)
        message(page, "#roiMsg", "Finding its edge...")
        assert green(page) == ["#saveRois"]                              # one green button: what is under way is not saved
        assert page.evaluate("() => { const e = new Event('beforeunload', { cancelable: true }); window.dispatchEvent(e); return e.defaultPrevented; }")
        page.locator("#nextBtn").click()
        page.wait_for_timeout(200)
        assert page.evaluate("st.code") == "W0001" and not page.evaluate(asks)
        held.pop().continue_()
        page.wait_for_function(asks)
        assert "The outlines you drew on this image are not saved." in page.locator("#leaveText").inner_text()
        page.locator("#leaveStay").click()
        assert page.evaluate("st.code") == "W0001" and [r[0] for r in rois(page)] == ["Neuron 1"]
        # no cell there: it stays, so the message is read; pressed again it goes on
        page.mouse.click(x, y)
        page.locator("#saveRois").click()                                # (the outline is saved, so that nothing asks)
        held.pop().continue_()
        message(page, "#roiMsg", "Saved 1 outline")
        page.mouse.click(x, y)
        page.keyboard.press("n")
        held.pop().fulfill(json={"ok": True, "region": None})
        message(page, "#roiMsg", "No cell stands out there.")
        page.wait_for_timeout(200)
        assert page.evaluate("st.code") == "W0001" and green(page) == ["#nextBtn"]
        # Save, then Next at once: the cell is found, saved to its own image, and the next one opens
        page.locator("[data-label='Neuron 2']").click()
        page.mouse.click(x, y)
        page.locator("#saveRois").click()
        page.locator("#nextBtn").click()
        page.wait_for_timeout(150)
        assert page.evaluate("st.code") == "W0001"
        held.pop().continue_()
        page.wait_for_function("st.code === 'W0002' && !st.loading")
        assert [r["label"] for r in saved(fresh_project, "W0001")] == ["Neuron 1", "Neuron 2"] and saved(fresh_project, "W0002") == []
        page.close()


def test_in_browse_another_image_drops_a_cell_that_was_clicked(chromium, fresh_project):  # noqa: F811
    """Nothing is saved there, so nothing is waited for: the answer belongs to the image that was left."""
    from wormscore import browse
    score(fresh_project)
    unblind(fresh_project, finished=True, log=quiet)
    srv = browse.make_server(fresh_project, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        page = opened(chromium, f"http://127.0.0.1:{srv.server_address[1]}")
        ready(page)
        page.locator("[data-tool=cell]").click()
        held = []
        page.route("**/cell", lambda r: held.append(r))
        first, second = page.evaluate("st.worms.slice(0, 2).map(w => w.code)")
        for measure in (False, True):                                   # by itself, and with Measure waiting for it
            page.evaluate("c => { openWorm(c); }", first)
            page.wait_for_function("c => st.code === c && !st.loading && st.drawn", arg=first)
            page.evaluate("st.rois = []; renderRoiList(); draw()")
            page.mouse.click(*page.evaluate(SPOT, 1))
            message(page, "#roiMsg", "Finding its edge...")
            if measure:
                page.locator("#saveRois").click()
            page.evaluate("c => { openWorm(c); }", second)
            page.wait_for_function("c => st.code === c && !st.loading", arg=second)
            page.evaluate("st.rois = []; renderRoiList(); draw()")
            held.pop().continue_()
            page.wait_for_timeout(300)
            assert page.evaluate("!st.finding && st.rois.length === 0") and page.locator("#measureOut table").count() == 0
        page.close()
    finally:
        srv.shutdown()
        srv.server_close()


def test_planes_and_the_identity_channel_are_what_is_asked_for(chromium, fresh_project):  # noqa: F811
    with serving(make_project(fresh_project, identity=True)) as (_, url):
        page = opened(chromium, url)
        ready(page)
        marking(page)
        asked = []

        def answer(route):
            asked.append(route.request.post_data_json)
            route.fulfill(json={"ok": True, "region": None})
        page.route("**/cell", answer)
        r = page.locator("#cv").bounding_box()
        middle = (r["x"] + r["width"] / 2, r["y"] + r["height"] / 2)
        for view, chan in (("mip", "both"), ("plane", "identity"), ("mip", "reporter")):
            page.locator(f"[data-view={view}]").click()
            if view == "plane":
                page.locator("#zSlider").fill("2")
            if page.evaluate("st.meta.has_identity"):
                page.locator(f"[data-chan={chan}]").click()
            n = len(asked)
            page.mouse.click(*middle)
            message(page, "#roiMsg", "No cell stands out there")
            assert len(asked) == n + 1 and asked[-1]["view"] == view and (view == "mip" or asked[-1]["z"] == 2)
            assert asked[-1].get("channel") == (chan if page.evaluate("st.meta.has_identity") else None)
        page.locator("[data-view='3d']").click()
        page.wait_for_function("st.view === '3d' && !st.rendering")
        assert page.locator("[data-tool=cell]").is_disabled()
        n = len(asked)
        page.mouse.click(*middle)
        assert len(asked) == n
        page.close()


def test_browse_measures_a_cell_that_was_clicked(chromium, fresh_project):  # noqa: F811
    from wormscore import browse
    score(fresh_project)
    unblind(fresh_project, finished=True, log=quiet)
    srv = browse.make_server(fresh_project, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        page = opened(chromium, f"http://127.0.0.1:{srv.server_address[1]}")
        ready(page)
        page.evaluate("st.rois = []; renderRoiList(); draw()")
        page.locator("[data-tool=cell]").click()
        page.mouse.click(*page.evaluate(SPOT, 1))
        message(page, "#roiMsg", "Click Measure to see the numbers.")
        page.locator("#saveRois").click()
        page.wait_for_selector("#measureOut table")
        assert "click" in page.locator("#measureOut").inner_text() or "click" in page.locator("#roiList").inner_text()
        looks_right(page, "measured in Browse", DARK)
        page.close()
    finally:
        srv.shutdown()
        srv.server_close()


def test_an_image_that_does_not_load_in_browse_can_be_tried_again(chromium, fresh_project):  # noqa: F811
    from wormscore import browse
    score(fresh_project)
    unblind(fresh_project, finished=True, log=quiet)
    srv = browse.make_server(fresh_project, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        page = opened(chromium, f"http://127.0.0.1:{srv.server_address[1]}")
        ready(page)
        code = page.evaluate("st.worms[1].code")
        page.route(f"**/api/worm/{code}", lambda r: r.fulfill(status=500, json={"ok": False, "error": "wormscore could not do that (busy)."}))
        page.evaluate("c => { openWorm(c); }", code)
        page.wait_for_selector("#loadErr:not(.hidden)")
        assert page.locator("#loadErrText").inner_text() == f"Could not load {code}: wormscore could not do that (busy)."      # one full stop
        looks_right(page, "an image that did not load", DARK)
        page.unroute(f"**/api/worm/{code}")
        page.locator("#loadErrRetry").click()
        page.wait_for_function("c => st.code === c && !st.loading && st.drawn", arg=code)
        assert page.locator("#loadErr").is_hidden()
        page.close()
    finally:
        srv.shutdown()
        srv.server_close()
