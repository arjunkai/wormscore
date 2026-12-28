"""Record the screen recording on wormscore.org: a project from Scan data to Unblind.

    python tools/demo_video.py OUT_DIR

Makes the real-worm demo project in OUT_DIR (4 heads from Sun and Hobert 2021, downloaded once and cached),
runs the app's home server in this process with its own settings file (your settings and recent projects
are not touched), drives it in Chromium with a drawn cursor, and writes OUT_DIR/demo.mp4 (1920x1080,
about a minute and a quarter, no sound), demo-poster.webp (its first frame) and the raw frames. Waiting and
images 3 and 4 are sped up 3x; images 1 and 2 are looked at and scored at normal speed. All four are normal
animals: every cell is "normal"; the dendrite is "yes" where the screen shows it (the L2 heads) and
"can't tell" where it does not (the L1 heads). So their results are 0% and 0%: at the end the finished demo of
20 simulated worms is opened from the list, to show results with a difference. The caption says what it is.

Needs: pip install playwright pillow; python -m playwright install chromium; ffmpeg on PATH.
The scoring choices follow the demo's criteria; if the scoring form changes, adjust ANSWERS.
While it scans, the app shows the whole path of the folder, so give an OUT_DIR that may be seen (C:/Lab).
"""
import base64
import json
import subprocess
import types
import sys
import threading
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from playwright.sync_api import sync_playwright

W, H, DSF = 1280, 720, 1.5               # browser window; frames are 1920x1080
START = (int(1280 * 0.8), int(720 * 0.82))  # cursor's first spot: empty, away from the site's play button
THEME = "dark"                           # the scoring page is dark too, so the video never flips
FAST = 3.0                               # speed-up while the app works and for images 3 and 4
# The demo's codes come from this seed (for the recording only; the app draws a new random one), so the
# order is always W0001 L2 head (33 planes, dendrite plain), W0002 L1, W0003 L2, W0004 L1: the two images
# shown at normal speed are one "yes" and one "can't tell". The planes are checked before scoring.
DEMO_SEED = 1
EXPECTED_PLANES = [33, 20, 26, 21]
ANSWERS = [("usable", "yes"), ("cells_seen", "2"), ("n1_call", "normal"), ("n1_process", "yes"),
           ("n2_call", "normal"), ("n2_process", "yes"), ("confidence", "sure")]
# The dendrite answer follows what the screen shows: at the fixed brightness range the two L2 heads show it
# running to the nose, the two L1 heads only their cell bodies. The heads are told apart by their number of
# planes (L1: 20 and 21, L2: 26 and 33); this script is not a blind scorer, it only acts one out.
DENDRITE_SHOWN = {26, 33}
CAPTIONS = {1: "Scan data: find every image and read its metadata",
            2: "Set the scoring criteria, or start from a template",
            3: "Build the blind set: random codes, key sealed",
            4: "Score each coded image: no file names, no genotypes",
            5: "Unblind: results, tests and a draft Methods paragraph",
            6: "Another project, already finished: 20 simulated worms"}       # no step, so no number
INTRO, OUTRO = "wormscore: a project from start to finish", "Free and open source  ·  wormscore.org"

# a drawn cursor and a ring on each click: headless screenshots show no mouse
CURSOR = """
(() => {
  const css = `#rc-cur{position:fixed;left:0;top:0;width:22px;height:22px;z-index:2147483647;pointer-events:none;
     transform:translate(-3px,-2px)} #rc-cur svg{filter:drop-shadow(0 1px 2px rgba(0,0,0,.45))}
   .rc-ring{position:fixed;z-index:2147483646;pointer-events:none;width:34px;height:34px;margin:-17px 0 0 -17px;
     border-radius:50%;border:3px solid rgba(26,127,75,.85);animation:rcring .45s ease-out forwards}
   @keyframes rcring{from{transform:scale(.3);opacity:1}to{transform:scale(1.4);opacity:0}}`;
  const add = () => {
    if (document.getElementById('rc-cur')) return;
    const s = document.createElement('style'); s.textContent = css; document.head.appendChild(s);
    const c = document.createElement('div'); c.id = 'rc-cur';
    c.innerHTML = '<svg width="22" height="22" viewBox="0 0 22 22"><path d="M3 2 L3 18 L7.5 14 L10.5 20.5 L13.2 19.3 L10.3 13 L16.5 13 Z" fill="#fff" stroke="#111" stroke-width="1.4" stroke-linejoin="round"/></svg>';
    c.style.left = 'X0px'; c.style.top = 'Y0px'; document.body.appendChild(c);
  };
  document.addEventListener('mousemove', e => { const c = document.getElementById('rc-cur');
    if (c) { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; } }, true);
  document.addEventListener('mousedown', e => { const r = document.createElement('div'); r.className = 'rc-ring';
    r.style.left = e.clientX + 'px'; r.style.top = e.clientY + 'px'; document.body.appendChild(r);
    setTimeout(() => r.remove(), 500); }, true);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', add); else add();
})();
""".replace("X0", str(START[0])).replace("Y0", str(START[1]))

READY = "typeof st !== 'undefined' && st.code && st.mip && !st.loading"     # scoring page has drawn an image


def start_home(out):
    from wormscore import home, pipeline
    pipeline.secrets = types.SimpleNamespace(randbits=lambda k: DEMO_SEED)     # fixed codes, see DEMO_SEED
    home.SETTINGS = out / "settings.json"
    app = home.HomeApp(open_windows=False, pick=lambda title: None, opener=lambda url: None)
    srv = home.make_home_server(app)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_address[1]}", srv


def finished_demo(project):
    """The demo of 20 simulated worms, answered as its own truth file says, and unblinded."""
    import csv
    from wormscore.demo import make_demo
    from wormscore.pipeline import inventory, prepare
    from wormscore.server import Project
    from wormscore.unblind import unblind
    quiet = lambda *a, **k: None
    make_demo(project)
    inventory(project, log=quiet)
    prepare(project, log=quiet)
    read = lambda f: list(csv.DictReader(open(f, encoding="utf-8-sig")))
    truth = {r["file"]: r for r in read(project / "demo_truth.csv")}
    p = Project(project)
    for r in read(project / "key" / "key.csv"):
        t = truth[r["file"]]
        p.save_score(r["code"], {"usable": "yes", "cells_seen": "2", "n1_call": t["cell_1"], "n2_call": t["cell_2"], "n1_dendrite": "yes",
                                 "n2_dendrite": "yes", "confidence": "sure", "count_this_image": "yes", "notes": "",
                                 "display_preset_when_saved": "enhanced", "flag_answers": {}})
    unblind(project, finished=True, log=quiet)


def record(out, project, finished):
    import urllib.request
    url, srv = start_home(out)

    def post(route, body):
        req = urllib.request.Request(f"{url}/api/{route}", json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)

    post("select", {"path": str(finished)})
    post("select", {"path": str(project)})
    post("theme", {"theme": THEME})
    frames_dir = out / "frames"
    frames_dir.mkdir(exist_ok=True)
    frames, caps, speed = [], [], [1.0]

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=DSF)
        ctx.add_init_script(CURSOR)
        page = ctx.new_page()
        cdp = ctx.new_cdp_session(page)

        def on_frame(ev):
            f = frames_dir / f"{len(frames):05d}.jpg"
            f.write_bytes(base64.b64decode(ev["data"]))
            frames.append([f.name, ev["metadata"]["timestamp"], speed[0]])
            cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})

        cdp.on("Page.screencastFrame", on_frame)
        wait = page.wait_for_timeout

        def caption(n):
            caps.append([time.time(), n])

        def move(target, steps=22):
            if isinstance(target, tuple):
                x, y = target
            else:
                b = target.bounding_box()
                x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
            page.mouse.move(x, y, steps=steps)

        def click(sel, pause=350, steps=22):
            t = page.locator(sel).first if isinstance(sel, str) else sel
            # jump, not smooth-scroll, to anything near an edge, so the aim is taken where it ends up
            if t.evaluate("e => { const r = e.getBoundingClientRect(); if (r.top < 70 || r.bottom > innerHeight - 50) {"
                          " e.scrollIntoView({block: 'center', behavior: 'instant'}); return true } return false }"):
                wait(250)
            move(t, steps)
            wait(120)
            page.mouse.down()
            page.mouse.up()
            wait(pause)

        page.goto(url)
        page.wait_for_selector("#main:not(:has(.loading))")
        page.mouse.move(*START)
        wait(500)
        cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": int(W * DSF),
                                          "maxHeight": int(H * DSF), "everyNthFrame": 1})
        wait(1200)

        caption(1)
        wait(1300)
        click("button[data-k=step1]")
        speed[0] = FAST
        page.wait_for_selector("button:has-text('Scan again')", timeout=60000)
        speed[0] = 1.0
        wait(1400)

        caption(2)
        wait(800)
        click("button[data-k=form]", pause=1300)
        click("button:has-text('Start from a template')", pause=2200)
        page.mouse.wheel(0, 300)
        wait(900)
        page.keyboard.press("Escape")
        wait(500)
        click("button:text-is('Save')", pause=1200)

        caption(3)
        wait(900)
        click("button:text-is('Build blind set')", pause=1200)
        click("#modal button.primary", pause=300)
        speed[0] = FAST
        page.wait_for_selector("button:has-text('Rebuild')", timeout=300000)
        speed[0] = 1.0
        wait(1500)

        caption(4)
        wait(700)
        click("button:has-text('Start scoring')", pause=200)
        page.goto(post("score", {})["url"])     # the app opens it in its own window; here the same tab
        page.wait_for_function(READY, timeout=60000)
        move((W * 0.4, H * 0.55))
        wait(700)
        planes_by_code = page.evaluate("""async () => { const out = [];
            for (const w of st.worms) out.push((await api('/api/worm/' + w.code)).meta.n_z);
            return out; }""")
        if planes_by_code != EXPECTED_PLANES:
            sys.exit(f"codes in an unexpected order (planes {planes_by_code}, expected {EXPECTED_PLANES}); "
                     "check DEMO_SEED")
        click("button:text-is('GFP')", pause=600)    # calls are made on the reporter; NeuroPAL only helps find cells

        def brightfield(on):
            if page.locator("#bfToggle").is_checked() != on:
                click("#bfToggle", pause=700)

        def look(scrub, steps):
            # brightfield shows the animal around the reporter; it is off again for the calls, since over the
            # grey animal a faint, beaded dendrite disappears and "dendrite visible" would be judged on less
            brightfield(True)
            wait(900)
            if scrub:
                click("button:text-is('Planes')", pause=500, steps=steps)
                bb = page.locator("#zSlider").bounding_box()
                y = bb["y"] + bb["height"] / 2
                move((bb["x"] + bb["width"] * 0.5, y), steps=steps)
                page.mouse.down()
                for f in [0.5, 0.35, 0.2, 0.3, 0.45, 0.6, 0.75, 0.6, 0.5]:
                    page.mouse.move(bb["x"] + bb["width"] * f, y, steps=8)
                    wait(140)
                page.mouse.up()
                wait(500)
                click("button:text-is('Projection')", pause=700, steps=steps)
            brightfield(False)
            wait(900)

        n = len(planes_by_code)
        # W0001 and W0002 at normal speed with a full look (brightfield, planes), so every call can be checked
        # on screen; W0003 and W0004 sped up, with brightfield shown and the same calls.
        for i in range(n):
            fast = i >= 2
            steps = 12 if fast else 20
            speed[0] = FAST if fast else 1.0
            page.wait_for_function(READY, timeout=60000)
            wait(300)
            look(scrub=not fast, steps=steps)
            notes = page.locator("input[name^=flag_]:visible")     # "I have read this" on a warning
            for k in range(notes.count()):
                click(notes.nth(k), pause=150, steps=steps)
            planes = planes_by_code[i]
            for name, value in ANSWERS:
                if planes not in DENDRITE_SHOWN:
                    if name.endswith("_process"):
                        value = "can't tell"
                    elif name == "confidence":
                        value = "fairly sure"       # the cells are clear, the dendrites are not
                loc = page.locator(f'input[name={name}][value="{value}"]')
                if loc.count() and loc.first.is_visible():
                    click(loc.first, pause=150 if fast else 260, steps=steps)
            wait(700)                       # a moment to see the calls before saving
            click("button:text-is('Save score')", pause=500, steps=steps)
            if i < n - 1:
                wait(400)
                old = page.evaluate("st.code")
                click("#nextBtn", pause=200, steps=steps)
                page.wait_for_function("c => st.code !== c", arg=old, timeout=30000)
            wait(900)
        speed[0] = 1.0
        wait(1200)

        page.goto(url)
        page.wait_for_selector("#main:not(:has(.loading))")
        caption(5)
        wait(1000)
        click("text=I have finished scoring", pause=500)
        click("button:text-is('Unblind')", pause=900)
        if page.locator("#modal:not([hidden]) button.primary").count():
            click("#modal:not([hidden]) button.primary", pause=300)
        speed[0] = FAST
        page.wait_for_selector("text=Last step: Unblind", timeout=300000)
        page.wait_for_function("() => !document.querySelector('[data-k=step1]')?.disabled", timeout=300000)
        speed[0] = 1.0
        wait(800)
        res = page.locator(".results-card").first
        if res.count():
            res.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'smooth'})")
        wait(3200)
        caption(6)
        click(page.locator("#recent button", has_text="simulated").first, pause=200)
        page.wait_for_function("() => [...document.querySelectorAll('.results-card')].some(e => e.innerText.includes('90%'))", timeout=30000)
        page.locator(".results-card").first.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'smooth'})")
        move((W * 0.62, H * 0.9))
        wait(4500)
        cdp.send("Page.stopScreencast")
        browser.close()
    srv.shutdown()
    if not (project / "outputs" / "unblinded" / "methods_text.md").is_file():
        sys.exit("Unblind did not finish; see the frames in " + str(frames_dir))
    return frames, caps


def make_video(out, frames, caps, fps=30, end_hold=3.0):
    cw, ch = 1920, 1080
    aw, ah = 1680, 945                    # the app, scaled, on a dark background with a caption below
    ax, ay = (cw - aw) // 2, 26
    letters = Path(__file__).parents[1] / "src" / "wormscore" / "static" / "geist.woff2"       # the app's own letters
    font, num_font = ImageFont.truetype(letters, 38), ImageFont.truetype(letters, 28)
    for f in (font, num_font):
        f.set_variation_by_axes([600])
    out_t, t = [0.0], 0.0                 # output time of each frame, with the marked stretches sped up
    for (_, t0, s0), (_, t1, _) in zip(frames, frames[1:]):
        t += (t1 - t0) / s0
        out_t.append(t)
    mask = Image.new("L", (aw, ah), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, aw - 1, ah - 1], radius=14, fill=255)
    shadow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([ax, ay + 6, ax + aw, ay + ah + 6], radius=14, fill=(0, 0, 0, 150))
    base = Image.new("RGB", (cw, ch), (32, 32, 32))      # a neutral grey, lighter than the app: its edge shows
    base.paste(shadow.filter(ImageFilter.GaussianBlur(14)), (0, 0), shadow.filter(ImageFilter.GaussianBlur(14)))

    def compose(src, cap):
        im = base.copy()
        im.paste(Image.open(out / "frames" / src).convert("RGB").resize((aw, ah), Image.LANCZOS), (ax, ay), mask)
        d = ImageDraw.Draw(im)
        n, text = cap
        cy = ay + ah + (ch - ay - ah) // 2
        r = 22
        x = (cw - d.textlength(text, font=font) - (2 * r + 18 if n else 0)) / 2
        if n:
            d.ellipse([x, cy - r, x + 2 * r, cy + r], fill=(26, 127, 75))
            d.text((x + r, cy), str(n), font=num_font, fill="white", anchor="mm")
            x += 2 * r + 18
        d.text((x, cy), text, font=font, fill=(236, 239, 242), anchor="lm")
        return im

    def caption_at(src_time):
        cur = (0, INTRO)
        for ct, n in caps:
            if ct <= src_time:
                cur = (n if n < 6 else 0, CAPTIONS[n])
        return cur

    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{cw}x{ch}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "slow",
                           "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out / "demo.mp4")],
                          stdin=subprocess.PIPE)
    k, last_key, last = 0, None, None
    total = out_t[-1] + end_hold
    for i in range(int(total * fps)):
        ot = i / fps
        while k + 1 < len(frames) and out_t[k + 1] <= ot:
            k += 1
        cap = (0, OUTRO) if ot > out_t[-1] + 0.3 else caption_at(frames[k][1])
        if (frames[k][0], cap) != last_key:
            last_key, last = (frames[k][0], cap), compose(frames[k][0], cap)
        if i == int(0.5 * fps):
            last.save(out / "demo-poster.webp", quality=85, method=6)    # full size: sharp on high-density screens
        ff.stdin.write(last.tobytes())
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg failed")
    print(f"{out / 'demo.mp4'}: {total:.1f} s")


def main():
    out = Path(sys.argv[1]).resolve()
    project = out / "Projects" / "BAG demo"
    if project.exists():
        sys.exit(f"{project} exists: give an empty OUT_DIR")
    out.mkdir(parents=True, exist_ok=True)
    from wormscore.realdemo import make_real_demo
    make_real_demo(project, log=lambda *a: None)
    finished = out / "Projects" / "Demo worms"
    finished_demo(finished)
    frames, caps = record(out, project, finished)
    (out / "frames.json").write_text(json.dumps(frames))
    make_video(out, frames, caps)


if __name__ == "__main__":
    main()
