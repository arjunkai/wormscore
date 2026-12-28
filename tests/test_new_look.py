"""The look of 27 December 2026: what it added to the pages, and what it must never do beside the image."""
import json
import random

import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import looks_right, open_from_list, walk_desk  # noqa: E402, F401
from test_every_control_home import open_home  # noqa: E402
from test_every_control_scoring import DARK, fill  # noqa: E402
from test_production_pass import score  # noqa: E402
from test_review_part3_page import chromium, make_project, opened, serving, show  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401

from wormscore import home  # noqa: E402
from wormscore.editconfig import names_in, preview  # noqa: E402
from wormscore.server import Project  # noqa: E402
from wormscore.unblind import unblind  # noqa: E402

quiet = lambda *a, **k: None

# every colour that is drawn around the image: words, fills, edges, rings, shadows and drawings
COLOURED = r"""() => { const out = [], px = document.createElement("canvas").getContext("2d", { willReadFrequently: true }); px.canvas.width = px.canvas.height = 1;
  const grey = c => { px.clearRect(0, 0, 1, 1); px.fillStyle = "#000"; px.fillStyle = c; px.fillRect(0, 0, 1, 1); const [r, g, b, a] = px.getImageData(0, 0, 1, 1).data; return !a || Math.max(r, g, b) - Math.min(r, g, b) <= 1; };
  for (const e of document.querySelectorAll("body, body *")) { if (e.id === "cv" || !e.checkVisibility({ checkVisibilityCSS: true })) continue; const s = getComputedStyle(e);
    for (const p of ["color", "backgroundColor", "borderTopColor", "borderLeftColor", "outlineColor", "fill", "stroke", "accentColor"]) {
      if (p.startsWith("border") && s[p.replace("Color", "Width")] === "0px" || (p === "fill" || p === "stroke") && !e.closest("svg") || s[p] === "none" || s[p] === "auto") continue;
      if (!grey(s[p])) out.push(`${e.tagName}.${e.className.baseVal ?? e.className} ${p} ${s[p]}`); }
    for (const c of (s.boxShadow.match(/rgba?\([^)]*\)|color\([^)]*\)/g) || [])) if (!grey(c)) out.push(`${e.tagName}.${e.className} shadow ${c}`); }
  return [...new Set(out)]; }"""


def test_around_the_image_there_are_only_black_and_neutral_greys(chromium, fresh_project):  # noqa: F811
    """A colour beside the image changes how its own colours are seen. Checked while scoring: before an answer, with answers,
    with what is missing marked, with the list, the rules and the keys open, and on the other views."""
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        seen = lambda where: (page.wait_for_timeout(60), page.evaluate(COLOURED))[1] == [] or pytest.fail(f"{where}: {page.evaluate(COLOURED)[:6]}")
        seen("first")
        page.locator("#scoreForm button[type=submit]").click()
        seen("what is missing")
        fill(page)
        seen("answered")
        page.locator("#allBtn").click()
        seen("the list")
        page.keyboard.press("Escape")
        for name in ("General rules", "Keys"):
            page.locator(".defs summary", has_text=name).click()
            seen(name)
        page.keyboard.press("Escape")
        for view in ("plane", "3d", "mip"):
            page.evaluate("v => setView(v)", view)
            seen(view)
        page.evaluate("st.range = 'faint'; syncButtons()")
        seen("Extra bright")
        # what can go wrong has no amber sign or ring either: the image stays in view behind these
        page.evaluate("""() => { document.querySelectorAll('.conn, .load-err, .img-warn, .load-err button, .conn button').forEach(e => e.classList.remove('hidden'));
            const m = document.querySelector('#saveMsg'); m.className = 'warn'; m.replaceChildren(drawing('warn'), 'Not saved.'); }""")
        seen("what can go wrong")
        # and the check sees a colour when there is one
        page.evaluate("document.querySelector('#codeTitle').style.color = '#4fbf7a'")
        assert page.evaluate(COLOURED)
        page.close()


def test_nothing_opens_in_front_of_the_image(chromium, fresh_project):  # noqa: F811
    """A reference picture opened in the corner of the window. The image is there now: it hid a fifth of it, and the buttons of the views."""
    from test_every_control_settings import png
    (fresh_project / "criteria").mkdir()
    (fresh_project / "criteria/0123456789abcdef.png").write_bytes(png())
    f = fresh_project / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    c["scoring"]["call_definitions"] = {k: {"text": "How it looks", "image": "criteria/0123456789abcdef.png"} for k in ("dim", "missing")}
    f.write_text(json.dumps(c), encoding="utf-8")
    in_front = """() => { const v = document.querySelector('#viewer').getBoundingClientRect(), out = new Set();
        for (let x = v.left + 3; x < v.right; x += 15) for (let y = v.top + 3; y < v.bottom; y += 15) { const e = document.elementFromPoint(x, y); if (e && !e.closest('#viewer')) out.add(e.tagName + '.' + e.className); }
        return [...out]; }"""
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        page.locator(".meanings summary").click()
        thumb = page.locator(".m-thumb").first
        thumb.click()
        big = page.locator(".m-row.open .m-big")
        assert big.locator("img").bounding_box()["width"] > 300 and not thumb.is_visible()
        assert page.evaluate(in_front) == []
        looks_right(page, "a reference picture, large", DARK)
        assert page.evaluate("document.activeElement.className") == "m-big"          # and the keyboard is with it
        page.keyboard.press("Enter")
        assert thumb.is_visible() and not page.locator(".m-row.open").count() and page.evaluate("document.activeElement.className") == "m-thumb"
        page.evaluate("document.body.append(Object.assign(document.createElement('p'), { style: 'position:fixed;left:40px;top:40px;width:90px;height:90px' }))")
        assert page.evaluate(in_front) != []                                          # and the check sees something that lies there
        page.close()


def test_images_added_after_unblind_come_before_the_results(chromium, walk_desk, tmp_path):  # noqa: F811
    """With images added after Unblind the project is scored blind again, and Browse is off. The page looked finished: a tick at Score, Continue
    scoring behind "Steps", and beside it the penetrance and the calls of each genotype."""
    from test_add_images import add_new_worms
    from wormscore.pipeline import prepare
    desk = walk_desk
    score(desk.project)
    unblind(desk.project, finished=True, log=quiet)
    page = open_home(chromium, desk)
    assert page.locator(".results-card").count() == 1 and page.locator(".steps").is_hidden()
    add_new_worms(desk.project, tmp_path, n=1)
    prepare(desk.project, add=True, log=quiet)
    page.reload()
    page.wait_for_selector(".steps:visible")
    said = page.locator("#main").inner_text()
    assert "Scored 6 of 8" in said and "outputs\\unblinded. They stand here again after the next Unblind." in said
    assert page.locator(".pick .st").first.inner_text() == "Scored 6 of 8"            # in the list too
    assert page.locator(".results-card").count() == 0 and "%" not in said and "Penetrance" not in said and "mutant" not in said
    step = page.locator(".steps > li").nth(3)
    assert "next" in step.get_attribute("class").split() and "primary" in step.get_by_role("button", name="Continue scoring").get_attribute("class")
    looks_right(page, "images added after Unblind", widths=(1280, 760))
    for d in sorted((desk.project / "blind").iterdir())[-2:]:
        Project(desk.project).save_score(d.name, {"usable": "yes", "cells_seen": "2", "n1_call": "normal", "n2_call": "normal", "confidence": "sure", "flag_answers": {}, "count_this_image": "yes"})
    page.reload()
    page.wait_for_selector(".steps:visible")
    assert "primary" in page.get_by_role("button", name="Unblind again").get_attribute("class") and not page.locator(".results-card").count()
    unblind(desk.project, finished=True, log=quiet)
    page.reload()
    page.wait_for_selector(".results-card")
    page.close()


def test_the_names_of_images_another_project_scores_blind_are_not_counted(chromium, walk_desk, tmp_path):  # noqa: F811
    """A new project with the image folder and the rules of a blind one said "control 3, mutant 3" from the names alone, before anything was saved."""
    from pathlib import Path
    from wormscore.config import template
    blind, other = walk_desk.project, tmp_path / "other"
    other.mkdir()
    (other / "config.json").write_text(json.dumps(template("Other")), encoding="utf-8")
    ask = lambda path, others: preview(other, form(other, (path, [("*control*", "control"), ("*mutant*", "mutant")])), others)["sources"][0]
    data = tmp_path / "plain"
    data.mkdir()
    (data / "x_control_1.tif").write_bytes(b"")
    folder = Path(json.loads((blind / "config.json").read_text(encoding="utf-8"))["sources"][0]["path"])
    assert ask(folder, [])["genotypes"] == {"control": 3, "mutant": 3}
    for path in (folder, folder.parent):           # the folder itself, and one that holds it
        said = ask(path, [str(blind), str(other)])
        assert said["genotypes"] == {} and said["blind_in"] == "Demo (simulated worms)" and "files" not in said
    assert ask(data, [str(blind), str(other)])["genotypes"] == {"control": 1}
    score(blind)
    unblind(blind, finished=True, log=quiet)
    assert ask(folder, [str(blind)])["genotypes"] == {"control": 3, "mutant": 3}
    page = open_home(chromium, walk_desk)
    assert page.evaluate("previewText({ folder_found: true, images: null, genotypes: {}, blind_in: 'My worms' }, true, { path: 'x' })[1][1].textContent") == \
        "These images are being scored blind in \u201cMy worms\u201d, so their names are not counted here."
    page.close()


def test_the_answers_to_go_are_what_save_asks_for(chromium, fresh_project):  # noqa: F811
    """"3 answers to go" beside Save, and Save itself, follow the same rules: nothing is to go exactly when Save would take it."""
    c = json.loads((fresh_project / "config.json").read_text(encoding="utf-8"))
    c["scoring"].update(neuron_questions=[{"id": "dendrite", "label": "Dendrite?", "options": ["yes", "no"], "required": True, "skip_when_calls": ["missing"]}],
                        side_questions=[{"id": "cord", "label": "Cord fine", "options": ["yes", "no"], "required": True}],
                        animal_questions=[{"id": "moves", "label": "Moves", "options": ["yes", "no"], "required": True},
                                          {"id": "old", "label": "Old", "options": ["yes", "no"]}])
    (fresh_project / "config.json").write_text(json.dumps(c), encoding="utf-8")
    rng = random.Random(7)
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        names = page.evaluate("[...new Set([...document.querySelectorAll('#scoreForm input[type=radio]')].map(i => i.name))]")
        both = """() => { const f = document.querySelector('#scoreForm'), { v, flag_answers } = answersNow(f), { problems } = openAnswers(f, v, flag_answers);
            sayToGo(); return [document.querySelector('#toGo').textContent, problems.length]; }"""
        said = set()
        for _ in range(120):
            # leave some answers out, more or fewer of them, and look at what each of the two says
            keep = {n: rng.choice(["", *[""] * rng.randint(0, 1), "any", "any", "any", "any"]) for n in names}
            keep["usable"] = rng.choice(["yes", "yes", "yes", "no", ""])
            page.evaluate("""(keep) => { const f = document.querySelector('#scoreForm'); f.reset();
                for (const [n, k] of Object.entries(keep)) { if (!k || n === 'reason') continue; const all = [...f.querySelectorAll(`[name="${n}"]`)]; (all.find(i => i.value === k) || all[all.length - 1]).checked = true; }
                wsForm.syncSkips(f, st.cfg.scoring); syncUsable(); if (keep.reason) f.elements.unusable_reason.selectedIndex = 1; st.formDirty = true; }""", {**keep, "reason": rng.choice(["", "x"])})
            text, asked = page.evaluate(both)
            assert (text == "Ready to save") == (asked == 0), (keep, text, asked)
            said.add(text)
        assert "Ready to save" in said and "1 answer to go" in said and len(said) > 4
        page.close()


def test_a_side_is_taken_back_by_pressing_it_again_and_is_saved_as_before(chromium, fresh_project):  # noqa: F811
    """The side was a list that began at "side ?", saved as "unknown". Two buttons now, with the same values in the file."""
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        side = lambda: page.evaluate("formValues().n1_side")
        left = page.locator("label", has=page.locator("[name=n1_side][value=left]"))
        assert side() == "unknown"
        left.click()
        assert side() == "left"
        left.click()
        assert side() == "unknown"
        left.click()
        page.locator("[name=n1_side][value=left]").focus()
        page.keyboard.press("Space")
        assert side() == "unknown"
        page.locator("label", has=page.locator("[name=n2_side][value=right]")).click()
        fill(page)
        page.locator("#scoreForm button[type=submit]").click()
        page.wait_for_function("document.querySelector('#saveMsg').textContent.startsWith('Saved ')")
        saved = srv.project.load("scores.json", {})["W0001"]
        assert (saved["n1_side"], saved["n2_side"]) == ("unknown", "right")
        # opened again, the buttons show what was saved
        show(page, "W0002")
        show(page, "W0001")
        assert page.evaluate("[formValues().n1_side, formValues().n2_side]") == ["unknown", "right"]
        page.close()


def test_the_number_keys_never_give_a_side(chromium, fresh_project):  # noqa: F811
    """1, then 1, then 1 goes from question to question. A side is no part of that walk: it was a list, which the keys passed over."""
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        for _ in range(12):
            page.keyboard.press("1")
        got = page.evaluate("formValues()")
        assert (got["n1_side"], got["n2_side"]) == ("unknown", "unknown")
        assert got["usable"] == "yes" and got["n1_call"] and got["n2_call"] and got["confidence"] == "sure"
        # with the keyboard on it, a number does answer it, and goes on to the next question
        page.locator("[name=n1_side][value=unknown]").focus()
        page.keyboard.press("2")
        assert page.evaluate("formValues().n1_side") == "right" and page.evaluate("document.activeElement.name") != "n2_side"
        page.close()


def test_two_hundred_images_open_where_one_is_and_take_six_rows(chromium, fresh_project):  # noqa: F811
    many = [{"code": f"W{i:04d}", "scored": i < 58, "has_roi": i < 4, "draft": i in (3, 90), "unanswered_flags": int(i in (5, 120))} for i in range(1, 201)]
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        page.evaluate("w => { st.worms = w; st.code = 'W0058'; renderList(); }", many)
        assert page.locator("#progText").inner_text() == "57 of 200 · 1 not saved"
        assert page.evaluate("(e => e.scrollWidth <= e.clientWidth)(document.querySelector('#progText'))")          # and none of it is cut off
        page.locator("#allBtn").click()
        box = page.evaluate("""() => { const l = document.querySelector('.l-nums').getBoundingClientRect(), c = document.querySelector('.l-nums .cur').getBoundingClientRect(), first = [...document.querySelectorAll('.l-nums .im')].find(b => b.getBoundingClientRect().bottom > l.top + 2).getBoundingClientRect();
            return { high: l.height, seen: c.top >= l.top && c.bottom <= l.bottom, whole: Math.abs(first.top - l.top) < 4, below: document.querySelector('#panel').getBoundingClientRect().bottom - document.querySelector('#list').getBoundingClientRect().bottom }; }""")
        assert box["high"] < 240 and box["seen"] and box["whole"] and box["below"] > 200, box
        looks_right(page, "two hundred images", DARK)
        name = lambda n: page.locator("#list .l-nums .im").nth(n - 1).get_attribute("aria-label")
        assert (name(2), name(3)) == ("W0002, scored, cells marked", "W0003, scored, cells marked, but changes not saved")
        assert (name(5), name(90), name(120)) == ("W0005, scored, 1 questions to confirm", "W0090, started, not saved", "W0120, not scored, 1 questions to confirm")
        # to be looked at again: scored, and changed since or with something new to confirm. An image still to score asks by itself
        assert page.evaluate("[...document.querySelectorAll('.l-nums .again')].map(b => b.textContent)") == ["W0003", "W0005"]
        assert page.evaluate("[...document.querySelectorAll('.l-nums .begun')].map(b => b.textContent)") == ["W0090"]
        for key, to in (("ArrowDown", "W0068"), ("ArrowLeft", "W0067"), ("ArrowUp", "W0057"), ("ArrowRight", "W0058")):
            page.keyboard.press(key)
            assert page.evaluate("document.activeElement.textContent") == to
        assert page.evaluate("st.view") == "mip"                    # the arrow keys went through the list, not the planes
        page.keyboard.press("Escape")
        assert page.locator("#list").is_hidden() and page.evaluate("document.activeElement.id") == "allBtn"
        page.close()


def test_a_press_elsewhere_closes_the_list_and_an_image_picked_in_it_opens(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        page.locator("#allBtn").click()
        assert page.locator("#allBtn").get_attribute("aria-expanded") == "true"
        page.locator("#canvasWrap").click(position={"x": 4, "y": 4})
        assert page.locator("#list").is_hidden() and page.locator("#allBtn").get_attribute("aria-expanded") == "false"
        open_from_list(page, "W0004")
        page.wait_for_function("st.code === 'W0004' && !st.loading && st.drawn")
        assert page.locator("#codeTitle").inner_text() == "W0004" and page.locator("#list").is_hidden()
        page.close()


def test_the_way_back_to_the_project(chromium, fresh_project):  # noqa: F811
    """In the app the project's name leads back to its page; started from the command line there is none, and it is only a name."""
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        assert page.locator("#backBtn").is_disabled() and page.locator("#backBtn svg").is_hidden()
        page.close()
        gone = []
        srv.project.show_home = lambda: gone.append(1)
        page = opened(chromium, url)
        page.locator("#backBtn").click()
        page.wait_for_timeout(300)
        assert gone == [1]
        page.close()


def test_the_way_back_shows_the_scored_project_unless_settings_are_open_there(tmp_path, monkeypatch, fresh_project):
    monkeypatch.setattr(home, "SETTINGS", tmp_path / "settings.json")
    app = home.HomeApp(open_windows=False)
    other = str(tmp_path / "other")
    home.remember(str(fresh_project))
    home.remember(other)
    app.scoring = (str(fresh_project), None, "")
    app.settings_dirty = True
    app.show_home()
    assert home.load_settings()["project"] == other              # changes not saved there: that page stays
    app.settings_dirty = False
    app.show_home()
    assert home.load_settings()["project"] == str(fresh_project)


# ---------------------------------------------------------------- Project settings: what the rules make of the names

def form(project, *sources):
    return {"project_name": "p", "sources": [{"name": "s", "path": str(p), "original_path": "", "genotypes": [{"match": m, "genotype": g} for m, g in rules],
                                              "default_genotype": "UNKNOWN", "exclude": [{"match": "*bad*", "reason": "x"}], "from": None} for p, rules in sources]}


def test_before_a_scan_the_files_are_counted_by_their_names(tmp_path):
    from wormscore.demo import make_demo
    p = tmp_path / "p"
    p.mkdir()
    make_demo(p, n_per_group=1, log=quiet)
    d = tmp_path / "images"
    (d / "day 2").mkdir(parents=True)
    for n in ("ctrl_1.czi", "ctrl_2.LIF", "mut_1.nd2", "mut_bad.nd2", "day 2/ctrl_3.tif", "notes.txt", "thumbs.db", "other.oir"):
        (d / n).write_bytes(b"not an image")                 # never opened: a scan would refuse them
    got = preview(p, form(p, (d, [("*ctrl*", "control"), ("*mut*", "mutant")])))["sources"][0]
    assert (got["images"], got["files"], got["genotypes"], got["left_out"], got["more"]) == (None, 6, {"control": 3, "mutant": 1, "UNKNOWN": 1}, 1, False)
    assert names_in(d, most=2)[1] is True                     # (kept from the call before)
    from wormscore import editconfig
    editconfig._listed.clear()
    assert names_in(d, most=2)[1] is False                    # a large folder: read for a moment, and said


def test_nothing_is_counted_by_name_while_the_project_is_scored_blind(demo_project, tmp_path):
    """The counts of images added since would tell their genotype before they are scored."""
    d = tmp_path / "more"
    d.mkdir()
    (d / "new_mutant.czi").write_bytes(b"")
    got = preview(demo_project, form(demo_project, (d, [("*mutant*", "mutant")])))["sources"][0]
    assert got["genotypes"] == {} and "files" not in got


# ---------------------------------------------------------------- the results on the project's page

def test_the_calls_and_the_methods_draft_on_the_page_are_the_files(chromium, walk_desk):  # noqa: F811
    desk = walk_desk
    score(desk.project, unusable=("W0002",))
    unblind(desk.project, finished=True, log=quiet)
    out = desk.project / "outputs" / "unblinded"
    page = open_home(chromium, desk)
    got = page.evaluate("st.data.project.results")
    rows = home._csv_rows(out / "summary_by_genotype.csv")
    assert got["calls"]["names"][:3] == ["normal", "dim", "missing"]
    for r, x in zip(rows, got["calls"]["rows"]):
        assert (x["genotype"], x["counts"][:3]) == (r["genotype"], [int(r.get(f"neuron_calls_{c}") or 0) for c in ("normal", "dim", "missing")])
        assert page.locator(".sqs").nth(rows.index(r)).locator("i").count() == sum(x["counts"])
    assert [(x["genotype"], x["pct"], x["low"], x["high"]) for x in got["penetrance"]] == \
        [(r["genotype"], float(r["penetrance_pct"]), float(r["ci95_low_pct"]), float(r["ci95_high_pct"])) for r in home._csv_rows(out / "penetrance.csv")]
    text = (out / "methods_text.md").read_text(encoding="utf-8")
    assert got["methods"] in text and got["methods"].startswith("**Blinded scoring.**") and "|---|" not in got["methods"]
    # what is copied is the draft's words, without the marks for bold
    page.evaluate("() => { window.copied = []; navigator.clipboard.writeText = t => { copied.push(t); return Promise.resolve(); }; }")
    page.locator("[data-k=methods-copy]").click()
    page.wait_for_function("window.copied.length")
    assert page.evaluate("copied[0]") == got["methods"].replace("**", "")
    # p is written as in a paper, in italics; the files keep their numbers
    assert page.evaluate("[...document.querySelectorAll('.r-p i')].every(i => i.textContent === 'p')")
    assert page.evaluate("sci('1.2e-04').map(x => x.textContent ?? x)") == ["1.2 \u00d7 10", "\u22124"]
    assert page.evaluate("sci('0.03')") == ["0.03"]
    looks_right(page, "results", widths=(1280, 900))
    page.close()


def test_many_genotypes_and_microscopes_are_rows_under_each_other(chromium, walk_desk):  # noqa: F811
    desk = walk_desk
    score(desk.project)
    unblind(desk.project, finished=True, log=quiet)
    page = open_home(chromium, desk)
    shown = {}          # what the server says about the results, with other numbers in it

    def answer(route):
        said = route.fetch()
        data = said.json()
        (data.get("project") or {}).get("results", {}).update(shown)
        route.fulfill(response=said, json=data)
    page.route("**/api/state*", answer)
    base = {"definition": "", "again": False, "system": "LSM 980", "left": 0, "which": ""}
    rows = [{**base, "genotype": g, "animals": n, "affected": k, "pct": 100 * k / n, "low": max(0, 100 * k / n - 12), "high": min(100, 100 * k / n + 12), "share": f"{100 * k // n}%, 95% CI 60.4 to 98.2"}
            for g, n, k in (("N2", 40, 2), ("rol-6(su1006)", 40, 20), ("unc-54(e1092)", 40, 10), ("rol-6(su1006); unc-54(e1092)", 40, 30), ("unc-15(e1214)", 40, 4))]
    calls = {"names": ["normal", "dim", "missing"], "rows": [{"system": "LSM 980", "genotype": r["genotype"], "counts": [70, 6, 4]} for r in rows]}
    for few in (rows[:2], rows[:3], rows[:4], rows, rows[:2] + [{**x, "system": "SP8"} for x in rows[:2]]):
        table = len(few) > 4 or len({x["system"] for x in few}) > 1
        shown.update(penetrance=few, calls=calls)
        page.reload()
        page.wait_for_selector(".results-card")
        assert page.locator(".r-table tbody tr").count() == (len(few) if table else 0)
        assert page.locator(".r-gt").count() == (0 if table else len(few))
        looks_right(page, f"{len(few)} {'rows' if table else 'columns'}", widths=(1440, 1000, 420))
        # the words of one genotype stand once, beside the point or under the name, and never run into the next one's column
        for width in (1440, 1000, 420) if not table else ():
            page.set_viewport_size({"width": width, "height": 860})
            said = page.evaluate("""() => [...document.querySelectorAll('.r-gt')].map((g, i) => {
                const c = g.getBoundingClientRect(), words = [g.querySelector('.r-say'), document.querySelectorAll('.r-under')[i]].filter(e => e.offsetParent);
                const r = document.createRange(); r.selectNodeContents(words[0]); return [words.length, r.getBoundingClientRect().right <= c.right]; })""")
            assert said == [[1, True]] * len(few), (width, said)
    page.close()


# ---------------------------------------------------------------- what a first day with the new pages showed

def test_any_answer_is_taken_back_by_pressing_it_again(chromium, fresh_project):  # noqa: F811
    """The notes said so and only a side did it. A slip could not be undone: another answer was the only way out."""
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        value = lambda n: page.evaluate("n => document.querySelector(`#scoreForm [name=${n}]:checked`)?.value ?? null", n)
        press = lambda n, v: page.locator("#scoreForm label", has=page.locator(f"[name={n}][value='{v}']")).click()
        press("usable", "yes")
        for name, answer in (("n1_call", "dim"), ("cells_seen", "2"), ("confidence", "fairly sure")):
            press(name, answer)
            assert value(name) == answer
            press(name, answer)
            assert value(name) is None, name
            press(name, answer)
            page.locator(f"[name={name}][value='{answer}']").focus()
            page.keyboard.press("Space")
            assert value(name) is None, name
        press("n1_call", "dim")
        press("n1_call", "normal")                      # another answer is no taking back
        assert value("n1_call") == "normal" and value("usable") == "yes"
        page.close()


def test_the_list_of_ten_images_has_no_scroll_bar_and_shows_a_whole_ring(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        room = """n => { st.worms = Array.from({ length: n }, (_, i) => ({ code: `W${String(i + 1).padStart(4, '0')}`, scored: i < 5, draft: i === 4 })); renderList();
            const l = document.querySelector('.l-nums'), r = l.querySelector('.again').getBoundingClientRect(), b = l.getBoundingClientRect();
            return [l.scrollHeight > l.clientHeight, r.top - b.top >= 3 && r.left - b.left >= 3]; }"""
        page.locator("#allBtn").click()
        assert [page.evaluate(room, n) for n in (10, 60, 200)] == [[False, True], [False, True], [True, True]]
        page.close()


def test_help_stands_inside_the_window_and_is_not_squeezed(chromium, fresh_project):  # noqa: F811
    """Near the right edge a sentence stood in eight short lines."""
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        page.evaluate("markAvailable(true); setTab('mark')")
        for b in page.locator(".tip-btn:visible").all():
            b.click()
            page.wait_for_timeout(60)
            box = page.locator(".tip-bubble.on").bounding_box()
            assert box["width"] > 200 and box["x"] >= 8 and box["x"] + box["width"] <= page.viewport_size["width"] - 8, b.get_attribute("aria-label")
        page.close()


def test_the_pages_of_a_project_begin_at_the_same_place(chromium, walk_desk):  # noqa: F811
    """The title of the scoring criteria stood 71 px further left than the project's, so it jumped when the page was opened."""
    page = open_home(chromium, walk_desk)
    for width in (1280, 1440, 1776):
        page.set_viewport_size({"width": width, "height": 790})
        at = page.locator("#main h2").first.bounding_box()["x"]
        for key in ("form", "settings"):
            page.locator(f"[data-k={key}]").click()
            page.wait_for_selector(".ps-foot")
            assert page.locator("#main h2").first.bounding_box()["x"] == at, (width, key)
            page.locator(".ps-foot .btn").first.click()
            page.wait_for_selector(".steps")
    # and there the label follows the names while they are typed
    page.locator("[data-k=form]").click()
    page.locator("[aria-label='Neuron 1 name']").fill("AWA")
    page.locator("[aria-label='Neuron 2 name']").fill("AWB")
    assert page.locator("label[for=sfOrder]").inner_text() == "How to tell AWA from AWB (optional)"
    page.close()


def test_what_is_wrong_in_a_window_does_not_push_its_buttons_away(chromium, walk_desk):  # noqa: F811
    """"Write a reason first" came up above the button that had just been pressed, and the next press missed it."""
    score(walk_desk.project)
    page = open_home(chromium, walk_desk)
    page.locator("[data-k=form]").click()
    page.locator("[data-k=sfUnlock]").click()
    go = page.get_by_role("button", name="Unlock the criteria")
    at = go.bounding_box()
    go.click()
    assert "Write a reason first." in page.locator("#mErr").inner_text() and go.bounding_box() == at
    page.close()
