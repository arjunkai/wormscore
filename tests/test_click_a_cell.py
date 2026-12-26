"""Click a cell (1.30.0): the edge of a cell found from one click, saved as an outline, and measured as one."""
import copy
import http.client
import json
import shutil
import threading
import time

import numpy as np
import pytest
from PIL import Image
from scipy import ndimage

from test_grainy_cells import built_by_1_29_0
from test_save_outlines import post
from wormscore import config as C
from wormscore import measure as M
from wormscore import server
from wormscore.browse import Browse
from wormscore.pipeline import prepare, read_csv

PX = 0.25
quiet = lambda *a, **k: None


def cell(yy, xx, y, x, size, px=PX, long=1.0, turn=0.0):
    """A round or stretched cell, size um in sigma, 1 at its centre."""
    u = ((yy - y) * np.sin(turn) + (xx - x) * np.cos(turn)) * px / (size * np.sqrt(long))
    v = ((yy - y) * np.cos(turn) - (xx - x) * np.sin(turn)) * px / (size / np.sqrt(long))
    return np.exp(-(u * u + v * v) / 2)


def seen(cells, seed=0, px=PX, planes=10, background=0.05, gain=5, top=255, extra=None):
    """The median-filtered projection of cells counted in single photons: (y, x, size, photons, ...) each."""
    rng = np.random.default_rng(seed)
    n = int(45 / px)
    yy, xx = np.mgrid[:n, :n]
    flat = sum((c[3] * cell(yy, xx, c[0], c[1], c[2], px, *c[4:]) for c in cells), np.zeros((n, n)))
    if extra is not None:
        flat = flat + extra(yy, xx)
    stack = np.array([rng.poisson(background + flat * np.exp(-(z - planes / 2) ** 2 / 4.5)) for z in range(planes)])
    return M.median_filter_stack(np.clip(stack * gain, 0, top).astype(np.uint16), 3).max(0)


def true_area(size):
    """um2 at or above half height of a round cell."""
    return np.pi * 2 * np.log(2) * size ** 2


def overlap(a, b):
    return (a & b).sum() / (a | b).sum()


def click(img, y, x, px=PX):
    return M.cell_at(img, px, y, x, C.DEFAULTS)[0]


# ---------------------------------------------------------------- finding the edge

@pytest.mark.parametrize("px", (0.1, 0.25, 0.5))
@pytest.mark.parametrize("photons", (2, 10, 40))
def test_a_cell_is_outlined_at_its_size_at_any_pixel_size(px, photons):
    at = 22 / px
    areas = []
    for seed in range(4):
        m = click(seen([(at, at, 1.5, photons)], seed, px), at, at, px)
        assert m is not None and m[int(at), int(at)]
        areas.append(m.sum() * px * px)
    assert 0.75 < np.median(areas) / true_area(1.5) < 1.35, areas


def test_where_on_the_cell_the_click_lands_does_not_matter():
    same = total = 0
    for seed in range(10):
        img = seen([(90, 90, 1.6, 6, 1.6, seed)], seed)
        first = click(img, 90, 90)
        for dy, dx in ((3, 0), (-3, 0), (0, 3), (0, -3), (2, 2), (-2, 2)):
            total += 1
            other = click(img, 90 + dy, 90 + dx)
            same += other is not None and np.array_equal(first, other)
    assert same >= total - 3, (same, total)


@pytest.mark.parametrize("bright", (30, 60))
@pytest.mark.parametrize("apart", (4.2, 6.0))
def test_a_dim_cell_touching_a_bright_one_is_outlined_alone(apart, bright):
    """On the slope of a cell 4 or 7 times brighter it has no top of its own in brightness, only in curvature. First
    versions gave both cells, or a sliver between them."""
    good = 0
    for seed in range(12):
        d = apart / PX / 2
        img = seen([(90, 90 - d, 1.3, bright), (90, 90 + d, 1.3, 8)], seed)
        dim, other = click(img, 90, 90 + d), click(img, 90, 90 - d)
        assert other is not None and not other[90, int(90 + d)]
        good += bool(dim is not None and not dim[90, int(90 - d)] and 0.6 < dim.sum() * PX ** 2 / true_area(1.3) < 1.7)
    assert good >= 11, good


def test_a_large_a_stretched_and_a_saturated_cell_are_not_cut_up():
    """Curvature read at one small scale has several tops on such a cell: slivers of it were outlined."""
    for seed in range(5):
        for made, size in (((90, 90, 3.0, 12), 3.0), ((90, 90, 1.8, 10, 2.4, 0.6), 1.8)):
            m = click(seen([made], seed), 90, 90)
            assert 0.7 < m.sum() * PX ** 2 / true_area(size) < 1.4, (seed, made)
        img = seen([(90, 90, 2.0, 400)], seed)           # far over the detector's maximum: flat on top
        assert (img == 255).sum() > 200
        m = click(img, 90, 90)
        yy, xx = np.mgrid[:180, :180]
        assert overlap(m, 400 * 5 * cell(yy, xx, 90, 90, 2.0) >= 127) > 0.85


def test_a_dendrite_is_left_out_of_the_body():
    def dendrite(yy, xx):
        return 9 * (xx > 90) * np.exp(-((yy - 90) * PX) ** 2 / (2 * 0.3 ** 2))          # nearly as bright as the cell
    m = click(seen([(90, 90, 1.8, 10)], 1, extra=dendrite), 90, 90)
    reach = (np.nonzero(m.any(0))[0].max() - 90) * PX
    assert reach < 4.5 and m.sum() * PX ** 2 < 1.5 * true_area(1.8), reach


def test_nothing_is_outlined_where_no_cell_stands_out():
    rng = np.random.default_rng(5)
    img = seen([(90, 90, 1.5, 10)], 3)
    far = [(int(y), int(x)) for y, x in rng.integers(5, 175, (60, 2)) if np.hypot(y - 90, x - 90) * PX > 9]
    assert len(far) > 30 and [p for p in far if click(img, *p) is not None] == []
    for flat in (np.zeros((120, 120), np.uint16), np.full((120, 120), 700, np.uint16), np.zeros((3, 4), np.uint8), np.full((1, 1), 9, np.uint8)):
        h, w = flat.shape
        for y, x in ((0, 0), (h - 1, w - 1), (h // 2, w // 2)):
            assert click(flat, y, x) is None


def test_a_cell_at_the_edge_of_the_image_is_outlined_inside_it():
    img = seen([(3, 90, 1.6, 12), (176, 177, 1.6, 12)], 2)
    for y, x in ((3, 90), (176, 177)):
        m = click(img, y, x)
        assert m is not None and m[y, x]


def test_a_click_is_answered_quickly_on_a_busy_background():
    """The gut is full of bright grains; a first version took minutes on it."""
    rng = np.random.default_rng(0)
    yy, xx = np.mgrid[:360, :360]
    img = np.zeros((360, 360))
    for y, x in rng.uniform(0, 360, (900, 2)):
        img += rng.uniform(20, 200) * np.exp(-((yy - y) ** 2 + (xx - x) ** 2) / (2 * 3.0 ** 2))
    img = np.clip(img + rng.poisson(5, img.shape), 0, 255)
    start = time.perf_counter()
    for y, x in rng.integers(60, 300, (12, 2)):
        click(img, y, x, 0.1)
    assert (time.perf_counter() - start) / 12 < 2


# ---------------------------------------------------------------- the line round it

def test_the_outline_holds_exactly_the_pixels_found():
    rng = np.random.default_rng(1)
    tried = 0
    for k in range(200):
        a = ndimage.gaussian_filter(rng.random((30, 34)), rng.uniform(0.6, 2.5))
        labels, n = ndimage.label(a > np.quantile(a, rng.uniform(0.3, 0.8)))
        for i in range(1, min(n, 6) + 1):
            m = ndimage.binary_fill_holes(labels == i)
            line = M.outline_of(m)
            assert np.array_equal(server.centre_mask({"type": "polygon", "points": line}, 30, 34), m)
            assert all(a[0] == b[0] or a[1] == b[1] for a, b in zip(line, line[1:] + line[:1]))
            assert len(set(zip(line, line[1:] + line[:1]))) == len(line)
            tried += 1
    assert tried > 300
    corners = np.array([[1, 1, 1, 0], [1, 0, 1, 1], [1, 1, 0, 1], [0, 1, 1, 1]], bool)     # two corners that touch
    m = ndimage.binary_fill_holes(corners)
    assert np.array_equal(server.centre_mask({"type": "polygon", "points": M.outline_of(m)}, 4, 4), m)


# ---------------------------------------------------------------- the server

@pytest.fixture
def scoring(fresh_project):
    srv = server.make_server(fresh_project, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv, srv.server_address[1], fresh_project
    srv.shutdown()
    srv.server_close()


def meta_of(project, code="W0001"):
    return json.loads((project / "blind" / code / "meta.json").read_text(encoding="utf-8"))


def ask(port, body, code="W0001"):
    status, data = post(port, f"/api/worm/{code}/cell", body)
    return status, json.loads(data) if status == 200 else None


def test_a_click_on_a_suggested_cell_gives_its_outline_and_no_number(scoring):
    srv, port, project = scoring
    c, m = meta_of(project)["candidates"][0], meta_of(project)
    status, got = ask(port, {"x": c["x"] + 0.5, "y": c["y"] + 0.5, "view": "mip", "z": 0})
    assert status == 200 and set(got) == {"ok", "region"}
    r = got["region"]
    assert set(r) == {"type", "points", "source", "clicked"} and (r["type"], r["source"]) == ("polygon", "click")
    assert r["clicked"] == {"x": c["x"] + 0.5, "y": c["y"] + 0.5, "view": "mip"}
    mask = server.centre_mask(r, m["height"], m["width"])
    with np.load(project / "blind" / "W0001" / "candidates.npz") as f:
        assert overlap(mask, f["arr_0"]) > 0.5
    # the same cell whatever part of the stack the server read: from the files, all planes in full
    planes = np.stack([M.unpack16(np.array(Image.open(f))) for f in sorted((project / "blind" / "W0001" / "planes").glob("z*.png"))])
    full = M.median_filter_stack(planes, 3).max(0)
    assert np.array_equal(mask, M.cell_at(full, m["pixel_um"], c["y"], c["x"], srv.project.cfg)[0])


def test_a_plane_is_read_when_a_plane_is_shown(scoring):
    srv, port, project = scoring
    c, m = meta_of(project)["candidates"][0], meta_of(project)
    planes = [M.unpack16(np.array(Image.open(f))) for f in sorted((project / "blind" / "W0001" / "planes").glob("z*.png"))]
    z = int(np.argmax([p[c["y"] - 2:c["y"] + 3, c["x"] - 2:c["x"] + 3].mean() for p in planes]))
    r = ask(port, {"x": c["x"], "y": c["y"], "view": "plane", "z": z})[1]["region"]
    assert r["clicked"] == {"x": c["x"], "y": c["y"], "view": "plane", "z": z}
    want = M.cell_at(M.median_filter_stack(planes[z][None], 3)[0], m["pixel_um"], c["y"], c["x"], srv.project.cfg)[0]
    assert np.array_equal(server.centre_mask(r, m["height"], m["width"]), want)


def test_a_place_that_is_not_in_the_image_is_refused_and_an_empty_one_says_so(scoring):
    _, port, project = scoring
    m = meta_of(project)
    good = {"x": 5, "y": 5, "view": "mip", "z": 0}
    for wrong in ({"x": -1}, {"y": m["height"]}, {"x": m["width"]}, {"x": "5"}, {"x": None}, {"x": True}, {"view": "3d"}, {"z": -1},
                  {"z": m["n_z"]}, {"z": 1.5}, {"z": "0"}, {"channel": "planes/.."}, {"channel": None}, {"x": float("nan")}, {"y": float("inf")}):
        assert ask(port, {**good, **wrong})[0] == 400, wrong
    assert ask(port, {})[0] == 400 and post(port, "/api/worm/W0001/cell", [1])[0] == 400
    assert ask(port, good, "W9999")[0] == 404
    status, got = ask(port, good)
    assert status == 200 and got["region"] is None or got["region"]["type"] == "polygon"
    # as for every request: not without this project's name
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    conn.request("POST", "/api/worm/W0001/cell", body=json.dumps(good), headers={"Content-Type": "application/json"})
    assert conn.getresponse().status == 409
    conn.close()


@pytest.mark.parametrize("older", (False, True))
def test_the_saved_outline_is_measured_on_exactly_the_pixels_found(fresh_project, older):
    """Also in a blind set built before 1.29.0, where the pixels under a drawn line count as inside."""
    if older:
        built_by_1_29_0(fresh_project)
        for f in (fresh_project / "blind").glob("*/meta.json"):
            m = json.loads(f.read_text(encoding="utf-8"))
            m.pop("outline_rule")
            f.write_text(json.dumps(m, indent=1))
    p = server.Project(fresh_project)
    m, c = meta_of(fresh_project), meta_of(fresh_project)["candidates"][0]
    region = {**p.cell_clicked("W0001", {"x": c["x"], "y": c["y"]}), "label": "Neuron 1"}
    p.save_rois("W0001", [region])
    (row,) = read_csv(fresh_project / "scoring" / "roi_measurements.csv")
    mask = server.centre_mask(region, m["height"], m["width"])
    assert row["source"] == "click" and float(row["area_um2"]) == round(mask.sum() * m["pixel_um"] ** 2, 2)
    planes = np.stack([M.unpack16(np.array(Image.open(f))) for f in sorted((fresh_project / "blind" / "W0001" / "planes").glob("z*.png"))])
    want = M.measure_region(planes, M.median_filter_stack(planes, 3), mask, mask, m["pixel_um"], m["saturation_value"], p.cfg)
    for k, v in want.items():
        assert row[k] == str(v), k
    assert json.loads((fresh_project / "scoring" / "rois.json").read_text(encoding="utf-8"))["W0001"] == [region]


def test_the_identity_channel_is_read_when_it_is_shown(demo_project, tmp_path):
    """A reporter that is missing has no edge to find: with the identity channel shown, its cell does."""
    from wormscore.demo import make_demo
    from wormscore.pipeline import inventory
    p = tmp_path / "ident"
    make_demo(p, n_per_group=1, identity=True, log=quiet)
    inventory(p, log=quiet)
    prepare(p, log=quiet)
    pr = server.Project(p)
    code = next(d.name for d in sorted((p / "blind").iterdir()) if json.loads((d / "meta.json").read_text())["has_identity"])
    m = pr.meta(code)
    c = m["candidates"][0]
    here = {"x": c["x"], "y": c["y"], "view": "mip", "z": 0}
    ident = np.stack([np.array(Image.open(f)) for f in sorted((p / "blind" / code / "identity").glob("z*.png"))])
    want = M.cell_at(M.median_filter_stack(ident, 3).max(0), m["pixel_um"], c["y"], c["x"], pr.cfg)[0]
    for shown in ("identity", "both"):                 # suggested cells are found on the identity channel here
        r = pr.cell_clicked(code, {**here, "channel": shown})
        assert r["clicked"]["channel"] == "identity"
        assert np.array_equal(server.centre_mask(r, m["height"], m["width"]), want)
    r = pr.cell_clicked(code, {**here, "channel": "reporter"})
    assert r is None or r["clicked"]["channel"] == "reporter"


def test_browse_finds_the_same_cell_and_saves_nothing(demo_project, tmp_path):
    from test_production_pass import score
    from wormscore.unblind import unblind
    p = shutil.copytree(demo_project, tmp_path / "p")
    pr = server.Project(p)
    c = pr.meta("W0001")["candidates"][0]
    here = {"x": c["x"], "y": c["y"], "view": "mip", "z": 0}
    want = pr.cell_clicked("W0001", here)
    score(p)
    unblind(p, finished=True, log=quiet)
    b = Browse(p)
    before = (p / "scoring" / "rois.json").read_bytes() if (p / "scoring" / "rois.json").exists() else None
    assert b.cell_clicked("W0001", here) == want and b.cell_clicked("W0001", {**here, "x": -4}) == "bad"
    after = (p / "scoring" / "rois.json").read_bytes() if (p / "scoring" / "rois.json").exists() else None
    assert before == after
    (row,) = b.measure("W0001", [{**want, "label": "Neuron 1"}])
    assert row["source"] == "click" and row["area_um2"] > 0


def test_the_draft_says_how_many_were_found_from_a_click():
    from wormscore.methods import click_sentence
    cfg = copy.deepcopy(C.DEFAULTS)
    row = lambda *s: {f"n{i}_roi_source": v for i, v in enumerate(s, 1)}
    said = lambda *rows: click_sentence(cfg, list(rows), cfg["measurement"])
    assert said(row("drawn", "suggestion S1")) == "" and said() == "" and click_sentence(cfg, None, cfg["measurement"]) == ""
    assert said(row("click", "drawn"), row("suggestion S2", "click"), row("", "")).startswith(
        "2 of the 4 regions were found by wormscore from the scorer's click on the cell (1 drawn by hand and 1 accepted from suggested spots): ")
    assert said(row("click", "drawn")).startswith("1 of the 2 regions was found")
    assert said(row("click", "click")).startswith("All regions were found") and said(row("click", "")).startswith("The region was found")
    assert "ring 6 to 10 um away" in said(row("click", "")) and "Gaussian of 0.5 um" in said(row("click", ""))


def test_an_image_without_a_pixel_size_says_so(tmp_path):
    """Open image said "division by zero" (found while trying a click on such a file)."""
    import tifffile
    from wormscore import single
    a = np.random.default_rng(0).poisson(3, (4, 2, 64, 64)).astype(np.uint16)
    f = tmp_path / "worm.ome.tif"
    tifffile.imwrite(f, a, ome=True, metadata={"axes": "ZCYX", "Channel": {"Name": ["GFP", "BF"]}})
    s = single.SingleImage(f)
    with pytest.raises(ValueError, match="gives no pixel size"):
        s.get(next(iter(s.items)))


def test_a_project_with_a_clicked_cell_unblinds_to_the_end(fresh_project):
    """1.30.0 stopped here with KeyError 'spot_ring_um': the sentence was tested with settings of its own, and no
    test unblinded a project in which a cell had been clicked."""
    from test_production_pass import score

    from wormscore.unblind import unblind
    p = score(fresh_project)
    p.save_rois("W0001", [{"type": "polygon", "label": "Neuron 1", "points": [[95, 95], [105, 95], [105, 105], [95, 105]], "source": "click"}])
    unblind(fresh_project, finished=True, log=lambda *a, **k: None)
    out = fresh_project / "outputs" / "unblinded"
    said = (out / "methods_text.md").read_text(encoding="utf-8")
    assert (out / "summary.txt").is_file() and "found by wormscore from the scorer's click on the cell" in said
    assert "a ring 6 to 10 um away" in said


def test_an_unblinding_that_stops_half_way_shows_no_genotype_and_leaves_the_old_results_whole(fresh_project, monkeypatch):
    """1.30.0 wrote merged.csv, with every genotype, before the step that stopped: log.md still called the project blind,
    so a score changed afterwards went into the results unmarked; and new tables stood beside the old summary."""
    from test_production_pass import score

    from wormscore import methods
    from wormscore.unblind import MAKING, unblind
    quiet = lambda *a, **k: None
    score(fresh_project)
    out, log = fresh_project / "outputs" / "unblinded", fresh_project / "log.md"
    real = methods.statement

    def stops(*a, **k):
        raise RuntimeError("stopped here")
    monkeypatch.setattr(methods, "statement", stops)
    with pytest.raises(RuntimeError):
        unblind(fresh_project, finished=True, log=quiet)
    assert not list(out.glob("*")) and not (fresh_project / "outputs" / MAKING).exists()
    assert " unblinded\n" not in log.read_text(encoding="utf-8")
    monkeypatch.setattr(methods, "statement", real)
    unblind(fresh_project, finished=True, log=quiet)
    before = {f.name: f.read_bytes() for f in out.iterdir()}
    assert {"merged.csv", "summary.txt", "methods_text.md"} <= set(before) and log.read_text(encoding="utf-8").count(" unblinded\n") == 1
    monkeypatch.setattr(methods, "statement", stops)
    with pytest.raises(RuntimeError):
        unblind(fresh_project, finished=True, log=quiet)
    assert {f.name: f.read_bytes() for f in out.iterdir()} == before
