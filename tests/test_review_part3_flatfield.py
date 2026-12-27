"""Flat-field correction (docs/METHODS.md, "Flat-field correction"), checked against hand values:

    corrected = (raw - dark) / flat x factor + mean(dark)

- flat: the session's slide images, each averaged over its planes, then averaged together, less the dark
  image, smoothed with a Gaussian (sigma 2% of the shorter side) and divided by its mean;
- factor: the median slide brightness over the microscope's sessions with the same settings, divided by
  this session's;
- dark: median over images, matched by microscope and settings;
- slide images refused above 0.1% saturated, of another size, or with a flat below 20% of its mean.

Gaussian expectations use a sampled Gaussian truncated at 4 sigma and normalised to 1 (scipy's default
kernel), written out here with numpy, and edges padded with the edge value."""
import hashlib
import json
import math
import shutil
from pathlib import Path

import numpy as np
import pytest
import tifffile
from PIL import Image

from wormscore import config as C
from wormscore import flatfield as FF
from wormscore import measure as M
from wormscore import methods, pipeline
from wormscore.demo import make_demo
from wormscore.files import read_csv

QUIET = {"log": lambda *a: None}
DEMO = "OME-TIFF (instrument not named)"        # the demo's microscope name, as session_key gives it
DAY1, DAY2, DAY3 = "2026-03-01", "2026-03-02", "2026-03-03"


def kernel(sigma):
    """The sampled Gaussian, truncated at 4 sigma (radius int(4 sigma + 0.5)), summing to 1."""
    r = int(4 * sigma + 0.5)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    return k / k.sum()


def smooth_row(row, sigma):
    """A 1-D row smoothed with that kernel, edges padded with the edge value."""
    g = kernel(sigma)
    r = len(g) // 2
    padded = np.concatenate([np.full(r, row[0]), row, np.full(r, row[-1])])
    return np.convolve(padded, g, mode="valid")


def ref(where, plane, key=("A", "s1", DAY1), saturated=0.0):
    """A slide (or dark) image as FF._images gives it: its plane already averaged over z."""
    return {"where": where, "path": None, "key": key, "plane": np.asarray(plane, float), "saturated": saturated}


def halves(shape, left, right, split=None):
    """left value in the columns before split (default: half the width), right after."""
    a = np.full(shape, float(right))
    a[:, :(shape[1] // 2 if split is None else split)] = left
    return a


# ------------------------------------------------------------------ how the flat is made

def test_a_linear_ramp_less_the_dark_image_becomes_the_ramp_over_its_mean():
    """200 x 300 pixels: sigma is 2% of 200 = 4 pixels. A Gaussian leaves a linear ramp as it is away from the
    edges; at the edges the padding with the edge value bends it, as smooth_row computes."""
    x = np.arange(300, dtype=float)
    ramp = np.tile(1000 + 2 * x, (200, 1))           # mean 1000 + 2 x 149.5 = 1299
    dark = {("A", "s1"): np.full((200, 300), 100.0)}
    refs = [ref("one", 100 + ramp + 300), ref("two", 100 + ramp - 300)]     # average: 100 + ramp
    skipped = []
    (s,), arrays = FF._make_sessions(refs, dark, skipped)
    flat = arrays["flat_0"].astype(float)
    assert skipped == []
    assert (s["images"], s["brightness"], s["dark"], s["dark_level"]) == (2, 1299.0, True, 100.0)
    # away from the edges (16 pixels: the kernel's reach) exactly ramp / 1299
    assert flat[:, 16:284] == pytest.approx(ramp[:, 16:284] / 1299, rel=1e-6)
    assert flat[0, 16] == pytest.approx(1032 / 1299, rel=1e-6) and flat[0, 283] == pytest.approx(1566 / 1299, rel=1e-6)
    # the whole row, edges included, as a 4-pixel Gaussian with the edge value padded gives it
    want = smooth_row(1000 + 2 * x, 4.0) / 1299
    assert flat[0] == pytest.approx(want, rel=1e-6) and flat[199] == pytest.approx(want, rel=1e-6)
    assert flat[0, 0] == pytest.approx(want[0], rel=1e-6) and abs(flat[0, 0] - 1000 / 1299) > 0.001
    # sigma 2 or 8 (half or twice), or no smoothing, bend the edge differently
    for other in (smooth_row(1000 + 2 * x, 2.0), smooth_row(1000 + 2 * x, 8.0), 1000 + 2 * x):
        assert abs(other[0] / 1299 - flat[0, 0]) > 1e-3
    # light range: the flat's own minimum and maximum, in % of its mean, to one decimal
    assert (s["light_min_pct"], s["light_max_pct"]) == (round(100 * want.min(), 1), round(100 * want.max(), 1))


def test_one_bright_pixel_spreads_as_a_gaussian_of_two_percent_of_the_shorter_side():
    """A 200 x 300 field of 1000 with one pixel 40000 brighter at (100, 150). Shorter side 200: sigma 4.
    The mean is 1000 + 40000 / 60000 = 1000.667 (the median would be 1000)."""
    plane = np.full((200, 300), 1000.0)
    plane[100, 150] += 40000
    (s,), arrays = FF._make_sessions([ref("spot", plane)], {}, [])
    flat = arrays["flat_0"].astype(float)
    mean = 1000 + 40000 / 60000
    assert s["brightness"] == 1000.67
    g = kernel(4.0)                                  # g[16] is the centre
    want = np.full((200, 300), 1000.0)
    want[84:117, 134:167] += 40000 * np.outer(g, g)
    assert flat == pytest.approx(want / mean, rel=1e-6)
    assert flat[0, 0] == pytest.approx(1000 / 1000.667, rel=1e-5)          # divided by the mean, not the median
    base = 1000 / mean
    # 4 pixels from the centre the excess is exp(-4^2 / (2 x 4^2)) = exp(-0.5) of the centre's
    assert (flat[100, 154] - base) / (flat[100, 150] - base) == pytest.approx(math.exp(-0.5), rel=1e-4)
    assert (flat[104, 150] - base) / (flat[100, 150] - base) == pytest.approx(math.exp(-0.5), rel=1e-4)
    # the centre itself: 1000 + 40000 g0^2, g0 = 1 / (sum of exp(-k^2/32), k = -16..16) = 1 / (4 sqrt(2 pi))
    assert flat[100, 150] * mean == pytest.approx(1000 + 40000 / (32 * math.pi), rel=1e-4)
    # scipy at the documented sigma gives the same; half or twice the sigma, or 2% of the longer side, does not
    from scipy import ndimage
    assert flat == pytest.approx(ndimage.gaussian_filter(plane, 4.0, mode="nearest") / mean, rel=1e-6)
    for sigma in (2.0, 8.0, 6.0):
        other = ndimage.gaussian_filter(plane, sigma, mode="nearest") / mean
        assert abs(other[100, 150] - flat[100, 150]) > 0.01


def test_small_images_are_smoothed_with_at_least_two_pixels():
    """Not in the Methods text: below 100 pixels, 2% of the side is under 2 pixels, and the code uses 2.
    50 x 60 field: at 2 pixels from the bright pixel the excess is exp(-2^2 / (2 x 2^2)) = exp(-0.5)."""
    plane = np.full((50, 60), 1000.0)
    plane[25, 30] += 4000
    (s,), arrays = FF._make_sessions([ref("small", plane)], {}, [])
    flat = arrays["flat_0"].astype(float)
    base = flat[0, 0]
    assert (flat[25, 32] - base) / (flat[25, 30] - base) == pytest.approx(math.exp(-0.5), rel=1e-4)


def test_slide_images_are_averaged_by_the_mean_not_the_median():
    """Three slide images of one session at 1000, 1000 and 4000: the mean 2000 is the session's brightness
    (the median would be 1000)."""
    refs = [ref(n, np.full((20, 20), v)) for n, v in (("a", 1000), ("b", 1000), ("c", 4000))]
    (s,), arrays = FF._make_sessions(refs, {}, [])
    assert (s["images"], s["brightness"]) == (3, 2000.0)
    assert arrays["flat_0"] == pytest.approx(np.ones((20, 20)), abs=1e-6)


def _ome(path, marker, size=None):
    """An OME-TIFF with the reporter (GFP) and a brightfield channel, (z, y, x) planes."""
    from wormscore.demo import PX_UM, Z_UM
    marker = np.asarray(marker)
    bf = np.full(marker.shape, 1800, np.uint16)
    path.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(path, np.stack([marker.astype(np.uint16), bf]), photometric="minisblack", ome=True,
                     metadata={"axes": "CZYX", "PhysicalSizeX": PX_UM, "PhysicalSizeY": PX_UM,
                               "PhysicalSizeZ": Z_UM, "Channel": {"Name": ["GFP", "Brightfield"]}})
    return path


@pytest.fixture(scope="module")
def scanned(tmp_path_factory):
    """A demo project, scanned (2 images, 384 x 384, no date), not built."""
    p = tmp_path_factory.mktemp("ffpart3") / "project"
    make_demo(p, n_per_group=1, **QUIET)
    pipeline.inventory(p, **QUIET)
    return p


@pytest.fixture
def proj(scanned, tmp_path):
    dst = tmp_path / "project"
    shutil.copytree(scanned, dst)
    return dst


def test_each_slide_image_is_averaged_over_its_planes_and_saturation_counts_every_plane(proj, tmp_path):
    """Planes of 1000, 2000 and 6000: the plane average is 3000 (median 2000, maximum 6000). 15 pixels at
    65535 in the first plane of 3 x 100 x 100: 15 / 30000 = 0.05% of the stack's pixels."""
    stack = np.stack([np.full((100, 100), v, np.uint16) for v in (1000, 2000, 6000)])
    stack[0, 0, :15] = 65535
    _ome(tmp_path / "slides" / "s.ome.tif", stack)
    skipped = []
    (r,) = FF._images(tmp_path / "slides", C.load(proj), lambda *a: None, skipped, project=proj)
    assert skipped == []
    assert r["plane"].shape == (100, 100) and r["plane"][50, 50] == 3000.0
    assert r["plane"][0, 0] == pytest.approx((65535 + 2000 + 6000) / 3)
    assert r["saturated"] == 15 / 30000


# ------------------------------------------------------------------ dark images

def test_dark_images_are_the_median_of_the_images_and_their_mean_is_added_back():
    """Three dark images per pixel: 100, 100 (140 in the first quarter of columns) and an outlier of 700. The
    median is 100 (140 in that quarter), whose mean is 0.25 x 140 + 0.75 x 100 = 110 (the mean of the
    three would be 300 and 313.3). A dark image of another size is left out."""
    base = halves((8, 8), 140, 100, split=2)
    darks = [ref("d1", base), ref("d2", base, key=("A", "s1", DAY2)), ref("d3", np.full((8, 8), 700.0)),
             ref("odd", np.full((4, 6), 5.0))]
    skipped = []
    got = FF._darks(darks, skipped)
    assert list(got) == [("A", "s1")] and np.array_equal(got[("A", "s1")], base)
    assert skipped == ["odd: 6 x 4 pixels, unlike the other dark images (8 x 8); not used"]
    (s,), arrays = FF._make_sessions([ref("slide", base + 1000)], got, [])
    assert (s["dark"], s["dark_level"], s["brightness"]) == (True, 110.0, 1000.0)
    assert np.array_equal(arrays["dark_0"], base)


def test_dark_images_of_other_settings_or_size_are_not_subtracted():
    slides = [ref("a", np.full((8, 8), 1100.0))]
    other_settings = {("A", "s2"): np.full((8, 8), 100.0), ("B", "s1"): np.full((8, 8), 100.0)}
    skipped = []
    (s,), arrays = FF._make_sessions(slides, other_settings, skipped)
    assert (s["dark"], s["dark_level"], s["brightness"], skipped) == (False, 0.0, 1100.0, [])
    assert not arrays["dark_0"].any()
    (s,), arrays = FF._make_sessions(slides, {("A", "s1"): np.full((4, 4), 100.0)}, skipped)
    assert (s["dark"], s["dark_level"], s["brightness"]) == (False, 0.0, 1100.0)
    assert skipped == ["dark images of A: not the size of the slide images of A, 2026-03-01, settings s1; that "
                       "session is corrected without them"]


# ------------------------------------------------------------------ slide images that cannot be used

def test_a_slide_image_above_a_tenth_of_a_percent_saturated_is_left_out():
    """0.09% and exactly 0.1% are used, 0.11% is not: brightness (1000 + 2000) / 2 = 1500."""
    refs = [ref("a", np.full((8, 8), 1000.0), saturated=0.0009), ref("b", np.full((8, 8), 2000.0), saturated=0.001),
            ref("c", np.full((8, 8), 6000.0), saturated=0.0011)]
    skipped = []
    (s,), _ = FF._make_sessions(refs, {}, skipped)
    assert (s["images"], s["brightness"]) == (2, 1500.0)
    assert skipped == ["c: saturated (0.11% of pixels at the detector's maximum); image the slide with less light"]


def test_a_slide_image_of_another_size_is_left_out():
    refs = [ref("a", np.full((8, 8), 1000.0)), ref("b", np.full((8, 8), 1000.0)), ref("c", np.full((4, 6), 5000.0))]
    skipped = []
    (s,), _ = FF._make_sessions(refs, {}, skipped)
    assert (s["images"], s["brightness"], s["width"], s["height"]) == (2, 1000.0, 8, 8)
    assert skipped == ["c: 6 x 4 pixels, unlike the other slide images of A, 2026-03-01, settings s1 (8 x 8); not used"]


@pytest.mark.parametrize("left, right, used", [(190, 1810, False), (210, 1790, True)])
def test_a_session_whose_flat_falls_below_a_fifth_of_its_mean_is_not_used(left, right, used):
    """Half the field at `left`, half at `right`, mean 1000: the flat is left / 1000 in the dim half (the
    smoothing reaches 16 pixels, the halves are 100 wide), 19% (refused) or 21% (used)."""
    skipped = []
    sessions, _ = FF._make_sessions([ref("a", halves((200, 200), left, right))], {}, skipped)
    if used:
        (s,) = sessions
        assert (s["light_min_pct"], s["light_max_pct"]) == (21.0, 179.0) and skipped == []
    else:
        assert sessions == []
        assert skipped == ["A, 2026-03-01, settings s1: the slide images are unlit in places (down to 19% of the "
                           "average light), so the slide did not fill the field; session not used"]


def test_slide_images_no_brighter_than_the_dark_images_are_not_used():
    skipped = []
    sessions, _ = FF._make_sessions([ref("a", np.full((8, 8), 100.0))], {("A", "s1"): np.full((8, 8), 100.0)}, skipped)
    assert sessions == [] and skipped == ["A, 2026-03-01, settings s1: the slide images are no brighter than the dark "
                                          "images; session not used"]


# ------------------------------------------------------------------ the correction on a stack

def _stub(flat, dark, dark_level, factor, ff=None, how=None):
    c = FF.Correction.__new__(FF.Correction)
    c.ff = ff or {"across_field": True, "between_sessions": True}
    c.arrays = {"flat_0": np.asarray(flat, np.float32), "dark_0": np.asarray(dark, np.float32)}
    c.resolve = lambda img: {"index": 0, "factor": factor, "how": how or FF.SAME, "dark_level": dark_level}
    return c


def test_the_correction_divides_by_the_flat_pixel_by_pixel_scales_once_and_adds_the_dark_mean_back():
    """flat [[0.5, 1], [2, 0.8]], dark [[100, 110], [90, 100]] (mean 100), factor 1.5:
    plane 0: raw - dark = [[500, 300], [1000, 800]]; / flat = [[1000, 300], [500, 1000]]; x 1.5 = [[1500, 450],
    [750, 1500]]; + 100 = [[1600, 550], [850, 1600]].
    plane 1: raw - dark = [[1, 2], [5, 3]]; / flat = [[2, 2], [2.5, 3.75]]; x 1.5 = [[3, 3], [3.75, 5.625]];
    + 100 = [[103, 103], [103.75, 105.625]] -> rounded 103, 103, 104, 106 (cut off: 103, 105).
    plane 2: raw - dark = [[0, 0], [3, 6]]; / flat = [[0, 0], [1.5, 7.5]]; x 1.5 = [[0, 0], [2.25, 11.25]];
    + 100 -> 100, 100, 102, 111."""
    c = _stub([[0.5, 1.0], [2.0, 0.8]], [[100, 110], [90, 100]], 100.0, 1.5)
    raw = np.array([[[600, 410], [1090, 900]], [[101, 112], [95, 103]], [[100, 110], [93, 106]]], np.uint16)
    out, clipped = c.apply_with_clipped(raw, {})
    assert out.dtype == np.uint16
    assert out.tolist() == [[[1600, 550], [850, 1600]], [[103, 103], [104, 106]], [[100, 100], [102, 111]]]
    assert not clipped.any()
    # across the field only: no factor (raw - dark) / flat + 100 = [[1100, 400], [600, 1100]]
    c.ff = {"across_field": True}
    assert c.apply(raw, {})[0].tolist() == [[1100, 400], [600, 1100]]
    # between sessions only: no flat, (raw - dark) x 1.5 + 100 = [[850, 550], [1600, 1300]]
    c.ff = {"between_sessions": True}
    assert c.apply(raw, {})[0].tolist() == [[850, 550], [1600, 1300]]


def test_corrected_values_are_rounded_and_clipped_to_0_and_65535():
    """flat 0.5, dark 100 (mean 100), factor 1: (raw - 100) / 0.5 + 100.
    raw 0 -> -100 -> 0; raw 140 -> 180; raw 30000 -> 59900;
    raw 33000 -> 65900 -> 65535 (and counted); raw 32817 -> 65534; raw 32818 -> 65536 -> 65535 (counted)."""
    c = _stub(np.full((1, 6), 0.5), np.full((1, 6), 100.0), 100.0, 1.0)
    raw = np.array([[[0, 140, 30000, 33000, 32817, 32818]]], np.uint16)
    out, clipped = c.apply_with_clipped(raw, {})
    assert out.tolist() == [[[0, 180, 59900, 65535, 65534, 65535]]]
    assert clipped.tolist() == [[False, False, False, True, False, True]]
    # fractions: flat 0.75, dark 0, factor 1: 1 / 0.75 = 1.333 -> 1; 2 / 0.75 = 2.667 -> 3 (not cut to 2)
    c = _stub(np.full((1, 2), 0.75), np.zeros((1, 2)), 0.0, 1.0)
    assert c.apply(np.array([[[1, 2]]], np.uint16), {}).tolist() == [[[1, 3]]]


def test_another_sessions_slide_images_correct_the_light_but_not_the_brightness():
    c = _stub(np.full((1, 1), 0.5), np.zeros((1, 1)), 0.0, 3.0, how="nearest day, 2026-03-01")
    assert c.apply(np.array([[[500]]], np.uint16), {}).tolist() == [[[1000]]]        # 500 / 0.5, no x 3


# ------------------------------------------------------------------ measured from slide images: sessions, factors, records

BASE = halves((200, 200), 180, 100, split=50)        # dark: 180 in the first 50 columns, 100 in the rest: mean 120
HALVES = halves((200, 200), 500, 1500)               # light: 500 in the left half, 1500 in the right: mean 1000


def fake_images(monkeypatch, folders):
    """FF._images replaced: each folder gives the records listed for it (the files exist, for the checksums)."""
    def _images(folder, cfg, log, skipped, *how):
        return [dict(r) for r in folders.get(Path(folder).name, [])]
    monkeypatch.setattr(FF, "_images", _images)


def records(folder, items):
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for name, key, plane, sat in items:
        (folder / name).write_bytes(name.encode() * 3)
        out.append({"where": name, "path": folder / name, "key": key, "plane": plane, "saturated": sat})
    return out


def sha_of(folder):
    h = hashlib.sha256()
    for f in sorted(folder.iterdir()):
        h.update(f.read_bytes())
    return h.hexdigest()


@pytest.fixture
def five_sessions(proj, tmp_path, monkeypatch):
    """Microscope A at settings s1 on three days (slide brightness 1000, 2000 and 6000 above the dark image),
    A at settings s2 (500: 150 in the left half, 850 in the right) and microscope B at settings s1 (8000); dark
    images for A at s1 only."""
    A1, A2, B1 = ("A", "s1"), ("A", "s2"), ("B", "s1")
    refs = records(tmp_path / "ref", [
        ("a1.tif", A1 + (DAY1,), BASE + HALVES, 0.0), ("a2.tif", A1 + (DAY1,), BASE + HALVES, 0.0),
        ("a3.tif", A1 + (DAY1,), BASE + 9000, 0.005),                       # saturated: left out
        ("b1.tif", A1 + (DAY2,), BASE + 2000, 0.0), ("c1.tif", A1 + (DAY3,), BASE + 6000, 0.0),
        ("d1.tif", A2 + (DAY1,), halves((200, 200), 150, 850), 0.0),
        ("e1.tif", B1 + (DAY1,), np.full((200, 200), 8000.0), 0.0)])
    darks = records(tmp_path / "dark", [("k1.tif", A1 + (DAY1,), BASE, 0.0), ("k2.tif", A1 + (DAY1,), BASE, 0.0),
                                        ("k3.tif", A1 + ("2026-02-20",), np.full((200, 200), 700.0), 0.0)])
    fake_images(monkeypatch, {"ref": refs, "dark": darks})
    said = []
    res = FF.measure(proj, tmp_path / "ref", tmp_path / "dark", log=said.append)
    return proj, res, said


def test_the_session_factor_is_the_median_of_its_group_over_this_sessions_brightness(five_sessions):
    """A at s1: 1000, 2000, 6000: median 2000 (the mean would be 3000), factors 2000 / 1000 = 2, 1 and
    2000 / 6000 = 0.3333 (a dim session is brightened). A at s2 and B at s1 are groups of one: factor 1."""
    _, res, _ = five_sessions
    got = [(s["system"], s["settings"], s["day"], s["images"], s["brightness"], s["dark"], s["dark_level"],
            s["group_brightness"], s["factor"], s["light_min_pct"], s["light_max_pct"]) for s in res["sessions"]]
    assert got == [("A", "s1", DAY1, 2, 1000.0, True, 120.0, 2000.0, 2.0, 50.0, 150.0),
                   ("A", "s1", DAY2, 1, 2000.0, True, 120.0, 2000.0, 1.0, 100.0, 100.0),
                   ("A", "s1", DAY3, 1, 6000.0, True, 120.0, 2000.0, 0.3333, 100.0, 100.0),
                   ("A", "s2", DAY1, 1, 500.0, False, 0.0, 500.0, 1.0, 30.0, 170.0),
                   ("B", "s1", DAY1, 1, 8000.0, False, 0.0, 8000.0, 1.0, 100.0, 100.0)]
    assert res["reference_images"] == 6                     # 7 read, the saturated one not used


def test_a_measured_correction_gives_the_hand_values_on_a_stack(five_sessions):
    """Session A, s1, 2026-03-01: flat 0.5 in the left half and 1.5 in the right, dark 180 in the first 50
    columns and 100 in the rest, mean(dark) 120, factor 2:
    column 25: (raw - 180) / 0.5 x 2 + 120; column 150: (raw - 100) / 1.5 x 2 + 120."""
    p, _, _ = five_sessions
    corr = FF.load(p, C.load(p))
    img = lambda settings, day, system="A": {"system": system, "settings": settings, "acquired": day + " 10:00:00",
                                            "height": 200, "width": 200}
    raw = np.stack([BASE + 300, BASE + 600])
    row = raw[0, 100]
    row[[175, 176, 30, 40]] = [100 + 901, 100 + 902, 0, 65535]
    out, clipped = corr.apply_with_clipped(raw.astype(np.uint16), img("s1", DAY1))
    # 300/0.5x2+120 = 1320; 300/1.5x2+120 = 520; 901/1.5x2+120 = 1321.3 -> 1321; 902/1.5x2+120 = 1322.7 -> 1323;
    # (0-180)/0.5x2+120 = -600 -> 0; (65535-180)/0.5x2+120 = 261540 -> 65535
    assert out[0, 100, [25, 150, 175, 176, 30, 40]].tolist() == [1320, 520, 1321, 1323, 0, 65535]
    assert out[1, 100, [25, 150]].tolist() == [2520, 920]           # 600/0.5x2+120, 600/1.5x2+120
    assert np.argwhere(clipped).tolist() == [[100, 40]]
    # 2026-03-03, factor 0.3333 (as stored, 4 decimals): 30000 x 0.3333 + 120 = 9999 + 120 = 10119
    out = corr.apply((BASE + 30000).astype(np.uint16)[None], img("s1", DAY3))
    assert (out == 10119).all()
    # A at s2: no dark image, factor 1, flat 0.3 / 1.7: 777 / 0.3 = 2590, 777 / 1.7 = 457.06 -> 457
    assert corr.apply(np.full((1, 200, 200), 777, np.uint16), img("s2", DAY1))[0, 100, [25, 150]].tolist() == [2590, 457]
    # B at s1: no dark image, factor 1, flat 1: as recorded
    assert (corr.apply(np.full((1, 200, 200), 777, np.uint16), img("s1", DAY1, "B")) == 777).all()


def test_the_log_and_methods_give_the_counts_and_ranges(five_sessions, tmp_path):
    p, res, said = five_sessions
    checksum = hashlib.sha256((p / "outputs" / "flat_field" / "flats.npz").read_bytes()
                              + (p / "outputs" / "flat_field" / "sessions.json").read_bytes()).hexdigest()
    assert json.loads((p / "config.json").read_text(encoding="utf-8"))["flat_field"]["checksum"] == checksum
    head = (f"Flat-field correction: across the field and between imaging sessions, from 6 slide images in 5 imaging "
            f"sessions (folder ref, sha256 {sha_of(tmp_path / 'ref')[:16]}; dark images from folder dark, sha256 "
            f"{sha_of(tmp_path / 'dark')[:16]}; checksum {checksum[:16]}).")
    lines = [head,
             "Session A, 2026-03-01, settings s1: 2 images, light across the field 50.0 to 150.0% of its mean, "
             "brightness factor 2.0.",
             "Session A, 2026-03-02, settings s1: 1 image, light across the field 100.0 to 100.0% of its mean, "
             "brightness factor 1.0.",
             "Session A, 2026-03-03, settings s1: 1 image, light across the field 100.0 to 100.0% of its mean, "
             "brightness factor 0.3333.",
             "Session A, 2026-03-01, settings s2: 1 image, light across the field 30.0 to 170.0% of its mean, "
             "brightness factor 1.0.",
             "Session B, 2026-03-01, settings s1: 1 image, light across the field 100.0 to 100.0% of its mean, "
             "brightness factor 1.0."]
    warning = "a3.tif: saturated (0.5% of pixels at the detector's maximum); image the slide with less light"
    assert said[:6] == lines and said[6:] == [f"Warning: {warning}"]
    log = (p / "log.md").read_text(encoding="utf-8")
    assert "\n".join(f"- {x}" for x in lines + [f"Not used: {warning}"]) in log
    text = methods.flat_field_sentence(p, C.load(p))
    assert text == (
        "Before scoring, the reporter channel of every image was corrected across the field and between imaging "
        "sessions using images of a uniform fluorescent reference slide taken at the same settings in each imaging "
        "session (5 sessions, 6 reference images; dark images taken with the light off were subtracted for 3 of 5 "
        "sessions; the other 2 had none at their settings, so their camera offset was taken as zero). The reference "
        "light across the field ranged down to 30.0% of its mean; session brightness factors ranged from 0.3333 to "
        "2.0; the scorer saw the corrected planes and all measurements used them; pixels at the detector's maximum "
        "were found before correction and still counted as saturated. ")


# ------------------------------------------------------------------ what Build makes from the corrected reporter

def _viewer_image():
    return {"marker_channel": 0, "bf_channel": 1, "identity_channel": 2, "pixel_um": 0.5, "system": "A", "bits": 16,
            "relative_path": "x.tif", "location_in_file": ""}


def _blob(y, x, height, shape=(64, 64), sigma=3.0):
    yy, xx = np.mgrid[:shape[0], :shape[1]]
    return height * np.exp(-((yy - y) ** 2 + (xx - x) ** 2) / (2 * sigma ** 2))


def test_saturated_pixels_are_found_on_the_raw_stack_and_values_above_65535_added(monkeypatch, proj):
    """flat 2 in the left half, 0.5 in the right; dark 0. Raw 65535 at (10, 10) is 32768 after correction but
    was saturated; raw 40000 at (10, 50) is 80000 -> 65535, over what a coded image holds; raw 40000 at
    (20, 10) is 20000 and raw 65534 at (30, 10) is 32767: neither is counted."""
    raw = np.full((2, 64, 64), 1000, np.uint16)
    raw[1, 10, 10], raw[0, 10, 50], raw[0, 20, 10], raw[1, 30, 10] = 65535, 40000, 40000, 65534
    chans = {0: raw, 1: np.full((2, 64, 64), 1800, np.uint16), 2: np.full((2, 64, 64), 100, np.uint16)}
    monkeypatch.setattr(pipeline.R, "read", lambda s, ci: chans[ci])
    cfg = C.load(proj)
    c = _stub(halves((64, 64), 2.0, 0.5), np.zeros((64, 64)), 0.0, 1.0)
    v = pipeline.read_for_viewer({**_viewer_image(), "identity_channel": None}, cfg, c)
    assert v["raw"][:, [10, 10, 20, 30], [10, 50, 10, 10]].max(0).tolist() == [32768, 65535, 20000, 32767]
    assert np.argwhere(v["sat_mask"]).tolist() == [[10, 10], [10, 50]]
    region = np.zeros((64, 64), bool)
    region[5:35, 5:55] = True
    m = M.measure_region(v["raw"], v["filt"], region, region, 0.5, 65535, cfg, v["sat_mask"])
    assert m["saturated_px_mip"] == 2


def test_suggestions_and_measurements_use_the_corrected_reporter_and_other_channels_are_not_corrected(monkeypatch, proj):
    """Two equal-width spots, the right one 1.5 x as bright when recorded; the flat is 0.25 on the left and 1 on
    the right, so after correction the left spot is 4 / 1.5 = 2.7 x the right one: the first suggestion moves to
    the left. Brightfield and identity channels are passed on as recorded."""
    marker = np.rint(1000 + _blob(32, 16, 2000) + _blob(32, 48, 3000)).astype(np.uint16)[None].repeat(3, 0)
    bf = np.rint(1800 + 10 * np.arange(64)[None, None, :] + np.zeros((3, 64, 64))).astype(np.uint16)
    ident = np.rint(100 + _blob(32, 16, 500) + _blob(32, 48, 500)).astype(np.uint16)[None].repeat(3, 0)
    chans = {0: marker, 1: bf, 2: ident}
    monkeypatch.setattr(pipeline.R, "read", lambda s, ci: chans[ci])
    cfg = C.load(proj)
    cfg["identity"] = C.resolve_identity({"preset": "mCherry", "spots_from": "reporter"})
    flat = halves((64, 64), 0.25, 1.0)
    v = pipeline.read_for_viewer(_viewer_image(), cfg, _stub(flat, np.zeros((64, 64)), 0.0, 1.0))
    corrected = np.rint(marker / flat).astype(np.uint16)          # (raw - 0) / flat x 1 + 0
    assert np.array_equal(v["raw"], corrected)
    assert np.array_equal(v["mip"], corrected.max(0))
    assert v["mip"][32, 16] == 12000 and v["mip"][32, 48] == 4000        # (1000 + 2000) / 0.25; 1000 + 3000
    assert np.array_equal(v["filt"], M.median_filter_stack(corrected, 3))
    assert (v["cands"][0]["y"], v["cands"][0]["x"]) == (32, 16)
    # as recorded, the brightest suggestion would be the right spot
    assert (M.candidate_spots(M.median_filter_stack(marker, 3).max(0), 0.5, cfg)[0]["x"]) == 48
    assert np.array_equal(v["bf"], M.brightfield_plane(bf, cfg))
    assert np.array_equal(v["id_mip"], M.identity_display(ident, cfg)[1])
    assert not np.array_equal(v["bf"], M.brightfield_plane(np.rint(bf / flat), cfg))


def test_build_measures_and_sets_display_ranges_on_the_corrected_reporter(proj, tmp_path, monkeypatch):
    """The correction is replaced by one that gives every plane 1000 with a 40 x 40 block of 4000. The display
    range then runs from the median of the projection (1000) to its 99.9th percentile (4000: the block is
    1600 / 147456 = 1.1% of the pixels); the first suggestion has a peak of 4000 on a background of 1000."""
    key = FF.session_key(pipeline.load_images(proj)[0])
    fake_images(monkeypatch, {"ref": records(tmp_path / "ref", [("s.tif", key, np.full((384, 384), 1000.0), 0.0)])})
    FF.measure(proj, tmp_path / "ref", **QUIET)
    made = np.full((16, 384, 384), 1000, np.uint16)
    made[:, 172:212, 172:212] = 4000
    monkeypatch.setattr(FF.Correction, "apply_with_clipped", lambda self, raw, img: (made.copy(), np.zeros((384, 384), bool)))
    pipeline.prepare(proj, **QUIET)
    (r,) = read_csv(proj / "outputs" / "display_ranges.csv")
    assert (r["system"], r["standard_low"], r["standard_high"], r["enhanced_low"], r["enhanced_high"]) == \
        (DEMO, "0", "65535", "1000", "4000")
    auto = read_csv(proj / "outputs" / "auto_measurements.csv")
    for row in [a for a in auto if a["candidate"] == "1"]:
        assert (float(row["peak_filtered"]), int(row["peak_raw"]), float(row["background_mip"])) == (4000, 4000, 1000)
        assert 172 <= int(row["y_px"]) < 212 and 172 <= int(row["x_px"]) < 212
    assert len({a["code"] for a in auto}) == 2
    for code in {a["code"] for a in auto}:
        plane = M.unpack16(np.array(Image.open(proj / "blind" / code / "planes" / "z00.png")))
        assert np.array_equal(plane, made[0])


# ------------------------------------------------------------------ a fallback: the average of two sessions

@pytest.fixture(scope="module")
def averaged(scanned, tmp_path_factory):
    """The demo's two undated images, with slide images from two dated sessions of their microscope: one with
    flat 0.5 / 1.5 (halves of 500 and 1500), one even at 3000. Each image uses the average of the two flats
    (0.75 / 1.25) and no brightness factor."""
    root = tmp_path_factory.mktemp("ffavg")
    p = root / "project"
    shutil.copytree(scanned, p)
    key = FF.session_key(pipeline.load_images(p)[0])
    refs = records(root / "ref", [("s1.tif", key[:2] + (DAY1,), halves((384, 384), 500, 1500), 0.0),
                                  ("s2.tif", key[:2] + (DAY2,), np.full((384, 384), 3000.0), 0.0)])
    said = []
    with pytest.MonkeyPatch.context() as mp:
        fake_images(mp, {"ref": refs})
        FF.measure(p, root / "ref", **QUIET)
    pipeline.prepare(p, log=said.append)
    return p, said


WARN = (f"Warning: 2 images from {DEMO}, no date used the average of the slide images of 2 sessions; brightness "
        "between sessions is not corrected for them. Add that session's slide images to correct them fully.")


def test_images_without_their_own_session_use_the_average_flat_and_are_counted_everywhere(averaged):
    p, said = averaged
    key = read_csv(p / "key" / "key.csv")
    assert [(r["imaging_session"], r["flat_field"], r["session_factor"]) for r in key] == \
        [(f"{DEMO}, no date", "average of 2 sessions", "not corrected")] * 2
    for r in key:
        img = next(i for i in pipeline.load_images(p) if i["local_path"] == r["local_path"])
        rec = pipeline.R.read(img, img["marker_channel"])[0].astype(float)
        got = M.unpack16(np.array(Image.open(p / "blind" / r["code"] / "planes" / "z00.png"))).astype(float)
        # sigma 2% of 384 = 7.68, reach 31 pixels: plateaus are columns up to 160 and from 224
        assert np.array_equal(got[:, :160], np.rint(rec[:, :160] / 0.75))
        assert np.array_equal(got[:, 224:], np.rint(rec[:, 224:] / 1.25))
    assert said.count(WARN) == 1
    log = (p / "log.md").read_text(encoding="utf-8")
    assert log.count(f"- {WARN}") == 1
    assert FF.build_note(p) == {"same": 0, "other": 2, "none": 0, "first": {"same": 0, "other": 2, "none": 0}}
    text = methods.flat_field_sentence(p, C.load(p))
    assert ("(2 sessions, 2 reference images; no dark images were taken, so the camera offset was taken as zero). The "
            "reference light across the field ranged down to 50.0% of its mean; session brightness factors ranged "
            "from 0.6667 to 2.0; ") in text           # 1000 and 3000: median 2000, 2000/1000, 2000/3000
    assert text.endswith("still counted as saturated. 2 images from sessions without slide images were corrected "
                         "across the field with the average of the slide images of several sessions on the same "
                         "microscope (their "
                         "brightness between sessions was not corrected); the pattern of light across the field "
                         "changes little unless the microscope is realigned. ")


def test_the_methods_draft_says_when_images_used_an_average_of_sessions(averaged):
    # review of 1.26.31: the draft said "the slide images of the nearest session" for these images too
    p, _ = averaged
    text = methods.flat_field_sentence(p, C.load(p))
    assert ("2 images from sessions without slide images were corrected across the field with the average of the "
            "slide images of several sessions on the same microscope (their brightness") in text and "nearest" not in text
