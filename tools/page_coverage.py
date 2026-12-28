"""What the tests have seen, pressed and run on wormscore's pages, kept so nobody checks it twice.

    python tools/page_coverage.py              run the page tests and write the list (about 4 minutes, 3 files at a time)
    python tools/page_coverage.py --check      which items changed since they were last checked (a second)
    python tools/page_coverage.py --merge DIR  write the list from recordings made earlier

It writes docs/COVERAGE.md, to read, and tools/page_coverage.json, to compare with. Two things are recorded
while the page tests run in Chromium:

- every button, box, list and link that was on a page, and whether a test used it (and which test);
- every function of the pages' scripts, and every branch in it, that ran (Chromium's own profiler).

The exact files that were tested are remembered. --check compares them with the files as they are now and names what
changed and the tests that cover it: only that needs checking again. Each screen the tests open is also looked at in
dark and light (tests/pagewalk.py: cut off, too pale, unnamed, on top of each other, wider than the window).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "src" / "wormscore" / "static"
RECORD = ROOT / "tools" / "page_coverage.json"
LIST = ROOT / "docs" / "COVERAGE.md"
EXCUSED = ROOT / "tools" / "page_coverage_excused.json"      # {"id": "why no test can do it, and how it was checked"}
SCRIPTS = ("home.js", "app.js", "form.js", "terms.js")
WATCHED = [f"src/wormscore/static/{f}" for f in (*SCRIPTS, "home.html", "index.html", "home.css", "style.css", "form.css")] \
    + ["src/wormscore/report.py", "src/wormscore/metadata.py", "src/wormscore/pages.py"]

# Runs in every page before its own scripts: remembers each control that could be seen, and each one used.
WATCH = r"""
(() => {
  if (window.top !== window || window.__cov) return;
  const seen = window.__cov = JSON.parse(sessionStorage.getItem("__cov") || "{}");
  const keep = () => { try { sessionStorage.setItem("__cov", JSON.stringify(seen)); } catch (e) { /* page is closing */ } };
  const CONTROLS = "button,input,select,textarea,summary,a[href],canvas,[role=button],[tabindex='0']";
  const plain = s => (s || "").replace(/\s+/g, " ").trim();
  const place = () => location.pathname.startsWith("/report") ? "Settings report" : location.pathname.startsWith("/metadata") ? "All fields page"
    : document.querySelector(".side .brand") ? "Home" : document.body?.classList.contains("browse") || document.querySelector("#browseInfo:not(.hidden)")
    ? "Browse" : document.querySelector("#scoreForm") ? "Scoring" : "Other page";
  const part = e => {
    const dlg = e.closest(".dialog");
    if (dlg) return "window: " + plain(dlg.querySelector("h2")?.textContent).replace(/\d+(\.\d+)+/g, "(version)").replace(/“.*?”/g, "(name)").slice(0, 50);
    if (e.closest(".p-head")) return "Project";          // the project's own name stands there
    const card = e.closest(".sf, .ps, .extra, .step, .results-card, .welcome, header, .side, .toolbar, .tab, #list");
    if (!card) return "";
    const head = card.querySelector(".s-title, h2, h3");
    const known = { "settings ps": "Project settings", sf: "Scoring criteria", markPanel: "Outline cells", scoreForm: "Score", panel: "side panel", toolbar: "toolbar" };
    const cls = [...card.classList].join(" ");
    return known[card.id] || known[cls] || plain(head?.firstChild?.textContent || card.id || cls).replace(/\(.*/, "").slice(0, 40);
  };
  const name = e => {
    const k = e.dataset.k;
    if (k) return k.replace(/:.*/, ":*");
    // what a lab types itself (its questions, answers, files) is one kind of thing, not one control each
    const asked = /^(n\d+|a|left|right)_(?!call$|side$)/.exec(e.name || "");
    if (asked) return `the answer to a question asked ${{ a: "once per animal", left: "for the left side", right: "for the right side" }[asked[1]] || "for each neuron"}`;
    if (/^(n\d+_call|cells_seen|flag_\w+)$/.test(e.name || "")) return `${e.name} (its answers)`;
    if (e.closest("#list") && e.tagName === "BUTTON") return "an image in the list";
    if (e.closest(".sf-opts") && e.type === "checkbox") return /^call is/.test(plain(e.labels?.[0]?.textContent)) ? "Skip when call is (each call)" : "Defect if (each answer)";
    if (e.classList.contains("cite-copy")) return "Copy citation";
    const own = e.id || (e.name ? `${e.name}${e.type === "radio" ? "=" + e.value : ""}` : "");
    const data = ["act", "view", "range", "chan", "zoom", "tab", "tool", "label"].find(d => e.dataset[d]);
    return own || (data ? `${data}=${e.dataset[data]}` : "") || plain(e.getAttribute("aria-label")).replace(/, answer .*?(: definition)?$/, ", answer (each)$1") || plain(e.labels?.[0]?.textContent)
      || plain(e.textContent) || e.placeholder || e.className;
  };
  const id = e => [place(), part(e), e.tagName.toLowerCase() + (e.type && e.tagName === "INPUT" ? ":" + e.type : ""),
    name(e).replace(/reference image for .*/, "reference image for (each answer)").replace(/\(that (neuron|side|animal) is/, "(that one is").replace(/[A-Z]:\\\S+|\/[\w./-]{12,}/g, "PATH").replace(/\d+/g, "#").slice(0, 70)].join(" | ");
  const note = (e, used) => {
    const key = id(e), r = seen[key] ||= { on: 0, off: 0, used: 0 };
    if (e.disabled || e.getAttribute("aria-disabled") === "true") r.off = 1; else r.on = 1;
    if (used) r.used = 1;
  };
  let soon = 0;
  const look = () => {
    soon = 0;
    for (const e of document.querySelectorAll(CONTROLS)) if (e.checkVisibility()) note(e, false);
    keep();
  };
  const later = () => { soon ||= setTimeout(look, 60); };
  const use = ev => {
    if (!(ev.target instanceof Element)) return;
    let e = ev.target.closest(CONTROLS);
    if (!e) e = ev.target.closest("label")?.control;
    if (e) { note(e, true); keep(); }
  };
  addEventListener("DOMContentLoaded", () => {
    new MutationObserver(later).observe(document, { subtree: true, childList: true, attributes: true, attributeFilter: ["class", "hidden", "disabled", "open"] });
    look();
  });
  for (const t of ["click", "change", "input", "pointerdown"]) addEventListener(t, use, true);
})();
"""


# ------------------------------------------------------------------ while the tests run (a pytest plugin)

class Recorder:
    def __init__(self, folder):
        self.folder, self.test = Path(folder), ""
        self.live, self.code, self.controls = {}, {}, {}

    def start(self, page):
        try:
            page.add_init_script(WATCH)
            s = page.context.new_cdp_session(page)
            s.send("Profiler.enable")
            s.send("Profiler.startPreciseCoverage", {"callCount": True, "detailed": True})
            self.live[page] = s
        except Exception:
            pass                    # WebKit has no profiler: Chromium's run is the one recorded
        return page

    def take(self, page):
        s = self.live.get(page)
        if s is None or page.is_closed():
            return
        try:
            got = s.send("Profiler.takePreciseCoverage")["result"]
            seen = page.evaluate("window.__cov || {}")
        except Exception:
            return
        for key, r in seen.items():
            o = self.controls.setdefault(key, {"on": 0, "off": 0, "used": []})
            o["on"], o["off"] = o["on"] or r["on"], o["off"] or r["off"]
            if r["used"] and self.test not in o["used"]:
                o["used"].append(self.test)
        for r in got:
            name = r["url"].split("?")[0].rsplit("/", 1)[-1]
            if name not in SCRIPTS or "/static/" not in r["url"]:
                continue
            fs = self.code.setdefault(name, {})
            for f in r["functions"]:
                top = f["ranges"][0]
                e = fs.setdefault(f"{top['startOffset']}-{top['endOffset']}", {"name": f["functionName"], "tests": [], "holes": None})
                if not top["count"]:
                    continue
                if self.test not in e["tests"]:
                    e["tests"].append(self.test)
                if f["isBlockCoverage"]:
                    holes = [[x["startOffset"], x["endOffset"], x["count"]] for x in f["ranges"][1:]]
                    e["holes"] = both(e["holes"], uncovered(holes))
                elif e["holes"] is None:
                    e["holes"] = []

    def save(self):
        if self.code or self.controls:
            self.folder.mkdir(parents=True, exist_ok=True)
            (self.folder / f"{os.getpid()}.json").write_text(json.dumps({"code": self.code, "controls": self.controls}))


def uncovered(ranges):
    """The characters no run reached, as sorted [start, end]: ranges are nested, the inner one decides."""
    out = []
    for a, b, n in sorted(ranges, key=lambda r: (r[0], -r[1])):
        if n:
            out = [p for x, y in out for p in (([x, min(y, a)] if x < a else None), ([max(x, b), y] if y > b else None)) if p] \
                if any(x < b and a < y for x, y in out) else out
        else:
            out.append([a, b])
    return merged(out)


def merged(spans):
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def both(one, two):
    """What neither run reached."""
    if one is None:
        return two
    return [[max(a, c), min(b, d)] for a, b in one for c, d in two if max(a, c) < min(b, d)]


_rec = None


def pytest_configure(config):
    global _rec
    if not os.environ.get("PAGE_COVERAGE"):
        return
    _rec = r = Recorder(os.environ["PAGE_COVERAGE"])
    from playwright.sync_api import Browser, BrowserContext, Page
    new, new_in, close, end, end_in, goto, again = (Browser.new_page, BrowserContext.new_page, Page.close, Browser.close,
                                                    BrowserContext.close, Page.goto, Page.reload)
    Browser.new_page = lambda self, **k: r.start(new(self, **k))
    BrowserContext.new_page = lambda self: r.start(new_in(self))

    def before(f, pages):
        def g(self, *a, **k):
            for p in pages(self):
                r.take(p)
            return f(self, *a, **k)
        return g
    Page.close, Page.goto, Page.reload = (before(f, lambda p: [p]) for f in (close, goto, again))
    BrowserContext.close = before(end_in, lambda c: c.pages)
    Browser.close = before(end, lambda b: [p for c in b.contexts for p in c.pages])


def pytest_runtest_setup(item):
    if _rec:
        _rec.test = item.nodeid.replace("tests/", "").split("[")[0]


def pytest_runtest_teardown(item):
    if _rec:
        for p in list(_rec.live):
            _rec.take(p)


def pytest_unconfigure(config):
    if _rec:
        _rec.save()


# ------------------------------------------------------------------ the list

def text_of(script):
    return (STATIC / script).read_bytes().decode("utf-8")


def mark(text):
    """A fingerprint of a piece of code that does not mind spaces and line ends."""
    return hashlib.sha256(" ".join(text.split()).encode()).hexdigest()[:12]


def merge(folder):
    code, controls = {}, {}
    for f in sorted(Path(folder).glob("*.json")):
        got = json.loads(f.read_text())
        for script, fs in got["code"].items():
            for k, e in fs.items():
                o = code.setdefault(script, {}).setdefault(k, {"name": e["name"], "tests": [], "holes": None})
                o["tests"] = sorted({*o["tests"], *e["tests"]})
                if e["holes"] is not None:
                    o["holes"] = both(o["holes"], e["holes"])
        for k, r in got["controls"].items():
            o = controls.setdefault(k, {"on": 0, "off": 0, "used": []})
            o["on"], o["off"], o["used"] = o["on"] or r["on"], o["off"] or r["off"], sorted({*o["used"], *r["used"]})
    return code, controls


def items_of(code):
    """One row for each function of the scripts, and one for each branch in it that never ran."""
    rows = []
    for script in SCRIPTS:
        src, fs = text_of(script), code.get(script, {})
        line = lambda i: src.count("\n", 0, i) + 1
        spans = sorted((*map(int, k.split("-")), e) for k, e in fs.items())
        for a, b, e in spans:
            if a == 0 and b >= len(src) - 2:
                name = "(the script itself)"
            else:
                name = e["name"] or " ".join(src[max(0, a - 50):a].split())[-40:] + " =>"
            inner = [(c, d) for c, d, _ in spans if a < c and d <= b]
            own = src[a:b]
            for c, d in sorted(inner, reverse=True):         # its own text, without the functions inside it
                if not any(x <= c and d <= y and (x, y) != (c, d) for x, y in inner):
                    own = own[:c - a] + "()" + own[d - a:]
            rows.append({"where": f"{script}:{line(a)}", "what": name, "mark": mark(own), "tests": e["tests"], "end": line(b)})
            if e["tests"]:
                for x, y in e["holes"] or []:
                    t = " ".join(src[x:y].split())
                    if len(re.sub(r"[^A-Za-z]", "", t)) > 2 and not NOTHING.match(t) and not any(c <= x and y <= d for c, d in inner):
                        rows.append({"where": f"{script}:{line(x)}", "what": f"in {name}: {t[:90]}", "mark": mark(t), "tests": []})
    return rows


# a fallback that shows nothing and does nothing (": null", '|| ""', "return;", "?.x"): counted, not listed
NOTHING = re.compile(r"""^(\?\?|\?\.|\?|:|\|\||&&)?\s*(null|""|\[\]|\{\}|0|return(\s+(null|false|true|""))?;?|\w+(\.\w+)*|\?\.\w+|"#fff")?;?$""")


def excused():
    return json.loads(EXCUSED.read_text(encoding="utf-8")) if EXCUSED.is_file() else {"controls": {}, "code": {}}


def keep(rec):
    """The record as JSON with one item on each line, so a change to it reads well in git."""
    one = lambda x: json.dumps(x, ensure_ascii=False)
    out = []
    for k, v in rec.items():
        if isinstance(v, dict):
            out.append(f"{one(k)}: {{\n" + ",\n".join(f" {one(a)}: {one(b)}" for a, b in v.items()) + "\n}")
        elif isinstance(v, list):
            out.append(f"{one(k)}: [\n" + ",\n".join(f" {one(x)}" for x in v) + "\n]")
        else:
            out.append(f"{one(k)}: {one(v)}")
    RECORD.write_text("{\n" + ",\n".join(out) + "\n}\n", encoding="utf-8")


def write(code, controls):
    import datetime as dt
    rows, ex = items_of(code), excused()
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    today = f"{dt.date.today():%Y-%m-%d}"
    why = lambda table, key: next((v for k, v in table.items() if k in key), "")
    used = {k: r for k, r in controls.items() if r["used"]}
    waits = {k: r for k, r in controls.items() if not r["used"] and r["on"]}
    off = {k: r for k, r in controls.items() if not r["used"] and not r["on"]}
    c_ex = {k: why(ex["controls"], k) for k in waits if why(ex["controls"], k)}
    ran = [r for r in rows if r["tests"]]
    not_ran = [r for r in rows if not r["tests"]]
    e_ex = [(r, why(ex["code"], f"{r['where'].split(':')[0]} {r['what']}")) for r in not_ran]
    left = [r for r, w in e_ex if not w]
    pct = lambda n, of: f"{n} of {of} ({100 * n / of:.1f}%)" if of else "0"
    L = ["# What has been checked on the pages", "",
         "Written by `python tools/page_coverage.py`; do not edit. The page tests are run in Chromium, and this lists every",
         "button, box, list and link that was on a page, with a test that used it, and what page code never ran.",
         "Answers a lab writes itself count as one kind of control; a fallback that shows and does nothing is not listed.",
         "`python tools/page_coverage.py --check` says what changed since, so only that needs checking again.", "",
         f"Last run: {today}, on top of commit {commit}.", "",
         "| | Done |", "|---|---|",
         f"| Controls used by a test, or checked another way | {pct(len(used) + len(c_ex), len(used) + len(waits))} |",
         f"| Functions and branches of the page scripts that ran, or are explained | {pct(len(rows) - len(left), len(rows))} |", ""]
    groups = defaultdict(list)
    for k in controls:
        page, part, kind, name = (k.split(" | ") + ["", "", ""])[:4]
        groups[(page, part)].append((kind, name, k))
    L += ["## Still to do", ""]
    todo = [k for k in waits if k not in c_ex]
    L += ([f"- [ ] {k}" for k in sorted(todo)] + [f"- [ ] `{r['where']}` {r['what']}" for r in left]) or ["Nothing."]
    L += ["", "## Every control", ""]
    for (page, part), xs in sorted(groups.items()):
        L += [f"### {page}{': ' + part if part else ''}", "", "| | Control | Checked by |", "|---|---|---|"]
        for kind, name, k in sorted(xs, key=lambda x: (x[1], x[0])):
            r = controls[k]
            how = f"`{r['used'][0]}`" + (f" and {len(r['used']) - 1} more" if len(r["used"]) > 1 else "") if r["used"] \
                else c_ex.get(k) or ("only ever shown switched off" if k in off else "**not yet**")
            L.append(f"| {'x' if r['used'] or k in c_ex else '-' if k in off else ' '} | {name.replace('|', '/')} ({kind}) | {how} |")
        L.append("")
    said = [(r, w) for r, w in e_ex if w]
    if said:
        L += ["## Code no test runs, and why", "", "| Where | What | Why |", "|---|---|---|"]
        L += [f"| `{r['where']}` | {r['what'].replace('|', '/')} | {w} |" for r, w in said] + [""]
    LIST.write_text("\n".join(L) + "\n", encoding="utf-8")
    keep({
        "checked": today, "commit": commit, "controls": {k: r["used"][:3] for k, r in sorted(controls.items())},
        "code": [{"what": r["what"], "script": r["where"].split(":")[0], "line": int(r["where"].split(":")[1]), "end": r["end"],
                  "mark": r["mark"], "tests": r["tests"][:3]} for r in ran],
        "files": {f: blob(ROOT / f) for f in WATCHED}})
    print(f"controls: {pct(len(used) + len(c_ex), len(used) + len(waits))}; code: {pct(len(rows) - len(left), len(rows))}; "
          f"to do: {len(todo)} controls, {len(left)} places. Written: {LIST.relative_to(ROOT)}")
    return len(todo) + len(left)


def blob(path):
    """git's own name for a file as it is now, kept in the repository so it can be compared with later."""
    return subprocess.run(["git", "hash-object", "-w", str(path)], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def check():
    """What changed since the last run, and which tests cover it."""
    if not RECORD.is_file():
        print("Nothing has been recorded yet. Run: python tools/page_coverage.py")
        return 1
    rec = json.loads(RECORD.read_text(encoding="utf-8"))
    changed = [f for f in WATCHED if blob(ROOT / f) != rec["files"].get(f)]
    if not changed:
        print(f"No page file changed since {rec['checked']}: {len(rec['controls'])} controls and {len(rec['code'])} pieces of code "
              "stay checked. Nothing to do.")
        return 0
    tests, print_ = set(), print
    print_(f"Changed since {rec['checked']}:")
    for f in changed:
        d = subprocess.run(["git", "diff", "--unified=0", rec["files"].get(f, ""), blob(ROOT / f)], cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8").stdout
        hunks = [(int(a), int(a) + max(int(n or 1), 1) - 1) for a, n in re.findall(r"^@@ -(\d+)(?:,(\d+))? ", d, re.M)]
        name = Path(f).name
        if name not in SCRIPTS:
            print_(f"  {f}: {len(hunks)} place(s). How the pages look: every screen again")
            tests.add("test_every_control")
            continue
        for a, b in hunks:
            inside = [r for r in rec["code"] if r["script"] == name and r["line"] <= b and a <= r["end"]]
            small = min(inside, key=lambda r: r["end"] - r["line"], default=None)
            print_(f"  {name}, line {a} as it was: " + (f"{small['what']} ({', '.join(small['tests'][:2])})" if small else "new code"))
            tests.update(x.split("::")[-1] for x in (small["tests"] if small else ["test_every_control"]))
    print_("Run these again:\n  python -m pytest -q -k \"" + " or ".join(sorted(tests)) + "\"")
    print_("Then, to tick them: python tools/page_coverage.py")
    return 1


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--check", action="store_true")
    p.add_argument("--merge", metavar="DIR")
    p.add_argument("--jobs", type=int, default=3, help="test files run at the same time (default 3; about 400 MB each)")
    p.add_argument("--keep", metavar="DIR", help="also keep the recordings there, for --merge")
    p.add_argument("-k", default="", help="only tests whose name matches (as pytest -k); for trying things out")
    p.add_argument("tests", nargs="*", default=[])
    a = p.parse_args()
    if a.check:
        raise SystemExit(check())
    if a.merge:
        raise SystemExit(1 if write(*merge(a.merge)) else 0)
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, "PAGE_COVERAGE": d, "PYTHONPATH": os.pathsep.join(
            [str(ROOT / "tools"), str(ROOT / "src"), os.environ.get("PYTHONPATH", "")])}
        files = a.tests or sorted({str(f) for f in (ROOT / "tests").glob("test_*.py")
                                   if re.search(r"playwright|chromium", f.read_text(encoding="utf-8"))})
        # the test files do not depend on each other: each is a run of its own, the longest first
        def one(f):
            base = Path(d) / ("tmp_" + Path(f).stem)
            r = subprocess.run([sys.executable, "-m", "pytest", "-q", "--no-header", "--tb=short", "-p", "page_coverage",
                                "-p", "no:cacheprovider", f"--basetemp={base}", f, *(["-k", a.k] if a.k else [])],
                               cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
            print(f"{Path(f).name}: {(r.stdout.strip().splitlines() or ['no answer'])[-1]}", flush=True)
            if r.returncode not in (0, 5):
                print(r.stdout[-6000:], r.stderr[-2000:], flush=True)
            return r.returncode in (0, 5)
        files.sort(key=lambda f: -Path(f).stat().st_size)
        with ThreadPoolExecutor(a.jobs) as pool:
            failed = 0 if all(list(pool.map(one, files))) else 1
        if a.keep:
            shutil.copytree(d, a.keep, dirs_exist_ok=True, ignore=shutil.ignore_patterns("tmp_*"))
        if failed:
            print("Some tests failed, so nothing is recorded: a list made from them would tick what does not work.")
            raise SystemExit(failed)
        raise SystemExit(1 if write(*merge(d)) else 0)


if __name__ == "__main__":
    main()
