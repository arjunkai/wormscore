"""Review of 1.26.31, part 3: measurements, agreement statistics, rank details, bleed-through,
autofluorescence and the dim check, each pinned to a value worked out by hand (or by another method)."""
import copy
import itertools
import json
import math
import random

import numpy as np
import pytest
import tifffile
from scipy import ndimage

from wormscore import bleed as B
from wormscore import config as C
from wormscore import measure as M
from wormscore import ranks, stats

from test_ranks import cfg_with as rank_cfg, row as rank_row

QUIET = {"log": lambda *a: None}
DIM = C.merge(C.DEFAULTS, {"unblinding": {"dim_cutoff_sd": 3}})


def distance_um(mask, px):
    """Distance of every pixel centre to the nearest pixel of mask, by brute force (not a distance transform)."""
    yy, xx = np.mgrid[:mask.shape[0], :mask.shape[1]]
    d = np.full(mask.shape, np.inf)
    for y, x in zip(*np.nonzero(mask)):
        d = np.minimum(d, np.hypot(yy - y, xx - x))
    return d * px


# ------------------------------------------------------------------ measure.py: one region, every number

def cell_stack():
    """5 planes of 40 x 40 at 1 um per pixel. Background differs plane by plane: 100, 110, 120, 135, 150.
    The region is the 3 x 3 square at rows and columns 18-20:
      plane 2 (sharpest): 420 everywhere but the centre, 1320 there (mean 520, median 420, max 1320)
      planes 1 and 3: 100 above that plane's background (210 and 235); planes 0 and 4: background.
    In plane 2 the background ring (2 to 6 um from the region) cycles 110, 130, 120, 110, 130: median 120,
    every pixel 0 or 10 from it, more than half 10, so the median absolute deviation is 10.
    Plane 0 has one hot pixel (5000) in the ring: it moves the ring's mean in the projection, not its median."""
    bg = [100, 110, 120, 135, 150]
    raw = np.empty((5, 40, 40), np.uint16)
    for z, b in enumerate(bg):
        raw[z] = b
    mask = np.zeros((40, 40), bool)
    mask[18:21, 18:21] = True
    raw[2][mask] = 420
    raw[2, 19, 19] = 1320
    raw[1][mask] = 210
    raw[3][mask] = 235
    d = distance_um(mask, 1.0)
    ring = (d > 2) & (d <= 6)
    ys, xs = np.nonzero(ring)
    raw[2, ys, xs] = np.resize([110, 130, 120, 110, 130], ys.size)
    raw[0, 19, 23] = 5000                    # 3 um right of the region: in the ring
    assert ring[19, 23]
    return raw, mask, ring


def test_every_number_of_a_region_matches_the_hand_values():
    raw, mask, ring = cell_stack()
    filt = ndimage.median_filter(raw, size=(1, 3, 3))
    m = M.measure_region(raw, filt, mask, mask, 1.0, 1320, DIM)
    # Median-filtered plane 2: corners see five background pixels (120), the edges and the centre 420.
    # Projection of the filtered stack over the region: 420 at most; so the peak is 420, not the hot 1320.
    assert m["peak_filtered"] == 420
    assert m["peak_raw"] == 1320
    # Raw projection of the region is plane 2 (420 x 8 and 1320): mean (8 x 420 + 1320) / 9 = 520, median 420.
    assert m["mean_mip"] == 520
    # The projection's ring is 150 (plane 4) everywhere but the hot pixel: median 150.
    assert m["background_mip"] == 150
    assert m["peak_minus_bg"] == 420 - 150
    assert m["mean_mip_minus_bg"] == 520 - 150
    # Filtered means per plane: plane 1 (4 x 110 + 5 x 210) / 9 = 165.6, plane 2 (4 x 120 + 5 x 420) / 9 = 286.7,
    # plane 3 (4 x 135 + 5 x 235) / 9 = 190.6, planes 0 and 4 flat: the sharpest plane is 2.
    assert (m["best_z"], m["n_z"], m["best_z_at_stack_edge"]) == (2, 5, False)
    assert m["mean_best_plane"] == 520
    assert m["background_best_plane"] == 120
    assert m["mean_best_minus_bg"] == 400
    # 8 x (420 - 120) + (1320 - 120) = 2400 + 1200
    assert m["integrated_best_minus_bg"] == 3600
    # each plane minus its own ring median: 9 x (100 - 100) + 9 x (210 - 110) + 3600 + 9 x (235 - 135) + 9 x (150 - 150)
    assert m["stack_sum_minus_bg"] == 0 + 900 + 3600 + 900 + 0
    assert m["area_um2"] == 9
    assert m["ring_px"] == int(ring.sum())
    # 1.4826 x median absolute deviation 10 = 14.826 (a plain SD of these values is about 8.9)
    assert m["background_sd_best_plane"] == 14.83
    assert m["saturated_px_mip"] == 1                     # only the 1320 pixel is at the highest value


def test_saturated_pixels_are_counted_exactly():
    raw, mask, _ = cell_stack()
    count = lambda sat: M.measure_region(raw, raw, mask, mask, 1.0, sat, C.DEFAULTS)["saturated_px_mip"]
    assert (count(1321), count(1320), count(421), count(420)) == (0, 1, 1, 9)    # at the value counts


@pytest.mark.parametrize("z, edge", [(0, True), (2, False), (4, True)])
def test_the_sharpest_plane_at_either_end_of_the_stack_is_marked(z, edge):
    raw = np.full((5, 30, 30), 100, np.uint16)
    mask = np.zeros((30, 30), bool)
    mask[13:18, 13:18] = True
    raw[z][mask] = 600
    m = M.measure_region(raw, raw, mask, mask, 1.0, 65535, C.DEFAULTS)
    assert (m["best_z"], m["best_z_at_stack_edge"]) == (z, edge)


def band_stack(px):
    """3 planes; region a 3 x 3 square at the centre of 60 x 60. Pixels up to 2 um from it are 1000, from 2 to
    6 um 200, further out 5000. The middle plane is the sharpest (the region 700 there, 600 elsewhere)."""
    mask = np.zeros((60, 60), bool)
    mask[29:32, 29:32] = True
    d = distance_um(mask, px)
    plane = np.where(d <= 2, 1000, np.where(d <= 6, 200, 5000)).astype(np.uint16)
    raw = np.stack([plane] * 3)
    raw[:, mask] = 600
    raw[1][mask] = 700
    return raw, mask, d


def test_the_ring_starts_2_um_out_and_is_4_um_wide():
    raw, mask, d = band_stack(0.5)
    m = M.measure_region(raw, raw, mask, mask, 0.5, 65535, C.DEFAULTS)
    assert m["ring_px"] == int(((d > 2) & (d <= 6)).sum())
    assert m["background_best_plane"] == 200 and m["background_mip"] == 200
    assert m["mean_best_minus_bg"] == 500
    # a ring twice as wide would take in more 5000 pixels (6 to 10 um) than 200 pixels
    assert ((d > 6) & (d <= 10)).sum() > ((d > 2) & (d <= 6)).sum()


def test_the_ring_leaves_out_other_regions():
    raw, mask, d = band_stack(0.5)
    other = np.zeros(mask.shape, bool)
    other[:, 29:] = True                              # another region: the right part of the ring
    raw[:, other & ~mask] = 5000
    exclude = mask | other
    m = M.measure_region(raw, raw, mask, exclude, 0.5, 65535, C.DEFAULTS)
    ring = (d > 2) & (d <= 6) & ~exclude
    assert m["ring_px"] == int(ring.sum())
    assert m["background_best_plane"] == 200          # the other region's 5000s are not background
    assert (other & (d > 2) & (d <= 6)).sum() > ring.sum()     # kept in, they would be most of the ring


def test_a_scan_line_streak_is_found_at_4_percent_of_the_detector_range():
    # 4% of 4095 is 163.8: a row 170 above its neighbours is a streak, one 160 above is not
    mip = np.full((40, 30), 100.0)
    mip[10] += 170
    mip[25] += 160
    assert M.streak_rows(mip, 4095, C.DEFAULTS) == [10]
    assert M.streak_rows(np.full((40, 30), 100.0), 4095, C.DEFAULTS) == []


# ------------------------------------------------------------------ suggested cells: the stated defaults

PX = 0.5


def disc_image(bands, n=80):
    """Value by distance (um) from the centre pixel (40, 40): bands is [(up to distance, value)], last one
    for everything further out."""
    yy, xx = np.mgrid[:n, :n]
    d = np.hypot(yy - 40, xx - 40) * PX
    img = np.full((n, n), float(bands[-1][1]))
    for r, v in reversed(bands[:-1]):
        img[d <= r] = v
    return img, d


def test_a_suggested_cell_reaches_down_to_half_the_peak_above_the_ring_background():
    # peak 1100, background 100: half is 600. Pixels of 650 (2 to 3 um) are in, of 550 (3 to 4 um) out.
    img, d = disc_image([(2, 1100), (3, 650), (4, 550), (None, 100)])
    c = M.candidate_spots(img, PX, C.DEFAULTS)[0]
    assert (c["y"], c["x"], c["peak"], c["local_bg"], c["prominence"]) == (40, 40, 1100, 100, 1000)
    assert np.array_equal(c["mask"], d <= 3)


def test_the_local_background_is_the_median_of_the_ring_6_to_10_um_out():
    # outside the 2 um disc the brightness falls 20 per um, so any other ring gives another median
    img, d = disc_image([(2, 3000), (None, 0)])
    out = d > 2
    img[out] = 400 - 20 * d[out]
    c = M.candidate_spots(img, PX, C.DEFAULTS)[0]
    want = float(np.median(img[(d > 6) & (d <= 10)]))
    assert want == pytest.approx(400 - 20 * math.sqrt(68), abs=2)     # half the ring's area lies within sqrt(68) um
    assert (c["y"], c["x"]) == (40, 40) and c["local_bg"] == pytest.approx(want, abs=1e-9)
    for other in ((5, 10), (7, 10), (6, 9), (6, 11)):
        assert abs(float(np.median(img[(d > other[0]) & (d <= other[1])])) - want) > 3
    assert c["peak"] == 3000 and np.array_equal(c["mask"], d <= 2)


def test_a_suggested_cell_reaches_at_most_8_um_from_its_maximum():
    # a 1 um disc of 2000 on a 3.5 um wide bar of 1100 that runs across the image, background 100. The ring is
    # mostly background (100), so half the peak is 1050: the bar is in, up to 8 um from the maximum
    img, d = disc_image([(1, 2000), (None, 100)])
    bar = np.zeros(img.shape, bool)
    bar[37:44, :] = True                                # rows 37-43: 3.5 um
    img[bar & (d > 1)] = 1100
    c = M.candidate_spots(img, PX, C.DEFAULTS)[0]
    assert (c["y"], c["x"], c["peak"], c["local_bg"]) == (40, 40, 2000, 100)
    assert np.array_equal(c["mask"], (bar | (d <= 1)) & (d <= 8))


@pytest.mark.parametrize("h, w, kept", [(4, 4, True), (3, 5, False)])
def test_regions_under_4_square_um_are_not_suggested(h, w, kept):
    # at 0.5 um per pixel, 4 um2 is 16 pixels: a 4 x 4 square is kept, 3 x 5 (15 pixels) is not
    img = np.full((80, 80), 100.0)
    img[38:38 + h, 38:38 + w] = 1100
    found = M.candidate_spots(img, PX, C.DEFAULTS)
    bright = [c for c in found if c["prominence"] > 0]
    if kept:        # the four middle pixels tie for the maximum: each gives the same 16-pixel region
        assert found[0]["prominence"] == 1000 and all(np.array_equal(c["mask"], img > 100) for c in bright)
    else:
        assert bright == []


def two_squares(dy, dx):
    """5 x 5 squares of 1100 at (40, 40) and of 900 at (40 + dy, 40 + dx), background 100."""
    img = np.full((96, 96), 100.0)
    img[38:43, 38:43] = 1100
    img[38 + dy:43 + dy, 38 + dx:43 + dx] = 900
    return img


@pytest.mark.parametrize("dy, dx, both", [(0, 9, False), (0, 10, True), (7, 7, False), (8, 8, True)])
def test_two_cells_close_together_are_suggested_apart_or_as_one(dy, dx, both):
    """Side by side, the 1.5 um smoothing merges cells 4.5 um apart and keeps 5 um apart (a smoothing of
    1.25 um would keep both at 4.5 um, of 1.75 um merge them at 5 um). On a diagonal the maxima must not share
    the 6 um square: 7 pixels apart each way share it, 8 do not (a 5.5 um square keeps both at 7, 7 um merges
    them at 8)."""
    bright = [c for c in M.candidate_spots(two_squares(dy, dx), PX, C.DEFAULTS) if c["prominence"] > 0]
    assert (bright[0]["y"], bright[0]["x"], bright[0]["prominence"]) == (40, 40, 1000)
    if both:
        assert len(bright) == 2 and (bright[1]["y"], bright[1]["x"], bright[1]["prominence"]) == (40 + dy, 40 + dx, 800)
    else:
        assert len(bright) == 1


# ------------------------------------------------------------------ ranks.py: quartiles and the p-value

def test_quartiles_interpolate_between_animals_as_quartile_inc():
    ro = {"name": "puncta", "question": "puncta"}
    cfg = rank_cfg([ro])
    animals = lambda g, vals: [rank_row(g, ("normal", "full"), ("normal", "full"), "3+" if v == 3 else str(v))
                               for v in vals]
    rows = animals("four", [0, 1, 2, 3]) + animals("six", [0, 1, 1, 2, 3, 3])
    table, _ = ranks.outcome_table(rows, cfg, ro)
    got = {r["genotype"]: (r["q1"], r["median"], r["q3"]) for r in table}
    # QUARTILE.INC of 0, 1, 2, 3: position (4 - 1) x 0.25 = 0.75 -> 0 + 0.75 x (1 - 0) = 0.75; q3 at 2.25 -> 2.25
    assert got["four"] == (0.75, 1.5, 2.25)
    # 0, 1, 1, 2, 3, 3: q1 at position 1.25 -> 1; q3 at 3.75 -> 2 + 0.75 x (3 - 2) = 2.75
    assert got["six"] == (1, 1.5, 2.75)
    for vals, g in (([0, 1, 2, 3], "four"), ([0, 1, 1, 2, 3, 3], "six")):
        assert got[g] == tuple(pytest.approx(float(np.percentile(vals, q, method="linear"))) for q in (25, 50, 75))


def midranks2(values):
    """Twice the midrank of each value (whole numbers), worked out by sorting."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + 1) + (j + 1)            # 2 x the mean of positions i+1 .. j+1
        i = j + 1
    return out


def exact_p_by_counting(a, b):
    """Two-sided permutation p of the rank sum, from the number of ways each rank sum can come about
    (counted subset by subset, not by listing the splits). Returns (p, number of rearrangements)."""
    r2 = midranks2(list(a) + list(b))
    na, n = len(a), len(a) + len(b)
    ways = [dict() for _ in range(na + 1)]
    ways[0][0] = 1
    for r in r2:
        for k in range(na, 0, -1):
            for s, w in ways[k - 1].items():
                ways[k][s + r] = ways[k].get(s + r, 0) + w
    obs, centre = sum(r2[:na]), na * (n + 1)
    total = sum(ways[na].values())
    hit = sum(w for s, w in ways[na].items() if abs(s - centre) >= abs(obs - centre))
    return hit / total, total


def test_the_documented_example_is_close_to_its_exact_p():
    """12 controls all 0 against 0, 0, 0, 0, 0, 0, 1, 2, 3, 3, 4, 6. Counted over all 2,704,156 rearrangements
    the exact p is 0.01373; the app takes 100,000 random ones (more than 100,000 rearrangements), so its p is
    within a few standard errors (sqrt(0.0137 x 0.9863 / 100,000) = 0.00037) of the exact one."""
    ctrl, mut = [0] * 12, [0, 0, 0, 0, 0, 0, 1, 2, 3, 3, 4, 6]
    exact, total = exact_p_by_counting(mut, ctrl)
    assert total == 2_704_156 == math.comb(24, 12)
    assert round(exact, 5) == 0.01373
    mw = ranks.mann_whitney(mut, ctrl)
    assert mw["method"] == "Monte Carlo" and mw["rearrangements"] == 100_000 and mw["seed"] == 1404
    assert mw["p"] == pytest.approx(exact, abs=3 * 0.00037)
    # with 100,000 random rearrangements the p is (hits + 1) / 100,001
    assert mw["p"] * 100_001 == pytest.approx(round(mw["p"] * 100_001), abs=1e-6)


def test_just_under_100000_rearrangements_the_p_is_exact():
    a, b = [0, 1, 1, 2, 3, 3, 4, 5, 6, 6], [0, 0, 1, 1, 2, 2, 3, 3, 4]        # 19 choose 10 = 92,378 splits
    r = midranks2(a + b)
    obs, centre = sum(r[:10]), 10 * 20
    splits = [sum(r[i] for i in idx) for idx in itertools.combinations(range(19), 10)]
    assert len(splits) == 92_378
    exact = sum(abs(s - centre) >= abs(obs - centre) for s in splits) / len(splits)
    mw = ranks.mann_whitney(a, b)
    assert mw["rearrangements"] == 92_378 and mw["seed"] == ""
    assert mw["p"] == pytest.approx(exact, abs=1e-12)


def test_over_100000_rearrangements_the_p_comes_from_100000_random_ones():
    a, b = [0, 1, 1, 2, 3, 3, 4, 5, 6, 6], [0, 0, 1, 1, 2, 2, 3, 3, 4, 5]     # 20 choose 10 = 184,756 splits
    exact, total = exact_p_by_counting(a, b)
    assert total == 184_756
    mw = ranks.mann_whitney(a, b)
    assert mw["rearrangements"] == 100_000 and mw["seed"] == 1404
    assert mw["p"] * 100_001 == pytest.approx(round(mw["p"] * 100_001), abs=1e-6)
    se = math.sqrt(exact * (1 - exact) / 100_000)
    assert mw["p"] == pytest.approx(exact, abs=4 * se)


# ------------------------------------------------------------------ agreement between repeats

def test_gwet_ac1_with_three_answers_matches_the_hand_value():
    # 10 pairs: a/a x 4, b/b x 3, c/c, a/b, b/c. Agreement 8/10 = 0.8.
    # Shares over all 20 answers: a 9/20, b 8/20, c 3/20. Chance (AC1) = sum p(1 - p) / (3 - 1)
    #   = (0.45 x 0.55 + 0.40 x 0.60 + 0.15 x 0.85) / 2 = 0.615 / 2 = 0.3075
    # AC1 = (0.8 - 0.3075) / (1 - 0.3075) = 0.4925 / 0.6925 = 0.7112
    pairs = [("a", "a")] * 4 + [("b", "b")] * 3 + [("c", "c"), ("a", "b"), ("b", "c")]
    got = stats.extra_agreement(pairs, ["a", "b", "c"])
    assert got["gwet_ac1"] == 0.711
    assert got["pabak"] == round((3 * 0.8 - 1) / 2, 3)


def textbook_kappa(pairs, cats):
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    pe = sum((sum(a == c for a, _ in pairs) / n) * (sum(b == c for _, b in pairs) / n) for c in cats)
    return None if pe == 1 else (po - pe) / (1 - pe)


def test_the_kappa_interval_is_the_middle_95_percent_of_the_resamples():
    cats = ["normal", "dim", "missing"]
    pairs = ([("normal", "normal")] * 12 + [("dim", "dim")] * 6 + [("missing", "missing")] * 4
             + [("normal", "dim")] * 3 + [("dim", "missing")] * 2 + [("missing", "normal"), ("dim", "normal"),
                                                                    ("normal", "missing")])
    got = stats.extra_agreement(pairs, cats)
    # the same 2,000 resamples drawn again (random.Random(0), one draw per pair), kappa from the textbook formula
    rng, n = random.Random(0), len(pairs)
    boot = sorted(k for k in (textbook_kappa([pairs[rng.randrange(n)] for _ in range(n)], cats)
                              for _ in range(2000)) if k is not None)
    assert len(boot) == 2000
    # 2.5th and 97.5th percentiles: positions 0.025 x 1999 = 49.975 and 0.975 x 1999 = 1949.0 (from 0); kappa is
    # given to 3 decimals
    assert boot[49] - 0.0006 <= got["kappa_ci95_low"] <= boot[50] + 0.0006
    assert boot[1948] - 0.0006 <= got["kappa_ci95_high"] <= boot[1950] + 0.0006
    assert got["kappa_ci95_low"] > boot[0] + 0.05 and got["kappa_ci95_high"] < boot[-1] - 0.05


@pytest.mark.parametrize("yes, given", [(3, True), (2, False)])
def test_no_interval_once_kappa_is_undefined_in_over_10_percent_of_resamples(yes, given):
    # a resample of 20 pairs misses every "yes" pair with probability ((20 - yes) / 20)^20:
    # 3 yes pairs: 0.85^20 = 0.039 (under 10%); 2: 0.9^20 = 0.122 (over)
    pairs = [("no", "no")] * (20 - yes) + [("yes", "yes")] * yes
    got = stats.extra_agreement(pairs, ["no", "yes"])
    if given:
        assert got["kappa_ci95_low"] == 1.0 and got["kappa_ci95_high"] == 1.0     # every defined resample agrees
    else:
        assert (got["kappa_ci95_low"], got["kappa_ci95_high"]) == ("", "")


def test_the_agreement_table_matches_neurons_by_their_recorded_side():
    # the repeat names the neurons the other way round; matched by side, every call agrees
    cfg = C.merge(C.DEFAULTS, {})
    orig = lambda c1, c2: {"score_usable": "yes", "score_n1_side": "left", "score_n1_call": c1,
                           "score_n2_side": "right", "score_n2_call": c2}
    swapped = lambda c1, c2: {"score_usable": "yes", "score_n1_side": "right", "score_n1_call": c2,
                              "score_n2_side": "left", "score_n2_call": c1}
    pairs = [(orig("normal", "missing"), swapped("normal", "missing")),
             (orig("dim", "normal"), swapped("dim", "normal")),
             (orig("missing", "dim"), swapped("missing", "dim"))]
    for (o, r), seen in zip(pairs, (("2", "2"), ("1", "2"), ("3+", "1"))):
        o["score_cells_seen"], r["score_cells_seen"] = seen
    table = {r["measure"]: r for r in stats.reliability(pairs, cfg)}
    call = table["neuron call"]
    assert (call["pairs"], call["same_answer"], call["percent_agreement"], call["kappa"]) == (6, 6, 100.0, 1.0)
    # cells seen, linear weights over 0, 1, 2, 3+ (one step 2/3, two steps 1/3): observed (1 + 2/3 + 1/3) / 3 = 2/3;
    # first scorer 1, 2, 3+ (1/3 each), second 2, 2, 1: chance (4 + 3 + 6 + 2 + 4 + 1) / 27 = 20/27;
    # kappa (18/27 - 20/27) / (7/27) = -2/7
    seen = table["cells seen"]
    assert (seen["pairs"], seen["same_answer"], seen["kappa"]) == (3, 1, round(-2 / 7, 3))


# ------------------------------------------------------------------ dim check

def dim_row(group, mean, sd, call="dim"):
    return {"settings_group": group, "system": "s", "score_n1_call": call,
            "n1_roi_mean_best_minus_bg": mean, "n1_roi_background_sd_best_plane": sd}


def test_a_region_exactly_at_the_dim_cutoff_is_not_below_it():
    out = stats.dim_check([dim_row("A", 30, 10), dim_row("A", 29.9, 10)], DIM)     # 3.0 and 2.99
    assert [(r["neurons_measured"], r["below_cutoff"]) for r in out] == [(2, 1)]


def test_the_dim_check_is_counted_per_settings_group():
    # group A noise 10: 30 / 10 = 3, 20 / 10 = 2; group B noise 5: 30 / 5 = 6, 10 / 5 = 2
    rows = [dim_row("A", 30, 10), dim_row("A", 20, 10), dim_row("B", 30, 5), dim_row("B", 10, 5)]
    out = [(r["settings_group"], r["neurons_measured"], r["below_cutoff"], r["signal_to_noise_median"],
            r["signal_to_noise_min"], r["signal_to_noise_max"]) for r in stats.dim_check(rows, DIM)]
    assert out == [("A", 2, 1, 2.5, 2.0, 3.0), ("B", 2, 1, 4.0, 2.0, 6.0)]


# ------------------------------------------------------------------ bleed-through: one image

def signal_image(n_bg=9600):
    """Source channel: 9,600 pixels at 100, then signal at 100 + 1500 and 100 + 2000 (100 pixels each)."""
    src = np.full(10_000, 100.0)
    src[n_bg:n_bg + 100] = 1600
    src[n_bg + 100:n_bg + 200] = 2100
    return src


def test_the_slope_goes_through_the_origin():
    # target = 10 + 2% of the signal: 40 above background at 1500, 50 at 2000.
    # Through the origin: (1500 x 40 + 2000 x 50) / (1500^2 + 2000^2) = 160,000 / 6,250,000 = 2.56%
    # (a fitted line would give the 2% and leave the offset of 10 aside)
    src = signal_image()
    tgt = np.full(10_000, 100.0)
    tgt[9600:9700], tgt[9700:9800] = 140, 150
    src[0], tgt[0] = 3000, 4000              # the brightest pixel of each channel: left out
    pct, n = B.slope(src.reshape(1, 100, 100), tgt.reshape(1, 100, 100))
    assert n == 200 and pct == pytest.approx(2.56, abs=1e-9)


def threshold_image():
    """Signal at three levels above a background of 100: 30 pixels at 300 above, 200 pixels at 1000 to 1200 above, 30 pixels at 1300 above (the source's highest value,
    as if saturated). The target has 2% of the bright signal, 20% of the dim one (another light source), and
    at the saturated pixels 2% of 4,000 (the true signal there)."""
    src = np.full(10_000, 100.0)
    tgt = np.full(10_000, 100.0)
    x = np.linspace(1000, 1200, 200)
    src[:200], tgt[:200] = 100 + x, 100 + 0.02 * x
    src[200:230], tgt[200:230] = 400, 100 + 0.2 * 300
    src[230:260], tgt[230:260] = 1400, 100 + 0.02 * 4000
    return src.reshape(1, 100, 100), tgt.reshape(1, 100, 100)


def test_only_pixels_above_half_the_range_count_as_signal():
    # the 99.9th percentile is 1400, so pixels with signal are above 100 + (1400 - 100) / 2 = 750: the dim 400s
    # are left out and the slope is the bright pixels' 2%
    src, tgt = threshold_image()
    pct, n = B.slope(src, tgt)
    assert n == 200 and pct == pytest.approx(2.0, abs=1e-9)


def test_pixels_at_the_highest_value_are_left_out_of_the_slope():
    src, tgt = threshold_image()
    assert src.max() == 1400 and (src == 1400).sum() == 30
    pct, n = B.slope(src, tgt)
    assert n == 200 and pct == pytest.approx(2.0, abs=1e-9)       # kept, the 30 would pull it up to about 3%


def two_sources(c):
    """Two identity channels that share their cells: b = a + or - c. Uncentred VIF is about
    1 + mean(u^2) / c^2 = 1 + 2.33e6 / c^2 for signals u from 1000 to 2000."""
    u = np.linspace(1000, 2000, 400)
    w = np.where(np.arange(400) % 2 == 0, c, -c)
    a, b = np.full(10_000, 100.0), np.full(10_000, 100.0)
    a[:400], b[:400] = 100 + u, 100 + u + w
    tgt = 100 + 0.03 * (a - 100) + 0.01 * (b - 100)
    vif = 1 / (1 - (u @ (u + w)) ** 2 / ((u @ u) * ((u + w) @ (u + w))))     # 1 / (1 - cos^2) of the columns
    return [a.reshape(1, 100, 100), b.reshape(1, 100, 100)], tgt.reshape(1, 100, 100), vif


@pytest.mark.parametrize("c, separable", [(700, True), (350, False)])
def test_channels_are_fitted_together_only_with_a_vif_under_10(c, separable):
    srcs, tgt, vif = two_sources(c)
    assert (5 < vif < 10) if separable else (10 < vif < 100)
    got, n, v = B.joint(srcs, tgt)
    assert v == pytest.approx(vif, rel=0.05)
    if separable:
        assert got == pytest.approx([3.0, 1.0], abs=1e-6)
    else:
        assert got is None


# ------------------------------------------------------------------ bleed-through: the project's value

@pytest.fixture(scope="module")
def bleed_project(tmp_path_factory):
    from wormscore.demo import make_demo
    p = tmp_path_factory.mktemp("bleed3") / "project"
    make_demo(p, n_per_group=1, identity=True, **QUIET)
    return p


def write_control(path, pct):
    """mCherry-only control: 2 x 64 x 64, background 100, signal 1000 to 2000 above it in steps of 100 (30
    pixels each); GFP is 100 plus pct% of that signal (whole numbers, so the slope is exactly pct)."""
    mch = np.full((2, 64, 64), 100, np.uint16)
    gfp = np.full((2, 64, 64), 100, np.uint16)
    flat_m, flat_g = mch.reshape(-1), gfp.reshape(-1)
    for k, x in enumerate(range(1000, 2001, 100)):
        flat_m[k * 30:(k + 1) * 30] = 100 + x
        flat_g[k * 30:(k + 1) * 30] = 100 + pct * x // 100
    bf = np.full((2, 64, 64), 500, np.uint16)
    tifffile.imwrite(path, np.stack([gfp, mch, bf]), photometric="minisblack", ome=True,
                     metadata={"axes": "CZYX", "PhysicalSizeX": 0.25, "PhysicalSizeY": 0.25, "PhysicalSizeZ": 1.0,
                               "Channel": {"Name": ["GFP", "mCherry", "Brightfield"]}})


def test_the_project_value_is_the_median_over_control_images(bleed_project, tmp_path):
    folder = tmp_path / "controls"
    folder.mkdir()
    for k, pct in enumerate((1, 2, 6)):
        write_control(folder / f"control_{k}.ome.tif", pct)
    res = B.measure(bleed_project, folder, "identity-only", **QUIET)
    # median of 1, 2 and 6 is 2 (their mean would be 3)
    assert (res["images"], res["median_pct"], res["min_pct"], res["max_pct"]) == (3, 2.0, 1.0, 6.0)


# ------------------------------------------------------------------ gut autofluorescence

NOISE = 1.4826 * 10      # robust SD of a ring of 190, 200 and 210 (40% 200): median absolute deviation 10


@pytest.fixture(scope="module")
def af(tmp_path_factory):
    """Six demo images with a DAPI channel of 190, 200 or 210 (30%, 40%, 30%) and, in the regions checked,
    a planted level in chosen planes:
      code 0: 30 above in the sharpest plane (30 / 14.826 = 2.02, under 3)
      code 1: 60 above in the sharpest plane (4.05)
      code 2: 60 above only in a plane next to the sharpest
      code 3: 60 above only two planes from the sharpest
      code 4: a saved outline (away from the cell) 60 above in its sharpest plane; the suggested cell is 60 above
              too, but with an outline saved only the outline is measured
      code 5: 60 above, but the image is not counted"""
    from PIL import Image
    from wormscore.demo import PX_UM, Z_UM, make_demo
    from wormscore.pipeline import inventory, prepare, read_csv
    from wormscore.server import roi_mask
    from wormscore.unblind import unblind
    from test_results_options import write_scores
    p = tmp_path_factory.mktemp("af3") / "p"
    make_demo(p, n_per_group=3, **QUIET)
    rng = np.random.default_rng(4)

    def write(f, blue):
        gfp, bf = tifffile.imread(f)[:2]
        tifffile.imwrite(f, np.stack([gfp, bf, blue.astype(np.uint16)]), photometric="minisblack", ome=True,
                         metadata={"axes": "CZYX", "PhysicalSizeX": PX_UM, "PhysicalSizeY": PX_UM,
                                   "PhysicalSizeZ": Z_UM, "Channel": {"Name": ["GFP", "Brightfield", "DAPI"]}})
    noise = {}
    for f in sorted((p / "data").glob("*.ome.tif")):
        gfp = tifffile.imread(f)[0]
        noise[f.name] = rng.choice([190, 200, 210], size=gfp.shape, p=[0.3, 0.4, 0.3])
        write(f, noise[f.name])
    inventory(p, **QUIET)
    prepare(p, **QUIET)
    key = [r for r in read_csv(p / "key" / "key.csv") if not r.get("repeat_of")]
    key.sort(key=lambda r: r["code"])
    assert len(key) == 6
    cases = {}
    rois = {}
    for i, k in enumerate(key):
        d = p / "blind" / k["code"]
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        marker = np.stack([M.unpack16(np.array(Image.open(d / "planes" / f"z{z:02d}.png")))
                           for z in range(meta["n_z"])]).astype(float)
        h, w = marker.shape[1:]
        cand = np.load(d / "candidates.npz")["arr_0"]
        region = cand
        if i == 4:      # an outline in the corner furthest from the cell, so the cell is not in its ring
            cy, cx = (int(v.mean()) for v in np.nonzero(cand))
            roi = {"label": "Neuron 1", "type": "ellipse", "cx": 30 if cx > w / 2 else w - 30,
                   "cy": 30 if cy > h / 2 else h - 30, "rx": 6, "ry": 6}
            region = roi_mask(roi, h, w, None, meta["outline_rule"])
            rois[k["code"]] = [roi]
        best = int(np.argmax(marker[:, region].mean(1)))
        nz = marker.shape[0]
        blue = noise[k["file"]].copy()
        if i == 0:
            planes, level = [best], 30
        elif i == 2:
            planes, level = [best + 1 if best + 1 < nz else best - 1], 60
        elif i == 3:
            planes, level = [z for z in (best - 2, best + 2) if 0 <= z < nz], 60
        else:
            planes, level = [best], 60
        for z in planes:
            blue[z][region] = 200 + level
        if i == 4:
            for z in range(nz):
                blue[z][cand] = 260
        write(p / "data" / k["file"], blue)
        cases[i] = (k["code"], best, planes)
    (p / "scoring").mkdir(exist_ok=True)
    (p / "scoring" / "rois.json").write_text(json.dumps(rois), encoding="utf-8")
    write_scores(p, [{"code": r["code"], "usable": "yes", "count_this_image": "no" if r["code"] == cases[5][0] else "yes",
                      "n1_call": "normal", "n2_call": "normal"} for r in read_csv(p / "key" / "key.csv")])
    unblind(p, finished=True, anyway=True, **QUIET)
    from wormscore import autofluor as AF
    summ = AF.check(p, **QUIET)
    rows = {r["code"]: r for r in read_csv(p / "outputs" / "unblinded" / AF.RESULTS)}
    return cases, rows, summ


def test_autofluorescence_is_signal_over_robust_noise_with_a_cutoff_of_3(af):
    cases, rows, summ = af
    r0, r1 = rows[cases[0][0]], rows[cases[1][0]]
    assert float(r0["signal_to_noise"]) == pytest.approx(30 / NOISE, abs=0.02)        # 2.02: not flagged
    assert r0["possibly_gut_autofluorescence"] == "False"
    assert float(r1["signal_to_noise"]) == pytest.approx(60 / NOISE, abs=0.02)        # 4.05: flagged
    assert r1["possibly_gut_autofluorescence"] == "True"
    assert summ["cutoff_sd"] == 3


def test_autofluorescence_takes_the_highest_of_the_sharpest_plane_and_the_two_beside_it(af):
    cases, rows, _ = af
    r2, r3 = rows[cases[2][0]], rows[cases[3][0]]
    assert int(r2["sharpest_plane"]) == cases[2][1]
    assert float(r2["signal_to_noise"]) == pytest.approx(60 / NOISE, abs=0.02)
    assert r2["possibly_gut_autofluorescence"] == "True"
    # two planes away is not looked at: the three planes read about 0
    assert abs(float(r3["signal_to_noise"])) < 0.3 and r3["possibly_gut_autofluorescence"] == "False"


def test_autofluorescence_measures_saved_outlines_and_counted_images_only(af):
    cases, rows, summ = af
    r4 = rows[cases[4][0]]
    assert (r4["region"], r4["source"]) == ("Neuron 1", "drawn")
    assert float(r4["signal_to_noise"]) == pytest.approx(60 / NOISE, abs=0.02)
    assert cases[5][0] not in rows
    assert summ["regions"] == 5 and summ["flagged"] == 3


def test_autofluorescence_noise_is_1_4826_times_the_median_absolute_deviation():
    from wormscore import autofluor as AF
    plane = np.full((20, 20), 200.0)
    ring = np.zeros((20, 20), bool)
    ring[:10] = True
    ys, xs = np.nonzero(ring)
    plane[ys, xs] = np.resize([190, 200, 210, 190, 210, 200, 190, 210, 200, 1000], ys.size)    # one bright pixel in ten
    mask = np.zeros((20, 20), bool)
    mask[15:18, 15:18] = True
    plane[mask] = 260
    # ring: 30% 190, 30% 200, 30% 210, 10% 1000: median 200, deviations 10 (60%), 0 (30%), 800 (10%): MAD 10
    assert AF._snr(plane, mask, ring) == pytest.approx(60 / 14.826)


def test_the_unlabelled_channel_is_a_blue_one_by_name_first():
    from wormscore import autofluor as AF
    assert AF.unlabelled_channel({"channel_roles": ["MARKER", "OTHER", "OTHER"], "channel_names": "GFP/Cy5/DAPI"}) == (2, "DAPI")
    assert AF.unlabelled_channel({"channel_roles": ["MARKER", "OTHER", "OTHER"], "channel_names": "GFP/Cy5/far red"}) == (1, "Cy5")
    assert AF.unlabelled_channel({"channel_roles": ["MARKER", "OTHER"], "channel_names": ["GFP", ""]}) == (1, "channel 2")
    assert AF.unlabelled_channel({"channel_roles": ["MARKER", "BRIGHTFIELD"], "channel_names": "GFP/BF"}) is None
