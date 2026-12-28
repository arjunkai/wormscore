"""Small repairs to the scoring page, found by using it from the first image to the last."""
import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import looks_right, open_from_list  # noqa: E402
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
        assert page.get_by_role("button", name="Outline cells (optional) unsaved").bounding_box()["height"] == one_line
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


def at(page, code):
    page.wait_for_function("c => st.code === c && !st.loading && st.drawn", arg=code)


def outline(page, x=60):
    page.evaluate("x => commitRoi({ type: 'ellipse', label: 'Neuron 1', source: 'drawn', cx: x, cy: 60, rx: 6, ry: 6 })", x)


def test_ctrl_enter_pressed_twice_goes_to_the_next_image(chromium, fresh_project):  # noqa: F811
    """The second press, while the first one saved, took back that the next image should open."""
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        fill(page)
        held = []
        page.route("**/score", lambda r: held.append(r))
        page.keyboard.press("Control+Enter")
        page.wait_for_function("st.saving")
        page.keyboard.press("Control+Enter")
        page.wait_for_timeout(100)
        assert len(held) == 1                                            # one save for the two presses
        held.pop().continue_()
        at(page, "W0002")
        assert page.evaluate("st.tab") == "score" and list(srv.project.load("scores.json", {})) == ["W0001"]
        page.close()


def test_ctrl_enter_on_the_outline_tab_saves_and_goes_on(chromium, fresh_project):  # noqa: F811
    """The line under the picture offers "Ctrl+Enter save and next" there too, and it did nothing."""
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        kept = lambda name, code: srv.project.load(name, {}).get(code)
        fill(page)
        save_score(page)
        page.keyboard.press("Control+Enter")                             # nothing left to save
        at(page, "W0002")
        fill(page)
        save_score(page)
        outline(page)
        page.keyboard.press("Control+Enter")
        at(page, "W0003")
        assert [r["label"] for r in kept("rois.json", "W0002")] == ["Neuron 1"]
        # an answer changed on the other tab is saved with it
        fill(page)
        save_score(page)
        tab(page, "score")
        page.locator("[name=n1_call][value=missing]").check()
        tab(page, "mark")
        outline(page)
        page.keyboard.press("Control+Enter")
        at(page, "W0004")
        assert kept("scores.json", "W0003")["n1_call"] == "missing" and len(kept("rois.json", "W0003")) == 1
        # while the outlines are being saved, and when they cannot be saved
        fill(page)
        save_score(page)
        outline(page)
        held = []
        page.route("**/rois", lambda r: held.append(r))
        page.locator(OUTLINES).click()
        page.wait_for_function("!!st.roisSaving")
        page.keyboard.press("Control+Enter")
        page.wait_for_timeout(100)
        assert page.evaluate("st.code") == "W0004" and len(held) == 1
        held.pop().fulfill(status=500, json={"ok": False, "error": "roi_measurements.csv is open in another program (Excel?)."})
        page.wait_for_function("document.querySelector('#roiMsg').textContent.startsWith('Not saved: ')")
        page.wait_for_timeout(100)
        assert page.evaluate("st.code") == "W0004" and green(page) == [OUTLINES]
        page.unroute("**/rois")
        page.keyboard.press("Control+Enter")
        at(page, "W0005")
        assert len(kept("rois.json", "W0004")) == 1
        page.close()


def test_ctrl_enter_waits_for_a_cell_that_was_clicked(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        fill(page)
        save_score(page)
        page.locator("[data-tool=cell]").click()
        held = []
        page.route("**/cell", lambda r: held.append(r))
        middle = page.evaluate("() => { const r = cv.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
        for region in (None, {"type": "polygon", "points": [[50, 50], [62, 50], [62, 62], [50, 62]], "source": "click"}):
            page.mouse.click(*middle)
            page.wait_for_function("!!st.finding")
            page.keyboard.press("Control+Enter")
            page.wait_for_timeout(100)
            assert page.evaluate("st.code") == "W0001" and len(held) == 1
            held.pop().fulfill(json={"ok": True, "region": region})
            if not region:                       # nothing was found: it stays and says so, and saves nothing
                page.wait_for_function("document.querySelector('#roiMsg').textContent.startsWith('No cell stands out there.')")
                page.wait_for_timeout(200)
                assert page.evaluate("st.code") == "W0001" and srv.project.load("rois.json", {}) == {}
        at(page, "W0002")
        assert [r["source"] for r in srv.project.load("rois.json", {})["W0001"]] == ["click"]
        page.close()


def test_ctrl_enter_on_the_outline_tab_after_the_last_image(chromium, fresh_project):  # noqa: F811
    score_as_seen(fresh_project)
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        tab(page, "mark")
        page.keyboard.press("Control+Enter")
        page.wait_for_function("document.querySelector('#roiMsg').textContent === 'Every image is scored.'")
        assert page.evaluate("st.code") == "W0001"
        page.close()


def test_reconnecting_goes_when_the_connection_is_back(chromium, fresh_project):  # noqa: F811
    """It stayed for up to 20 s, until the page's own next check, also after a score had been saved."""
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        up = lambda: page.locator("#conn").is_visible()
        lost = lambda route: route.abort("connectionrefused")
        # one request fails and the next answers: here the score is saved
        fill(page)
        page.wait_for_timeout(900)                                       # (the copy of the answers has been sent)
        page.route("**/score", lost)
        page.locator(SAVE).click()
        page.wait_for_function("document.querySelector('#saveMsg').textContent.startsWith('Not saved: lost connection')")
        assert up() and "Reconnecting to wormscore..." in page.locator("#connText").inner_text()
        page.unroute("**/score")
        page.locator(SAVE).click()
        page.wait_for_function("document.querySelector('#saveMsg').textContent.startsWith('Saved ')")
        assert not up() and list(srv.project.load("scores.json", {})) == ["W0001"]
        # nothing else is asked: the page looks again by itself within 2 s, and goes on doing so while there is no answer
        page.locator("#nextBtn").click()
        page.wait_for_function("st.code === 'W0002' && !st.loading")
        page.wait_for_timeout(500)
        page.route("**/api/**", lost)
        page.evaluate("api('/api/worms').catch(() => 0)")
        page.wait_for_function("!document.querySelector('#conn').classList.contains('hidden')")
        page.wait_for_timeout(3000)
        assert up()
        page.unroute("**/api/**")
        page.wait_for_function("document.querySelector('#conn').classList.contains('hidden')", timeout=3500)
        page.close()


def boxes(page):
    return page.evaluate("""() => { const b = s => { const r = document.querySelector(s).getBoundingClientRect(); return { left: r.left, top: r.top, right: r.right, width: r.width, height: r.height }; };
      return { area: b('#canvasWrap'), panel: b('#panel'), picture: st.meta.width * st.geom.s * cv.getBoundingClientRect().width / cv.width }; }""")


def test_the_picture_has_room_at_200_percent(chromium, fresh_project):  # noqa: F811
    """A laptop's 1440 x 900 at 200% is 720 x 450, and less with a browser's own bars: the picture was a stamp above the answers."""
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        for (w, h), least in (((720, 450), 160), ((720, 380), 160), ((800, 600), 200), ((640, 400), 120)):
            page.set_viewport_size({"width": w, "height": h})
            page.wait_for_function("([w, h]) => innerWidth === w && innerHeight === h && st.geom", arg=[w, h])
            page.wait_for_timeout(120)
            b = boxes(page)
            assert b["picture"] >= least and b["panel"]["left"] >= b["area"]["right"] - 1 and b["panel"]["top"] <= b["area"]["top"], (w, h, b)
            looks_right(page, f"scoring at {w} x {h}")
        # an image is scored in it from the first question to the next image, and the plane slider is there when it does something
        page.set_viewport_size({"width": 720, "height": 450})
        assert not page.locator("#zSlider").is_visible() and not page.locator("#keysText").is_visible()
        page.locator("[data-view=plane]").click()
        assert page.locator("#zSlider").is_visible()
        page.locator("[data-view=mip]").click()
        fill(page)
        save_score(page)
        page.locator(NEXT).click()
        page.wait_for_function("st.code === 'W0002' && !st.loading")
        # a tall window has the answers under the image, as before, and one of a usual size beside it
        page.set_viewport_size({"width": 720, "height": 800})
        page.wait_for_timeout(120)
        b = boxes(page)
        assert b["panel"]["top"] > b["area"]["top"] + b["area"]["height"] and b["panel"]["width"] == 720
        page.set_viewport_size({"width": 1440, "height": 830})
        page.wait_for_timeout(120)
        b = boxes(page)
        assert (b["panel"]["width"], b["area"]["left"], b["area"]["width"]) == (400, 0, 1040)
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
            open_from_list(page, code)
            page.wait_for_function("c => st.code === c && !st.loading", arg=code)
            assert page.evaluate("st.tab") == "mark"
            tab(page, "score")
            assert high() == height, code
            tab(page, "mark")
        page.close()


COVERED = """() => [...document.querySelectorAll('#scoreForm .opt-k')].filter(k => k.checkVisibility({ visibilityProperty: true })).map(k => {
  const a = k.getBoundingClientRect(), words = [...k.parentElement.childNodes].filter(n => n.nodeType === 3 && n.data.trim()).map(n => { const r = document.createRange(); r.selectNodeContents(n); return r.getBoundingClientRect(); });
  return words.some(b => a.left < b.right + 1 && a.right > b.left - 1 && a.top < b.bottom - 3 && a.bottom > b.top + 3); })"""


def test_number_keys_show_only_while_the_keyboard_is_used(chromium, fresh_project):  # noqa: F811
    """After a click on an answer the numbers stood on its row, touching the words, and nobody knew what they were."""
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        for sel in ("[name=usable][value=yes]", "[name=n1_call][value=normal]"):
            page.locator(f"label:has({sel})").click()
            assert page.locator(sel).is_checked() and page.evaluate(COVERED) == []
        looks_right(page, "an answer clicked", widths=(1400, 1000))
        for rows in range(1, 6):                                      # a number answers and goes on to the next question
            page.keyboard.press("1")
            shown = page.evaluate(COVERED)
            assert not any(shown) and len(shown) in (0, 2, 3), rows    # none where the answers are numbers themselves
        page.locator("[name=n1_call][value=dim]").focus()
        assert page.evaluate(COVERED) == [False] * 3
        looks_right(page, "the number keys", widths=(1400, 1000))
        page.locator("label:has([name=n1_call][value=missing])").click()
        assert page.evaluate(COVERED) == []
        page.close()
