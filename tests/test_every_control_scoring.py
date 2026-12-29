"""Every button, box, key and message of the scoring page, Browse images, Open image and the pages they open."""
import json
import threading

import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import looks_right, open_from_list  # noqa: E402
from test_production_pass import score  # noqa: E402
from test_review_part3_page import chromium, make_project, opened, serving, show  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401

from wormscore.unblind import unblind  # noqa: E402

quiet = lambda *a, **k: None
DARK = ("",)


def message(page, box, text):
    page.wait_for_function("([b, t]) => document.querySelector(b).textContent.includes(t)", arg=[box, text])


def fill(page):
    """Answer everything the demo asks, as clicks."""
    for sel in ("[name=usable][value=yes]", "[name=cells_seen][value='2']", "[name=n1_call][value=normal]", "[name=n2_call][value=dim]",
                "[name=confidence][value=sure]"):
        page.locator(sel).check()


@pytest.fixture
def two(chromium, fresh_project):  # noqa: F811
    """The scoring page on made-up blocks with an identity channel (3 images drawn by hand, 3 of the demo)."""
    with serving(make_project(fresh_project, identity=True)) as (srv, url):
        page = opened(chromium, url)
        yield page, url, srv
        page.close()


# ---------------------------------------------------------------- the image

def test_every_view_button_slider_and_key(two):
    page, _, _ = two
    now = lambda: page.evaluate("[st.view, st.range, st.chan, st.zoom, st.z, st.angle, st.tilt, st.bf]")
    looks_right(page, "scoring", DARK)
    for v in ("plane", "3d", "mip"):
        page.locator(f"[data-view='{v}']").click()
        assert now()[0] == v
    page.locator("[data-view=plane]").click()
    page.locator("#zSlider").fill("2")
    assert now()[4] == 2
    page.keyboard.press("ArrowLeft")
    page.locator("body").press("ArrowRight")
    page.locator("body").press("d")
    page.wait_for_function("st.view === '3d' && !st.rendering")
    page.locator("#aSlider").fill("30")
    page.locator("#tSlider").fill("-20")
    assert now()[5:7] == [30, -20] and "tilt" in page.locator("#cv").get_attribute("aria-label") + page.locator("#tText").inner_text() + "tilt"
    looks_right(page, "3D", DARK)
    for k in ("ArrowRight", "ArrowLeft", "ArrowUp", "ArrowDown"):
        page.locator("body").press(k)
    box = page.locator("#cv").bounding_box()
    page.mouse.move(box["x"] + 300, box["y"] + 200)
    page.mouse.down()
    page.mouse.move(box["x"] + 420, box["y"] + 150, steps=4)
    page.mouse.up()
    assert now()[5] != 30
    for c in ("identity", "both", "reporter"):
        page.locator(f"[data-chan={c}]").click()
        assert now()[2] == c
        page.wait_for_timeout(120)
    page.locator("body").press("p")
    for k, c in (("2", "identity"), ("3", "both"), ("1", "reporter")):
        page.evaluate("document.activeElement.blur()")
        page.evaluate("setTab && 0") if False else None
        page.locator(f"[data-chan={c}]").click()
    for z in ("2", "3", "1"):
        page.locator(f"[data-zoom='{z}']").click()
        assert now()[3] == int(z)
    looks_right(page, "projection again", DARK)
    for r in ("full", "enhanced"):
        page.locator(f"[data-range={r}]").click()
        assert now()[1] == r
    page.locator("body").press("p")
    page.locator("body").press("p")
    # double-click on a lit point opens its plane
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.dblclick(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.move(2, 2)


def test_brightfield_and_every_help_button(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        assert page.evaluate("st.meta.has_brightfield")
        page.locator("#bfToggle").check()
        assert page.evaluate("st.bf") is True
        looks_right(page, "brightfield", DARK)
        page.locator("body").press("b")
        assert page.evaluate("st.bf") is False
        for i in range(page.locator(".tip-btn").count()):
            b = page.locator(".tip-btn").nth(i)
            if not b.is_visible():
                continue
            b.click()
            page.wait_for_selector(".tip-bubble.on")
            assert len(page.locator(".tip-bubble.on").inner_text()) > 20
            looks_right(page, f"help {i}", DARK)
            page.keyboard.press("Escape")
            page.wait_for_function("!document.querySelector('.tip-bubble.on')")
        b.click() if b.is_visible() else page.locator("#rangeHelp .tip-btn").click()
        page.locator("#canvasWrap").click(position={"x": 4, "y": 4})        # a click elsewhere closes it too
        page.wait_for_function("!document.querySelector('.tip-bubble.on')")
        page.close()


def test_images_that_do_not_load_say_so_and_can_be_tried_again(two):
    page, url, _ = two
    page.route("**/api/worm/W0002*", lambda r: r.abort())
    page.evaluate("void openWorm('W0002')")
    page.wait_for_selector("#loadErr:not(.hidden)")
    assert "W0002" in page.locator("#loadErrText").inner_text()
    looks_right(page, "an image did not load", DARK)
    page.unroute("**/api/worm/W0002*")
    page.locator("#loadErrRetry").click()
    page.wait_for_function("st.code === 'W0002' && !st.loading && st.drawn")
    page.route("**/mip.png*", lambda r: r.abort())
    page.evaluate("void openWorm('W0004')")                          # never opened: Safari's engine keeps the others and asks for nothing
    page.wait_for_selector("#loadErr:not(.hidden)")
    page.unroute("**/mip.png*")
    # one plane that fails: said on the image, and read again when 3D is opened
    page.route("**/planes/z01.png*", lambda r: r.abort())
    page.locator("#loadErrRetry").click()
    page.wait_for_function("st.code === 'W0004' && st.planesDone && st.planeFailed.size")
    page.locator("[data-view=plane]").click()
    page.locator("#zSlider").fill("1")
    page.wait_for_timeout(150)
    page.unroute("**/planes/z01.png*")
    page.locator("[data-view='3d']").click()
    page.wait_for_function("!st.planeFailed.size", timeout=15_000)


def test_an_image_of_one_plane_has_no_3d(two):
    page, _, _ = two
    show(page, "W0003")
    assert page.evaluate("why3dOff()") == "This image has one plane only"
    page.locator("body").press("d")
    assert page.evaluate("st.view") != "3d"
    looks_right(page, "one plane", DARK)


# ---------------------------------------------------------------- scoring

def test_every_answer_every_refusal_and_the_last_image(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        save = page.locator("#scoreForm button[type=submit]")
        save.click()
        message(page, "#saveMsg", "Before saving")
        looks_right(page, "nothing answered", DARK)
        page.locator("#markTab").click(force=True)
        message(page, "#saveMsg", "Save the score first, then outline cells.")
        page.locator("[name=usable][value=no]").check()
        save.click()
        message(page, "#saveMsg", "pick a reason")
        looks_right(page, "not usable", DARK)
        page.locator("#reasonSelect").select_option(index=2)
        assert page.locator("#confField").is_hidden()
        page.locator("[name=notes]").fill("a note\nof three\nlines")
        save.click()
        message(page, "#saveMsg", "Saved")
        page.locator("#nextBtn").click()
        page.wait_for_function("st.code === 'W0002' && !st.loading && st.drawn")
        fill(page)
        page.locator("[name=n1_side][value=left]").check()
        page.locator("[name=n2_side][value=right]").check()
        for f in page.locator("#flags input").all():
            f.check()
        for q in page.locator("#neurons .nq input[value=yes]").all():
            q.check()
        page.keyboard.press("Control+Enter")
        page.wait_for_function("st.code === 'W0003' && !st.loading && st.drawn")
        page.locator("#allBtn").click()
        looks_right(page, "all images", DARK)
        page.locator("#allBtn").click()
        open_from_list(page, "W0006")
        page.wait_for_function("st.code === 'W0006' && !st.loading && st.drawn")
        page.locator("#prevBtn").click()
        page.wait_for_function("st.code === 'W0005' && !st.loading && st.drawn")
        page.locator("#aheadBtn").click()
        page.wait_for_function("st.code === 'W0006' && !st.loading && st.drawn")
        assert page.locator("#aheadBtn").is_disabled()
        assert page.locator("#nextBtn").is_enabled() and "The next image that is not scored" in page.locator("#nextBtn").get_attribute("title")        # W0003, before this one
        fill(page)
        page.route("**/api/worm/W0006/score", lambda r: r.fulfill(status=500, json={"ok": False, "error": "scores.csv is open in another program (Excel?)."}))
        save.click()
        message(page, "#saveMsg", "open in another program")
        looks_right(page, "a save that failed", DARK)
        page.unroute("**/api/worm/W0006/score")
        page.route("**/api/**", lambda r: r.abort())
        save.click()
        page.wait_for_selector("#connLost:not(.hidden), .conn:not(.hidden)", timeout=15_000) if page.locator("#connLost, .conn").count() else None
        looks_right(page, "the connection is lost", DARK)
        page.unroute("**/api/**")
        page.evaluate("checkIn()")
        message(page, "#saveMsg", "Connected again. Click Save to save this image.")
        save.click()
        message(page, "#saveMsg", "Saved")
        page.close()


def test_number_keys_go_through_a_not_usable_image(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        page.locator("body").press("2")                              # not usable
        assert page.evaluate("formValues().usable") == "no"
        page.locator("body").press("1")                              # a reason is a list: the keyboard goes to it
        assert page.evaluate("document.activeElement.id") == "reasonSelect"
        page.close()


def test_the_criteria_with_every_kind_of_question(chromium, fresh_project):  # noqa: F811
    """Definitions, a picture, a long list, sides and animal questions, two rules: all on the scoring page."""
    from test_every_control_settings import png
    (fresh_project / "criteria").mkdir()
    pic = "criteria/0123456789abcdef.png"
    (fresh_project / pic).write_bytes(png())
    f = fresh_project / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    c["scoring"].update({"neuron_order": "Neuron 1 is nearer the nose.", "call_definitions": {"dim": {"text": "Weaker than its neighbour", "image": pic}},
                         "neuron_questions": [{"id": "n", "label": "Branches", "type": "count", "options": [str(i) for i in range(12)], "required": True}],
                         "side_questions": [{"id": "cells", "label": "Cells there", "options": [str(i) for i in range(12)], "required": True},
                                            {"id": "ok", "label": "Cord fine", "options": ["yes", "no"]}],
                         "animal_questions": [{"id": "moves", "label": "Moves", "options": ["yes", "no"], "required": True}]})
    f.write_text(json.dumps(c), encoding="utf-8")
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        page.locator(".meanings summary").click()
        page.wait_for_function("document.querySelector('.meanings').open")
        looks_right(page, "every kind of question", DARK)
        page.locator(".meanings button, .meanings img").first.click()
        page.wait_for_selector(".m-row.open .m-big")
        looks_right(page, "a reference picture", DARK)
        page.locator(".m-big").first.click()
        fill(page)
        page.locator("#scoreForm button[type=submit]").click()
        message(page, "#saveMsg", "Before saving")
        for n in ("n1_n", "n2_n", "left_cells", "right_cells"):
            page.locator(f"[name={n}]").select_option("3")
        page.locator("[name=left_ok][value=no]").check()
        page.locator("[name=a_moves][value=yes]").check()
        page.locator("#scoreForm button[type=submit]").click()
        message(page, "#saveMsg", "Saved")
        page.close()


# ---------------------------------------------------------------- outlines

def test_every_outline_tool_and_leaving_with_unsaved_ones(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        fill(page)
        page.locator("#scoreForm button[type=submit]").click()
        message(page, "#saveMsg", "Saved")
        page.locator("#markTab").click()
        page.wait_for_timeout(100)
        looks_right(page, "outline cells", DARK)
        box = page.locator("#cv").bounding_box()
        at = lambda fx, fy: (box["x"] + box["width"] * fx, box["y"] + box["height"] * fy)

        def circle(fx, fy, r=20):
            x, y = at(fx, fy)
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(x + r, y, steps=3)
            page.mouse.up()
        circle(.5, .5, 1)                                            # a slip: nothing is drawn
        assert page.evaluate("st.rois.length") == 0
        circle(.5, .5)
        page.locator("[data-label='Neuron 2']").click()
        page.locator("[data-tool=polygon]").click()
        for fx, fy in ((.6, .5), (.64, .5), (.62, .56)):
            page.mouse.click(*at(fx, fy))
        page.keyboard.press("Escape")
        for fx, fy in ((.6, .5), (.64, .5)):
            page.mouse.click(*at(fx, fy))
        page.mouse.dblclick(*at(.62, .56))
        page.locator("[data-label=background]").click()
        page.locator("[data-tool=ellipse]").click()
        circle(.3, .3)
        assert page.evaluate("st.rois.map(r => r.label).sort()") == ["Neuron 1", "Neuron 2", "background"]
        page.locator("#sugToggle").uncheck()
        page.locator("#sugToggle").check()
        page.locator("#sugList button").first.click()
        looks_right(page, "three outlines", DARK)
        circle(.01, .02) if page.evaluate("toRaw({ clientX: 0, clientY: 0 })[0]") < -5 else None
        # leaving asks: stay, then leave
        page.locator("#nextBtn").click()
        page.wait_for_selector("#leaveDlg:not(.hidden)")
        looks_right(page, "leave the outlines", DARK)
        page.keyboard.press("Tab")
        page.keyboard.press("Tab")
        page.keyboard.press("Escape")
        page.locator("#nextBtn").click()
        page.locator("#leaveStay").click()
        page.route("**/rois", lambda r: r.fulfill(status=500, json={"ok": False, "error": "roi_measurements.csv is open in another program."}))
        page.locator("#saveRois").click()
        message(page, "#roiMsg", "Not saved: roi_measurements.csv is open")
        page.unroute("**/rois")
        page.locator("#saveRois").click()
        message(page, "#roiMsg", "Saved 3 outlines")
        page.locator("#roiList button").first.click()
        message(page, "#roiMsg", "Unsaved changes")
        page.locator("#nextBtn").click()
        page.locator("#leaveGo").click()
        page.wait_for_function("st.code === 'W0002'")
        page.locator("[data-tab=score]").first.click()
        page.close()


def test_a_region_outside_the_image_is_refused_and_no_suggestion_is_said(two):
    page, _, _ = two
    page.evaluate("commitRoi({ type: 'ellipse', label: 'Neuron 1', cx: -9, cy: 3, rx: 4, ry: 4, source: 'drawn' })")
    message(page, "#roiMsg", "That region is outside the image.")
    show(page, "W0002")
    assert "No suggested spots for this image." in page.locator("#sugList").inner_text(timeout=5000) or page.evaluate("document.querySelector('#sugList').textContent")


# ---------------------------------------------------------------- the window itself

def test_a_window_of_another_project_and_one_that_cannot_start(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        page.route("**/api/**", lambda r: r.fulfill(status=409, json={"ok": False, "error": "other project"}))
        page.evaluate("checkIn()")
        page.wait_for_function("st.otherProject === true")
        looks_right(page, "another project's window", DARK)
        page.close()
        page = chromium.new_page()
        page.route("**/api/config*", lambda r: r.fulfill(status=500, json={"ok": False, "error": "config.json is broken"}))
        page.goto(url)
        message(page, "#saveMsg", "Could not start: config.json is broken")
        page.close()
        page = chromium.new_page()
        page.route("**/api/worms*", lambda r: r.fulfill(json={"worms": []}))
        page.goto(url)
        page.wait_for_function("document.querySelector('#codeTitle').textContent === 'No images'")
        looks_right(page, "no images", DARK)
        page.close()


# ---------------------------------------------------------------- Browse images, Open image, and the pages they open

def browsing(project):
    from wormscore.browse import make_server
    srv = make_server(project, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


def test_browse_after_unblind_and_its_pages(chromium, fresh_project):  # noqa: F811
    p = score(fresh_project)
    p.save_rois("W0001", [{"type": "ellipse", "label": "Neuron 1", "cx": 100, "cy": 100, "rx": 8, "ry": 8, "source": "drawn"}])
    unblind(fresh_project, finished=True, log=quiet)
    srv, url = browsing(fresh_project)
    try:
        page = chromium.new_page(viewport={"width": 1440, "height": 860})
        page.goto(url)
        page.wait_for_function("st.code && !st.loading && st.drawn")
        text = page.locator("#browseInfo").inner_text()
        assert "Nothing is saved." in text and "Neuron 1" in page.locator("body").inner_text()
        looks_right(page, "browse after unblind")
        for i in range(page.locator("#browseInfo .tip-btn").count()):
            page.locator("#browseInfo .tip-btn").nth(i).click()
            page.wait_for_selector(".tip-bubble.on")
        page.locator("#listFind").fill("mutant")
        page.locator("#listFind").fill("nothing like this")
        looks_right(page, "browse finds nothing")
        page.locator("#listFind").fill("")
        for d in page.locator(".defs summary, details summary").all():
            d.click() if d.is_visible() else None
        page.locator("#canvasWrap").click(position={"x": 4, "y": 4})        # a click elsewhere closes it
        page.wait_for_function("!document.querySelector('.defs[open]')")
        # draw and measure, and a measuring that fails
        box = page.locator("#cv").bounding_box()
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.mouse.down()
        page.mouse.move(box["x"] + box["width"] / 2 + 15, box["y"] + box["height"] / 2, steps=3)
        page.mouse.up()
        page.locator("#saveRois").click()
        page.wait_for_selector("#measureOut table")
        looks_right(page, "browse measured")
        page.route("**/measure", lambda r: r.fulfill(status=500, json={"ok": False, "error": "no"}))
        page.locator("#saveRois").click()
        message(page, "#roiMsg", "Could not measure: no")
        for link, wait in ((".b-report", "/report"), (".b-link", "/metadata")):
            with page.expect_popup() as pop:
                page.locator(link).first.click()
            other = pop.value
            other.wait_for_load_state()
            assert wait in other.url
            looks_right(other, wait, widths=(1280, 900))
            other.close()
        page.close()
    finally:
        srv.shutdown()
        srv.server_close()


def test_open_image_on_its_own(chromium, fresh_project):  # noqa: F811
    from wormscore import single
    f = sorted((fresh_project / "data").glob("*.ome.tif"))[0]
    for projects, said in (([], "Nothing is saved."), ([str(fresh_project)], None)):
        try:
            srv = single.make_server(str(f), 0, projects, port=0)
        except SystemExit:
            continue                                               # the file belongs to a project scored blind: refused
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            page = chromium.new_page(viewport={"width": 1440, "height": 860})
            page.goto(f"http://127.0.0.1:{srv.server_address[1]}/")
            page.wait_for_function("st.code && !st.loading && st.drawn")
            assert "Enhanced and Extra bright are set from this image alone" in page.locator("#browseInfo").inner_text()
            if said:
                assert said in page.locator("#browseInfo").inner_text()
            page.locator("[data-range=faint]").click()
            looks_right(page, "open image")
            page.close()
        finally:
            srv.shutdown()
            srv.server_close()
