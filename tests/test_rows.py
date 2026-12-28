"""The short lists whose order counts (neurons, calls, levels, questions, genotype rules): six dots in front of a row are dragged, or pressed for a menu,
or moved with the arrow keys."""
import json

import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import SHOTS, looks_right, move, photograph, walk_desk  # noqa: E402, F401
from test_every_control_settings import cfg, save, settings  # noqa: E402, F401
from test_production_pass import score  # noqa: E402
from test_review_part3_page import chromium  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401

CALLS = "() => [...document.querySelectorAll('[data-list=calls] > [data-row]')].map(r => [r.querySelector('.it-name').value, r.querySelector('textarea').value, r.querySelector('[type=checkbox]').checked])"
FOCUS = "document.activeElement.getAttribute('aria-label')"


def names(page):
    return [c[0] for c in page.evaluate(CALLS)]


def middle(page, what):
    dots = page.get_by_label(f"Move {what}", exact=True)
    dots.scroll_into_view_if_needed()
    b = dots.bounding_box()
    return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2


def test_a_row_is_dragged_and_takes_everything_with_it(settings):  # noqa: F811
    desk, go = settings
    page = go("form")
    page.get_by_label("Call 2: definition").fill("half as bright")
    page.get_by_label("Call 2 counts as a defect").uncheck()
    assert page.evaluate(CALLS) == [["normal", "", False], ["dim", "half as bright", False], ["missing", "", True]]
    x, y = middle(page, "call 2")
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y + 3)
    assert page.locator(".held").count() == 0                              # a hand that trembles moves nothing
    page.mouse.move(x + 40, y + 50, steps=6)
    assert page.locator(".held").count() == 1 and names(page) == ["normal", "dim", "missing"]
    page.wait_for_timeout(160)
    if SHOTS:
        photograph(page, "a call being dragged", "dark", 1440)             # it lies over the others on purpose, so it is only looked at
    page.mouse.up()
    assert page.evaluate(CALLS) == [["normal", "", False], ["missing", "", True], ["dim", "half as bright", False]]
    assert page.evaluate(FOCUS) == "Move call 3" and page.locator(".held, .moving, .dragging, .move-menu").count() == 0
    # to the top, further than the list is long
    x, y = middle(page, "call 3")
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y - 400, steps=10)
    page.mouse.up()
    assert names(page) == ["dim", "normal", "missing"]
    # Escape puts a row back where it was, and so does a press that goes nowhere
    x, y = middle(page, "call 1")
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y + 60, steps=5)
    page.keyboard.press("Escape")
    page.mouse.move(x, y + 90)
    page.mouse.up()
    assert names(page) == ["dim", "normal", "missing"] and page.locator(".held, .moving, .dragging").count() == 0 and page.locator(".sf").count() == 1
    page.keyboard.press("Escape") if page.locator(".move-menu").count() else None
    # the system takes the pointer away in the middle of it (a touch that becomes a scroll): the row goes back too
    x, y = middle(page, "call 1")
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y + 60, steps=5)
    assert page.locator(".held").count() == 1
    page.get_by_label("Move call 1", exact=True).evaluate("e => e.dispatchEvent(new PointerEvent('pointercancel', { bubbles: true }))")
    assert names(page) == ["dim", "normal", "missing"] and page.locator(".held, .moving, .dragging").count() == 0
    page.mouse.up()
    page.keyboard.press("Escape") if page.locator(".move-menu").count() else None
    save(page)
    c = cfg(desk.project)["scoring"]
    assert c["calls"] == ["dim", "normal", "missing"] and c["defect_calls"] == ["missing"] and c["call_definitions"]["dim"]["text"] == "half as bright"


def test_nobody_has_to_drag(settings):  # noqa: F811
    desk, go = settings
    page = go("form")
    dots = page.get_by_label("Move call 1", exact=True)
    dots.click()
    menu = page.get_by_role("menu")
    looks_right(page, "the menu of a row")
    assert menu.get_by_role("menuitem", name="Move up").is_disabled() and page.evaluate("document.activeElement.textContent") == "Move down"
    page.keyboard.press("Escape")
    assert menu.count() == 0 and page.evaluate(FOCUS) == "Move call 1" and page.locator(".sf").count() == 1          # the page itself stays
    dots.click()
    page.get_by_text("Extra questions").first.click()                      # a press beside it closes it
    assert menu.count() == 0
    dots.click()
    page.locator(".main").evaluate("e => e.dispatchEvent(new Event('scroll'))")          # the end of a scroll from before: the row did not move
    assert menu.count() == 1
    page.locator(".main").evaluate("e => e.scrollBy(0, 30)")
    page.wait_for_function("!document.querySelector('.move-menu')")
    # a name was typed just before: the page is drawn anew under the menu, and Escape goes back to the same dots
    page.get_by_label("Call 1", exact=True).click()
    page.keyboard.press("End")
    page.keyboard.type("!")
    page.get_by_label("Move call 1", exact=True).click()
    page.wait_for_timeout(120)
    assert menu.count() == 1
    page.keyboard.press("Escape")
    assert page.evaluate(FOCUS) == "Move call 1"
    page.get_by_label("Call 1", exact=True).fill("normal")
    move(page, "call 1", "down")
    assert names(page) == ["dim", "normal", "missing"] and page.evaluate(FOCUS) == "Move call 2"
    page.keyboard.press("Enter")                                           # with the keyboard alone: the menu, its arrows, a choice
    page.keyboard.press("ArrowDown")
    assert page.evaluate("document.activeElement.textContent") == "Move down"
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    assert names(page) == ["normal", "dim", "missing"]
    page.keyboard.press("ArrowUp")                                         # the first row stays
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    assert names(page) == ["dim", "missing", "normal"] and page.evaluate(FOCUS) == "Move call 3"
    page.wait_for_function("document.querySelector('#said')?.textContent === 'Now 3 of 3.'")
    # at the lower edge of the window it opens above its row; the arrows go round in it
    page.set_viewport_size({"width": 1280, "height": 420})
    dots = page.locator(".grip[aria-label='Move call 2']")
    dots.evaluate("e => e.scrollIntoView({ block: 'end' })")
    page.evaluate("""() => { const d = document.querySelector(".grip[aria-label='Move call 2']").getBoundingClientRect();
        document.querySelector(".main").scrollBy(0, d.bottom - document.querySelector(".ps-foot").getBoundingClientRect().top - 8); }""")          # half behind Cancel and Save
    page.wait_for_timeout(120)
    dots.focus()
    page.keyboard.press("Enter")
    m, d = menu.bounding_box(), dots.bounding_box()
    assert m["y"] + m["height"] <= d["y"] and m["y"] >= 0, (m, d)
    for text in ("Move down", "Move up"):
        page.keyboard.press("ArrowUp")
        assert page.evaluate("document.activeElement.textContent") == text
    page.keyboard.press("Tab")
    assert menu.count() == 0
    page.set_viewport_size({"width": 1440, "height": 790})
    # one neuron has no order
    page.get_by_label("Remove neuron 2").click()
    assert page.get_by_label("Move neuron 1", exact=True).count() == 0 and page.get_by_label("Remove neuron 1").is_disabled()


def test_a_long_text_opens_over_the_rows_and_closes_again(settings):  # noqa: F811
    """"When u type a lot it looks kinda weird": one tall box stood beside small ones."""
    desk, go = settings
    page = go("form")
    box = page.get_by_label("Call 2: definition")
    rows = lambda: page.evaluate("[...document.querySelectorAll('[data-list=calls] > [data-row]')].map(r => [r.offsetTop, r.offsetHeight])")
    still = rows()
    assert {h for _, h in still} == {36} and box.bounding_box()["height"] == 36
    box.click()
    page.keyboard.type("You can still see the cell body,")
    page.keyboard.press("Enter")                                           # no second line
    page.keyboard.type(" but it is less than half as bright as a normal cell and you have to look for it.")
    said = "You can still see the cell body, but it is less than half as bright as a normal cell and you have to look for it."
    assert box.input_value() == said and box.bounding_box()["height"] > 50 and rows() == still          # all of it is seen, and nothing moved
    assert page.evaluate("(() => { const t = document.querySelector('[aria-label=\"Call 2: definition\"]'); return t.scrollHeight <= t.clientHeight + 1; })()")
    if SHOTS:
        photograph(page, "a long text while it is written", "dark", 1440)
    page.get_by_label("Call 1", exact=True).click()
    line = page.locator("[aria-label='Call 2: definition'] + .it-line")
    assert box.bounding_box()["height"] == 36 and rows() == still and line.inner_text() == said and box.get_attribute("title") == said
    assert line.evaluate("e => e.scrollWidth > e.clientWidth && getComputedStyle(e).textOverflow") == "ellipsis"
    page.get_by_label("Call 3: definition").evaluate("(e, t) => { e.value = t; e.dispatchEvent(new Event('input')); }", "nothing\n  there")
    assert page.get_by_label("Call 3: definition").input_value() == "nothing there"
    assert "less than half as bright" in page.locator(".sf-prev").inner_text()
    looks_right(page, "calls with their words", widths=(1280, 960, 700))
    page.get_by_role("button", name="Add call").click()                    # at the end, and the keyboard is in its name
    assert page.evaluate(FOCUS) == "Call 4" and names(page) == ["normal", "dim", "missing", ""]
    page.keyboard.type("moved")
    save(page)
    assert cfg(desk.project)["scoring"]["calls"] == ["normal", "dim", "missing", "moved"]


def test_the_cursor_stays_when_a_name_was_just_typed(settings):  # noqa: F811
    """After a level of a scale was named, a click or Tab into its description lost the cursor, and what was typed next was gone."""
    desk, go = settings
    page = go("form")
    page.get_by_role("button", name="Add question").click()
    n = page.locator(".sf-q").count()
    page.keyboard.type("How long is the dendrite?")
    q = page.locator(".sf-q").last
    q.get_by_label("Scale").check()
    words = {}
    for k, (name, looks) in enumerate((("full", "reaches the nose"), ("short", "ends before the nerve ring"), ("none", "nothing there")), start=1):
        q.get_by_label(f"Question {n}: level {k}").fill("")
        page.keyboard.type(name)
        if k % 2:
            page.keyboard.press("Tab")
        else:
            q.get_by_label(f"Question {n}, level {k}: definition").click()
        page.wait_for_timeout(120)
        page.keyboard.type(looks)
        words[name] = {"text": looks}
    q.get_by_label("Choice").check()                                       # the same with answers in one line
    q.get_by_label(f"Question {n}: answers").fill("whole, short, none")
    page.keyboard.press("Tab")
    page.wait_for_timeout(120)
    page.keyboard.type(", as in the wild type")
    assert q.get_by_label(f"Question {n}, answer 1: definition").input_value() == "reaches the nose, as in the wild type"
    save(page)
    asked = cfg(desk.project)["scoring"]["neuron_questions"][-1]
    assert asked["options"][:3] == ["whole", "short", "none"] and asked["definitions"] == {**{k: v for k, v in words.items() if k != "full"}, "whole": {"text": "reaches the nose, as in the wild type"}}


def test_a_double_click_on_an_x_removes_one_row(settings):  # noqa: F811
    desk, go = settings
    page = go("form")
    for name in ("moved", "unsure"):
        page.get_by_role("button", name="Add call").click()
        page.keyboard.type(name)
    assert names(page) == ["normal", "dim", "missing", "moved", "unsure"]
    assert [c[2] for c in page.evaluate(CALLS)] == [False, True, True, False, False]          # a new one counts as nothing until somebody ticks it
    x = page.get_by_label("Remove call 2", exact=True)
    x.scroll_into_view_if_needed()
    b = x.bounding_box()
    page.mouse.dblclick(b["x"] + 14, b["y"] + 14)
    assert names(page) == ["normal", "missing", "moved", "unsure"]
    page.wait_for_timeout(500)
    page.mouse.click(b["x"] + 14, b["y"] + 14)                              # and a second, meant one works
    assert names(page) == ["normal", "moved", "unsure"]


def test_genotype_rules_and_a_locked_form(settings):  # noqa: F811
    desk, go = settings
    page = go()
    first = lambda: page.locator(".ps .rules").first.locator("[aria-label^='Pattern']").evaluate_all("xs => xs.map(x => x.value)")
    assert first() == ["*control*", "*mutant*"]
    x, y = middle(page, "rule 1")
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y + 44, steps=6)
    page.mouse.up()
    assert first() == ["*mutant*", "*control*"]
    move(page, "rule 2", "up")
    assert first() == ["*control*", "*mutant*"]
    looks_right(page, "genotype rules with their dots", widths=(1280, 960, 700))
    page.get_by_label("Remove rule 2").click()
    assert page.locator(".ps .rules .grip").count() == 0
    # locked: nothing to move, to remove or to add
    page.evaluate("st.dirty = false")
    c = cfg(desk.project)
    c["scoring"]["call_definitions"] = {"dim": {"text": "You can still see the cell body, but it is less than half as bright as a normal cell and you have to look for it."}}
    (desk.project / "config.json").write_text(json.dumps(c), encoding="utf-8")
    score(desk.project)
    page.reload()
    page.wait_for_selector(".steps")
    page = go("form")
    assert page.locator(".sf .grip, .sf .it-x, .sf .btn.add").count() == 0 and page.get_by_label("Call 1", exact=True).is_disabled()
    # a long text of a locked call: its line covers the whole box, in the box's colour (letters stood behind the "...")
    line = page.locator("[aria-label='Call 2: definition'] + .it-line")
    assert line.evaluate("""e => { const r = e.getBoundingClientRect(), b = e.previousElementSibling.getBoundingClientRect(); const page = getComputedStyle(document.body).backgroundColor;
        return [Math.round(r.left - b.left), Math.round(b.right - r.right), getComputedStyle(e).backgroundColor === page, e.scrollWidth > e.clientWidth]; }""") == [1, 1, True, True]
    looks_right(page, "locked criteria with columns")


def test_the_page_goes_along_when_a_row_is_dragged_past_its_edge(settings):  # noqa: F811
    desk, go = settings
    c = cfg(desk.project)
    c["scoring"]["calls"] = [f"call {i}" for i in range(1, 9)]
    (desk.project / "config.json").write_text(json.dumps(c), encoding="utf-8")
    page = go("form")
    page.set_viewport_size({"width": 1280, "height": 420})
    page.get_by_label("Move call 1", exact=True).evaluate("e => e.scrollIntoView({ block: 'center' })")
    x, y = middle(page, "call 1")
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, 420 - 80, steps=6)                                  # beside Cancel and Save, where the page goes on
    page.wait_for_timeout(1500)
    page.mouse.move(x, 420 - 82)
    page.mouse.up()
    assert names(page)[-1] == "call 1" and names(page)[0] == "call 2"


def test_answers_and_levels_have_pictures_and_question_marks(settings):  # noqa: F811
    """Only a call's picture was ever opened by a test; an answer's and a level's window has its name from another place."""
    from test_every_control_settings import png
    desk, go = settings
    page = go("form")
    for kind, options in (("Choice", "straight, normal"), ("Scale", None)):
        page.get_by_role("button", name="Add question").click()
        n = page.locator(".sf-q").count()
        page.keyboard.type(f"Dendrite, {kind}")
        page.locator(".sf-q").last.get_by_label(kind).check()
        if options:
            page.get_by_label(f"Question {n}: answers").fill(options)
            page.keyboard.press("Tab")
            what, name = f"Question {n}, answer 2", "normal"
        else:
            what, name = f"Question {n}, level 1", "normal"
            page.get_by_label(f"Question {n}: level 1").fill(name)
            page.keyboard.press("Tab")
        page.wait_for_timeout(120)
        with page.expect_file_chooser() as fc:
            page.get_by_label(f"Add a reference image for {what}").click()
        fc.value.set_files({"name": "a.png", "mimeType": "image/png", "buffer": png()})
        page.get_by_label(f"Show the reference image for {what}").click()
        page.wait_for_selector("#modal:not([hidden])")
        assert page.locator("#modal h2, #modal h3").first.inner_text() == name
        page.keyboard.press("Escape")
    for name in ("What is the kind of answer?", "What is the primary outcome?"):
        page.get_by_label(name).first.scroll_into_view_if_needed()
        page.wait_for_timeout(80)                                          # its text closes when the page is scrolled
        page.get_by_label(name).first.click()
        page.wait_for_selector(".tip-bubble.on")
        assert len(page.locator(".tip-bubble.on").inner_text()) > 40
        page.keyboard.press("Escape")
