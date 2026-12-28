"""What the look of 27 December 2026 added and no other test pressed or showed: small buttons, rare sentences, and what happens when the app does not
answer one of them."""
import json

import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import looks_right, walk_desk  # noqa: E402, F401
from test_every_control_home import open_home  # noqa: E402
from test_every_control_scoring import DARK  # noqa: E402
from test_every_control_settings import cfg, save, settings  # noqa: E402, F401
from test_production_pass import score  # noqa: E402
from test_review_part3_page import chromium, opened, serving  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401
from test_truthful_home_page import shown_with  # noqa: E402

from wormscore.browse import make_server as browse_server  # noqa: E402
from wormscore.pipeline import read_csv  # noqa: E402
from wormscore.server import Project  # noqa: E402
from wormscore.unblind import unblind  # noqa: E402

quiet = lambda *a, **k: None


def test_the_results_on_the_page_to_their_last_button(chromium, walk_desk):  # noqa: F811
    desk = walk_desk
    score(desk.project)
    unblind(desk.project, finished=True, log=quiet)
    page = open_home(chromium, desk)
    page.wait_for_selector(".results-card")
    text = page.locator(".r-text")
    more = page.locator("[data-k=methods-more]")
    low = text.bounding_box()["height"]
    more.click()
    assert more.inner_text() == "Show less" and text.bounding_box()["height"] > low and more.get_attribute("aria-expanded") == "true"
    page.evaluate("st.pageKey = ''; refresh(true)")                        # it stays open when the page is drawn again
    page.wait_for_timeout(150)
    assert more.inner_text() == "Show less"
    more.click()
    assert more.inner_text() == "Show all of it" and text.bounding_box()["height"] == low
    # images that were moved to another group, more than the line has room for
    codes = [f"W{i:04d}" for i in range(1, 8)]
    assert "The genotype of 7 images was changed after scoring began: W0001, W0002, W0003, W0004, W0005 and 2 more. summary.txt says when and why." \
        in shown_with(page, regrouped=codes)
    # the calls of two microscopes, each named
    rows = [{"system": s, "genotype": g, "counts": [4, 1, 1]} for s in ("LSM 980", "SP8") for g in ("control", "mutant")]
    assert shown_with(page, calls={"names": ["normal", "dim", "missing"], "rows": rows}).count("SP8") >= 2
    page.locator("[data-k=results-top]").click()
    page.wait_for_timeout(200)
    page.locator(".stat [data-k=step4]").click()
    page.wait_for_selector("#modal:not([hidden])")
    page.keyboard.press("Escape")
    page.close()


def test_what_the_rules_make_of_the_images_in_rare_cases(settings):  # noqa: F811
    desk, go = settings
    page = go()
    said = lambda pv, src="{ path: 'C:/x', genotypes: [], default_genotype: '' }": page.evaluate(
        f"pv => {{ const d = document.createElement('div'); d.append(...previewText(pv, true, {src})[1].filter(Boolean)); return d.textContent; }}", pv)
    assert "Not scanned with these settings yet. Save, then run Scan data to see how the rules sort the images." in said({"folder_found": True, "images": None, "genotypes": {}})
    many = said({"folder_found": True, "images": None, "files": 5000, "more": True, "genotypes": {"control": 2500, "UNKNOWN": 2500}})
    assert "At least 5,000 files, by their names. Not scanned with these settings yet." in many and "2500 match no rule." in many
    assert "2 match no rule" in said({"folder_found": True, "images": 2, "genotypes": {"UNKNOWN": 2}}, "{ path: 'C:/x', genotypes: [], default_genotype: '  ' }")
    # hidden repeats: one of a few buttons
    page.locator("#psRepeats label").nth(1).click()
    assert page.locator("#psRepeats input").nth(1).is_checked()
    looks_right(page, "hidden repeats chosen")
    page.locator("#psRepeats label").nth(0).click()
    # a second folder: each is locked once scoring has begun, and only the first line offers to change that
    c = cfg(desk.project)
    c["sources"].append({**c["sources"][0], "name": "second", "path": str(desk.project.parent)})
    page.evaluate("st.leaveGuard = null")
    score(desk.project)
    (desk.project / "config.json").write_text(json.dumps(c), encoding="utf-8")
    page.reload()
    page.wait_for_selector(".steps, .note")
    page = go()
    assert page.locator(".ps .src").count() == 2 and page.locator(".ps").get_by_text("Locked: scoring has started").count() >= 3
    looks_right(page, "two locked folders")


def test_the_preview_of_the_criteria_can_be_pressed(settings):  # noqa: F811
    desk, go = settings
    page = go("form")
    sides = page.locator(".sf-prev input[name=n1_side]")
    for i in range(sides.count()):
        sides.nth(i).check()
        assert sides.nth(i).is_checked()
    sides.last.click()                                                     # pressed again it is taken back: the button that is not shown holds "unknown"
    assert page.evaluate("document.querySelector('.sf-prev input[name=n1_side]:checked').value") == "unknown"
    # it goes on below its edge, and fades out there until its end is reached
    page.set_viewport_size({"width": 1400, "height": 520})
    page.wait_for_function("document.querySelector('.sf-prev').classList.contains('more')")
    page.locator(".sf-prev").evaluate("e => e.scrollTo(0, e.scrollHeight)")
    page.wait_for_function("!document.querySelector('.sf-prev').classList.contains('more')")


def test_a_button_whose_answer_does_not_come_breaks_nothing(chromium, fresh_project):  # noqa: F811
    """The way back to the project, "Change" in Browse images and what the home page answers to it: the app is busy or gone."""
    import threading
    score(fresh_project)
    broken = []
    with serving(fresh_project) as (srv, url):
        srv.project.show_home = quiet
        page = opened(chromium, url)
        page.on("pageerror", lambda e: broken.append(str(e)))
        page.route("**/api/home", lambda r: r.abort())
        page.locator("#nextBtn").click()                                   # every image is scored: "Back to project"
        page.locator("#backBtn").click()
        page.wait_for_timeout(150)
        # a note to confirm that this version has no words for, and a wheel that counts in lines (Firefox)
        page.evaluate("() => { FLAG_QUESTIONS.odd = { q: '', options: ['read twice'] }; st.meta.flags = [{ id: 'odd', text: 'Something odd.' }]; renderFlags(); }")
        assert "read twice" in page.locator("#flags").inner_text()
        page.locator("#flags [name=flag_odd]").click()
        assert page.locator("#flags [name=flag_odd]").is_checked()
        page.evaluate("setView('plane')")
        z = page.evaluate("st.z")
        page.locator("#canvasWrap").evaluate("e => e.dispatchEvent(new WheelEvent('wheel', { deltaY: 3, deltaMode: 1, cancelable: true, bubbles: true }))")
        assert page.evaluate("st.z") == z + 1
        page.close(run_before_unload=False)
    unblind(fresh_project, finished=True, log=quiet)
    srv = browse_server(fresh_project, port=0)
    srv.project.show_home = quiet
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    page = opened(chromium, f"http://127.0.0.1:{srv.server_address[1]}/")
    page.on("pageerror", lambda e: broken.append(str(e)))
    try:
        at = lambda: page.evaluate("st.worms.findIndex(w => w.code === st.code)")
        first = at()
        page.locator("#aheadBtn").click()
        page.wait_for_function("i => !st.loading && st.worms.findIndex(w => w.code === st.code) === i", arg=first + 1)
        page.locator("#prevBtn").click()
        page.wait_for_function("i => !st.loading && st.worms.findIndex(w => w.code === st.code) === i", arg=first)
        page.route("**/api/home", lambda r: r.abort())
        page.get_by_role("button", name="Change", exact=True).click()
        page.locator("#backBtn").click()
        page.wait_for_timeout(150)
        looks_right(page, "browse after a press that was not answered", DARK)
    finally:
        page.close()
        srv.shutdown()
        srv.server_close()
    assert broken == []


def test_change_is_taken_up_even_when_it_cannot_be_ticked_off(settings):  # noqa: F811
    desk, go = settings
    page = go()
    page.evaluate("st.leaveGuard = null")
    page.route("**/api/asked", lambda r: r.abort())
    source = cfg(desk.project)["sources"][0]["name"]
    page.evaluate("s => { takeAsk({ id: 7, source: s, file: 'a.tif', match: 'a.tif', images: 1 }); }", source)
    rule = page.locator("[aria-label^='Pattern'][aria-label$='rule 1']")
    page.wait_for_function("document.querySelector(\"[aria-label^='Pattern'][aria-label$='rule 1']\")?.value === 'a.tif'")
    assert rule.input_value() == "a.tif" and page.evaluate("st.askTaken") == 7


def test_a_new_question_is_skipped_for_a_neuron_that_is_not_there(settings):  # noqa: F811
    """It was skipped for the last call, whatever that said: with "moved" at the end the question was never asked for a neuron out of its place."""
    desk, go = settings
    page = go("form")
    said = page.evaluate("""["missing", "Off", " gone ", "absent", "not seen", "no cell body", "nothing there", "moved", "dim", "not normal", "nose", ""].map(wsForm.nothingThere)""")
    assert said == [True] * 7 + [False] * 5
    page.get_by_role("button", name="Add call").click()
    page.keyboard.type("moved")
    page.get_by_role("button", name="Add question").click()
    page.keyboard.type("Axon reaches the ring?")
    q = page.locator(".sf-q").last
    assert q.get_by_label("call is missing").is_checked() and not q.get_by_label("call is moved").is_checked() and not q.get_by_label("call is normal").is_checked()
    # config.json opened from the settings: it is said where it went
    page = go()
    page.evaluate("st.leaveGuard = null")
    page.locator(".ps").get_by_role("button", name="edit config.json").click()
    page.wait_for_selector(".steps")
    assert "config.json is open in your editor. The page follows once you save it there." in page.locator("#toast").inner_text()


def test_small_things_beside_the_image(chromium, fresh_project):  # noqa: F811
    """A date broken at its hyphen, a name written across its own square, a large picture that Escape did not make small again."""
    f = fresh_project / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    (fresh_project / "criteria").mkdir(exist_ok=True)
    from PIL import Image
    Image.new("RGB", (60, 40), (20, 120, 60)).save(fresh_project / "criteria" / "a.png")
    c["scoring"]["call_definitions"] = {"normal": {"text": "bright", "image": "criteria/a.png"}}
    f.write_text(json.dumps(c), encoding="utf-8")
    score(fresh_project)
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        assert page.locator("#saveMsg .nowrap").count() == 1 and page.locator("#saveMsg").inner_text().startswith("Saved 20")
        page.locator(".meanings summary").click()
        page.locator(".m-thumb").first.click()
        big = page.locator(".m-big").first
        assert big.is_visible() and page.evaluate("document.activeElement.className") == "m-big"
        page.keyboard.press("Escape")
        assert big.is_hidden() and page.evaluate("document.activeElement.className") == "m-thumb"
        page.locator(".m-thumb").first.click()
        big.click()
        assert big.is_hidden() and page.evaluate("document.activeElement.className") == "m-thumb"
        # a square outlined by hand: its name stands beside it
        page.evaluate("""() => { markAvailable(true); setTab('mark'); st.rois = [{ type: 'polygon', label: 'background', points: [[180, 180], [205, 180], [205, 205], [180, 205]], source: 'drawn' }];
            window.__at = []; const was = ctx.fillText.bind(ctx); ctx.fillText = (t, x, y) => { __at.push([t, x, y]); was(t, x, y); }; draw(); }""")
        assert page.evaluate("""() => { const [n, x, y] = __at.find(a => a[0] === 'background'), [x0, y0, x1, y1] = roiBox(st.rois[0]);
            ctx.font = `bold ${13 * st.zoom}px system-ui`; return x >= x1 || x + ctx.measureText(n).width <= x0 || y <= y0 || y - 10 >= y1; }""")
        page.close(run_before_unload=False)


def test_unblinded_without_one_image_that_counts(chromium, walk_desk):  # noqa: F811
    """No percentage, so no results on the page: the last step keeps the way to the folder and to Unblind again."""
    desk = walk_desk
    p = Project(desk.project)
    for r in read_csv(desk.project / "key" / "key.csv"):
        p.save_score(r["code"], {"usable": "no", "unusable_reason": p.cfg["scoring"]["unusable_reasons"][0], "count_this_image": "yes", "notes": "",
                                 "flag_answers": {f["id"]: "noted" for f in p.meta(r["code"])["flags"]}})
    unblind(desk.project, finished=True, log=quiet)
    page = open_home(chromium, desk)
    page.wait_for_selector("[data-k=results]")
    assert page.locator(".results-card").count() == 0
    looks_right(page, "unblinded without results")
    page.locator("[data-k=results]").click()
    page.wait_for_timeout(200)
    page.locator("[data-k=step4]").click()
    page.wait_for_selector("#modal:not([hidden])")
    page.keyboard.press("Escape")
    page.close()


def test_images_added_after_unblind_wait_for_the_next_one(chromium, walk_desk):  # noqa: F811
    """The project is scored blind again: no genotype on the page, and the last step says where the results so far are."""
    import shutil
    from pathlib import Path

    from wormscore.pipeline import inventory, prepare
    desk = walk_desk
    score(desk.project)
    unblind(desk.project, finished=True, log=quiet)
    old = next(f for f in sorted(Path(cfg(desk.project)["sources"][0]["path"]).rglob("*.tif")) if "mutant" in f.name)
    shutil.copy(old, old.with_name("mutant_new" + old.suffix))
    inventory(desk.project, log=quiet)
    prepare(desk.project, log=quiet)
    page = open_home(chromium, desk)
    again = page.locator("[data-k=step4]", has_text="Unblind again")
    again.wait_for()
    said = page.locator("#main").inner_text()
    assert "The results so far are in outputs\\unblinded. They stand here again after the next Unblind." in said
    assert page.locator(".results-card").count() == 0 and "mutant" not in said and "control" not in said
    looks_right(page, "blind again after images were added")
    again.click()
    page.wait_for_selector("#modal:not([hidden])")
    page.keyboard.press("Escape")
    page.close()
