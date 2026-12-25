"""Display helpers and every measurement wormscore makes.

All brightness numbers come from functions in this file, so this is the file to read
when writing a Methods section.
"""
import heapq
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy import ndimage


# ---------------------------------------------------------------- display

def window(img, lo, hi):
    """Fixed linear display window: lo -> 0, hi -> 255, values outside are clipped."""
    out = (img.astype(float) - lo) / float(hi - lo)
    return (np.clip(out, 0, 1) * 255).astype(np.uint8)


def brightfield_plane(bf_stack, cfg):
    """Middle brightfield plane, contrast-stretched per image (brightfield is never measured)."""
    plane = bf_stack[len(bf_stack) // 2].astype(float)
    p_lo, p_hi = np.percentile(plane, cfg["display"]["brightfield_contrast_percentiles"])
    return window(plane, p_lo, max(p_hi, p_lo + 1))


def identity_display(stack, cfg):
    """The identity channel for display only: one window per image, from the median of its maximum
    projection (background) to a high percentile (bright cells), applied to every plane. Scaled per
    image on purpose: the identity marker is only for finding the cell, and if its brightness differed
    between genotypes, a fixed range could hint at the genotype. It is never measured.
    Returns 8-bit (z, y, x) planes and the 8-bit projection."""
    mip = stack.max(0).astype(float)
    p_lo, p_hi = cfg["display"]["identity_contrast_percentiles"]
    lo, hi = np.percentile(mip, [p_lo, p_hi])
    hi = max(hi, lo + 1)
    # one plane at a time, a few on separate threads: the same values as window(stack, lo, hi), whose
    # whole-stack float copies took about 3.5 GB and 18 s on a 2048 x 2048 x 50 stack
    out = np.empty(stack.shape, np.uint8)
    with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
        list(pool.map(lambda z: out.__setitem__(z, window(stack[z], lo, hi)), range(stack.shape[0])))
    return out, window(mip, lo, hi)


def overlay(marker_display, bf_display):
    """Brightfield in gray at half strength with the marker added in the green channel."""
    bf = bf_display.astype(float) * 0.5
    g = np.clip(bf + marker_display.astype(float), 0, 255)
    return np.dstack([bf, g, bf]).astype(np.uint8)


def pack16(img):
    """Exact 16-bit values in an RGB PNG: red = high byte, green = low byte."""
    v = img.astype(np.uint16)
    return np.dstack([(v >> 8).astype(np.uint8), (v & 255).astype(np.uint8), np.zeros(v.shape, np.uint8)])


def unpack16(rgb):
    return rgb[..., 0].astype(np.uint16) * 256 + rgb[..., 1]


# ---------------------------------------------------------------- measurement

def median_filter_stack(stack, size):
    """Median filter on each plane separately. Removes single hot pixels and one-pixel
    scan-line streaks so they cannot become the 'peak'."""
    if size != 3 or stack.ndim != 3 or min(stack.shape[1:]) < 2 or not np.issubdtype(stack.dtype, np.number) \
            or (np.issubdtype(stack.dtype, np.floating) and np.isnan(stack).any()):
        return ndimage.median_filter(stack, size=(1, size, size))
    # 1.26.10: the usual 3 x 3 filter, worked out as the median of the nine neighbours with whole-plane
    # minimum and maximum steps, a few planes at a time on separate threads. The values are exactly those
    # of ndimage.median_filter (a test compares them, edges included); on a 2048 x 2048 x 50 stack it took
    # about 40 s of the time to build or open an image.
    out = np.empty_like(stack)
    with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
        list(pool.map(lambda z: _median9(stack[z], out[z]), range(stack.shape[0])))
    return out


_MEDIAN9 = ((1, 2), (4, 5), (7, 8), (0, 1), (3, 4), (6, 7), (1, 2), (4, 5), (7, 8), (0, 3), (5, 8), (4, 7),
            (3, 6), (1, 4), (2, 5), (4, 7), (4, 2), (6, 4), (4, 2))


def _median9(plane, out):
    """Median of each pixel's 3 x 3 neighbourhood, edges mirrored as ndimage's default ("reflect") does."""
    p = np.pad(plane, 1, mode="symmetric")
    h, w = plane.shape
    v = [p[dy:dy + h, dx:dx + w].copy() for dy in range(3) for dx in range(3)]
    for a, b in _MEDIAN9:           # each step leaves the smaller value in a and the larger in b
        lo = np.minimum(v[a], v[b])
        np.maximum(v[a], v[b], out=v[b])
        v[a] = lo
    out[...] = v[4]


# 1.29.1: the second try of candidate_spots. wormscore's own choices, set on real photon-counting images and made-up ones.
GRAINY_SMOOTH_UM = 0.5       # Gaussian sigma that joins the specks of a dim cell counted in single photons
GRAINY_DISC_UM = 0.9         # a region found that way must hold a disc of this radius: a scan line or a dendrite does not


def candidate_spots(mip_filtered, px_um, cfg, grainy=False):
    """Automatic suggestions for where a cell body might be. Never a decision.

    1. Smooth the median-filtered projection with a Gaussian about the size of a soma.
    2. Local maxima (each the brightest point of the min_separation_um square around it, so maxima
       about half that distance apart are kept) are possible cells, brightest first.
    3. Around each maximum, the local background is the median of a ring (spot_ring_um).
    4. The region is every connected pixel at or above half of the way from the
       background to the peak (full width at half maximum), within max_radius_um.
    5. Regions smaller than min_object_area_um2 are skipped (too small for a soma).
    grainy (1.29.1, blind sets with new codes): a maximum skipped at step 4 or 5 is tried once more on the
    projection smoothed by GRAINY_SMOOTH_UM. In an image counted in single photons a dim cell is a cloud of
    specks; half of the brightest speck cut it into pieces "too small for a soma", and it was not suggested
    while even background was. Peak, background and prominence are still read from the unsmoothed projection.
    An image with no cell still returns its brightest spot; its prominence will be small."""
    mc = cfg["measurement"]
    img = mip_filtered.astype(float)
    smooth = ndimage.gaussian_filter(img, mc["smooth_um"] / px_um)
    size = int(mc["min_separation_um"] / px_um) | 1
    peaks = (smooth == ndimage.maximum_filter(smooth, size=size)) & (smooth > 0)
    ys, xs = np.nonzero(peaks)
    order = np.argsort(-smooth[ys, xs], kind="stable")
    r_in, r_out = mc["spot_ring_um"]
    min_px = mc["min_object_area_um2"] / px_um ** 2
    # 1.26.6: each maximum is worked out in the square that holds everything it uses (the ring, the
    # 1 um peak disc and max_radius_um), not over the whole image. The numbers and regions are exactly
    # the same; a 2048 x 2048 field with few cells took minutes because every local maximum was tried
    # with whole-image passes.
    reach = int(np.ceil(max(r_out, mc["max_radius_um"], 1.0) / px_um)) + 1
    h, w = img.shape
    soft = ndimage.gaussian_filter(img, GRAINY_SMOOTH_UM / px_um) if grainy else None
    found = []

    def region(part, bg, peak, d_um, at):
        labels, _ = ndimage.label((part >= bg + 0.5 * (peak - bg)) & (d_um <= mc["max_radius_um"]))
        grown = labels == labels[at] if labels[at] else None
        return grown if grown is not None and grown.sum() >= min_px else None

    for k in order:
        y, x = int(ys[k]), int(xs[k])
        y0, y1, x0, x1 = max(0, y - reach), min(h, y + reach + 1), max(0, x - reach), min(w, x + reach + 1)
        yy, xx = np.mgrid[y0:y1, x0:x1]
        d_um = np.hypot(yy - y, xx - x) * px_um
        part = img[y0:y1, x0:x1]
        bg = float(np.median(part[(d_um > r_in) & (d_um <= r_out)]))
        peak = float(part[d_um <= 1.0].max())
        grown = region(part, bg, peak, d_um, (y - y0, x - x0))
        if grown is None and grainy:
            again = soft[y0:y1, x0:x1]
            grown = region(again, float(np.median(again[(d_um > r_in) & (d_um <= r_out)])),
                           float(again[d_um <= 1.0].max()), d_um, (y - y0, x - x0))
            if grown is not None and \
                    ndimage.distance_transform_edt(np.pad(grown, 1)).max() * px_um < GRAINY_DISC_UM:
                grown = None
        if grown is None:
            continue
        mask = np.zeros(img.shape, bool)
        mask[y0:y1, x0:x1] = grown
        found.append({"y": y, "x": x, "peak": peak, "local_bg": bg,
                      "prominence": peak - bg, "mask": mask})
        if len(found) == mc["n_candidates"]:
            break
    return found


# ---------------------------------------------------------------- the cell at a click (1.30.0)
# wormscore's own choices, set on made-up worms with known cells and looked at on a lab's own images. That cells which
# touch are told apart by how the brightness curves, and not only by a dip between them, follows Toyoshima et al. 2016.
CLICK_EDGE_UM = 0.5          # Gaussian sigma of the picture the edge is read from
CLICK_HILL_UM = 1.0          # Gaussian sigma of the picture climbed from the click to the cell's top
CLICK_REACH_UM = 2.0         # the top is looked for this far from the click; further off, the click itself counts
CLICK_SCALE = 0.7            # curvature is read at this share of the bright area's half width (0.75 to 2.5 um)
CLICK_NECK = 0.85            # two parts are one cell when their border is at least this share of the narrower one's width
CLICK_DIP = 0.1              # ... and the brightness between them falls by less than this share of the dimmer top
CLICK_TRIM = 0.5             # a process thinner than this share of the body is left out
CLICK_PARTS = 8              # tops looked at, nearest first: bounds the work on a busy background
CLICK_MIN_SD = 5.0           # a cell stands out from its ring by this many robust SDs, taken as at least
WHOLE_NUMBER_SD = 0.29       # the SD of rounding to whole grey values, 1/sqrt(12): a black ring has none of its own
CLICK_MIN_AREA_UM2 = 2.0
CLICK_MIN_DISC_UM = 0.6      # and holds a disc of this radius


def click_window_um(cfg):
    """How far around a click the picture is read."""
    return cfg["measurement"]["spot_ring_um"][1] + CLICK_REACH_UM + 4.0


def _half_width(mask, px_um):
    """Radius of the largest disc a region holds."""
    return float(ndimage.distance_transform_edt(np.pad(mask, 1)).max()) * px_um


def _climb(picture, start, far_px):
    """Uphill, pixel by pixel, to the top the start belongs to; None when it is further than far_px."""
    p = start
    while True:
        y0, x0 = max(0, p[0] - 1), max(0, p[1] - 1)
        near = picture[y0:p[0] + 2, x0:p[1] + 2]
        k = np.unravel_index(int(near.argmax()), near.shape)
        n = (y0 + int(k[0]), x0 + int(k[1]))
        if picture[n] <= picture[p]:
            return p
        p = n
        if np.hypot(p[0] - start[0], p[1] - start[1]) > far_px:
            return None


def _roundness(picture, sigma_px):
    """The smaller of the two downward curvatures at each pixel, 0 where the brightness does not curve down in every
    direction: high on a cell, about 0 along a process and in the saddle between two cells."""
    yy, xx, xy = (ndimage.gaussian_filter(picture, sigma_px, order=o) for o in ((2, 0), (0, 2), (1, 1)))
    return np.clip(-((yy + xx) / 2 + np.hypot((yy - xx) / 2, xy)), 0, None) * sigma_px ** 2


def _half_height(soft, top, d_um, ring):
    """(pixels joined to top at or above half its height over the ring's median, that median, the height's top)."""
    bg, peak = float(np.median(soft[ring])), float(soft[d_um <= 1.0].max())
    if peak <= bg:
        return None
    labels, _ = ndimage.label(soft >= bg + 0.5 * (peak - bg))
    return (labels == labels[top], bg, peak) if labels[top] else None


def _share_out(curve, area, tops):
    """The area divided among the tops (1, 2, ...): each pixel goes to the top it is reached from along the most curved
    way, the nearest one where nothing curves (a watershed of the curvature, inside the area). Not of the brightness: a
    dim cell on the slope of a bright one has no top of brightness, and was left a sliver."""
    h, w = curve.shape
    wide = w + 2                                     # a border of one pixel all round, so no edge needs a test
    level, free = np.pad(-curve, 1).ravel().tolist(), np.pad(area, 1).ravel().tolist()
    out, heap, n = [0] * len(free), [], 0
    for i, (y, x) in enumerate(tops, 1):
        k = (y + 1) * wide + x + 1
        out[k] = i
        heap.append((level[k], n, k))
        n += 1
    heapq.heapify(heap)
    while heap:
        at, _, k = heapq.heappop(heap)
        for j in (k - wide, k + wide, k - 1, k + 1):
            if free[j] and not out[j]:
                out[j] = out[k]
                heapq.heappush(heap, (max(level[j], at), n, j))
                n += 1
    return np.array(out).reshape(h + 2, wide)[1:-1, 1:-1]


def _join_parts(parts, soft, bg, tops, px_um):
    """Joins parts of one cell, the least neck-like pair first, until every border left is a narrowing (CLICK_NECK) or
    has a dip in brightness beside it (CLICK_DIP). A part less than half as high as the other is never joined to it: it
    is not in that cell's region by the half-height rule either."""
    height = {i: float(soft[p]) for i, p in enumerate(tops, 1)}
    while True:
        ids = [int(i) for i in np.unique(parts) if i]
        grown = {i: ndimage.binary_dilation(parts == i) for i in ids}
        width = {i: 2 * _half_width(parts == i, px_um) for i in ids}
        worst = None
        for a in ids:
            for b in (b for b in ids if b > a):
                line = grown[a] & (parts == b)
                if not line.any():
                    continue
                ratio = float(line.sum()) * px_um / max(min(width[a], width[b]), px_um)
                low, between = min(height[a], height[b]), float(soft[line | (grown[b] & (parts == a))].max())
                if ratio >= CLICK_NECK and (low - between) / max(low - bg, 1e-9) < CLICK_DIP \
                        and low - bg >= 0.5 * (max(height[a], height[b]) - bg) and (worst is None or ratio > worst[0]):
                    worst = (ratio, a, b)
        if worst is None:
            return parts
        _, a, b = worst
        parts[parts == b] = a
        height[a] = max(height[a], height.pop(b))


def cell_at(picture, px_um, y, x, cfg):
    """The cell body at a click: (mask, None), or (None, why) when no cell stands out there. The picture is the
    median-filtered projection or plane; y and x are the pixel clicked.

    1. Climb from the click to the top it belongs to, so where on a cell the click lands hardly matters.
    2. The region is every connected pixel at or above half the height of that top over the local background (the
       median of a ring, spot_ring_um), on the picture smoothed by CLICK_EDGE_UM: the rule of a suggested spot.
    3. If the region has more than one top (by curvature, read at the cell's own size), it is divided between them,
       and parts whose border is neither a narrowing nor a dip are joined again.
    4. Processes thinner than half the body are left out, and nothing is further than max_radius_um from the top."""
    mc = cfg["measurement"]
    r_in, r_out = mc["spot_ring_um"]
    reach = int(np.ceil(click_window_um(cfg) / px_um)) + 1
    y, x = int(y), int(x)
    y0, x0 = max(0, y - reach), max(0, x - reach)
    part = picture[y0:y + reach + 1, x0:x + reach + 1].astype(float)
    start = (y - y0, x - x0)
    soft = ndimage.gaussian_filter(part, CLICK_EDGE_UM / px_um)
    yy, xx = np.indices(part.shape)

    def seen_from(p):
        d = np.hypot(yy - p[0], xx - p[1]) * px_um
        ring = (d > r_in) & (d <= r_out)
        return d, ring, _half_height(soft, p, d, ring) if ring.any() else None

    top = _climb(ndimage.gaussian_filter(part, CLICK_HILL_UM / px_um), start, CLICK_REACH_UM / px_um) or start
    d, ring, got = seen_from(top)
    if got is None:
        return None, "flat"
    # the cell's size, for the scale of the curvature: of the brightest thing in the region, at its own half height
    # (a dim cell's region runs into a bright neighbour, and is far larger than either)
    near = np.where(got[0] & (d <= mc["max_radius_um"]), soft, got[1])
    labels, _ = ndimage.label(near >= got[1] + 0.5 * (near.max() - got[1]))
    size = _half_width(labels == labels[np.unravel_index(int(near.argmax()), near.shape)], px_um)
    curve = _roundness(part, float(np.clip(CLICK_SCALE * size, 0.75, 2.5)) / px_um)
    own = _climb(curve, start, max(CLICK_REACH_UM, size) / px_um)
    if own and own != top and curve[own] > 0:        # a dim cell beside a bright one has a top of its own only here
        other = seen_from(own)
        if other[2] is not None:
            top, (d, ring, got) = own, other
    area, bg, peak = got
    sd = 1.4826 * float(np.median(np.abs(soft[ring] - bg)))
    if peak - bg < CLICK_MIN_SD * max(sd, WHOLE_NUMBER_SD):
        return None, "faint"

    area = ndimage.binary_fill_holes(area)
    tops = (curve == ndimage.maximum_filter(curve, size=int(2.0 / px_um) | 1)) & area & (curve > 0) \
        & (curve >= 0.25 * curve[top])
    away = lambda p: np.hypot(p[0] - top[0], p[1] - top[1]) * px_um
    others = sorted(((int(a), int(b)) for a, b in zip(*np.nonzero(tops)) if away((a, b)) > 1.5), key=away)[:CLICK_PARTS]
    if others:
        parts = _join_parts(_share_out(curve, area, [top] + others), soft, bg, [top] + others, px_um)
        area = parts == parts[top]
    area = ndimage.binary_fill_holes(area & (d <= mc["max_radius_um"]))
    labels, _ = ndimage.label(area)
    area = labels == labels[top]

    depth = ndimage.distance_transform_edt(np.pad(area, 1))[1:-1, 1:-1] * px_um
    size = float(depth.max())
    labels, _ = ndimage.label(depth > CLICK_TRIM * size)
    nearest = np.unravel_index(int(np.where(labels > 0, d, np.inf).argmin()), labels.shape)
    body = labels == labels[nearest]
    area &= ndimage.distance_transform_edt(~body) * px_um <= CLICK_TRIM * size + 0.5 * px_um
    labels, _ = ndimage.label(ndimage.binary_fill_holes(area))
    area = labels == labels[nearest]
    if area.sum() * px_um ** 2 < CLICK_MIN_AREA_UM2 or size < CLICK_MIN_DISC_UM:
        return None, "small"
    out = np.zeros(picture.shape, bool)
    out[y0:y0 + part.shape[0], x0:x0 + part.shape[1]] = area
    return out, None


def outline_of(mask):
    """The corner points (x, y) of the line round a region, along the pixels' edges: the pixels whose centre is inside it
    are exactly the region's. For one region without holes, joined side to side, as cell_at gives."""
    m = np.pad(mask, 1)
    ys, xs = np.nonzero(m)
    nexts = {}                                       # each edge once, clockwise on the page, the region on its right
    for y, x in zip(ys.tolist(), xs.tolist()):
        for free, a, b in ((not m[y - 1, x], (x, y), (x + 1, y)), (not m[y, x + 1], (x + 1, y), (x + 1, y + 1)),
                           (not m[y + 1, x], (x + 1, y + 1), (x, y + 1)), (not m[y, x - 1], (x, y + 1), (x, y))):
            if free:
                nexts.setdefault(a, []).append(b)
    first = (int(xs[0]), int(ys[0]))
    p, way, line = first, (1, 0), []
    while True:
        go = nexts[p]
        if len(go) > 1:                              # two corners meet: turn right, which keeps to the same pixel
            right = (p[0] - way[1], p[1] + way[0])
            n = right if right in go else go[0]
        else:
            n = go[0]
        go.remove(n)
        step = (n[0] - p[0], n[1] - p[1])
        if step != way or not line:
            line.append((p[0] - 1, p[1] - 1))
        p, way = n, step
        if p == first and not nexts[p]:
            return line


def background_ring(mask, exclude, px_um, cfg):
    """Ring around the region: starts gap_um outside its edge and is width_um wide.
    Pixels belonging to other regions are left out of the ring."""
    gap = cfg["measurement"]["background_ring_gap_um"]
    width = cfg["measurement"]["background_ring_width_um"]
    dist_um = ndimage.distance_transform_edt(~mask) * px_um
    return (dist_um > gap) & (dist_um <= gap + width) & ~exclude & ~mask


def measure_region(raw, filt, mask, exclude, px_um, sat, cfg, sat_mask=None):
    """All numbers for one region (a drawn region or an automatic suggestion).

    raw, filt: (z, y, x) marker stacks, unfiltered and median-filtered.
    mask: (y, x) region. exclude: (y, x) pixels to keep out of the background ring.
    sat: the highest value this microscope's detector can record.
    sat_mask: (y, x) pixels at that maximum in any plane, for flat-field corrected stacks (1.21.0),
    whose values no longer show it; None counts pixels of the projection at sat, as before."""
    mip_raw = raw.max(0)
    mip_f = filt.max(0)
    ring = background_ring(mask, exclude, px_um, cfg)
    zprof = filt[:, mask].mean(1)
    best_z = int(np.argmax(zprof))
    best = raw[best_z].astype(float)
    bg_mip = float(np.median(mip_raw[ring])) if ring.any() else float("nan")
    bg_best = float(np.median(best[ring])) if ring.any() else float("nan")
    # Sum projection with each plane's own ring background subtracted: keeps the light from
    # every plane (a max projection keeps only the brightest), and planes that miss the cell
    # add only noise. Depends on plane count and z-step, so compare stacks of the same shape.
    bg_z = np.median(raw[:, ring].astype(float), axis=1) if ring.any() else np.full(raw.shape[0], np.nan)
    stack_sum = float((raw[:, mask].astype(float) - bg_z[:, None]).sum())
    mean_mip = float(mip_raw[mask].mean())
    mean_best = float(best[mask].mean())
    peak_f = float(mip_f[mask].max())
    extra = {}
    if cfg["unblinding"]["dim_cutoff_sd"]:
        # Background noise for the dim cutoff: robust SD (1.4826 x median absolute deviation)
        # of the ring in the sharpest plane, so a stray bright pixel in the ring barely moves it.
        # Only measured when a cutoff is set, so other projects' tables keep their columns.
        ring_best = best[ring]
        extra["background_sd_best_plane"] = (
            round(1.4826 * float(np.median(np.abs(ring_best - np.median(ring_best)))), 2)
            if ring.any() else float("nan"))
    return {
        "area_um2": round(float(mask.sum()) * px_um ** 2, 2),
        "peak_raw": int(mip_raw[mask].max()),
        "peak_filtered": round(peak_f, 1),
        "mean_mip": round(mean_mip, 2),
        "background_mip": round(bg_mip, 2),
        "peak_minus_bg": round(peak_f - bg_mip, 2),
        "mean_mip_minus_bg": round(mean_mip - bg_mip, 2),
        "best_z": best_z,
        "n_z": int(raw.shape[0]),
        "best_z_at_stack_edge": best_z in (0, raw.shape[0] - 1),
        "mean_best_plane": round(mean_best, 2),
        "background_best_plane": round(bg_best, 2),
        "mean_best_minus_bg": round(mean_best - bg_best, 2),
        "integrated_best_minus_bg": round(float((best[mask] - bg_best).sum()), 1),
        "stack_sum_minus_bg": round(stack_sum, 1),
        "saturated_px_mip": int((mip_raw[mask] >= sat).sum() if sat_mask is None else sat_mask[mask].sum()),
        "ring_px": int(ring.sum()),
    } | extra


def streak_rows(mip_raw, sat, cfg):
    """Rows whose mean is far above their neighbours: horizontal scan-line artifacts."""
    rows = mip_raw.astype(float).mean(1)
    local = ndimage.median_filter(rows, size=9)
    jump = cfg["measurement"]["streak_jump_fraction"] * sat
    return [int(r) for r in np.nonzero(rows - local > jump)[0]]
