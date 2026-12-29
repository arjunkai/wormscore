"""Shared by the tests that press every control (test_every_control_*.py): a home server whose folder windows are
answered by the test, a page whose state and answers a test can set, and a check of how a screen looks."""
import copy
import json
import os
import re
import threading
import time
from contextlib import contextmanager

import pytest

from wormscore import home

# One entry for each thing wrong with the screen as it stands. Colours are worked out as WCAG 2.2 does.
LOOK = r"""
() => {
  const out = [], seen = e => e.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true });
  const say = (what, e, more = "") => out.push(`${what}: ${e.tagName.toLowerCase()}${e.id ? "#" + e.id : ""}${e.className && e.className.baseVal === undefined
    ? "." + String(e.className).trim().replace(/\s+/g, ".") : ""} "${(e.getAttribute("aria-label") || e.textContent || e.value || "").trim().slice(0, 50)}" ${more}`);
  const modal = [...document.querySelectorAll(".modal, dialog[open]")].filter(m => seen(m)).at(-1);
  const root = modal || document.body;
  if (document.documentElement.scrollWidth > innerWidth + 1) out.push(`the page is ${document.documentElement.scrollWidth} px wide in a window of ${innerWidth}`);
  const px = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
  px.canvas.width = px.canvas.height = 1;
  const rgba = c => { px.clearRect(0, 0, 1, 1); px.fillStyle = c; px.fillRect(0, 0, 1, 1); const d = px.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const over = (a, b) => [0, 1, 2].map(i => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
  const lum = c => [0.2126, 0.7152, 0.0722].reduce((s, w, i) => { const v = c[i] / 255; return s + w * (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4); }, 0);
  const back = e => {
    const all = [];
    for (let x = e; x; x = x.parentElement) {
      const s = getComputedStyle(x);
      if (s.backgroundImage !== "none" && !/svg/.test(s.backgroundImage)) return null;     // a picture or gradient: not judged
      const c = rgba(s.backgroundColor);
      if (c[3]) all.push(c);
      if (c[3] === 1) break;
    }
    return all.reverse().reduce((b, c) => over(c, b), [255, 255, 255, 1]);
  };
  for (const e of root.querySelectorAll("*")) {
    if (!seen(e) || e.closest("svg, canvas, .sr, [aria-hidden=true], script, style, option, datalist")) continue;
    const s = getComputedStyle(e);
    const own = [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
    const control = e.matches("button, input, select, textarea, a[href], summary");
    if ((own || control) && s.overflowX !== "visible" && s.overflowX !== "auto" && s.overflowX !== "scroll" && !e.matches("input, textarea, select")
        && e.scrollWidth > e.clientWidth + 1 && !e.closest("[title]")) say("cut off", e, `${e.scrollWidth} of ${e.clientWidth} px`);
    if (own && !e.closest(":disabled, [aria-disabled=true]")) {
      const b = back(e), size = parseFloat(s.fontSize), big = size >= 24 || (size >= 18.66 && +s.fontWeight >= 700);
      if (b) {
        const f = over(rgba(s.color), b), [hi, lo] = [lum(f), lum(b)].sort((x, y) => y - x);
        const r = (hi + 0.05) / (lo + 0.05);
        if (r < (big ? 3 : 4.5) - 0.02) say("too pale", e, `${r.toFixed(2)}:1`);
      }
    }
    if (control && e.type !== "hidden" && e.type !== "file") {
      const name = e.getAttribute("aria-label") || e.getAttribute("aria-labelledby") || e.labels?.length || e.title || (e.tagName !== "INPUT" && e.textContent.trim());
      if (!name) say("no name", e, e.placeholder || "");
      if (!e.closest("label, p") && e.type !== "range") {
        const r = e.getBoundingClientRect();
        if (r.width && (r.width < 15.5 || r.height < 15.5)) say("very small", e, `${Math.round(r.width)} x ${Math.round(r.height)}`);
      }
    }
  }
  const scroller = e => { for (let x = e.parentElement; x; x = x.parentElement) if (/auto|scroll/.test(getComputedStyle(x).overflowY)) return x; return null; };
  const held = e => { for (let x = e; x; x = x.parentElement) if (/sticky|fixed/.test(getComputedStyle(x).position)) return x; return null; };
  const cs = [...root.querySelectorAll("button, input, select, textarea, summary")].filter(e => seen(e) && e.type !== "file" && !e.closest(".sr"));
  cs.forEach((a, i) => cs.slice(i + 1).forEach(b => {
    // what scrolls under a bar that stays is not on top of it
    if (a.contains(b) || b.contains(a) || scroller(a) !== scroller(b) || held(a) !== held(b)) return;
    const p = a.getBoundingClientRect(), q = b.getBoundingClientRect();
    const w = Math.min(p.right, q.right) - Math.max(p.left, q.left), t = Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top);
    // a button at the end of a box to type in, where the words leave room for it
    const box = [a, b].find(x => x.matches("input, textarea")), sign = box === a ? b : a;
    if (box && sign.matches("button") && box.parentElement === sign.parentElement && parseFloat(getComputedStyle(box).paddingRight) >= box.getBoundingClientRect().right - sign.getBoundingClientRect().left) return;
    if (w > 3 && t > 3) say("on top of each other", a, `and "${(b.getAttribute("aria-label") || b.textContent || b.id).trim().slice(0, 40)}"`);
  }));
  const ids = [...document.querySelectorAll("[id]")].map(e => e.id);
  for (const d of new Set(ids.filter((x, i) => ids.indexOf(x) !== i))) out.push(`two things have the id ${d}`);
  return [...new Set(out)];
}
"""


# a folder: every screen the tests look at is photographed too, so that somebody can look through all of them
SHOTS = os.environ.get("WORMSCORE_SHOTS")


def photograph(page, where, theme, width):
    name = re.sub(r"[^A-Za-z0-9]+", "-", os.environ.get("PYTEST_CURRENT_TEST", "").split("::")[-1].split(" ")[0].split("[")[0])[5:45]
    page.screenshot(path=os.path.join(SHOTS, f"{name}--{re.sub(r'[^A-Za-z0-9]+', '-', where)[:44]}--{theme or 'dark'}-{width}.png"))


def looks_right(page, where="", themes=("dark", "light"), widths=()):
    """Fails with a list when something on the screen is cut off, too pale, unnamed, overlapping or too wide."""
    page.wait_for_timeout(180)          # a message or a window that is still fading in
    wrong = []
    was = page.evaluate("document.documentElement.dataset.theme || ''")
    size = page.viewport_size
    page.add_style_tag(content="*,*::before,*::after{transition:none!important;animation-duration:0s!important}")
    for w in widths or (size["width"],):
        page.set_viewport_size({"width": w, "height": size["height"]})
        for t in themes:
            if was:
                page.evaluate("t => { document.documentElement.dataset.theme = t; }", t)
            wrong += [f"[{where} {t} {w}] {x}" for x in page.evaluate(LOOK)]
            if SHOTS:
                photograph(page, where, t, w)
    if was:
        page.evaluate("t => { document.documentElement.dataset.theme = t; }", was)
    page.set_viewport_size(size)
    assert not wrong, "\n".join(wrong)


def open_from_list(page, code):
    """The way a scorer goes to another image: the line that names the open one, then the image's own box."""
    page.locator("#allBtn").click()
    page.locator("#list button", has_text=code).click()


class Desk:
    """The home server for one test: the answers to its folder windows, and what it was asked to open."""

    def __init__(self, project, tmp_path, monkeypatch):
        monkeypatch.setattr(home, "SETTINGS", tmp_path / "settings.json")
        self.picks, self.opened, self.project = [], [], project
        self.asked = 0

        def pick(*a, **k):
            answer = self.picks.pop(0) if self.picks else None
            self.asked += 1
            return answer
        self.app = home.HomeApp(open_windows=False, opener=lambda p: self.opened.append(str(p)), pick=pick)
        self.srv = home.make_home_server(self.app)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}/"

    @contextmanager
    def step(self, page):
        """Press what starts a step inside this, and it waits until that step has begun and ended."""
        real, begun = self.app.job.start, []
        self.app.job.start = lambda *a, **k: begun.append(1) or real(*a, **k)
        try:
            yield
            end = time.time() + 90
            while (not begun or self.app.job.running) and time.time() < end:
                page.wait_for_timeout(60)
            assert begun and not self.app.job.running, "the step did not begin, or did not end"
        finally:
            self.app.job.start = real
        page.evaluate("refresh(true)")
        page.wait_for_timeout(200)

    @contextmanager
    def no_folder(self, page):
        """Press what opens a folder window inside this: the window is closed without a choice. Waits until it was
        asked for, or on a slow computer this press would take the folder meant for the next one."""
        n, end = self.asked, time.time() + 60
        assert not self.picks
        yield
        while self.asked == n and time.time() < end:
            page.wait_for_timeout(30)
        assert self.asked == n + 1
        page.wait_for_timeout(150)

    def select(self, project=None):
        self.app.post("select", {"path": str(project or self.project)})

    def stop(self):
        self.app.stop_scoring()
        self.srv.shutdown()
        self.srv.server_close()


@pytest.fixture
def walk_desk(fresh_project, tmp_path, monkeypatch):
    d = Desk(fresh_project, tmp_path, monkeypatch)
    yield d
    d.stop()


class Pretend:
    """The home page with a state the test sets: for cards that need a microscope, an update or hours of work. What
    the page sends is kept in .sent; the server's own side of each request has its tests elsewhere."""

    def __init__(self, page, state):
        self.page, self.state, self.sent, self.answers = page, copy.deepcopy(state), [], {}
        page.route("**/api/**", self.answer)

    def answer(self, route):
        r = route.request
        what = r.url.split("/api/")[1].split("?")[0]
        if what == "state":
            return route.fulfill(json=self.state)
        body = r.post_data_json or {}
        self.sent.append((what, body))
        got = self.answers.get(what, {"ok": True})
        got = got(body) if callable(got) else got
        return route.fulfill(json=got, status=400 if got.get("error") else 200)

    def show(self, **project):
        """Change the project (or, with a key "top", the rest of the state) and wait until the page has drawn it."""
        self.state.update(project.pop("top", {}))
        self.state["project"].update(project)
        self.page.evaluate("st.pageKey = ''; st.updKey = ''; refresh(true)")
        self.page.wait_for_timeout(120)

    def last(self, what):
        return [b for w, b in self.sent if w == what][-1]


def may_copy(page):
    """The page may copy, as it may in the app. Chromium asks for that right first; Safari's engine takes the click itself for it and
    lets no page read the clipboard, so there what was really copied is also kept on the page. Call it when the page is open."""
    if page.context.browser.browser_type.name == "chromium":
        page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.evaluate("""() => { const c = navigator.clipboard, write = c.writeText.bind(c);
                             c.writeText = t => write(t).then(() => { window.__copied = t; }); }""")


def copied(page):
    """The text on the clipboard."""
    read = page.context.browser.browser_type.name == "chromium"
    return page.evaluate("navigator.clipboard.readText()" if read else "window.__copied || ''")


def dialog(page):
    """The open window of the home page."""
    page.wait_for_selector("#modal:not([hidden])")
    return page.locator("#modal .dialog")


def press(page, name, exact=False):
    """Press a button of the open window by its words."""
    dialog(page).get_by_role("button", name=name, exact=exact).first.click()


def move(page, what, way):
    """One place up or down: the six dots in front of a row, pressed, have a menu."""
    page.get_by_label(f"Move {what}", exact=True).click()
    page.get_by_role("menuitem", name=f"Move {way}").click()


def toast(page, text):
    page.wait_for_function("t => document.body.innerText.includes(t)", arg=text)


def done(page):
    """Wait until the step that runs is over."""
    page.wait_for_function("async () => { const r = await (await fetch('/api/state')).json(); return !r.job.running; }", timeout=90_000)
    page.evaluate("refresh(true)")
    page.wait_for_timeout(250)


def as_json(x):
    return json.dumps(x)
