"""The scoring page draws what the blind set holds: pixels read back from the canvas and compared with
hand-worked values (review of 1.26.31, part 3).

The demo project's first images are replaced by small made-up images whose values are chosen so the
expected screen levels can be worked out by hand. One Chromium for the module, a new page per test.
Needs Playwright with Chromium (skipped without it).
"""
import json
import math
import os
import shutil
import threading
from contextlib import contextmanager

import numpy as np
import pytest
from PIL import Image

from wormscore.server import make_server

from test_scoring_page import playwright  # noqa: F401  (module-scoped Playwright fixture, reused)

sync_api = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def chromium(playwright):  # noqa: F811
    """The browser the page tests use: Chromium, or what WORMSCORE_ENGINE names ("webkit" is Safari's engine, which the Mac app's
    window has too)."""
    engine = os.environ.get("WORMSCORE_ENGINE") or "chromium"
    try:
        b = getattr(playwright, engine).launch()
    except Exception as exc:          # the engine is not installed on this computer
        pytest.skip(f"{engine} is not installed for Playwright ({type(exc).__name__})")
    yield b
    b.close()


# ------------------------------------------------------------------ made-up images

def png16(path, a):
    """16-bit values packed as the blind set packs them: red = high byte, green = low byte."""
    a = np.asarray(a, np.uint16)
    Image.fromarray(np.dstack([(a >> 8).astype(np.uint8), (a & 255).astype(np.uint8),
                               np.zeros(a.shape, np.uint8)]), "RGB").save(path)


def write_image(project, code, planes, pixel_um, z_step_um, enhanced, full, identity=None, flags=(),
                counted=True, candidates=None):
    """Replace blind/<code> with the given stack (n_z, height, width)."""
    planes = np.asarray(planes, np.uint16)
    n_z, hgt, wid = planes.shape
    d = project / "blind" / code
    shutil.rmtree(d)
    (d / "planes").mkdir(parents=True)
    for z in range(n_z):
        png16(d / "planes" / f"z{z:02d}.png", planes[z])
    png16(d / "mip.png", planes.max(0))
    if identity is not None:
        identity = np.asarray(identity, np.uint8)
        (d / "identity").mkdir()
        for z in range(n_z):
            Image.fromarray(identity[z], "L").save(d / "identity" / f"z{z:02d}.png")
        Image.fromarray(identity.max(0), "L").save(d / "identity_mip.png")
    cands = candidates or []
    masks = []
    for c in cands:
        yy, xx = np.mgrid[:hgt, :wid]
        masks.append((yy - c["y"]) ** 2 + (xx - c["x"]) ** 2 <= c["r"] ** 2)
    np.savez_compressed(d / "candidates.npz", *(masks or [np.zeros((hgt, wid), bool)]))
    meta = {"code": code, "n_z": n_z, "width": wid, "height": hgt, "pixel_um": pixel_um, "z_step_um": z_step_um,
            "display_um_per_px": 0.2, "frame_px": 940, "has_brightfield": False,
            "full_range": list(full), "enhanced_range": list(enhanced), "saturation_value": full[1],
            "flags": list(flags), "candidates": [{**c, "best_z_at_stack_edge": False, "saturated": False} for c in cands],
            "same_field_as": [], "counted_by_default": counted}
    if identity is not None:
        meta["has_identity"] = True
    (d / "meta.json").write_text(json.dumps(meta, indent=1))


# W0001, "blocks": 48 x 40 pixels of 0.8 um (4 screen pixels each at 0.2 um per screen pixel), 3 planes.
# Background 1000 in every plane; one 8 x 8 block per plane, so the projection shows all three:
#   plane 1: block A, x 4..11,  y 4..11, value 2100
#   plane 2: block B, x 20..27, y 4..11, value 2600
#   plane 3: block C, x 36..43, y 4..11, value 3500
# Enhanced range 1000..3000 and Standard 0..4095 (set in meta.json; the image's own range is 1000..3500).
BLOCKS = {"A": (4, 2100, 0), "B": (20, 2600, 1), "C": (36, 3500, 2)}


def blocks_stack():
    p = np.full((3, 40, 48), 1000, np.uint16)
    for x0, v, z in BLOCKS.values():
        p[z, 4:12, x0:x0 + 8] = v
    return p


# W0002, "point": 48 x 40 pixels of 0.8 um, 3 planes 4 um apart (z stretched 4 / 0.8 = 5 times), background
# 100 and one bright voxel of 1100 at x 20, y 10 in plane 3. Enhanced range 100..1100.
def point_stack():
    p = np.full((3, 40, 48), 100, np.uint16)
    p[2, 10, 20] = 1100
    return p


def make_project(fresh_project, identity=False):
    ident_blocks = ident_point = None
    if identity:
        # the identity channel (8-bit, drawn as it is): 100 on blocks A and B in their own planes;
        # in the point image one voxel of 200 at x 30, y 30 in plane 1
        ident_blocks = np.zeros((3, 40, 48), np.uint8)
        ident_blocks[0, 4:12, 4:12] = 100
        ident_blocks[1, 4:12, 20:28] = 100
        ident_point = np.zeros((3, 40, 48), np.uint8)
        ident_point[0, 30, 30] = 200
        cfg = json.loads((fresh_project / "config.json").read_text(encoding="utf-8"))
        cfg["marker"] = {"color": [0, 1, 0]}
        cfg["identity"] = {"preset": "mCherry", "color": [0, 1, 1]}
        (fresh_project / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    write_image(fresh_project, "W0001", blocks_stack(), 0.8, 1.0, (1000, 3000), (0, 4095), identity=ident_blocks,
                candidates=[{"rank": 1, "y": 8, "x": 24, "r": 3.0}])
    write_image(fresh_project, "W0002", point_stack(), 0.8, 4.0, (100, 1100), (0, 4095), identity=ident_point)
    # W0003: a field 1024 pixels of 0.6 um wide (614 um), 8 rows, all at the top of the Enhanced range
    write_image(fresh_project, "W0003", np.full((1, 8, 1024), 3000, np.uint16), 0.6, 1.0, (1000, 3000), (0, 4095))
    return fresh_project


@contextmanager
def serving(project):
    srv = make_server(project, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        yield srv, f"http://127.0.0.1:{srv.server_address[1]}/"
    finally:
        srv.shutdown()
        srv.server_close()


@pytest.fixture
def blocks(fresh_project):
    return make_project(fresh_project)


@pytest.fixture
def two_channels(fresh_project):
    return make_project(fresh_project, identity=True)


def opened(browser, url, code="W0001"):
    page = browser.new_page(viewport={"width": 1536, "height": 785})
    page.goto(url)
    page.wait_for_function("typeof st !== 'undefined' && st.code && st.drawn && !st.loading")
    if page.evaluate("st.code") != code:
        show(page, code)
    return page


def show(page, code):
    """Another image, whatever is not saved on this one: when every question is answered the page asks first (test_first_day)."""
    page.evaluate("c => { openWorm(c); }", code)
    page.wait_for_function("c => st.dialogOpen || st.code === c", arg=code)
    if page.evaluate("st.dialogOpen && [SAVE_FIRST, SAVE_AGAIN].some(w => document.querySelector('#leaveTitle').textContent === w.title)"):
        page.locator("#leaveGo").click()
    page.wait_for_function("c => st.code === c && !st.loading && st.drawn && st.drawn.vals === st.mip", arg=code)


def posts(page):
    """Every POST the page sends from now on (its address and body)."""
    out = []
    page.on("request", lambda r: out.append((r.url, r.post_data)) if r.method == "POST" else None)
    return out


def canvas_px(page, x, y):
    return page.evaluate("([x, y]) => Array.from(ctx.getImageData(x, y, 1, 1).data.slice(0, 3))", [x, y])


def image_px(page, x, y):
    """The colour drawn for one image pixel, before it is scaled onto the screen canvas."""
    return page.evaluate("([x, y]) => Array.from(offCtx.getImageData(x, y, 1, 1).data.slice(0, 3))", [x, y])


def origin(page, wid, hgt, s):
    """Where the image's top left corner is on the canvas: centred in the 940-pixel frame (hand-worked,
    with the canvas's own height for the frame's height)."""
    fh = page.evaluate("cv.height")
    return (940 - wid * s) / 2, (fh - hgt * s) / 2


def block_centre_on_canvas(page, name):
    """The canvas pixel at the middle of a block of W0001 (4 canvas pixels per image pixel)."""
    ox, oy = origin(page, 48, 40, 4)
    x0 = BLOCKS[name][0]
    return int(ox + (x0 + 4) * 4) + 1, int(oy + 8 * 4) + 1


# ------------------------------------------------------------------ what is drawn

def level(v, lo, hi):
    """A value's screen level on a linear display range, as the Methods state it."""
    return round(min(255.0, max(0.0, (v - lo) / (hi - lo) * 255)))


def test_hand_worked_levels():
    # Enhanced 1000..3000: 2100 -> 1100 / 2000 * 255 = 140.25; 2600 -> 1600 / 2000 * 255 = 204; 3500 -> clipped 255
    assert [level(v, 1000, 3000) for v in (1000, 2100, 2600, 3500)] == [0, 140, 204, 255]
    # Standard 0..4095: 1000 -> 62.27; 2100 -> 130.77; 2600 -> 161.90; 3500 -> 217.95
    assert [level(v, 0, 4095) for v in (1000, 2100, 2600, 3500)] == [62, 131, 162, 218]


def test_standard_and_enhanced_are_drawn_linearly_from_the_ranges_in_meta(chromium, blocks):
    with serving(blocks) as (_, url):
        page = opened(chromium, url)
        assert page.evaluate("st.range") == "enhanced"
        # green reporter: the level is in green only; red and blue stay 0
        for name, want in (("A", 140), ("B", 204), ("C", 255)):
            assert canvas_px(page, *block_centre_on_canvas(page, name)) == [0, want, 0], name
        ox, oy = origin(page, 48, 40, 4)
        assert canvas_px(page, int(ox + 30 * 4), int(oy + 20 * 4)) == [0, 0, 0]          # background 1000 = the low end
        page.keyboard.press("e")                                                          # E: Standard
        page.wait_for_function("st.range === 'full'")
        for name, want in (("A", 131), ("B", 162), ("C", 218)):
            assert canvas_px(page, *block_centre_on_canvas(page, name)) == [0, want, 0], name
        assert canvas_px(page, int(ox + 30 * 4), int(oy + 20 * 4)) == [0, 62, 0]
        page.locator("[data-range=enhanced]").click()
        assert canvas_px(page, *block_centre_on_canvas(page, "A")) == [0, 140, 0]


def test_the_image_drawn_is_the_one_of_the_code_shown(chromium, blocks):
    with serving(blocks) as (_, url):
        page = opened(chromium, url)
        # each plane shows its own block only (Enhanced levels from the test above)
        page.evaluate("setView('plane')")
        for z, lit in ((0, "A"), (1, "B"), (2, "C")):
            page.evaluate(f"setZ({z})")
            page.wait_for_function(f"st.drawn && st.drawn.vals === st.planes[{z}]")
            for name in BLOCKS:
                want = {"A": 140, "B": 204, "C": 255}[name] if name == lit else 0
                assert canvas_px(page, *block_centre_on_canvas(page, name)) == [0, want, 0], (z, name)
        # another code (not the one decoded ahead): its own pixels, the wide field at the top of the range
        show(page, "W0003")
        assert page.evaluate("cv.width") == 3072
        assert canvas_px(page, 3070, page.evaluate("Math.floor(cv.height / 2)")) == [0, 255, 0]
        assert image_px(page, 1023, 7) == [0, 255, 0]
        # the next code (decoded ahead): the point image, one lit pixel at x 20, y 10 and none at block A
        show(page, "W0002")
        assert image_px(page, 20, 10) == [0, 255, 0] and image_px(page, 8, 8) == [0, 0, 0]
        show(page, "W0001")
        assert image_px(page, 8, 8) == [0, 140, 0] and image_px(page, 20, 10) == [0, 204, 0]     # blocks A and B
        assert image_px(page, 30, 20) == [0, 0, 0]


def test_the_scale_bar_is_10_um_at_the_image_pixel_size(chromium, blocks):
    with serving(blocks) as (_, url):
        page = opened(chromium, url)
        ox, oy = origin(page, 48, 40, 4)
        # the bar starts 10 canvas pixels in from the image's lower left corner and is 3 pixels high
        row = math.floor(oy + 40 * 4 - 10) + 1
        line = page.evaluate("y => Array.from(ctx.getImageData(0, y, cv.width, 1).data)", row)
        white = [x for x in range(len(line) // 4) if min(line[4 * x:4 * x + 3]) >= 250]
        # 10 um at 0.8 um per image pixel is 12.5 image pixels; 4 canvas pixels each: 50 canvas pixels
        assert len(white) == round(10 / 0.8 * 4) == 50
        assert white == list(range(white[0], white[0] + 50)) and white[0] == ox + 10
        # in the wide field (0.6 um, 3 canvas pixels per image pixel; 8 rows, drawn green) it is the same
        # 10 um: 16.7 image pixels x 3 = 50 canvas pixels, starting 10 in from the image's left edge (0)
        show(page, "W0003")
        fh = page.evaluate("cv.height")
        row = math.floor((fh - 8 * 3) / 2 + 8 * 3 - 10) + 1
        line = page.evaluate("y => Array.from(ctx.getImageData(0, y, cv.width, 1).data)", row)
        white = [x for x in range(len(line) // 4) if min(line[4 * x:4 * x + 3]) >= 250]
        assert white == list(range(10, 10 + round(10 / 0.6 * 3)))


def test_a_field_wider_than_188_um_is_drawn_whole_and_shrunk_to_fit(chromium, blocks):
    # Documented limit (METHODS.md, review #18): an image wider than the 940 x 0.2 = 188 um frame makes the
    # canvas larger and the page shrinks it to fit, so it is shown smaller than the others.
    with serving(blocks) as (_, url):
        page = opened(chromium, url)
        size = "() => [cv.width, parseFloat(cv.style.width), document.querySelector('#canvasWrap').clientWidth]"
        frame, frame_css, wrap = page.evaluate(size)
        assert frame == 940 and frame_css <= wrap
        show(page, "W0003")
        wide, wide_css, wrap2 = page.evaluate(size)
        assert wide == round(1024 * 0.6 / 0.2) == 3072 and wide_css <= wrap2       # the whole field, inside the window
        # screen pixels per um, wide field over the others: 940 / 3072 = 0.306, "about a third"
        assert (wide_css / wide) / (frame_css / frame) == pytest.approx(940 / 3072, rel=0.01)
        assert canvas_px(page, 1, page.evaluate("Math.floor(cv.height / 2)")) == [0, 255, 0]      # first column drawn
        assert canvas_px(page, 3071, page.evaluate("Math.floor(cv.height / 2)")) == [0, 255, 0]   # and the last


def test_identity_and_reporter_colours_are_added_and_keys_1_2_3_pick_the_channel(chromium, two_channels):
    with serving(two_channels) as (_, url):
        page = opened(chromium, url)
        assert page.evaluate("st.cfg.marker_color") == [0, 1, 0] and page.evaluate("st.cfg.identity.color") == [0, 1, 1]
        assert page.evaluate("st.chan") == "both"
        # both: reporter green (A 140, B 204) plus identity 100 in green and blue; B's green 304 is capped at 255
        a, b, c = (block_centre_on_canvas(page, n) for n in "ABC")
        assert canvas_px(page, *a) == [0, 140 + 100, 100]
        assert canvas_px(page, *b) == [0, 255, 100]
        assert canvas_px(page, *c) == [0, 255, 0]           # C has no identity signal
        page.keyboard.press("1")                            # reporter alone
        page.wait_for_function("st.chan === 'reporter'")
        assert [canvas_px(page, *p) for p in (a, b)] == [[0, 140, 0], [0, 204, 0]]
        page.keyboard.press("2")                            # identity alone
        page.wait_for_function("st.chan === 'identity'")
        assert [canvas_px(page, *p) for p in (a, b, c)] == [[0, 100, 100], [0, 100, 100], [0, 0, 0]]
        page.keyboard.press("3")
        page.wait_for_function("st.chan === 'both'")
        assert canvas_px(page, *a) == [0, 240, 100]


# ------------------------------------------------------------------ the 3D view

def test_3d_at_0_and_0_is_the_maximum_projection(chromium, blocks):
    with serving(blocks) as (_, url):
        page = opened(chromium, url)
        page.wait_for_function("st.planesDone")
        page.evaluate("() => { window.flat = Array.from(ctx.getImageData(0, 0, cv.width, cv.height).data); }")
        page.keyboard.press("d")
        page.wait_for_function("st.view === '3d'")
        assert page.evaluate("st.angle") == 0 and page.evaluate("st.tilt") == 0
        same = "() => { const d = ctx.getImageData(0, 0, cv.width, cv.height).data; return d.length === flat.length && flat.every((v, i) => v === d[i]); }"
        assert page.evaluate(same)
        # and the turn itself at 0 and 0, worked out from the planes, is the projection pixel for pixel
        for code in ("W0001", "W0002"):
            show(page, code)
            page.wait_for_function("st.planesDone")
            assert page.evaluate("async () => { const r = await render3d(st.openSeq, 0, 0); return r.img.every((v, i) => v === st.mip[i]); }")


def turned_to(page, a, t):
    page.wait_for_function("([a, t]) => st.angle === a && st.tilt === t && st.drawn && st.drawn.vals === st.rot.get(`${a},${t}`)?.img",
                           arg=[a, t], timeout=15000)


def brightest(page, channel=1):
    """The image pixel drawn brightest in one colour channel (x, y) and its level."""
    return page.evaluate("""ch => { const d = offCtx.getImageData(0, 0, off.width, off.height).data;
        let best = -1, at = -1; for (let i = 0; i < d.length / 4; i++) if (d[4 * i + ch] > best) { best = d[4 * i + ch]; at = i; }
        return [at % off.width, Math.floor(at / off.width), best]; }""", channel)


def test_3d_turns_and_tilts_in_5_degree_steps_to_60_with_z_stretched(chromium, blocks):
    with serving(blocks) as (srv, url):
        page = opened(chromium, url, "W0002")
        page.wait_for_function("st.planesDone")
        sent = posts(page)
        before = sorted(p.name for p in blocks.rglob("*") if "scoring" in p.parts)
        page.keyboard.press("d")
        for _ in range(6):                 # six presses of 5 degrees
            page.keyboard.press("ArrowRight")
        assert page.locator("#aText").inner_text() == "30°"
        turned_to(page, 30, 0)
        # The bright voxel (x 20, y 10, plane 3) turned 30 degrees about the vertical axis through the stack's
        # middle. Middle: x (48 - 1) / 2 = 23.5; z in pixels, stretched 4 / 0.8 = 5: planes at 0, 5, 10, middle 5.
        # x' = (20 - 23.5) cos 30 + (10 - 5) sin 30 + 23.5 = -3.031 + 2.5 + 23.5 = 22.97 -> pixel 23 (rounded)
        # (without the stretch it would be -3.031 + 0.5 + 23.5 = 20.97 -> 21; turned the other way 17.97 -> 18)
        assert brightest(page) == [23, 10, 255]
        # Between two planes, ceil(5 x sin 30) = 3 steps are blended in. Between planes 2 (100) and 3 (1100) at x 20:
        #   a third of the way: 100 x 2/3 + 1100 / 3 = 433.3 at z 6.67: x' = -3.031 + 1.667 x 0.5 + 24 = 21.80 -> 21,
        #     level 333.3 / 1000 x 255 = 85
        #   two thirds: 766.7 at z 8.33: x' = -3.031 + 3.333 x 0.5 + 24 = 22.64 -> 22, level 170
        assert [image_px(page, x, 10)[1] for x in range(20, 25)] == [0, 85, 170, 255, 0]
        # the keys line says which plane the brightest point under the cursor is in: plane 3
        ox, oy = origin(page, 48, 40, 4)
        box = page.locator("#cv").bounding_box()
        k = box["width"] / page.evaluate("cv.width")
        page.mouse.move(box["x"] + (ox + 23.5 * 4) * k, box["y"] + (oy + 10.5 * 4) * k)
        assert page.locator("#depthTip").inner_text() == "Brightest here: plane 3 of 3 · double-click to open it"
        # back to 0, then tilt 30 about the horizontal axis (middle y (40 - 1) / 2 = 19.5):
        # y' = (10 - 19.5) cos 30 + (10 - 5) sin 30 + 19.5 = -8.227 + 2.5 + 19.5 = 13.77 -> row 14; x stays 20
        for _ in range(6):
            page.keyboard.press("ArrowLeft")
        for _ in range(6):
            page.keyboard.press("ArrowUp")
        assert page.locator("#tText").inner_text() == "30°" and page.locator("#aText").inner_text() == "0°"
        turned_to(page, 0, 30)
        assert brightest(page) == [20, 14, 255]
        # the limit is 60 either way: 13 more presses stop at 60
        for _ in range(13):
            page.keyboard.press("ArrowUp")
            page.keyboard.press("ArrowLeft")
        assert page.evaluate("[st.angle, st.tilt]") == [-60, 60]
        assert page.locator("#aText").inner_text() == "-60°" and page.locator("#tText").inner_text() == "60°"
        assert page.evaluate("[aSlider.min, aSlider.max, aSlider.step]") == ["-60", "60", "5"]
        # nothing was sent to be saved, and nothing was written
        page.wait_for_timeout(300)
        assert sent == []
        assert sorted(p.name for p in blocks.rglob("*") if "scoring" in p.parts) == before


def test_3d_turns_the_identity_channel_with_its_own_brightest_point(chromium, two_channels):
    with serving(two_channels) as (_, url):
        page = opened(chromium, url, "W0002")
        page.wait_for_function("st.planesDone")
        page.evaluate("setAngle(30, 0)")
        turned_to(page, 30, 0)
        # reporter voxel: pixel 23, row 10 (as in the test above), green only
        assert image_px(page, 23, 10) == [0, 255, 0]
        # identity voxel (x 30, y 30, plane 1 at z 0): x' = (30 - 23.5) cos 30 + (0 - 5) sin 30 + 23.5
        # = 5.629 - 2.5 + 23.5 = 26.63 -> pixel 27, row 30; drawn as it is, 200, in green and blue
        assert image_px(page, 27, 30) == [0, 200, 200]
        assert brightest(page, 2) == [27, 30, 200]


def test_3d_turns_images_over_1_5_million_pixels_at_half_size(chromium, blocks):
    # 1250 x 1250 = 1.56 million pixels, 0.5 um, 2 planes 1 um apart. One lit pixel of 1100 at x 1000, y 600 in
    # plane 1, and a dimmer 600 at x 1001, y 601, in the same 2 x 2 block. Enhanced range 100..1100.
    p = np.full((2, 1250, 1250), 100, np.uint16)
    p[0, 600, 1000] = 1100
    p[0, 601, 1001] = 600
    write_image(blocks, "W0004", p, 0.5, 1.0, (100, 1100), (0, 4095))
    with serving(blocks) as (_, url):
        page = opened(chromium, url, "W0004")
        page.wait_for_function("st.planesDone")
        page.evaluate("setAngle(5, 0)")
        turned_to(page, 5, 0)
        lit = page.evaluate("""() => { const d = offCtx.getImageData(0, 0, off.width, off.height).data, out = [];
            for (let i = 0; i < d.length / 4; i++) if (d[4 * i + 1] === 255) out.push([i % off.width, Math.floor(i / off.width)]);
            return out; }""")
        # Half size: 625 x 625, each pixel the brightest of 2 x 2, so the block (500, 300) holds 1100. The
        # stretch is 1 / (0.5 x 2) = 1, planes at z 0 and 1, middle 0.5; middle x (625 - 1) / 2 = 312.
        # x' = (500 - 312) cos 5 + (0 - 0.5) sin 5 + 312 = 187.285 - 0.044 + 312 = 499.24 -> 499, row 300,
        # shown back at full size as the 2 x 2 pixels x 998..999, y 600..601.
        # (At full size it would be one pixel: (1000 - 624.5) cos 5 + (0 - 1) sin 5 + 624.5 = 998.48 -> 998.)
        assert sorted(lit) == [[998, 600], [998, 601], [999, 600], [999, 601]]


def test_the_brightest_plane_under_the_cursor_is_shown_and_opens_on_double_click(chromium, blocks):
    with serving(blocks) as (_, url):
        page = opened(chromium, url)
        page.wait_for_function("st.planesDone")
        box = page.locator("#cv").bounding_box()
        k = box["width"] / page.evaluate("cv.width")
        at = lambda x, y: (box["x"] + x * k, box["y"] + y * k)
        tip = page.locator("#depthTip")
        for name, plane in (("A", 1), ("B", 2), ("C", 3)):
            page.mouse.move(*at(*block_centre_on_canvas(page, name)))
            assert tip.inner_text() == f"Brightest here: plane {plane} of 3 · double-click to open it", name
        ox, oy = origin(page, 48, 40, 4)
        page.mouse.move(*at(ox + 30 * 4, oy + 25 * 4))             # unlit background: no plane is said
        assert tip.is_hidden()
        page.mouse.dblclick(*at(*block_centre_on_canvas(page, "B")))
        page.wait_for_function("st.view === 'plane'")
        assert page.evaluate("st.z") == 1 and page.locator("#zText").inner_text() == "plane 2 of 3"


def test_the_arrow_keys_move_planes_right_and_up_forward(chromium, blocks):
    with serving(blocks) as (_, url):
        page = opened(chromium, url)
        assert page.evaluate("[st.view, st.z]") == ["mip", 1]       # opens on the projection, the middle plane chosen
        page.locator("#cv").click(position={"x": 5, "y": 5})
        page.keyboard.press("ArrowRight")                            # from the projection: opens the plane shown
        assert page.evaluate("[st.view, st.z]") == ["plane", 1]
        page.keyboard.press("ArrowRight")
        assert page.evaluate("st.z") == 2 and page.locator("#zText").inner_text() == "plane 3 of 3"
        page.keyboard.press("ArrowRight")                            # stops at the last plane
        assert page.evaluate("st.z") == 2
        page.keyboard.press("ArrowLeft")
        page.keyboard.press("ArrowDown")
        assert page.evaluate("st.z") == 0 and page.locator("#zText").inner_text() == "plane 1 of 3"
        page.keyboard.press("ArrowUp")
        assert page.evaluate("st.z") == 1


# ------------------------------------------------------------------ the form

def edit_scoring(project, **changes):
    cfg = json.loads((project / "config.json").read_text(encoding="utf-8"))
    cfg["scoring"].update(changes)
    (project / "config.json").write_text(json.dumps(cfg), encoding="utf-8")


DENDRITE = {"id": "dendrite", "label": "dendrite visible?", "options": ["yes", "no", "can't tell"],
            "required": True, "skip_when_calls": ["missing"]}
ADULT = {"id": "adult", "label": "Adult?", "options": ["yes", "no"], "required": True}
PROCESS = {"id": "process", "label": "Process reaches the ring?", "options": ["yes", "no"], "required": True}
# more than 7 answers: asked as a list, not buttons; not required
STAGE = {"id": "stage", "label": "Stage", "options": ["L1", "L2", "L3", "L4", "young adult", "day 1", "day 2", "older"]}


def pick(page, name, value):
    page.locator(f'#scoreForm input[name="{name}"][value="{value}"]').click()


def save(page):
    page.locator("#scoreForm button[type=submit]").click()


def score_posts(sent):
    return [json.loads(body) for url, body in sent if url.endswith("/score")]


def test_cells_seen_calls_confidence_and_required_questions_are_asked_before_saving(chromium, blocks):
    edit_scoring(blocks, neuron_questions=[DENDRITE], side_questions=[PROCESS], animal_questions=[ADULT, STAGE])
    with serving(blocks) as (srv, url):
        page = opened(chromium, url)
        sent = posts(page)
        save(page)
        assert page.locator("#saveMsg").inner_text() == "Before saving: say whether the image is usable."
        pick(page, "usable", "yes")
        save(page)
        assert page.locator("#saveMsg").inner_text() == (
            "Before saving: count the cell bodies; score all 2 neurons; answer the left and right questions marked *; "
            "answer the questions about this animal marked *; pick a confidence.")
        for name, value in (("cells_seen", "1"), ("n1_call", "normal"), ("n2_call", "dim"), ("confidence", "sure")):
            pick(page, name, value)
        save(page)
        # the required dendrite question for both neurons, the side question and the animal question are still open
        assert page.locator("#saveMsg").inner_text() == (
            "Before saving: answer the questions marked *; answer the left and right questions marked *; "
            "answer the questions about this animal marked *.")
        assert page.evaluate("[...document.querySelectorAll('#scoreForm .missing')].map(e => e.className)") == \
            ["qset neuron n1 missing", "qset neuron n2 missing", "qset side-qs missing", "qset animal-qs missing"]
        pick(page, "n1_dendrite", "yes")
        pick(page, "n2_dendrite", "no")
        pick(page, "left_process", "yes")                    # one side only
        save(page)
        assert page.locator("#saveMsg").inner_text() == (
            "Before saving: answer the left and right questions marked *; answer the questions about this animal marked *.")
        pick(page, "right_process", "no")
        save(page)
        assert page.locator("#saveMsg").inner_text() == "Before saving: answer the questions about this animal marked *."
        assert score_posts(sent) == []                       # nothing was sent while an answer was missing
        assert page.locator('#scoreForm select[name="a_stage"]').count() == 1
        page.locator('#scoreForm select[name="a_stage"]').select_option("day 1")
        pick(page, "a_adult", "yes")
        save(page)
        page.wait_for_function("document.querySelector('#saveMsg').textContent.startsWith('Saved ') || st.tab === 'mark'")
        body = score_posts(sent)[0]
        saved = srv.project.load("scores.json", {})["W0001"]
        for k, v in (("usable", "yes"), ("cells_seen", "1"), ("n1_call", "normal"), ("n2_call", "dim"),
                     ("n1_dendrite", "yes"), ("n2_dendrite", "no"), ("left_process", "yes"), ("right_process", "no"),
                     ("a_adult", "yes"), ("a_stage", "day 1"), ("confidence", "sure"),
                     ("count_this_image", "yes"), ("display_preset_when_saved", "enhanced")):
            assert body[k] == saved[k] == v, k


def test_answers_are_kept_as_a_draft_and_come_back_after_a_reload(chromium, blocks):
    with serving(blocks) as (srv, url):
        page = opened(chromium, url)
        sent = posts(page)
        pick(page, "usable", "yes")
        pick(page, "n1_call", "dim")
        page.locator("#scoreForm textarea[name=notes]").fill("faint")
        for _ in range(200):                                 # a draft is sent a moment after the last change
            if srv.project.drafts().get("W0001", {}).get("values", {}).get("notes") == "faint":
                break
            page.wait_for_timeout(50)
        assert any(u.endswith("/draft") for u, b in sent)
        drafted = srv.project.drafts()["W0001"]["values"]
        assert (drafted["usable"], drafted["n1_call"], drafted["notes"]) == ("yes", "dim", "faint")
        assert srv.project.load("scores.json", {}) == {}     # a draft is never a score
        page.reload()
        page.wait_for_function("typeof st !== 'undefined' && st.code === 'W0001' && st.drawn && !st.loading")
        assert page.locator("#saveMsg").inner_text().startswith("Restored answers you had not saved (")
        assert page.evaluate("['usable', 'n1_call', 'notes'].map(n => document.querySelector('#scoreForm').elements[n].value)") == \
            ["yes", "dim", "faint"]
        assert page.locator("#list button", has_text="W0001").get_attribute("aria-label") == "W0001, started, not saved"


def test_brightfield_is_added_at_half_strength_and_left_out_of_3d(chromium, blocks):
    # brightfield (8-bit, contrast set per image when built) is drawn at half strength under the reporter
    Image.fromarray(np.full((40, 48), 100, np.uint8), "L").save(blocks / "blind" / "W0001" / "brightfield.png")
    f = blocks / "blind" / "W0001" / "meta.json"
    meta = json.loads(f.read_text())
    meta["has_brightfield"] = True
    f.write_text(json.dumps(meta, indent=1))
    with serving(blocks) as (_, url):
        page = opened(chromium, url)
        a = block_centre_on_canvas(page, "A")
        assert canvas_px(page, *a) == [0, 140, 0]
        page.keyboard.press("b")
        page.wait_for_function("st.bf && st.drawn.bf")
        # 100 x 0.5 = 50 in each colour, plus the reporter's 140 in green
        assert canvas_px(page, *a) == [50, 190, 50]
        assert image_px(page, 30, 30) == [50, 50, 50]
        page.keyboard.press("d")                              # 3D: one flat image cannot turn, so it is left out
        page.wait_for_function("st.view === '3d' && !st.drawn.bf")
        assert canvas_px(page, *a) == [0, 140, 0]
        assert page.locator("#bfToggle").is_disabled()


def test_a_question_the_call_skips_is_hidden_cleared_and_saved_empty(chromium, blocks):
    edit_scoring(blocks, neuron_questions=[DENDRITE])
    with serving(blocks) as (srv, url):
        page = opened(chromium, url)
        sent = posts(page)
        for name, value in (("usable", "yes"), ("cells_seen", "1"), ("n1_call", "normal"), ("n2_call", "normal"),
                            ("n1_dendrite", "yes"), ("n2_dendrite", "no"), ("confidence", "sure")):
            pick(page, name, value)
        n2 = '#scoreForm .neuron.n2 .nq[data-q="dendrite"]'
        assert page.locator(n2).is_visible()
        pick(page, "n2_call", "missing")                     # a call the dendrite question skips
        assert page.locator(n2).is_hidden()
        assert page.evaluate("document.querySelector('#scoreForm').elements['n2_dendrite'].value") == ""
        pick(page, "n2_call", "dim")                         # shown again, still empty
        assert page.locator(n2).is_visible()
        assert page.evaluate("document.querySelector('#scoreForm').elements['n2_dendrite'].value") == ""
        pick(page, "n2_call", "missing")
        save(page)                                           # the skipped question is not required
        page.wait_for_function("st.tab === 'mark'")
        body = score_posts(sent)[0]
        saved = srv.project.load("scores.json", {})["W0001"]
        assert body.get("n2_dendrite", "") == "" and saved["n2_dendrite"] == ""
        assert body["n1_dendrite"] == saved["n1_dendrite"] == "yes"


def test_a_restored_draft_hides_and_clears_skipped_questions_in_the_page(chromium, blocks):
    edit_scoring(blocks, neuron_questions=[DENDRITE])
    (blocks / "scoring_drafts").mkdir(exist_ok=True)
    values = {"usable": "yes", "cells_seen": "2", "n1_call": "missing", "n1_dendrite": "yes",
              "n2_call": "normal", "n2_dendrite": "no", "confidence": "unsure"}
    (blocks / "scoring_drafts" / "drafts.json").write_text(
        json.dumps({"W0001": {"values": values, "at": "2026-11-29 10:00:00"}}), encoding="utf-8")
    with serving(blocks) as (_, url):
        page = opened(chromium, url)
        assert page.locator("#saveMsg").inner_text() == \
            "Restored answers you had not saved (2026-11-29 10:00:00). Check them, then click Save."
        form = "document.querySelector('#scoreForm').elements"
        assert page.evaluate(f"['n1_call', 'n2_call', 'n2_dendrite', 'confidence'].map(n => {form}[n].value)") == \
            ["missing", "normal", "no", "unsure"]
        # neuron 1's call skips the dendrite question: hidden, and the drafted "yes" cleared
        assert page.locator('#scoreForm .neuron.n1 .nq[data-q="dendrite"]').is_hidden()
        assert page.evaluate(f"{form}['n1_dendrite'].value") == ""
        assert page.locator('#scoreForm .neuron.n2 .nq[data-q="dendrite"]').is_visible()


FOUR_FLAGS = [{"id": "repeat", "text": "Same stage position as W0005: probably the same animal imaged again."},
              {"id": "edge", "text": "The brightest spot is sharpest in the first or last plane."},
              {"id": "saturation", "text": "A suggested cell has pixels at the detector's maximum."},
              {"id": "streak", "text": "Horizontal scan-line artifact near row 12."}]


def set_flags(project, code, flags, counted):
    f = project / "blind" / code / "meta.json"
    meta = json.loads(f.read_text())
    meta["flags"], meta["counted_by_default"] = flags, counted
    f.write_text(json.dumps(meta, indent=1))


def answer_unusable(page):
    pick(page, "usable", "no")
    page.locator("#reasonSelect").select_option(index=1)


def test_the_four_confirmations_must_be_answered_and_are_saved(chromium, fresh_project):
    set_flags(fresh_project, "W0001", FOUR_FLAGS, counted=False)
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        flags = page.locator("#flags .flag")
        assert flags.count() == 4
        asked = page.evaluate("""[...document.querySelectorAll('#flags .flag')].map(f => [f.querySelector('p').textContent,
            f.querySelector('.q')?.textContent || "", [...f.querySelectorAll('label')].map(l => l.textContent.trim()),
            [...f.querySelectorAll('input')].map(i => i.value)])""")
        assert asked == [
            [FOUR_FLAGS[0]["text"], "Count this image for this animal?", ["count", "do not count"], ["count", "do not count"]],
            [FOUR_FLAGS[1]["text"], "Is the whole cell inside the stack?", ["yes", "no", "can't tell"], ["yes", "no", "can't tell"]],
            [FOUR_FLAGS[2]["text"], "", ["I have read this"], ["noted"]],
            [FOUR_FLAGS[3]["text"], "", ["I have read this"], ["noted"]]]
        # 1.28.0: a single acknowledgement is a checkbox (it can be unticked), a choice of several stays radios
        assert page.evaluate("[...document.querySelectorAll('#flags .flag input')].map(i => i.type)") == \
            ["radio", "radio", "radio", "radio", "radio", "checkbox", "checkbox"]
        pick(page, "flag_streak", "noted")
        pick(page, "flag_streak", "noted")                   # ticked, then unticked again
        assert not page.locator('#scoreForm input[name="flag_streak"]').is_checked()
        assert page.locator("#list button", has_text="W0001").get_attribute("aria-label") == \
            "W0001, not scored, 4 questions to confirm"
        sent = posts(page)
        answer_unusable(page)
        pick(page, "flag_repeat", "count")
        pick(page, "flag_edge", "can't tell")
        pick(page, "flag_saturation", "noted")
        save(page)                                           # one still unanswered
        assert page.locator("#saveMsg").inner_text() == "Before saving: answer the questions at the top."
        assert page.evaluate("[...document.querySelectorAll('#scoreForm .missing')].map(e => e.querySelector('input').name)") == ["flag_streak"]
        assert score_posts(sent) == []
        pick(page, "flag_streak", "noted")
        save(page)
        page.wait_for_function("document.querySelector('#saveMsg').textContent.startsWith('Saved ')")
        want = {"repeat": "count", "edge": "can't tell", "saturation": "noted", "streak": "noted"}
        body = score_posts(sent)[0]
        saved = srv.project.load("scores.json", {})["W0001"]
        assert body["flag_answers"] == saved["flag_answers"] == want
        # answered "count", so it is counted although the build's default was not to count it
        assert body["count_this_image"] == saved["count_this_image"] == "yes"


@pytest.mark.parametrize("flags, answer, counted, want", [
    (FOUR_FLAGS[:1], "do not count", True, "no"),
    (FOUR_FLAGS[:1], "count", False, "yes"),
    ([], None, False, "no"),                  # no repeat question: the build's default
    ([], None, True, "yes"),
])
def test_count_this_image_follows_the_repeat_answer_or_the_default(chromium, fresh_project, flags, answer, counted, want):
    set_flags(fresh_project, "W0001", flags, counted)
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        answer_unusable(page)
        if answer:
            pick(page, "flag_repeat", answer)
        save(page)
        page.wait_for_function("document.querySelector('#saveMsg').textContent.startsWith('Saved ')")
        assert srv.project.load("scores.json", {})["W0001"]["count_this_image"] == want


# ------------------------------------------------------------------ outlines

def test_a_drawn_circle_and_outline_are_posted_and_saved_in_image_pixels(chromium, blocks):
    with serving(blocks) as (srv, url):
        page = opened(chromium, url)
        page.evaluate("api(`/api/worm/${st.code}/score`, {usable: 'no', unusable_reason: 'x', flag_answers: {}})"
                      ".then(() => openWorm(st.code))")
        page.wait_for_function("document.querySelector('#markTab').getAttribute('aria-disabled') !== 'true' && st.drawn")
        page.locator("#markTab").click()
        page.locator("#sugToggle").uncheck()                  # suggested spots drawn over block B would hide it
        # Block B (image x 20..27, y 4..11) as found on the canvas: the pixels drawn at its level, 204
        # (searched between blocks A and C only, image x 14..33, so no edge of another block counts)
        ox, oy = origin(page, 48, 40, 4)
        found = page.evaluate("""([left, right]) => { const d = ctx.getImageData(0, 0, cv.width, cv.height).data;
            let x0 = 1e9, x1 = -1, y0 = 1e9, y1 = -1;
            for (let i = 0; i < d.length / 4; i++) if (d[4 * i] === 0 && d[4 * i + 1] === 204 && d[4 * i + 2] === 0) {
              const x = i % cv.width, y = Math.floor(i / cv.width);
              if (x < left || x >= right) continue;
              x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
            return [x0, x1, y0, y1]; }""", [ox + 14 * 4, ox + 34 * 4])
        cx, cy = (found[0] + found[1] + 1) / 2, (found[2] + found[3] + 1) / 2      # canvas pixels
        box = page.locator("#cv").bounding_box()
        k = box["width"] / page.evaluate("cv.width")
        at = lambda x, y: (box["x"] + x * k, box["y"] + y * k)
        s = 0.8 / 0.2                                          # canvas pixels per image pixel
        # a circle from B's middle (24, 8) dragged 3 right and 4 down: radius 5 image pixels
        page.mouse.move(*at(cx, cy))
        page.mouse.down()
        page.mouse.move(*at(cx + 3 * s, cy + 4 * s), steps=4)
        page.mouse.up()
        # an outline for Neuron 2 on three of B's corners: (20, 4), (28, 4), (28, 12)
        page.locator("#labelSeg button").nth(1).click()
        page.locator("#toolSeg button[data-tool=polygon]").click()
        corners = [(cx - 4 * s, cy - 4 * s), (cx + 4 * s, cy - 4 * s), (cx + 4 * s, cy + 4 * s)]
        page.mouse.click(*at(*corners[0]))
        page.mouse.click(*at(*corners[1]))
        page.mouse.dblclick(*at(*corners[2]))
        # a circle started outside the image is refused
        page.locator("#labelSeg button").nth(2).click()        # Background
        page.locator("#toolSeg button[data-tool=ellipse]").click()
        page.mouse.move(*at(ox - 30, oy + 20))
        page.mouse.down()
        page.mouse.move(*at(ox - 10, oy + 20), steps=3)
        page.mouse.up()
        assert page.locator("#roiMsg").inner_text() == "That region is outside the image. Draw it on the animal."
        assert page.evaluate("st.rois.length") == 2
        # a background circle inside the image, at (40, 30) with radius 3 (canvas from the hand-worked origin)
        page.mouse.move(*at(ox + 40 * s, oy + 30 * s))
        page.mouse.down()
        page.mouse.move(*at(ox + 43 * s, oy + 30 * s), steps=3)
        page.mouse.up()
        sent = posts(page)
        page.locator("#saveRois").click()
        page.wait_for_function("document.querySelector('#roiMsg').textContent === 'Saved 3 outlines'")
        rois = json.loads(next(body for u, body in sent if u.endswith("/rois")))["rois"]
        assert srv.project.load("rois.json", {})["W0001"] == rois
        circle, outline, background = rois
        assert (background["type"], background["label"]) == ("ellipse", "background")
        assert [background[k] for k in ("cx", "cy", "rx")] == pytest.approx([40, 30, 3], abs=0.3)
        assert (circle["type"], circle["label"], circle["source"]) == ("ellipse", "Neuron 1", "drawn")
        assert circle["cx"] == pytest.approx(24, abs=0.3) and circle["cy"] == pytest.approx(8, abs=0.3)
        assert circle["rx"] == circle["ry"] == pytest.approx(5, abs=0.3)
        assert (outline["type"], outline["label"]) == ("polygon", "Neuron 2")
        assert len(outline["points"]) == 3
        for got, want in zip(outline["points"], [(20, 4), (28, 4), (28, 12)]):
            assert got == pytest.approx(want, abs=0.3)
