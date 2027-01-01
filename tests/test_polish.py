"""The polish of 2026-12-25: each of these fails on 1.30.0."""
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import Pretend, looks_right, walk_desk  # noqa: E402, F401
from test_every_control_home import open_home  # noqa: E402
from test_every_control_scoring import browsing, fill  # noqa: E402
from test_production_pass import score  # noqa: E402
from test_review_part3_page import chromium, opened, serving  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401

from wormscore.unblind import unblind  # noqa: E402

GREEN = "s => [...document.querySelectorAll(s)].filter(b => b.checkVisibility() && b.classList.contains('primary')).map(b => b.textContent.trim().split(' ')[0])"


def test_a_double_click_opens_the_project_that_was_clicked(chromium, walk_desk, tmp_path):  # noqa: F811
    """The clicked project jumped to the top of the list, so the second press opened whichever came under the pointer."""
    page = open_home(chromium, walk_desk)
    for name in ("two", "three"):
        shutil.copytree(walk_desk.project, tmp_path / name)
        walk_desk.picks.append(str(tmp_path / name))
        page.locator("[data-act=open-project]").click()
        page.wait_for_function("n => st.data.project.path.endsWith(n)", arg=name)
    paths = "() => [...document.querySelectorAll('.pick')].map(e => e.title || e.textContent)"
    before = page.evaluate(paths)
    page.locator(".pick").nth(2).dblclick(delay=60)
    page.wait_for_function("p => st.data.project.path === p", arg=str(walk_desk.project))
    page.wait_for_timeout(600)
    assert page.evaluate("st.data.project.path") == str(walk_desk.project)
    assert page.evaluate(paths) == before
    page.close()


def test_a_steps_warnings_have_the_cards_width_and_its_buttons_look_alike(chromium, walk_desk):  # noqa: F811
    page = open_home(chromium, walk_desk)
    fake = Pretend(page, page.evaluate("st.data"))
    fake.show(coded=None, scored=0, rule_warnings=["4 images match no genotype rule and count as UNKNOWN. Write the rules in Project settings.",
                                                   "The genotype rule *x* for y matches no image. Check its spelling in Project settings."])
    seen = page.evaluate("""() => { const s = document.querySelector('.step'), r = q => s.querySelector(q).getBoundingClientRect(), act = r('.s-act'), all = [...s.querySelectorAll('.warn-note')].map(e => e.getBoundingClientRect());
      return { n: all.length, under: all.every(w => w.top >= act.bottom), wide: all.every(w => Math.abs(w.right - act.right) < 1 && Math.abs(w.left - r('.s-body').left) < 1),
               tick: Math.abs((r('.num').top + r('.num').bottom) / 2 - (act.top + act.bottom) / 2), looks: new Set([...s.querySelectorAll('.s-act button')].map(b => getComputedStyle(b).backgroundColor)).size }; }""")
    assert seen["n"] == 2 and seen["under"] and seen["wide"] and seen["tick"] < 3 and seen["looks"] == 1, seen
    looks_right(page, "two warnings on a done step", widths=(1280, 700))
    page.close()


def test_locked_criteria_have_one_button_and_it_closes(chromium, walk_desk):  # noqa: F811
    """Save stood there and said "Saved." with nothing to save."""
    score(walk_desk.project, leave=("W0005", "W0006"))
    page = open_home(chromium, walk_desk)
    page.locator("[data-k=form]").click()
    page.wait_for_selector(".ps-foot")
    assert page.locator(".ps-foot button").all_inner_texts() == ["Close"]
    page.locator(".ps-foot button").click()
    page.wait_for_selector(".steps")
    page.close()


def test_one_green_button_at_a_time_and_faint_says_so_by_the_calls(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        buttons = "#nextBtn, #scoreForm button[type=submit], #saveRois"
        assert page.evaluate(GREEN, buttons) == ["Save"]
        says = lambda: page.evaluate("getComputedStyle(document.querySelector('.neuron > .qname'), '::after').content").strip('"')
        where = lambda: [page.locator(s).first.bounding_box()["y"] for s in (".neuron .calls", "#scoreForm .notes")]
        assert says() == "none" and page.locator("[data-range=faint]").is_visible()
        at = where()
        page.locator("[data-range=faint]").click()
        assert says() == "Extra bright is on" and where() == at          # and nothing moved under the mouse
        page.locator("[data-range=enhanced]").click()
        assert says() == "none"
        fill(page)
        page.locator("#scoreForm button[type=submit]").click()
        page.wait_for_function("document.querySelector('#nextBtn').classList.contains('primary')")
        assert page.evaluate(GREEN, buttons) == ["Next"]
        page.close()


def test_the_next_image_opens_on_enhanced_after_faint(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        assert page.locator("[data-range=faint]").is_visible()
        page.locator("[data-range=faint]").click()
        first = page.evaluate("st.code")
        page.locator("#nextBtn").click()
        page.wait_for_function("c => st.code !== c && !st.loading", arg=first)
        assert page.evaluate("st.range") == "enhanced" and page.locator("[data-range=enhanced]").get_attribute("aria-pressed") == "true"
        assert page.evaluate("getComputedStyle(document.querySelector('.neuron > .qname'), '::after').content").strip('"') == "none"
        page.locator("[data-range=full]").click()               # Standard stays: only Extra bright hides how bright a cell is
        second = page.evaluate("st.code")
        page.locator("#nextBtn").click()
        page.wait_for_function("c => st.code !== c && !st.loading", arg=second)
        assert page.evaluate("st.range") == "full"
        page.close()


def test_images_in_browse_stand_apart(chromium, fresh_project):  # noqa: F811
    """The gap between two images is more than the gap between one image's own lines."""
    score(fresh_project)
    unblind(fresh_project, finished=True, log=lambda *a: None)
    srv, url = browsing(fresh_project)
    try:
        page = chromium.new_page(viewport={"width": 1440, "height": 860})
        page.goto(url)
        page.wait_for_function("st.code && !st.loading && st.drawn")
        lines, rows = page.evaluate("""() => { const b = [...document.querySelectorAll('#list .brow')], t = (e, s) => e.querySelector(s).getBoundingClientRect();
          return [t(b[0], '.b-sub').top - t(b[0], '.b-main').bottom, t(b[1], '.b-main').top - t(b[0], '.b-sub').bottom]; }""")
        assert rows >= 14 and rows > 3 * max(lines, 1), (lines, rows)
        page.close()
    finally:
        srv.shutdown()
        srv.server_close()
