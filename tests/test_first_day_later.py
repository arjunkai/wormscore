"""The smaller things somebody's first day left (27 December 2026): where to go after the last image, one image to the other group from the
image itself, finding an image by what was seen on it, and ten words, names and gestures that did not do what was expected."""
import json
import re
from types import SimpleNamespace

import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import looks_right, toast, walk_desk  # noqa: E402, F401
from test_every_control_home import open_home  # noqa: E402
from test_every_control_scoring import DARK, fill  # noqa: E402
from test_production_pass import score  # noqa: E402
from test_review_part3_page import chromium, opened, serving  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401

from wormscore import config as C  # noqa: E402
from wormscore import home  # noqa: E402
from wormscore.browse import Browse  # noqa: E402
from wormscore.browse import make_server as browse_server  # noqa: E402
from wormscore.pipeline import read_csv  # noqa: E402
from wormscore.server import Project  # noqa: E402
from wormscore.unblind import unblind  # noqa: E402

quiet = lambda *a, **k: None
SAVE = "#scoreForm button[type=submit]"


def at(page, code):
    page.wait_for_function("c => st.code === c && !st.loading && st.drawn", arg=code)


def test_the_button_goes_to_what_is_not_scored_and_then_back_to_the_project(chromium, fresh_project):  # noqa: F811
    """Next image went to the one after this, scored or not, and after the last image nothing said that all were done."""
    p, gone = Project(fresh_project), []
    score(fresh_project)
    kept = p.load("scores.json", {})
    left = {c: s for c, s in kept.items() if c not in ("W0002", "W0005")}
    (fresh_project / "scoring" / "scores.json").write_text(json.dumps(left), encoding="utf-8")
    with serving(fresh_project) as (srv, url):
        srv.project.show_home = lambda: gone.append(1)
        page = opened(chromium, url, "W0004")
        go = page.locator("#nextBtn")
        assert go.inner_text() == "Next image"
        go.click()
        at(page, "W0005")
        page.keyboard.press("n")                       # the last one that is open lies before this one
        at(page, "W0002")
        page.locator("#aheadBtn").click()              # the arrows go one by one, scored or not
        at(page, "W0003")
        page.evaluate("void openWorm('W0002')")
        at(page, "W0002")
        fill(page)
        page.locator(SAVE).click()
        page.wait_for_function("document.querySelector('#saveMsg').textContent.startsWith('Saved ')")
        go.click()
        at(page, "W0005")
        assert go.is_disabled() and "last image to score" in go.get_attribute("title")
        fill(page)
        page.locator(SAVE).click()
        page.wait_for_function("document.querySelector('#nextBtn').textContent === 'Back to project'")
        assert page.locator("#roiMsg").inner_text() == "Every image is scored." and page.evaluate("document.querySelector('#saveMsg').textContent").endswith("Every image is scored.")
        assert "primary" in go.get_attribute("class") and gone == []
        looks_right(page, "every image is scored", DARK)
        page.keyboard.press("n")                       # the key goes on through the images, as when somebody looks at them again
        at(page, "W0006")
        page.keyboard.press("n")                       # the last one
        page.wait_for_timeout(150)
        assert gone == [] and page.evaluate("st.code") == "W0006"
        page.evaluate("void openWorm('W0005')")
        at(page, "W0005")
        go.click()
        page.wait_for_timeout(200)
        assert gone == [1] and page.evaluate("st.code") == "W0005"
        page.close()


def test_one_image_is_moved_to_the_other_group_from_the_image(chromium, walk_desk):  # noqa: F811
    """It took six steps in Project settings, and the results did not say that a group had been changed."""
    desk = walk_desk
    score(desk.project)
    unblind(desk.project, finished=True, log=quiet)
    key = {r["code"]: r for r in read_csv(desk.project / "key" / "key.csv")}
    code = next(c for c, r in sorted(key.items()) if r["genotype"] == "mutant")
    page = open_home(chromium, desk)
    url = page.evaluate("api('/api/browse', {}).then(r => r.url)")
    image = chromium.new_page(viewport={"width": 1440, "height": 790})
    image.goto(url)
    image.wait_for_function("typeof st !== 'undefined' && st.code && !st.loading && st.drawn")
    image.evaluate("c => { openWorm(c); }", code)
    at(image, code)
    image.get_by_role("button", name="Change", exact=True).click()
    page.evaluate("refresh(true)")
    page.get_by_text("Give a file another genotype after scoring began?").wait_for()
    assert "Moved or renamed folder" not in page.locator("#modal").inner_text()          # what is asked is about the file, not about the folders
    looks_right(page, "a reason to move an image")
    page.locator("#modal").get_by_role("button", name="Cancel").click()          # not now; asked for again from the image
    assert page.locator("[aria-label='Genotype, rule 1']").is_disabled()
    image.get_by_role("button", name="Change", exact=True).click()
    page.evaluate("refresh(true)")
    page.get_by_text("Give a file another genotype after scoring began?").wait_for()
    page.locator("#srcReason").fill("it was in the wrong tube")
    page.get_by_role("button", name="Continue").click()
    rule = page.locator("[aria-label='Genotype, rule 1']")
    rule.wait_for()
    assert page.evaluate("document.activeElement.getAttribute('aria-label')") == "Genotype, rule 1"
    assert page.locator("[aria-label^='Pattern'][aria-label$='rule 1']").input_value() == key[code]["file"]
    rule.fill("control")
    looks_right(page, "a rule for one image")
    page.locator(".ps-foot button", has_text="Save").click()
    toast(page, "Saved. Click Unblind again, so the results use it.")
    page.evaluate("refresh(true)")                     # asked once: the settings do not open again
    page.wait_for_selector(".results-card")
    assert {r["code"]: r["genotype"] for r in read_csv(desk.project / "key" / "key.csv")}[code] == "control"
    unblind(desk.project, finished=True, log=quiet)
    page.reload()
    page.wait_for_selector(".results-card")
    assert f"The genotype of 1 image was changed after scoring began: {code}. summary.txt says when and why." in page.locator(".r-notes").inner_text()
    image.close()
    page.close()


def test_the_rule_for_an_image_fits_its_file_and_no_other():
    """A rule reads square brackets as a set of letters, so the rule for "worm [1].czi" was one for "worm 1.czi"."""
    def asked(code, *files):
        items = {}
        for n, (rel, place) in enumerate(files, start=1):
            row = {"source": "mine", "file": rel.split("/")[-1], "location_in_file": place}
            items[f"W{n}"] = {"id": f"W{n}", "coded": True, "row": row, "img": {**row, "relative_path": rel.replace("/", "\\")}}
        return Browse.regroup(SimpleNamespace(items=items), code)
    files = ["worm [1].czi", "worm 1.czi", "x[ab].czi", "xa.czi", "x[a-c]1.tif", "xa1.tif", "Ex[flp-17p::GFP] 2.nd2", "day 1/w1.tif", "day 2/w1.tif", "day [2]/w1.tif"]
    for n, name in enumerate(files, start=1):
        got = asked(f"W{n}", *[(x, "whole file") for x in files])
        assert [x for x in files if C.matches(got["match"], x)] == [name] and got["images"] == 1, got
    # every image of a Leica file has the file's genotype
    leica = [("a.lif", "Series 1"), ("a.lif", "Series 2"), ("b.lif", "Series 1")]
    assert asked("W2", *leica) == {"source": "mine", "file": "a.lif", "match": "a.lif", "images": 2} and asked("W3", *leica)["images"] == 1
    assert asked("W9", *leica) is None


def test_it_is_said_that_a_file_moves_with_all_its_images(chromium, walk_desk):  # noqa: F811
    score(walk_desk.project)
    page = open_home(chromium, walk_desk)
    source = json.loads((walk_desk.project / "config.json").read_text(encoding="utf-8"))["sources"][0]["name"]
    page.evaluate("s => { takeAsk({ id: 1, source: s, file: 'day [1].lif', match: 'day [[]1].lif', images: 12 }); }", source)
    page.locator("#srcReason").wait_for()
    assert page.locator("#srcReason").get_attribute("placeholder") == "For example: day [1].lif was in the wrong tube."
    page.locator("#srcReason").fill("it was in the wrong tube")
    page.get_by_role("button", name="Continue").click()
    toast(page, "day [1].lif holds 12 images. The rule is for all of them.")
    assert page.locator("[aria-label^='Pattern'][aria-label$='rule 1']").input_value() == "day [[]1].lif"
    looks_right(page, "a rule for a file with several images")
    page.close()


def test_a_genotype_with_a_new_name_is_no_image_in_another_group():
    row = lambda code, now, was="": {"code": code, "genotype": now, **({"genotype_changed_after_scoring": f"{was} -> {now} (2026-12-27)"} if was else {})}
    assert home.regrouped([row("W1", "wild type", "control"), row("W2", "wild type", "control"), row("W3", "mutant")]) == []
    assert home.regrouped([row("W1", "control"), row("W2", "control", "mutant"), row("W3", "mutant")]) == ["W2"]
    assert home.regrouped([row("W1", "mutant", "control"), row("W2", "mutant")]) == ["W1"]            # the last control became one of the others
    assert home.regrouped([row("W1", "control")]) == []


def test_browse_finds_an_image_by_what_was_seen_on_it(chromium, fresh_project):  # noqa: F811
    """"The mutant that lacks a cell" was found by opening one image after the other."""
    import threading
    truth = {r["file"]: r for r in read_csv(fresh_project / "demo_truth.csv")}
    key = {r["code"]: r for r in read_csv(fresh_project / "key" / "key.csv")}
    p = Project(fresh_project)
    calls = {c: [truth[r["file"]][k] for k in ("cell_1", "cell_2")] for c, r in key.items()}
    first = sorted(calls)[0]
    calls[first] = ["missing", "dim"]
    for code, (a, b) in calls.items():
        p.save_score(code, {"usable": "yes", "count_this_image": "yes", "cells_seen": "2", "confidence": "sure", "n1_call": a, "n2_call": b, "flag_answers": {}, "notes": ""})
    last = sorted(calls)[-1]
    p.save_score(last, {"usable": "no", "unusable_reason": p.cfg["scoring"]["unusable_reasons"][0], "count_this_image": "yes", "flag_answers": {}, "notes": ""})
    unblind(fresh_project, finished=True, log=quiet)
    srv = browse_server(fresh_project, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    page = opened(chromium, f"http://127.0.0.1:{srv.server_address[1]}/", first)
    try:
        rows = lambda: page.locator(".brow").all_inner_texts()
        assert "missing, dim" in rows()[0] and "not usable" in rows()[-1]
        both = page.evaluate("""() => { st.worms[1].calls = ["missing", "missing"]; st.worms[2].calls = ["normal", "normal"]; renderList(); return [...document.querySelectorAll('.brow')].slice(1, 3).map(r => r.innerText); }""")
        assert "2 missing" in both[0] and "normal" not in both[1]                    # a cell that is as it should be takes no room
        page.evaluate("loadList()")
        looks_right(page, "browse with the calls", DARK)
        page.locator("#listFind").fill("missing")
        assert [r.split()[0] for r in rows()] == [c for c in sorted(calls) if "missing" in calls[c] and c != last]
        assert page.get_by_role("button", name="Change", exact=True).count() == 0          # started on its own there is no home page to go to
    finally:
        page.close()
        srv.shutdown()
        srv.server_close()


def test_the_wheel_dragging_and_the_scale_do_what_they_do_in_other_viewers(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        view = page.locator("#canvasWrap").bounding_box()
        page.mouse.move(view["x"] + view["width"] / 2, view["y"] + view["height"] / 2)
        plane = lambda: page.evaluate("[st.view, st.z]")
        page.mouse.wheel(0, 100)
        assert plane()[0] == "mip"                     # Projection: nothing to go through
        page.evaluate("setView('plane')")
        page.wait_for_function("st.planesDone || st.planes.every(Boolean)")
        z = plane()[1]
        for by, there in ((100, 1), (100, 2), (-100, 1)):
            page.mouse.wheel(0, by)
            page.wait_for_function("z => st.z === z", arg=z + there)
        for _ in range(3):                             # a touch pad sends many small ones
            page.mouse.wheel(0, 25)
        page.wait_for_function("z => st.z === z", arg=z + 2)
        # the scale at 1x is in the picture; at 2x it stands in the window, twice as long, wherever the image is moved to
        scale = page.locator("#scale")
        assert scale.is_hidden()
        page.evaluate("setView('mip')")
        page.locator("[data-zoom='2']").click()
        one = page.evaluate("""() => { const c = document.querySelector('#cv'), fit = parseFloat(c.style.width) / c.width; return 10 / st.meta.display_um_per_px * fit * st.zoom; }""")
        bar = page.locator("#scale i").bounding_box()
        assert abs(bar["width"] - one) < 1.5 and page.evaluate("getComputedStyle(document.querySelector('#cv')).cursor") == "grab"
        where = lambda: page.evaluate("[document.querySelector('#canvasWrap').scrollLeft, document.querySelector('#canvasWrap').scrollTop]")
        x0, y0 = where()
        page.mouse.move(view["x"] + view["width"] / 2, view["y"] + view["height"] / 2)
        page.mouse.down()
        page.mouse.move(view["x"] + view["width"] / 2 - 120, view["y"] + view["height"] / 2 - 60, steps=6)
        page.mouse.up()
        x1, y1 = where()
        assert abs(x1 - x0 - 120) < 2 and abs(y1 - y0 - 60) < 2
        assert abs(page.locator("#scale i").bounding_box()["x"] - bar["x"]) < 1 and abs(page.locator("#scale i").bounding_box()["y"] - bar["y"]) < 1
        looks_right(page, "twice as large", DARK)
        # on the Outline tab a drag draws, and moves nothing
        page.evaluate("markAvailable(true); setTab('mark')")
        page.mouse.move(view["x"] + view["width"] / 2, view["y"] + view["height"] / 2)
        page.mouse.down()
        page.mouse.move(view["x"] + view["width"] / 2 - 80, view["y"] + view["height"] / 2 - 40, steps=4)
        page.mouse.up()
        assert where() == [x1, y1] and page.evaluate("st.rois.length") == 1
        page.locator("[data-zoom='1']").click()
        assert scale.is_hidden()
        page.close()


def test_the_names_of_cells_that_touch_do_not_lie_on_each_other(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        page.evaluate("markAvailable(true); setTab('mark')")
        written = """at => { st.meta.candidates = at.map(([x, y], i) => ({ rank: i + 1, x, y, r: 5 }));
            st.rois = at.length > 1 ? [{ type: 'ellipse', label: 'Neuron 1', cx: at[0][0] + 4, cy: at[0][1] + 14, rx: 6, ry: 6, source: 'drawn' }] : [];
            const names = [], real = ctx.fillText;
            ctx.fillText = (text, x, y) => { if (/^(S\\d|Neuron)/.test(text)) names.push([x, y - 9, x + ctx.measureText(text).width, y]); real.call(ctx, text, x, y); };
            draw(); ctx.fillText = real; return names; }"""
        hit = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
        for cells in ([[190, 190], [203, 193]], [[190, 190], [203, 193], [196, 204]], [[190, 190], [201, 190], [212, 190], [196, 201]], [[190, 190], [193, 191], [191, 194]]):
            names = page.evaluate(written, cells)
            assert len(names) == len(cells) + 1 and not any(hit(a, b) for k, a in enumerate(names) for b in names[k + 1:]), cells
        # one cell on its own keeps its name where it was: to the right, a little above
        (x, _, _, y), = page.evaluate(written, [[190, 190]])
        cx, cy, s = page.evaluate("[...toScreen(190, 190), st.geom.s]")
        assert abs(x - (cx + 5 * s + 6)) < .01 and abs(y - (cy - 4)) < .01
        looks_right(page, "names of cells that touch", DARK)
        page.close()


def test_an_image_that_cannot_be_used_is_not_asked_how_sure(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        page.locator("#scoreForm label", has=page.locator("[name=confidence][value=sure]")).click()
        page.locator("#scoreForm label", has=page.locator("[name=usable][value=no]")).click()
        assert page.locator("#confField").is_hidden() and page.locator("[name=notes]").is_visible()
        page.locator("[name=unusable_reason]").select_option(index=1)
        page.locator(SAVE).click()
        page.wait_for_function("document.querySelector('#saveMsg').textContent.startsWith('Saved ')")
        assert not srv.project.load("scores.json", {})["W0001"].get("confidence")
        page.locator("#scoreForm label", has=page.locator("[name=usable][value=yes]")).click()
        assert page.locator("#confField").is_visible()
        page.close()


def test_the_words_that_were_not_clear(chromium, walk_desk):  # noqa: F811
    """Does a dim cell count as seen? Is a background needed? Which neuron is it when only one can be seen? And "Open results" opened a folder."""
    desk = walk_desk
    with serving(desk.project) as (_, url):
        page = opened(chromium, url)
        page.locator("#countLabel .tip-btn").click()
        page.wait_for_selector(".tip-bubble.on")
        assert "dim ones too" in page.locator(".tip-bubble.on").inner_text()
        assert "Optional" in page.locator("#labelSeg .lbg").get_attribute("title")
        looks_right(page, "what counts as seen", DARK)
        page.close()
    c = json.loads((desk.project / "config.json").read_text(encoding="utf-8"))
    c["scoring"]["count_question"] = {"label": "Branches", "options": ["0", "1", "2", "3+"]}
    (desk.project / "config.json").write_text(json.dumps(c), encoding="utf-8")
    with serving(desk.project) as (_, url):
        page = opened(chromium, url)
        assert page.locator("#countLabel").inner_text() == "Branches"          # somebody's own question has their words only
        page.close()
    score(desk.project)
    unblind(desk.project, finished=True, log=quiet)
    page = open_home(chromium, desk)
    page.get_by_role("button", name="Open results folder").click()
    page.wait_for_timeout(200)
    assert len(desk.opened) == 1 and re.search(r"outputs.unblinded$", desk.opened[0])
    page.locator("[data-k=settings]").click()
    path = page.locator("#srcPath0")
    path.wait_for()
    end = "e => e.scrollLeft + e.clientWidth >= e.scrollWidth - 2"
    page.wait_for_timeout(100)
    assert path.evaluate("e => e.scrollWidth > e.clientWidth") and path.evaluate(end) and path.get_attribute("title") == path.input_value()
    page.close()
