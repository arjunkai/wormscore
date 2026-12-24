"""1.29.1: found on a lab's own photon-counting images. A dim cell there is a cloud of specks, and was not suggested;
and the pixel size was rounded to 4 decimals before anything was measured."""
import csv
import json
import shutil

import numpy as np
from scipy import ndimage

from wormscore import config as C
from wormscore import measure as M
from wormscore.browse import Browse
from wormscore.pipeline import blind_set_marks, inventory, measuring_px, prepare

PX = 0.25
quiet = lambda *a: None


def grainy_worm(seed, photons, apart_um=9.0, cells=2, streak=False):
    """Two cells 1.1 um in sigma, counted in single photons (5 grey levels each); the second is the dim one."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[:200, :200]
    mu, at = np.full((12, 200, 200), 0.03), []
    for s, p in ((-1, 6 * photons), (1, photons))[:cells]:
        y, x = 100 + s * apart_um / PX / 2 * 0.6, 100 + s * apart_um / PX / 2 * 0.8
        at.append((y, x))
        for z in range(12):
            mu[z] += p * np.exp(-(z - 6) ** 2 / 4.5 - ((yy - y) ** 2 + (xx - x) ** 2) * PX * PX / 2.42)
    v = np.clip(rng.poisson(mu) * 5, 0, 255).astype(np.uint8)
    if streak:
        v[6, 60:63] = np.maximum(v[6, 60:63], (rng.random((3, 200)) < 0.75) * 60)
    return M.median_filter_stack(v, 3).max(0), at


def on(found, at, um=1.5):
    return any(np.hypot(c["y"] - at[0], c["x"] - at[1]) * PX <= um for c in found)


def test_a_dim_grainy_cell_is_suggested():
    before = after = 0
    for seed in range(20):
        mip, at = grainy_worm(seed, 2.0)
        before += all(on(M.candidate_spots(mip, PX, C.DEFAULTS), a) for a in at)
        after += all(on(M.candidate_spots(mip, PX, C.DEFAULTS, grainy=True), a) for a in at)
    assert before <= 8 and after >= 18, (before, after)


def test_what_was_suggested_keeps_its_pixels_and_its_numbers():
    """The second try only adds: a spot that passed the first is the same spot, unless four others come before it."""
    kept = 0
    for seed in range(12):
        mip, _ = grainy_worm(seed, 8.0)
        new = {(c["y"], c["x"]): c for c in M.candidate_spots(mip, PX, C.DEFAULTS, grainy=True)}
        for c in M.candidate_spots(mip, PX, C.DEFAULTS):
            if (c["y"], c["x"]) in new:
                n = new[c["y"], c["x"]]
                assert (n["peak"], n["local_bg"], n["prominence"]) == (c["peak"], c["local_bg"], c["prominence"])
                assert np.array_equal(n["mask"], c["mask"])
                kept += 1
    assert kept >= 12


def test_a_line_is_not_taken_for_a_cell():
    """Smoothing makes a scan line 1 um wide and longer than any cell. It must hold a disc to be suggested."""
    for seed in range(6):
        mip, at = grainy_worm(seed, 3.0, streak=True)
        first = {(c["y"], c["x"]) for c in M.candidate_spots(mip, PX, C.DEFAULTS)}
        added = [c for c in M.candidate_spots(mip, PX, C.DEFAULTS, grainy=True) if (c["y"], c["x"]) not in first]
        for c in added:
            assert ndimage.distance_transform_edt(np.pad(c["mask"], 1)).max() * PX >= M.GRAINY_DISC_UM
        assert not [c for c in added if 58 <= c["y"] <= 64 and not any(np.hypot(c["y"] - a[0], c["x"] - a[1]) < 8 for a in at)]


def rows(p):
    with open(p, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def metas(project):
    return {f.parent.name: json.loads(f.read_text(encoding="utf-8")) for f in sorted((project / "blind").glob("*/meta.json"))}


def exact_sizes(project, factor=1.00015):
    """The same project as if its files gave a pixel size with more decimals."""
    f = project / "outputs" / "inventory.csv"
    t = rows(f)
    for r in t:
        r["pixel_um_exact"] = float(r["pixel_um"]) * factor
    with open(f, "w", newline="", encoding="utf-8") as g:
        w = csv.DictWriter(g, list(t[0]))
        w.writeheader()
        w.writerows(t)
    return {r["pixel_sha256"]: r for r in t}


def built_by_1_29_0(project):
    """The same blind set, codes and all, as 1.29.0 built it: its mark taken away and built again with its codes kept."""
    for f in (project / "blind").glob("*/meta.json"):
        m = json.loads(f.read_text(encoding="utf-8"))
        m.pop("spot_rule", None)
        f.write_text(json.dumps(m, indent=1))
    prepare(project, log=quiet)
    return project


def test_the_scan_keeps_the_size_the_file_gives(demo_project, tmp_path):
    p = shutil.copytree(demo_project, tmp_path / "p")
    inventory(p, log=quiet)
    for r in rows(p / "outputs" / "inventory.csv"):
        assert r["pixel_um_exact"] == "" or round(float(r["pixel_um_exact"]), 4) == float(r["pixel_um"])


def test_a_new_blind_set_measures_with_it_and_an_older_one_does_not(demo_project, tmp_path):
    p = shutil.copytree(demo_project, tmp_path / "p")
    exact_sizes(p)
    prepare(p, reassign=True, log=quiet)
    assert blind_set_marks(p)["grainy"] is True
    key = {r["code"]: r for r in rows(p / "key" / "key.csv")}
    for code, m in metas(p).items():
        assert m["spot_rule"] == "grainy" and m["pixel_um"] == float(key[code]["pixel_um"]) * 1.00015
    # built by 1.29.0: no mark. Its codes are kept, and so are its suggestions, its pixel size and every byte
    built_by_1_29_0(p)
    first = metas(p)
    assert not any("spot_rule" in m for m in first.values())
    assert all(m["pixel_um"] == float(key[c]["pixel_um"]) for c, m in first.items())
    assert "spot_rule" not in (p / "outputs" / "display_ranges.csv").read_text(encoding="utf-8")
    assert Browse.grainy is True and blind_set_marks(p) == {"centre": True, "faint": True, "grainy": False}
    shutil.rmtree(p / "blind")          # the table still says which it was
    assert blind_set_marks(p) == {"centre": True, "faint": True, "grainy": False}


def test_an_inventory_from_before_measures_with_the_rounded_size():
    assert measuring_px({"pixel_um": 0.2095, "pixel_um_exact": ""}) == 0.2095
    assert measuring_px({"pixel_um": 0.2095}) == 0.2095
    assert measuring_px({"pixel_um": 0.2095, "pixel_um_exact": "0.20945"}) == 0.20945
    assert measuring_px({"pixel_um": 0.2095, "pixel_um_exact": "0.20945"}, exact=False) == 0.2095
