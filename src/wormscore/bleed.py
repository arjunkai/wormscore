"""Bleed-through check (1.20.0) from single-color control images, for projects with an identity channel.

Bleed-through (crosstalk) is light from one fluorophore recorded in the other's channel. With two
markers in the same cells it cannot be told apart from real signal in the project's own images (both
channels are bright in the same places), so it is measured on controls that carry one marker only,
imaged at the project's settings (single-label controls, as Bolte and Cordelieres 2006, J Microsc
224:213, recommend before any two-channel analysis):

- identity-only controls: the identity marker's light in the reporter channel. This one matters for
  results: it would add to every measured reporter brightness.
- reporter-only controls: the reporter's light in the identity channel, which would make the identity
  channel brighter where the reporter is bright, so bright cells would be easier to find.

For each control image, every plane is used. The background of each channel is its median; pixels
with signal are those in the source channel above background + half the range to its 99.9th
percentile, leaving out pixels saturated in either channel. The bleed-through is the least-squares
slope, through the origin, of the target channel above its background against the source channel
above its background, as a percentage. The median over images is the project's value.

Nothing here touches the blind set or the scores: the controls are other animals, read only.
"""
import datetime as dt
import json
from pathlib import Path

from . import config as C
from .files import append_log, plural, write_csv

KINDS = {
    # kind: (source channel role, target channel role)
    "identity-only": ("IDENTITY", "MARKER"),
    "reporter-only": ("MARKER", "IDENTITY"),
}
RESULTS = "bleed_through.json"
LOG_TITLE = "bleed-through check"
MAX_PIXELS = 4_000_000       # a sample of the signal pixels is enough for a slope, and keeps it quick
# Review of 1.26.31: below this median signal (grey levels above background, in the labelled channel's signal
# pixels) the slope is unreliable: the median background of few discrete counts, and the noise in the labelled
# channel, bias it. In simulated photon-count images with a true 2%, signals peaking at 20 and 100 counts read
# 5.4% and 2.7%, at 1,000 counts 1.9% (tools/review_simulations.py bleed). The limit of 100 is the app's own.
LOW_SIGNAL = 100
VIF_MAX = 10.0               # a common limit for the centred VIF (Kutner et al. 2005, p. 409); for the uncentred VIF it is the app's own choice


def _names(cfg, kind):
    rep, ident = cfg["marker"]["label"], cfg["identity"]["label"]
    return (ident, rep) if kind == "identity-only" else (rep, ident)


def control_files(folder, cfg):
    """(ImageJ source settings or None, image files in folder) as Scan data decides it: ImageJ TIFFs
    only if the project's images are ImageJ TIFFs. Also used for flat-field reference images."""
    from . import readers as R
    source = next((s for s in cfg["sources"] if s.get("imagej_tiff")), None)
    def usable(p):
        role = R.file_role(p)
        return role == "raw image" or (role == R.NOT_USED and source is not None
                                       and p.suffix.lower() in (".tif", ".tiff") and R.is_imagej_stack(p))
    return source, sorted(p for p in Path(folder).rglob("*") if p.is_file() and usable(p))


def slope(src, tgt, level=False):
    """(bleed-through %, signal pixels used) for one image: (z, y, x) arrays of the same shape. level: also the
    median of the labelled channel above its background over those pixels. "Saturated" here means at either
    channel's highest value in this image (saturated, or the brightest pixels of an image with none)."""
    import numpy as np
    src = src.astype(np.float64, copy=False)
    tgt = tgt.astype(np.float64, copy=False)
    sat = (src >= src.max()) | (tgt >= tgt.max())
    bs, bt = np.median(src), np.median(tgt)
    top = np.percentile(src, 99.9)
    if top <= bs:
        return (None, 0, None) if level else (None, 0)
    mask = (src > bs + 0.5 * (top - bs)) & ~sat
    n = int(mask.sum())
    if n < 20:
        return (None, n, None) if level else (None, n)
    x, y = src[mask] - bs, tgt[mask] - bt
    signal = float(np.median(x))
    if x.size > MAX_PIXELS:
        idx = np.random.default_rng(0).choice(x.size, MAX_PIXELS, replace=False)
        x, y = x[idx], y[idx]
    pct = float(100 * (x * y).sum() / (x * x).sum())
    return (pct, n, signal) if level else (pct, n)


def project_settings(project):
    """{(microscope, settings text)} of the project's scanned images (outputs/inventory.csv), or None before a
    scan. Settings groups are made from these two (review of 1.26.31: the Methods draft said the controls were
    taken at the same settings, and nothing checked it)."""
    from .files import read_csv
    inv = Path(project) / "outputs" / "inventory.csv"
    if not inv.is_file():
        return None
    return {(r.get("system", ""), r.get("settings", "")) for r in read_csv(inv) if r.get("settings")}


def settings_status(img, known):
    """'same', 'different' or 'not recorded' for one control image against the project's settings."""
    if known is None or not img.get("settings") or not known:
        return "not recorded"
    return "same" if (img.get("system", ""), img["settings"]) in known else "different"


def joint(sources, tgt):
    """Several identity channels at once (1.26.0, for NeuroPAL): (list of bleed-through % per source channel,
    signal pixels used, largest variance inflation factor), or (None, n, vif) when they cannot be told apart.

    All sources label the same cells, so a slope against one alone would also pick up the others' light.
    The target above its background is fitted to every source above its background together (least squares
    through the origin) over pixels with signal in any source, leaving out pixels saturated in any channel.
    The channels can only be separated where their patterns differ (NeuroPAL's color code differs from
    neuron to neuron); with a variance inflation factor above VIF_MAX the fit is not used."""
    import numpy as np
    srcs = [s.astype(np.float64, copy=False) for s in sources]
    tgt = tgt.astype(np.float64, copy=False)
    sat = tgt >= tgt.max()
    mask = np.zeros(tgt.shape, bool)
    for s in srcs:
        sat |= s >= s.max()
        bs, top = np.median(s), np.percentile(s, 99.9)
        if top > bs:
            mask |= s > bs + 0.5 * (top - bs)
    mask &= ~sat
    n = int(mask.sum())
    if n < 20 * len(srcs):
        return None, n, None
    X = np.stack([s[mask] - np.median(s) for s in srcs], axis=1)
    y = tgt[mask] - np.median(tgt)
    if X.shape[0] > MAX_PIXELS:
        idx = np.random.default_rng(0).choice(X.shape[0], MAX_PIXELS, replace=False)
        X, y = X[idx], y[idx]
    vif = uncentred_vif(X)
    if not np.isfinite(vif) or vif > VIF_MAX:
        return None, n, vif
    coef = np.linalg.lstsq(X, y, rcond=None)[0]
    return [float(100 * c) for c in coef], n, vif


def uncentred_vif(X):
    """The largest variance inflation factor of the columns of X for a fit through the origin: X'X scaled to a
    unit diagonal, inverted, largest diagonal entry (Belsley 1991, Conditioning Diagnostics). Centred
    correlations would describe a fit with an intercept and miss columns that share an offset. inf if a
    column is all zero or the columns are exactly dependent."""
    import numpy as np
    g = X.T @ X
    d = np.sqrt(np.diag(g))
    if not np.all(d > 0):
        return float("inf")
    try:
        v = float(np.max(np.diag(np.linalg.inv(g / np.outer(d, d)))))
    except np.linalg.LinAlgError:
        return float("inf")
    return v if np.isfinite(v) and v > 0 else float("inf")


def _joint_roles(cfg):
    """[(role, label)] of every identity channel, primary first, or [] without extra channels."""
    extra = cfg.get("identity_extra") or []
    if not extra:
        return []
    return [("IDENTITY", cfg["identity"]["label"])] + [(f"IDENTITY{k}", x["label"]) for k, x in enumerate(extra, start=2)]


def measure(project, folder, kind, log=print):
    """Measure the controls in folder; save, log and return the result."""
    from . import readers as R
    import numpy as np
    project, folder = Path(project), Path(folder)
    if kind not in KINDS:
        raise SystemExit("Unknown kind of control.")
    cfg = C.load(project)
    if not cfg.get("identity"):
        raise SystemExit("This project has no identity channel, so there is no bleed-through to check.")
    # only the project's own image folders are refused (their images would be read as controls)
    from .flatfield import check_folder
    check_folder(project, folder, cfg, "control images")
    src_role, tgt_role = KINDS[kind]
    src_name, tgt_name = _names(cfg, kind)
    source, files = control_files(folder, cfg)
    rows, skipped = [], []
    known = project_settings(project)
    jroles = _joint_roles(cfg) if kind == "identity-only" else []
    jvals, jlost = [[] for _ in jroles], {"not_separable": 0, "missing": 0, "too_little": 0}
    for path in files:
        rel = str(path.relative_to(folder))
        try:
            # 1.26.20: read as the project's images were scanned (see flatfield._images)
            from .flatfield import reading
            with reading(project):
                images = R.images_in(path, cfg, source)
        except Exception as exc:       # one unreadable file is reported, not fatal
            skipped.append(f"{rel}: could not be read ({type(exc).__name__})")
            continue
        for img in images:
            where = f"{rel} {img.get('location_in_file', '')}".strip()
            roles = img["channel_roles"]
            si, ti = R.pick(roles, src_role), R.pick(roles, tgt_role)
            if si is None or ti is None:
                skipped.append(f"{where}: the {src_name} or {tgt_name} channel could not be identified from metadata")
                continue
            pct, n, signal = slope(R.read(img, si), R.read(img, ti), level=True)
            if pct is None:
                skipped.append(f"{where}: too little {src_name} signal to measure")
                continue
            row = {"image": where, "bleed_through_pct": round(pct, 2), "signal_pixels": n,
                   "median_signal_above_background": round(signal, 1),
                   "settings_as_project": settings_status(img, known)}
            if jroles:
                idx = [R.pick(roles, r) for r, _ in jroles]
                if any(i is None for i in idx):
                    jlost["missing"] += 1
                else:
                    got, _, vif = joint([R.read(img, i) for i in idx], R.read(img, ti))
                    if got is None:
                        jlost["not_separable" if vif is not None else "too_little"] += 1
                    else:
                        for k, v in enumerate(got):
                            jvals[k].append(v)
                            row[f"joint_{jroles[k][1]}_pct"] = round(v, 2)
                    if vif is not None:
                        row["joint_max_vif"] = round(vif, 1) if vif != float("inf") else "inf"
            rows.append(row)
            log(f"{where}: {pct:.2f}%")
    if not rows:
        raise SystemExit("No control image could be measured. " + ("; ".join(skipped[:3]) if skipped else
                                                                   "The folder has no images wormscore can read."))
    vals = sorted(r["bleed_through_pct"] for r in rows)
    med = float(np.median(vals))
    res = {"kind": kind, "from": src_name, "into": tgt_name, "folder": folder.name, "images": len(rows),
           "median_pct": round(med, 2), "min_pct": vals[0], "max_pct": vals[-1], "skipped": len(skipped),
           "measured": f"{dt.datetime.now():%Y-%m-%d %H:%M}",
           "settings_check": {s: sum(1 for r in rows if r["settings_as_project"] == s)
                              for s in ("same", "different", "not recorded")},
           "median_signal": round(float(np.median([r["median_signal_above_background"] for r in rows])), 1)}
    if jroles:
        res["joint"] = {"images": len(jvals[0]), **jlost, "channels": [
            {"from": label, "median_pct": round(float(np.median(v)), 2), "min_pct": round(min(v), 2),
             "max_pct": round(max(v), 2)} for (_, label), v in zip(jroles, jvals)] if jvals[0] else []}
    out = project / "outputs"
    out.mkdir(exist_ok=True)
    write_csv(out / f"bleed_through_{kind}.csv", rows)
    saved = results(project)
    saved[kind] = res
    (out / RESULTS).write_text(json.dumps(saved, indent=1), encoding="utf-8")
    append_log(project, LOG_TITLE, [line(res)] + ([joint_line(res)] if res.get("joint") else [])
               + [f"Not measured: {s}" for s in skipped[:20]])
    log(line(res))
    if res.get("joint"):
        log(joint_line(res))
    return res


def line(res):
    return (f"{res['from']} into the {res['into']} channel, from {res['images']} {res['kind']} control "
            f"image{'s' if res['images'] != 1 else ''} (folder {res['folder']}): median {res['median_pct']}% "
            f"of the {res['from']} signal (range {res['min_pct']} to {res['max_pct']}%).")


def joint_line(res):
    """All identity channels fitted together (1.26.0): one sentence for log.md and the home page."""
    j, into = res["joint"], res["into"]
    lost = [f"{plural(j[k], 'image')} {why}" for k, why in (
        ("not_separable", "where the channels were too alike to separate"),
        ("missing", "without every identity channel"), ("too_little", "with too little signal")) if j.get(k)]
    if not j["channels"]:
        return (f"All identity channels together into the {into} channel: not measured ("
                + ("; ".join(lost) or "no image") + ").")
    parts = [f"{c['from']} {c['median_pct']}%" for c in j["channels"]]
    return (f"All identity channels fitted together into the {into} channel, from {plural(j['images'], 'image')}: "
            + ", ".join(parts) + " of each channel's signal (medians)" + (f"; left out: {'; '.join(lost)}" if lost else "") + ".")


def results(project):
    """The latest result of each kind, {kind: result}."""
    f = Path(project) / "outputs" / RESULTS
    try:
        got = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except ValueError:
        return {}
    return {k: v for k, v in got.items() if k in KINDS and isinstance(v, dict)}


def settings_phrase(got):
    """Review of 1.26.31: whether the controls were taken at the project's settings, as their files record it."""
    checks = [r.get("settings_check") for r in got.values()]
    if any(c is None for c in checks):          # measured before the check existed
        return " [state whether they were taken at the project's settings]"
    same, diff, unknown = (sum(c[k] for c in checks) for k in ("same", "different", "not recorded"))
    if diff:
        return (f" [{diff} of {same + diff + unknown} control images were recorded at settings that match none of the "
                "project's images; state why]")
    if unknown:
        return " [the files do not record their settings; state whether they were taken at the project's settings]"
    return " taken at the same settings as the project's images (the settings each file records match)"


def low_signal_phrase(got):
    low = [r for r in got.values() if r.get("median_signal") is not None and r["median_signal"] < LOW_SIGNAL]
    if not low:
        return ""
    return ("[The labelled channel's signal was low (median " + ", ".join(f"{r['median_signal']:g}" for r in low)
            + " grey levels above background), where this slope is unreliable: in simulated photon-count images with "
            "a true bleed-through of 2%, signals peaking at 20 and 100 counts read 5.4% and 2.7%; discuss.] ")


def methods_sentence(project):
    """For the Methods draft, or "" if no check was made (the Methods then read as before)."""
    got = results(project)
    if not got:
        return ""
    parts = [f"{r['from']} into the {r['into']} channel was {r['median_pct']}% of the {r['from']} signal "
             f"(median of {r['images']} {r['kind']} control image{'s' if r['images'] != 1 else ''}, range "
             f"{r['min_pct']} to {r['max_pct']}%)" for r in (got[k] for k in KINDS if k in got)]
    text = ("Bleed-through was measured on single-label control images" + settings_phrase(got) + ", as the "
            "least-squares slope through the origin of the other channel against the labelled channel over pixels "
            "with signal (pixels at either channel's highest value in the image left out: saturated pixels, or the "
            "brightest of an image with none): " + "; ".join(parts) + ". " + low_signal_phrase(got))
    j = got.get("identity-only", {}).get("joint")
    if j and j["channels"]:
        text += (f"Because the identity channels label the same cells, the {got['identity-only']['into']} channel of the same "
                 "control images was also fitted to all of them together (multiple least squares through the origin; "
                 f"images with an uncentred variance inflation factor above {VIF_MAX:g} left out): "
                 + ", ".join(f"{c['from']} {c['median_pct']}%" for c in j["channels"])
                 + f" of each channel's signal (medians of {plural(j['images'], 'image')}). ")
    elif j:
        why = ("the identity channels were too alike to separate" if j.get("not_separable") else
               "not every identity channel was found" if j.get("missing") else "there was too little signal")
        text += f"Their joint bleed-through was not measured: in these control images {why}. "
    return text
