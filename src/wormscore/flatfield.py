"""Flat-field correction (1.21.0) from reference-slide images taken in each imaging session.

Optional, and set before scoring. A uniform fluorescent slide imaged at the project's settings shows
how the light falls across the field (brighter in the middle, dimmer at the edges and corners) and,
from one session to the next, how bright the lamp or laser was that day. With the correction on,
Build blind set corrects the reporter planes of every coded image before anything is drawn or
measured, so a cell at the edge of the field is shown and measured as bright as one in the middle:

    corrected = (raw - dark) / flat * factor + mean(dark)

- flat: the session's slide images (each averaged over its planes, then averaged together), less the
  dark image, smoothed and divided by its mean (1 = the field's average light). Only with "across_field".
- factor: the median, over that microscope's sessions with the same settings, of the slide brightness,
  divided by this session's. Only with "between_sessions".
- dark: images taken with the light off at the same settings (optional). Without them the camera
  offset is taken as 0, and the Methods draft says so. mean(dark) is added back, so the background
  stays at its usual level and the display ranges keep their meaning.

An imaging session is one microscope, settings, objective and zoom, and one acquisition day (from metadata).
Nothing that can be worked around stops the build (1.21.1); each fallback is a warning in the Build log,
a column of key.csv, log.md and the Methods draft. The pattern of light across the field changes little
unless the microscope is realigned, so for an image without slide images from its own session:
- a dated image uses the nearest day's slide images (same microscope and settings);
- an image without a date (ImageJ TIFF; Leica LIF scanned before 1.26.18), when the microscope has several sessions, uses
  their average;
- an image whose microscope has slide images only at other settings uses those of the same size;
in each case the light across the field is corrected and the brightness between sessions is not (the
day's slide brightness is unknown). An image with no usable slide images at all is used as recorded.
Pixels at the detector's maximum are found before correction and still counted as saturated.

Slide images for later sessions can be added at any time, also after scoring began: the sessions in
use are not changed, so every coded image keeps the planes it was scored on. Starting again or turning
the correction off would change images already scored, so those are only possible before scoring.
For the same reason a rebuild that keeps the codes, once scoring has begun, corrects each coded image
as key.csv records it was corrected: slide images added since are used only for images added after
them. A coded image that cannot be corrected as recorded is built as the setting now says, with a
warning in the Build log and log.md.

Raw files are never changed, and the scores are never read. A project without "flat_field" in
config.json is built, shown and measured exactly as before.
"""
import csv
import datetime as dt
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from . import config as C
from .files import append_log, plural, write_csv
from .rescan import same_reading

KEY = "flat_field"                    # config.json key; absent unless the correction is on
FOLDER = "flat_field"                 # outputs/flat_field/
LOG_TITLE = "flat-field correction"
SMOOTH = 0.02                         # Gaussian sigma, as a share of the shorter image side
MIN_LIGHT = 0.2                       # a session whose flat is dimmer than this anywhere is not used
MAX_SATURATED = 1e-3                  # slide images with more saturated pixels than this are not used
SAME = "same session"                 # key.csv flat_field value for an image with its own session's slides


def lock_reason(project):
    """Why the correction can no longer be started again or turned off, or "": from the first score, or
    once a second-scorer package holds images from this blind set (either would change scored images)."""
    from .editconfig import scoring_started
    from .scoreform import packages_exist
    if scoring_started(project):
        return "Scoring has started, so the slide images already in use stay as they are."
    if packages_exist(project):
        return "A second-scorer package was made from this blind set, so the slide images already in use stay as they are."
    return ""


DATE_FORMATS = ("%m/%d/%Y %I:%M:%S %p", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y", "%d.%m.%Y %H:%M:%S", "%d.%m.%Y",
                "%Y/%m/%d %H:%M:%S", "%Y/%m/%d", "%d/%m/%Y %H:%M:%S")


def acquired_day(acquired):
    """The acquisition day as YYYY-MM-DD, or "" if unknown. ISO dates (OME, Zeiss, Leica) are read directly;
    Nikon and Olympus write the date as the acquiring computer's locale shows it, for example
    "9/24/2020 4:01:38 PM", so a few common forms are tried (US month/day first)."""
    import re
    a = " ".join(str(acquired or "").split())
    if re.match(r"\d{4}-\d{2}-\d{2}", a):
        return a[:10]
    for fmt in DATE_FORMATS:
        try:
            return dt.datetime.strptime(a, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return ""


# 1.26.18: day first with AM/PM ("17/7/2009 4:01:38 PM", a day-first computer with a 12-hour clock), and
# day first without a time. acquired_day gives such a date no day, as 1.26.17 did; Scan data now reads it
# (scanned_day) and writes the day into inventory.csv (column acquired_day). An existing project therefore
# corrects, measures and reports exactly as before until it is scanned again; its slide images are read
# by the same rule as its images (days_from_scan).
SCAN_FORMATS = ("%d/%m/%Y %I:%M:%S %p", "%d/%m/%Y")
DAY_COLUMN = "acquired_day"


def scanned_day(acquired):
    """The day Scan data writes into inventory.csv: acquired_day, and when that gives none, the day-first
    forms above. They are tried last, so only a date that had no day gets one (a day above 12 says which
    number is the day); a date that reads both ways is still read month first."""
    day = acquired_day(acquired)
    if day:
        return day
    a = " ".join(str(acquired or "").split())
    for fmt in SCAN_FORMATS:
        try:
            return dt.datetime.strptime(a, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return ""


def days_from_scan(project):
    """Whether the project's inventory.csv has the day column (scanned by 1.26.18 or later). Slide images
    are then read with scanned_day too, otherwise as 1.26.17 read them."""
    try:
        with open(Path(project) / "outputs" / "inventory.csv", encoding="utf-8") as fh:
            return DAY_COLUMN in fh.readline().strip().split(",")
    except FileNotFoundError:
        return True         # never scanned: nothing to keep as an older version read it (found by review)
    except OSError:
        return False


def leica_days_from_scan(project):
    """Whether the project's images were scanned with their Leica dates (1.26.18; before, Leica images had
    no date). Until then slide images from a Leica are read without theirs too, so the project corrects as
    before; a project with no dated Leica image is read as before as well."""
    try:
        with open(Path(project) / "outputs" / "inventory.csv", encoding="utf-8", newline="") as fh:
            return any(r.get("format") == "Leica LIF" and (r.get("acquired") or "").strip() for r in csv.DictReader(fh))
    except FileNotFoundError:
        return True         # never scanned: nothing to keep as an older version read it (found by review)
    except OSError:
        return False


def utc_days_from_scan(project):
    """Whether the project's images were scanned with UTC times given in the computer's time zone (1.26.20:
    Zeiss, FV3000 2.x and OME times written in UTC). The scan then wrote such a date with its offset
    ("2019-12-16 11:45:40 -05:00"). Until then slide images are read with the UTC time as before, so the
    project corrects as before; a project with no such date is read as before as well."""
    from .readers import UTC_FORMATS
    import re
    try:
        with open(Path(project) / "outputs" / "inventory.csv", encoding="utf-8", newline="") as fh:
            return any(r.get("format") in UTC_FORMATS and re.search(r" [+-]\d\d:\d\d$", r.get("acquired") or "")
                       for r in csv.DictReader(fh))
    except FileNotFoundError:
        return True         # never scanned: nothing to keep as an older version read it (found by review)
    except OSError:
        return False


def zoom_from_scan(project):
    """Whether the project's images were scanned by 1.26.20 or later (inventory.csv has scanned_with), which
    reads a Zeiss laser scanning microscope's scan zoom. Until then Zeiss slide images keep the zoom read
    before (a detector's, 1), so the project corrects as before."""
    try:
        with open(Path(project) / "outputs" / "inventory.csv", encoding="utf-8") as fh:
            return "scanned_with" in fh.readline().strip().split(",")
    except FileNotFoundError:
        return True         # never scanned: nothing to keep as an older version read it (found by review)
    except OSError:
        return False


def lasaf_from_scan(project):
    """1.26.23: whether slide images are read with the objective and zoom of LAS AF files (TCS SP5), that is
    with the current reading. Until the project scans with 1.26.23, they are read without, as its images."""
    from . import readers as R
    with reading(project):          # 1.26.24: a newer level than 1.26.23's reads them too
        return not R._before_1_26_23()


def leica_zoom_from_scan(project):
    """1.26.25: whether slide images are read with a Leica zoom to two decimals (scanned by 1.26.25 or later)."""
    from . import readers as R
    with reading(project):
        return not R._before_1_26_25()


def reading(project):
    """1.26.21: the reading for slide and control images: as the project's images were read, from the
    oldest version in inventory.csv's scanned_with column (readers.reading_as). An inventory from before
    1.26.20 has no such column (as 1.26.19); a project never scanned reads as this version."""
    from . import readers as R
    try:
        with open(Path(project) / "outputs" / "inventory.csv", encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
    except FileNotFoundError:
        return R.reading_as(None)
    except (OSError, csv.Error, UnicodeDecodeError):
        return R.as_before()
    if not rows or "scanned_with" not in rows[0]:
        return R.reading_as("" if not zoom_from_scan(project) else None)
    # a value that is no version (edited by hand) is passed over; with none at all the column says only that
    # the project was scanned by 1.26.20 or later, read as this version, as before (found by review)
    versions = [v for v in (tuple(int(x) for x in re.findall(r"\d+", r.get("scanned_with") or "")[:3]) for r in rows)
                if len(v) == 3]
    return R.reading_as(".".join(map(str, min(versions))) if versions else None)


UNCLEAR_DATE = "day or month first: not known"


def imaging_date(acquired):
    """The acquisition day for the imaging_date column of per_neuron.csv (1.26.13). ISO dates give their
    first 10 characters, as before. Nikon and Olympus write the date as the acquiring computer shows it
    ("11/3/2009 12:20:54 PM"); the column held its first 10 characters ("11/3/2009 1"). Such a date is now
    given as YYYY-MM-DD when only one reading is possible (a number above 12 is the day). When two are
    (3 November or 11 March), the date is given as written and marked, not guessed. Text that is no date
    is given whole. This is a label: nothing is grouped or tested by it."""
    import re
    raw = str(acquired or "")
    if re.match(r"\d{4}-\d{2}-\d{2}", raw):
        return raw[:10]
    a = " ".join(raw.split())
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)", a)
    if not m:
        # text from the file that is no date: kept whole, but never as a formula in a spreadsheet
        return acquired_day(a) or (("'" + a) if a[:1] in ("=", "+", "-", "@") else a)
    p, q, year = (int(x) for x in m.groups())
    if p != q and p <= 12 and q <= 12:
        return f"{m.group(0)} ({UNCLEAR_DATE})"
    try:
        return dt.date(year, *((p, q) if q > 12 else (q, p))).isoformat()
    except ValueError:
        return a


def _same_record(system, column, now, recorded):
    """A flat-field column of key.csv against what this build would write. The imaging session's settings
    may be worded differently since (same_reading); the microscope and the day must be the same text."""
    if now == recorded or column != "imaging_session":
        return now == recorded
    a, b = now.partition(", settings "), recorded.partition(", settings ")
    return a[0] == b[0] and same_reading(system, a[2]) == same_reading(system, b[2])


def recorded_zoom(row, img):
    """The zoom key.csv recorded for the image: the end of its imaging_session ("..., settings <settings> |
    <objective> | <zoom>"), "" if it has none, None if that cannot be told (the settings are worded otherwise)."""
    session = row.get("imaging_session") or ""
    if not session:
        return None
    text = session.partition(", settings ")[2]
    settings, objective = str(img.get("settings", "") or ""), str(img.get("objective", "") or "")
    before = " | ".join(x for x in (settings, objective) if x)
    if not before:
        return text
    if text == before:
        return ""
    if text.startswith(before + " | "):
        return text[len(before) + 3:]
    if objective:            # the settings may be worded otherwise since; the objective ends them
        head, sep, tail = text.rpartition(" | ")
        if text.endswith(" | " + objective) or text == objective:
            return ""
        if sep and (head.endswith(" | " + objective) or head == objective):
            return tail
    return None


def session_key(img):
    """(microscope, settings, day) of an image or a slide image. "settings" includes the objective and the
    zoom, which change the light across the field but are not in every format's settings string."""
    settings = " | ".join(x for x in (str(img.get("settings", "") or ""), str(img.get("objective", "") or ""),
                                      str(img.get("zoom", "") or "")) if x)
    # the day Scan data wrote (1.26.18), or for an inventory without it the day as 1.26.17 read it
    day = img[DAY_COLUMN] if DAY_COLUMN in img else acquired_day(img.get("acquired", ""))
    return (img.get("system", ""), settings, day or "")


def _label(key):
    system, settings, day = key
    return f"{system}, {day or 'no date'}" + (f", settings {settings}" if settings else "")


def settings_of(cfg):
    """The correction settings, or None if it is off (config.json has no flat_field)."""
    ff = cfg.get(KEY)
    return ff if isinstance(ff, dict) and (ff.get("across_field") or ff.get("between_sessions")) else None


def check_folder(project, folder, cfg, what="slide images"):
    """Stop only if the folder holds (or is inside) the project's own image folders: those images would
    be read as slide images. Any other folder, inside the project or not, is fine."""
    folder = Path(folder)
    if not folder.is_dir():
        raise SystemExit(f"{folder} is not a folder.")
    f = folder.resolve()
    for s in cfg["sources"]:
        if not isinstance(s.get("path"), str) or not s["path"]:
            continue
        src = Path(s["path"]).resolve()
        if f == src or src in f.parents or f in src.parents:
            raise SystemExit(f"That folder holds the project's own images ({s.get('name') or src.name}). "
                             f"Put the {what} in a folder of their own.")


def _images(folder, cfg, log, skipped, new_days=False, leica_days=False, utc_days=False, scan_zoom=False,
            project=None):
    """Every readable image in folder, with its marker plane averaged over z. new_days: the day is read as
    Scan data reads it now (days_from_scan), so slide images and images follow the same rule. leica_days:
    Leica slide images keep their date (leica_days_from_scan); otherwise they have none, as before. utc_days:
    a time written in UTC is given in the computer's time zone (utc_days_from_scan); otherwise as before."""
    from . import readers as R
    from .bleed import control_files
    from .pipeline import saturation_for
    import numpy as np
    folder = Path(folder)
    source, files = control_files(folder, cfg)
    out = []
    for path in files:
        rel = str(path.relative_to(folder))
        try:
            # 1.26.20: until the project's images are scanned with this version (scan_zoom), its slide images
            # are read as 1.26.19 read them, so their settings text matches the images' (found by review)
            # 1.26.21: and as 1.26.20 read them for a project scanned by 1.26.20 (reading)
            with reading(project) if project is not None else (R.reading_as(None) if scan_zoom else R.as_before()):
                images = R.images_in(path, cfg, source)
        except Exception as exc:
            skipped.append(f"{rel}: could not be read ({type(exc).__name__})")
            continue
        for img in images:
            where = f"{rel} {img.get('location_in_file', '')}".strip()
            ci = R.pick(img["channel_roles"], "MARKER")
            if ci is None:
                skipped.append(f"{where}: the {cfg['marker']['label']} channel could not be identified from metadata")
                continue
            try:
                stack = R.read(img, ci)
            except Exception as exc:          # one unreadable image is reported, not fatal
                skipped.append(f"{where}: could not be read ({type(exc).__name__})")
                continue
            if not leica_days and img.get("format") == "Leica LIF":
                img["acquired"] = ""
            if not utc_days and "_acquired_before" in img:
                img["acquired"] = img["_acquired_before"]
            if not scan_zoom and "_zoom_before" in img:
                img["zoom"] = img["_zoom_before"]
            if new_days:
                img[DAY_COLUMN] = scanned_day(img.get("acquired", ""))
            out.append({"where": where, "path": path, "key": session_key(img),
                        "plane": stack.astype(np.float64).mean(0),
                        "saturated": float((stack >= saturation_for(img, cfg)).mean())})
            log(f"{where}: read")
    return out


def _sha(paths):
    h = hashlib.sha256()
    for p in sorted(set(paths)):
        h.update(Path(p).read_bytes())
    return h.hexdigest()


def _most_common_size(items, what, skipped):
    """The items of the most common plane size; the others are reported and left out."""
    sizes = Counter(r["plane"].shape for r in items)
    keep = sizes.most_common(1)[0][0]
    for r in items:
        if r["plane"].shape != keep:
            skipped.append(f"{r['where']}: {r['plane'].shape[1]} x {r['plane'].shape[0]} pixels, unlike the other "
                           f"{what} ({keep[1]} x {keep[0]}); not used")
    return [r for r in items if r["plane"].shape == keep]


def _darks(darks, skipped):
    """Dark image per microscope and settings (it does not change from day to day)."""
    import numpy as np
    return {k: np.median([r["plane"] for r in _most_common_size(items, "dark images", skipped)], axis=0)
            for k, items in _group(darks, lambda r: r["key"][:2]).items()}


def _make_sessions(refs, dark, skipped, start=0, skip_keys=()):
    """(sessions without factors, their arrays) from slide images grouped by session. A session that
    cannot be used is reported in skipped; its images then use another session's slide images."""
    import numpy as np
    from scipy import ndimage
    sessions, flats = [], {}
    for k, items in sorted(_group(refs, lambda r: r["key"]).items()):
        if k in skip_keys:
            skipped.append(f"{_label(k)}: already has slide images, kept as it was")
            continue
        ok = []
        for r in items:
            if r["saturated"] > MAX_SATURATED:
                skipped.append(f"{r['where']}: saturated ({100 * r['saturated']:.2g}% of pixels at the detector's "
                               "maximum); image the slide with less light")
            else:
                ok.append(r)
        if not ok:
            continue
        ok = _most_common_size(ok, f"slide images of {_label(k)}", skipped)
        d = dark.get(k[:2])
        if d is not None and d.shape != ok[0]["plane"].shape:
            skipped.append(f"dark images of {k[0]}: not the size of the slide images of {_label(k)}; that session "
                           "is corrected without them")
            d = None
        avg = np.mean([r["plane"] for r in ok], axis=0) - (d if d is not None else 0.0)
        level = float(avg.mean())
        if level <= 0:
            skipped.append(f"{_label(k)}: the slide images are no brighter than the dark images; session not used")
            continue
        flat = ndimage.gaussian_filter(avg, max(2.0, SMOOTH * min(avg.shape)), mode="nearest") / level
        if flat.min() < MIN_LIGHT:
            skipped.append(f"{_label(k)}: the slide images are unlit in places (down to {100 * flat.min():.0f}% of the "
                           "average light), so the slide did not fill the field; session not used")
            continue
        i = start + len(sessions)
        flats[f"flat_{i}"] = flat.astype(np.float32)
        flats[f"dark_{i}"] = (d if d is not None else np.zeros_like(avg)).astype(np.float32)
        sessions.append({"index": i, "system": k[0], "settings": k[1], "day": k[2], "images": len(ok),
                         "width": int(avg.shape[1]), "height": int(avg.shape[0]), "brightness": round(level, 2),
                         "dark": d is not None, "dark_level": round(float(d.mean()), 2) if d is not None else 0.0,
                         "light_min_pct": round(100 * float(flat.min()), 1),
                         "light_max_pct": round(100 * float(flat.max()), 1)})
    return sessions, flats


def measure(project, folder, dark_folder=None, across_field=True, between_sessions=True, log=print):
    """Make the correction from slide (and dark) images; save, log and turn it on (before scoring)."""
    import numpy as np
    project = Path(project)
    why = lock_reason(project)
    if why:
        raise SystemExit(why + " To add slide images for later days, use Add slide images.")
    if not (across_field or between_sessions):
        raise SystemExit("Choose what to correct: the light across the field, between sessions, or both.")
    cfg = C.load(project)
    check_folder(project, folder, cfg)
    if dark_folder:
        check_folder(project, dark_folder, cfg, "dark images")
    skipped = []
    new_days, leica_days, utc_days = days_from_scan(project), leica_days_from_scan(project), utc_days_from_scan(project)
    scan_zoom = zoom_from_scan(project)
    refs = _images(folder, cfg, log, skipped, new_days, leica_days, utc_days, scan_zoom, project)
    if not refs:
        raise SystemExit("No slide image could be read. " + ("; ".join(skipped[:3]) if skipped else
                                                            "The folder has no images wormscore can read."))
    darks = _images(dark_folder, cfg, log, skipped, new_days, leica_days, utc_days, scan_zoom, project) if dark_folder else []
    if dark_folder and not darks:
        skipped.append("No dark image could be read, so the camera offset is taken as 0.")
    sessions, flats = _make_sessions(refs, _darks(darks, skipped), skipped)
    if not sessions:
        raise SystemExit("None of the slide images could be used: " + "; ".join(skipped[:3]))
    for group in _group(sessions, lambda s: (s["system"], s["settings"])).values():
        mid = float(np.median([s["brightness"] for s in group]))
        for s in group:
            s["group_brightness"] = round(mid, 2)
            s["factor"] = round(mid / s["brightness"], 4)
    summary_ = {"sessions": sessions, "reference_folder": Path(folder).name,
                "dark_folder": Path(dark_folder).name if darks else "",
                "reference_images": sum(s["images"] for s in sessions),
                "reference_sha256": _sha([r["path"] for r in refs]),
                "dark_sha256": _sha([r["path"] for r in darks]) if darks else "", "skipped": skipped[:50],
                "measured": f"{dt.datetime.now():%Y-%m-%d %H:%M}",
                **({"leica_days": True} if leica_days else {}), **({"utc_days": True} if utc_days else {}),
                **({"scan_zoom": True} if scan_zoom else {}),
                **({"lasaf_objective": True} if lasaf_from_scan(project) else {}),
                **({"leica_zoom": True} if leica_zoom_from_scan(project) else {})}
    _save(project, summary_, flats, {"across_field": bool(across_field), "between_sessions": bool(between_sessions)})
    cfg = C.load(project)
    lines = log_lines(project, cfg)
    append_log(project, LOG_TITLE, lines + [f"Not used: {s}" for s in skipped[:20]])
    for line in lines + [f"Warning: {s}" for s in skipped]:
        log(line)
    return summary_


def add_sessions(project, folder, log=print):
    """Add slide images for imaging sessions that have none yet (1.21.1). Allowed after scoring began:
    sessions in use are not changed, and a new session's brightness is brought to the level its
    microscope's sessions were brought to, so every coded image keeps the planes it was scored on.
    Dark images: the microscope's existing ones (none for a microscope new to the project)."""
    import numpy as np
    project, folder = Path(project), Path(folder)
    cfg = C.load(project)
    ff, sm = settings_of(cfg), summary(project)
    if not ff or not sm:
        raise SystemExit("The flat-field correction is off. Turn it on with Add slide images first.")
    corr = Correction(project, cfg)          # checks that the stored correction is intact
    check_folder(project, folder, cfg)
    skipped = []
    refs = _images(folder, cfg, log, skipped, days_from_scan(project), leica_days_from_scan(project),
                   utc_days_from_scan(project), zoom_from_scan(project), project)
    if not refs:
        raise SystemExit("No slide image could be read. " + ("; ".join(skipped[:3]) if skipped else
                                                            "The folder has no images wormscore can read."))
    old = sm["sessions"]
    # 1.26.16: slide images of a session the project already has, read now with another wording of its
    # settings (same_reading), belong to that session: they are named as it is. Found by review: they were
    # stored as a new microscope setting, with a brightness factor of their own.
    known = {}
    for s in old:
        known.setdefault((s["system"], same_reading(s["system"], s["settings"])), s["settings"])
    for r in refs:
        system, settings, day = r["key"]
        r["key"] = (system, known.get((system, same_reading(system, settings)), settings), day)
    dark = {}
    for s in old:      # the dark image each microscope and settings already uses
        if s["dark"] and (s["system"], s["settings"]) not in dark:
            dark[(s["system"], s["settings"])] = corr.arrays[f"dark_{s['index']}"].astype(np.float64)
    have = {(s["system"], s["settings"], s["day"]) for s in old}
    new, arrays = _make_sessions(refs, dark, skipped, start=1 + max(s["index"] for s in old), skip_keys=have)
    if not new:
        raise SystemExit("No new session was added: " + "; ".join(skipped[:3]))
    stamp = f"{dt.datetime.now():%Y-%m-%d %H:%M}"
    started = bool(lock_reason(project))
    for k, group in _group(new, lambda s: (s["system"], s["settings"])).items():
        before = [s for s in old if (s["system"], s["settings"]) == k]
        mid = (before[0].get("group_brightness") or before[0]["brightness"] * before[0]["factor"]) if before \
            else float(np.median([s["brightness"] for s in group]))
        for s in group:
            s.update(group_brightness=round(mid, 2), factor=round(mid / s["brightness"], 4), added=stamp,
                     added_after_scoring_began=started)
    sha = _sha([r["path"] for r in refs])
    summary_ = {**sm, "sessions": old + new, "reference_images": sm["reference_images"] + sum(s["images"] for s in new),
                "added": sm.get("added", []) + [{"folder": folder.name, "sha256": sha, "sessions": len(new), "when": stamp}]}
    _save(project, summary_, {**corr.arrays, **arrays}, {k: v for k, v in ff.items() if k != "checksum"})
    lines = [f"Slide images added for {plural(len(new), 'new imaging session')} (folder {folder.name}, sha256 {sha[:16]})"
             + ("; scoring had begun" if started else "") + ". Sessions already in use were not changed."]
    lines += [session_line(s, ff) for s in new]
    append_log(project, LOG_TITLE, lines + [f"Not used: {s}" for s in skipped[:20]])
    for line in lines + [f"Warning: {s}" for s in skipped]:
        log(line)
    return new


def turn_off(project, log=print):
    """Remove the correction from config.json (before scoring only); the measured files are kept."""
    project = Path(project)
    why = lock_reason(project)
    if why:
        raise SystemExit(why)
    _write_config(project, None)
    append_log(project, LOG_TITLE, ["Turned off: the next Build uses the images as recorded."])
    log("Flat-field correction turned off.")


def _save(project, summary_, flats, settings):
    """Write outputs/flat_field and the flat_field key (with the checksum of what was written)."""
    import numpy as np
    out = Path(project) / "outputs" / FOLDER
    out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / "flats.npz", **flats)
    write_csv(out / "sessions.csv", [{k: v for k, v in s.items() if k != "index"} for s in summary_["sessions"]])
    (out / "sessions.json").write_text(json.dumps(summary_, indent=1), encoding="utf-8")
    checksum = hashlib.sha256((out / "flats.npz").read_bytes() + (out / "sessions.json").read_bytes()).hexdigest()
    _write_config(project, {**settings, "checksum": checksum})


def _write_config(project, value):
    """Only the flat_field key changes (with a backup, as Project settings saves)."""
    from .editconfig import write
    raw = json.loads((Path(project) / "config.json").read_text(encoding="utf-8"))
    if value is None:
        raw.pop(KEY, None)
    else:
        raw[KEY] = value
    write(project, raw)


def _group(items, key):
    out = defaultdict(list)
    for it in items:
        out[key(it)].append(it)
    return out


def summary(project):
    """What was measured, or None."""
    f = Path(project) / "outputs" / FOLDER / "sessions.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None
    except ValueError:
        return None


def build_note(project):
    """How the last Build corrected the images: {"same": n, "other": n, "none": n}, or None."""
    f = Path(project) / "outputs" / FOLDER / "build.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None
    except ValueError:
        return None


# ------------------------------------------------------------------ used by Build

class Correction:
    """The correction of one project, as Build applies it."""

    def __init__(self, project, cfg):
        import numpy as np
        self.project, self.used_now = Path(project), {}
        self.ff = settings_of(cfg)
        out = Path(project) / "outputs" / FOLDER
        try:
            data = (out / "flats.npz").read_bytes() + (out / "sessions.json").read_bytes()
        except OSError:
            raise SystemExit("The flat-field correction is on, but its measurements are missing (outputs/flat_field). "
                             "Choose the slide images again, or turn the correction off.")
        if hashlib.sha256(data).hexdigest() != self.ff.get("checksum"):
            raise SystemExit("The flat-field measurements in outputs/flat_field were changed after they were made, so "
                             "they no longer match the record in log.md. Restore them from a backup, or (before "
                             "scoring) choose the slide images again.")
        self.summary = json.loads((out / "sessions.json").read_text(encoding="utf-8"))
        with np.load(out / "flats.npz") as z:
            self.arrays = {k: z[k] for k in z.files}
        self.sessions = self.summary["sessions"]

    pins = {}       # image -> the earlier session list it is held to (set per object by keep_coded)
    held_day = frozenset()  # images held to the day as 1.26.17 read it (set per object by keep_coded)
    used_now = {}   # code -> the session (or sessions) this build corrected it with (set per object by key_columns)
    kept_changed = False

    def _states(self):
        """The session lists this project has had, latest first: all of them, then without each later
        addition (add_sessions stamps the sessions it adds; the sessions before them never change)."""
        stamps = []
        for s in self.sessions:
            if s.get("added") and s["added"] not in stamps:
                stamps.append(s["added"])
        return [self.sessions] + [[s for s in self.sessions if not s.get("added") or s["added"] in stamps[:i]]
                                  for i in range(len(stamps) - 1, -1, -1)]

    def keep_coded(self, images, key_rows):
        """For a rebuild that keeps the codes once scoring has begun: each coded image is corrected as
        key.csv records it was (columns imaging_session, flat_field, session_factor), with the slide
        images the project had then, not with sessions added since. Such a rebuild used to correct every
        image again with all sessions, so images already scored changed without a word.
        Returns (images held to earlier slide images, images that cannot be corrected as recorded)."""
        rows = {(r["local_path"], r["location_in_file"]): r for r in key_rows if not r.get("repeat_of")}
        # 1.26.16 (found by review): the words in key.csv ("nearest day, 2026-03-05 (other settings)") do not
        # say which session's slide images were used, and a session added later can take that place under
        # the same words. Each build now records the session per code (key/flat_field_sessions.json), and an
        # image is held to the session list that gives that session. For a key built before, the words are
        # all there is: if they fit more than one session, the image is counted as one that may change.
        recorded = used_record(self.project) if getattr(self, "project", None) else {}
        self.pins, self.held_day, self.held_acquired, self.held_zoom = {}, set(), {}, {}
        self.held_session = {}
        kept = changed = 0
        for img in images:
            row = rows.get(_ident(img))
            if row is None:
                continue
            code = row.get("code")

            def fitting(img):
                fits = []
                for sessions in self._states():
                    cols = self.key_columns(img, sessions)
                    if all(_same_record(img.get("system", ""), k, str(v), row.get(k) or "") for k, v in cols.items()):
                        ses = self.resolve(img, sessions)
                        fits.append((sessions, None if ses is None else ses["index"]))
                return [f for f in fits if f[1] == recorded[code]] if code in recorded else fits
            fits = fitting(img)
            # 1.26.18: a scan that now reads the image's day (DAY_COLUMN) where 1.26.17 read none: the image
            # keeps the correction it was scored with, from the day as it was read then
            # 1.26.20: and from the date as key.csv recorded it (a UTC time was then given as written, a Leica
            # date not at all), not from the date the new scan gives
            was = {k: v for k, v in img.items() if k != DAY_COLUMN}
            if "acquired" in row:
                was["acquired"] = row["acquired"]
            held = False
            if not fits and DAY_COLUMN in img and session_key(was) != session_key(img):
                fits = fitting(was)
                if fits:
                    self.held_day.add(_ident(img))
                    self.held_acquired[_ident(img)] = was.get("acquired", "")
                    held = True
            # 1.26.20: a Zeiss scan zoom read where 1.26.19 read a detector's: the image keeps the zoom key.csv
            # recorded (the end of its imaging_session), with the day as above
            old_zoom = recorded_zoom(row, img)
            if not fits and old_zoom is not None and old_zoom != str(img.get("zoom", "") or ""):
                for base in ([was, img] if DAY_COLUMN in img else [img]):
                    fits = fitting({**base, "zoom": old_zoom})
                    if fits:
                        if base is was:
                            self.held_day.add(_ident(img))
                            self.held_acquired[_ident(img)] = was.get("acquired", "")
                        self.held_zoom[_ident(img)] = old_zoom
                        held = True
                        break
            # 1.26.20: whatever else a new reading changed (a settings text read more fully, for example), an
            # image whose session this project recorded keeps that session and key.csv's words for it (found
            # by review: a FluoView PMT gain or a Nikon light source read since moved scored images)
            if not fits and code in recorded and self._held(recorded[code], row) is not None:
                self.held_session[_ident(img)] = (self._held(recorded[code], row),
                                                  {k: row.get(k, "") for k in ("imaging_session", "flat_field", "session_factor")})
                fits, held = [(self.sessions, recorded[code])], True
            if code not in recorded:
                # a key from before 1.26.16: slide images added after the image got its code cannot be the
                # ones it was scored with, so a session list without them comes first
                digits = lambda t: "".join(ch for ch in str(t or "") if ch.isdigit())[:12]
                coded = digits(row.get("added_on"))
                later = lambda s: (s.get("added") and digits(s["added"]) > coded) if coded else s.get("added_after_scoring_began")
                first = [f for f in fits if not any(later(s) for s in f[0])]
                fits = first or fits
                if len({str(f[1]) for f in fits}) > 1:
                    changed += 1        # the words fit more than one session: the warning says to compare
            if not fits:
                changed += 1
            else:
                if fits[0][0] is not self.sessions:
                    self.pins[_ident(img)] = fits[0][0]
                if held or fits[0][0] is not self.sessions:
                    kept += 1           # once per image (an image held to its old day may also be pinned)
        self.kept_changed = bool(changed)
        return kept, changed

    def _held(self, index, row):
        """The session recorded for a code, as resolve gives one, "none" if it was not corrected, or None if
        the record and key.csv do not agree (then it is not held: the warning says the image may change)."""
        import numpy as np
        how = row.get("flat_field") or ""
        if index is None:
            return "none" if how.startswith("not corrected") else None
        if not how or how.startswith("not corrected"):
            return None
        # only while the correction is set as it was: a between_sessions turned on or off by hand changes the
        # factor, and the warning must say so (found by review)
        want = lambda ses: (ses["factor"] if how == SAME else "not corrected") if self.ff.get("between_sessions") else 1.0
        agrees = lambda ses: _same_record("", "session_factor", str(want(ses)), row.get("session_factor") or "")
        if isinstance(index, str) and index.startswith("avg:"):
            parts = [next((s for s in self.sessions if str(s["index"]) == i), None) for i in index[4:].split("+")]
            if not parts or None in parts:
                return None
            if f"flat_{index}" not in self.arrays:
                self.arrays[f"flat_{index}"] = np.mean([self.arrays[f"flat_{s['index']}"] for s in parts], axis=0)
            held = {**parts[0], "index": index, "dark_from": parts[0]["index"], "how": how}
            return held if agrees(held) else None
        ses = next((s for s in self.sessions if s["index"] == index), None)
        return None if ses is None or not agrees(ses) else {**ses, "how": how}

    def recorded_acquired(self, img):
        """The date key.csv gets: for an image held to its old day, the date it was recorded with, so the
        next build holds it again (found by review: a second build after a new scan used to change images
        already scored)."""
        return getattr(self, "held_acquired", {}).get(_ident(img), img.get("acquired", ""))

    def _as_recorded(self, img):
        """The image as keep_coded holds it: without the day of a new scan, and with the date key.csv
        recorded, if it keeps the old one."""
        zoom = getattr(self, "held_zoom", {}).get(_ident(img))
        if _ident(img) not in self.held_day:
            return img if zoom is None else {**img, "zoom": zoom}
        was = {k: v for k, v in img.items() if k != DAY_COLUMN}
        if _ident(img) in getattr(self, "held_acquired", {}):
            was["acquired"] = self.held_acquired[_ident(img)]
        if zoom is not None:
            was["zoom"] = zoom
        return was

    def session_for(self, img, sessions=None):
        """The image's own session, or None: same microscope and settings, and the same day, or the only
        session of that microscope and settings when either has no date."""
        system, settings, day = session_key(img)
        sessions = self.sessions if sessions is None else sessions
        # 1.26.13: settings that this version only words differently than the one that measured the slide
        # images (same_reading: a Leica detector's name, an OME-TIFF objective's numbers) are the same session
        same = [s for s in sessions if s["system"] == system and s["settings"] == settings] \
            or [s for s in sessions if s["system"] == system
                and same_reading(system, s["settings"]) == same_reading(system, settings)]
        hit = [s for s in same if s["day"] == day] if day else []
        if hit:
            return hit[0]
        if len(same) == 1 and (not day or not same[0]["day"]):
            return same[0]
        return None

    def resolve(self, img, sessions=None):
        """How this image is corrected: a session (its own, or one standing in for it, with "how" saying
        which), or None (used as recorded; "why" from not_corrected). sessions: the sessions to choose
        from; by default all of them, or the earlier list keep_coded holds this image to."""
        import numpy as np
        held = getattr(self, "held_session", {}).get(_ident(img))
        if held is not None and sessions is None:
            return None if held[0] == "none" else held[0]
        img = self._as_recorded(img)
        size = (int(img["height"]), int(img["width"])) if "height" in img else None
        fits = lambda s: size is None or (s["height"], s["width"]) == size
        if sessions is None:
            sessions = self.pins.get(_ident(img), self.sessions)
        own = self.session_for(img, sessions)
        if own is not None and fits(own):
            return {**own, "how": SAME}
        system, settings, day = session_key(img)
        group = [s for s in sessions if s["system"] == system and s["settings"] == settings and fits(s)] \
            or [s for s in sessions if s["system"] == system and fits(s)
                and same_reading(system, s["settings"]) == same_reading(system, settings)]
        others = [s for s in sessions if s["system"] == system and fits(s)]
        # 1.26.12: among sessions with other settings, those with the image's objective and zoom come first.
        # The light across the field depends on the objective; a session's settings end with them
        # (session_key). Since 1.26.7 reads more of the settings for Zeiss, Nikon and OME-TIFF, images
        # scanned again no longer match slide images measured before, and the nearest day alone could
        # pick the slide images of another objective taken the same day.
        optics = " | ".join(x for x in (str(img.get("objective", "") or ""), str(img.get("zoom", "") or "")) if x)
        optics = same_reading("", optics)
        same_optics = [s for s in others if optics and (same_reading("", s["settings"]) == optics
                                                        or same_reading("", s["settings"]).endswith(" | " + optics))]
        pool = group or same_optics or others
        if not pool:
            return None
        where = "" if group else " (other settings)"
        dated = [s for s in pool if s["day"]]
        if day and dated:
            when = _date(day)
            near = min(dated, key=lambda s: (abs((_date(s["day"]) - when).days) if when and _date(s["day"]) else 0, s["day"]))
            return {**near, "how": f"nearest day, {near['day']}{where}"}
        if len(pool) == 1:
            return {**pool[0], "how": f"slide images of {pool[0]['day'] or 'no date'}{where}"}
        key = "avg:" + "+".join(str(s["index"]) for s in pool)      # named by its sessions: lists can differ per image
        if f"flat_{key}" not in self.arrays:
            self.arrays[f"flat_{key}"] = np.mean([self.arrays[f"flat_{s['index']}"] for s in pool], axis=0)
        return {**pool[0], "index": key, "dark_from": pool[0]["index"], "how": f"average of {len(pool)} sessions{where}"}

    def not_corrected(self, img, sessions=None):
        system = session_key(img)[0]
        if sessions is None:
            sessions = self.pins.get(_ident(img), self.sessions)
        if any(s["system"] == system for s in sessions):
            return "slide images of another size"
        return "no slide images from this microscope"

    def apply(self, raw, img):
        """The corrected reporter stack (uint16, clipped to 0 to 65535), or raw if no slide images fit.
        Saturation is found on the raw stack by the caller (saturated.png)."""
        return self.apply_with_clipped(raw, img)[0]

    def apply_with_clipped(self, raw, img):
        """(the corrected stack, (y, x) pixels above 65535 in any plane, which the coded image cannot hold).
        Review of 1.26.31: such pixels were clipped and not counted as saturated; Build adds them to
        saturated.png, so measurements count them like pixels at the detector's maximum."""
        import numpy as np
        ses = self.resolve(img)
        if ses is None:
            return raw, np.zeros(raw.shape[1:], bool)
        flat = self.arrays[f"flat_{ses['index']}"] if self.ff.get("across_field") else 1.0
        dark = self._dark(ses)
        factor = ses["factor"] if self.ff.get("between_sessions") and ses["how"] == SAME else 1.0
        out = (raw.astype(np.float64) - dark) / flat * factor + ses["dark_level"]
        out = np.rint(out)
        return np.clip(out, 0, 65535).astype(np.uint16), (out > 65535).any(0)

    def _dark(self, ses):
        """The dark image of a session (an average stands in with its first session's)."""
        return self.arrays[f"dark_{ses.get('dark_from', ses['index'])}"]

    def key_columns(self, img, sessions=None, code=None):
        """code: given by Build for the image it is making, so the session used is recorded for that code."""
        held = getattr(self, "held_session", {}).get(_ident(img))
        if held is not None and sessions is None:
            if code:
                self.used_now[code] = None if held[0] == "none" else held[0]["index"]
            return dict(held[1])
        img = self._as_recorded(img)
        ses = self.resolve(img, sessions)
        if code:
            self.used_now[code] = None if ses is None else ses["index"]
        if ses is None:
            return {"imaging_session": _label(session_key(img)),
                    "flat_field": f"not corrected: {self.not_corrected(img, sessions)}", "session_factor": "not corrected"}
        same = ses["how"] == SAME
        return {"imaging_session": _label(session_key(img) if not same else (ses["system"], ses["settings"], ses["day"])),
                "flat_field": ses["how"],
                "session_factor": (ses["factor"] if same else "not corrected") if self.ff.get("between_sessions") else 1.0}

    def warnings(self, images, fixed=False, named=True):
        """For the Build log and log.md: images corrected with another session's slide images, or not at all.
        fixed: a rebuild that keeps the codes once scoring has begun. Coded images then stay as they are,
        so the advice to add slide images is left out. named=False: images were added to a blind set, and theirs are the
        last codes. Then one sentence that is always the same: how many had no slide images told whether the added ones were taken
        on such a day, which in many labs is one genotype's."""
        if not named:
            return ["Images of a day without slide images are corrected with another day's, or not at all. The Methods draft gives their "
                    "number after Unblind (key.csv, column flat_field, says which)."]
        other, none = defaultdict(int), defaultdict(int)
        for s in images:
            s = self._as_recorded(s)
            ses = self.resolve(s)
            if ses is None:
                none[(_label(session_key(s)), self.not_corrected(s))] += 1
            elif ses["how"] != SAME:
                other[(_label(session_key(s)), ses["how"])] += 1
        tail = "; brightness between sessions is not corrected for them" if self.ff.get("between_sessions") else ""
        fully, at_all = (("",) * 2 if fixed and self.kept_changed else      # this build changes some: keep_lines says so
                         ("Coded images stay as they were scored.",) * 2 if fixed else
                         ("Add that session's slide images to correct them fully.",
                          "Add that session's slide images to correct them."))
        out = [f"Warning: {plural(n, 'image')} from {k} used {_how_words(how)}{tail}. {fully}".rstrip()
               for (k, how), n in sorted(other.items())]
        out += [f"Warning: {plural(n, 'image')} from {k} could not be corrected ({why}) and {'is' if n == 1 else 'are'} "
                f"used as recorded, not comparable in brightness with the others. {at_all}".rstrip()
                for (k, why), n in sorted(none.items())]
        return out


def _ident(img):
    return (img.get("local_path"), img.get("location_in_file"))


def keep_lines(kept, changed, named=True, on=True):
    """For the Build log and log.md, from keep_coded's counts. changed also counts coded images built with
    the correction when it is now off, or the other way round (config.json edited by hand). named=False: as for warnings(),
    no number, and the first sentence whenever the correction is on."""
    out = []
    if not named and on:
        out.append("Coded images keep the flat-field correction they were scored with. Slide images added after scoring began are "
                   "used only for images added after them.")
    elif kept:
        out.append(f"{plural(kept, 'coded image')} {'keeps' if kept == 1 else 'keep'} the flat-field correction "
                   f"{'it was' if kept == 1 else 'they were'} scored with. Slide images added after scoring began are "
                   "used only for images added after them.")
    if changed:
        out.append(f"Warning: this build changes the flat-field correction of {plural(changed, 'coded image') if named else 'some coded images'}: the "
                   "setting, the slide images or the scan are not as when key.csv recorded it. Images already "
                   "scored were scored before the change. Compare the flat_field column of key.csv before unblinding.")
    return out


def _how_words(how):
    """A key.csv flat_field value as words for a sentence: 'nearest day, 2026-03-01' -> 'the slide images of
    the nearest day (2026-03-01)'."""
    where = " taken at other settings" if how.endswith(" (other settings)") else ""
    how = how.replace(" (other settings)", "")
    if how.startswith("nearest day, "):
        return f"the slide images of the nearest day ({how[len('nearest day, '):]}){where}"
    if how.startswith("average of "):
        return f"the average of the slide images of {how[len('average of '):]}{where}"
    return f"the {how}{where}"


def _date(day):
    try:
        return dt.date.fromisoformat(day)
    except ValueError:
        return None


def load(project, cfg):
    """The project's Correction, or None if it is off."""
    return Correction(project, cfg) if settings_of(cfg) else None


USED = "flat_field_sessions.json"       # in key/: which session corrected each code (it would tell imaging days apart)


def used_record(project):
    try:
        got = json.loads((Path(project) / "key" / USED).read_text(encoding="utf-8"))
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def record_build(project, key_rows, used=None):
    """outputs/flat_field/build.json: how many coded images were corrected with their own session's slide
    images, with another's, or not at all (for the home page, which never reads key.csv). "first": the same without the images
    added later. The page shows that one while the project is scored blind: one more told the day of an added image."""
    count = lambda rows: {"same": sum(r.get("flat_field") == SAME for r in rows),
                          "other": sum(r.get("flat_field", "") not in (SAME, "") and not r["flat_field"].startswith("not corrected")
                                       for r in rows),
                          "none": sum(r.get("flat_field", "").startswith("not corrected") for r in rows)}
    rows = [r for r in key_rows if not r.get("repeat_of")]
    first = [r for r in rows if not r.get("added_on")]
    note = count(rows) | ({"first": count(first)} if len(first) < len(rows) else {})
    (Path(project) / "outputs" / FOLDER / "build.json").write_text(json.dumps(note), encoding="utf-8")
    if used is not None:        # codes made by this build, with those an Add new images left as they were
        before = used_record(project)
        codes = {r["code"] for r in rows}
        both = {c: v for c, v in before.items() if c in codes} | {c: v for c, v in used.items() if c in codes}
        (Path(project) / "key" / USED).write_text(json.dumps(both, indent=1), encoding="utf-8")


def _what(ff):
    return " and ".join(x for x, on in (("across the field", ff.get("across_field")),
                                         ("between imaging sessions", ff.get("between_sessions"))) if on)


def log_lines(project, cfg):
    """For log.md at each setting and at Build; [] when the correction is off."""
    ff, sm = settings_of(cfg), summary(project)
    if not ff or not sm:
        return []
    ses = sm["sessions"]
    lines = [f"Flat-field correction: {_what(ff)}, from {plural(sm['reference_images'], 'slide image')} in "
             f"{plural(len(ses), 'imaging session')} (folder {sm['reference_folder']}, sha256 {sm['reference_sha256'][:16]}"
             + (f"; dark images from folder {sm['dark_folder']}, sha256 {sm.get('dark_sha256', '')[:16]}"
                if sm["dark_folder"] else "; no dark images, camera offset taken as 0")
             + f"; checksum {ff['checksum'][:16]})."]
    return lines + [session_line(s, ff) for s in ses]


def session_line(s, ff):
    return (f"Session {_label((s['system'], s['settings'], s['day']))}: {plural(s['images'], 'image')}, light across "
            f"the field {s['light_min_pct']} to {s['light_max_pct']}% of its mean"
            + (f", brightness factor {s['factor']}" if ff.get("between_sessions") else "")
            + (" (added after scoring began)" if s.get("added_after_scoring_began") else "") + ".")


def methods_sentence(project, cfg):
    """For the Methods draft, or "" when the correction is off (the Methods then read as before)."""
    ff, sm = settings_of(cfg), summary(project)
    if not ff or not sm:
        return ""
    ses = sm["sessions"]
    lows = [s["light_min_pct"] for s in ses]
    facs = [s["factor"] for s in ses]
    return ("Before scoring, the reporter channel of every image was corrected " + _what(ff) + " using images of a "
            f"uniform fluorescent reference slide taken at the same settings in each imaging session ({len(ses)} "
            f"session{'s' if len(ses) != 1 else ''}, {sm['reference_images']} reference images"
            + "; " + _dark_phrase(sm, ses) + "). "
            + (f"The reference light across the field ranged down to {min(lows)}% of its mean; " if ff.get("across_field")
               else "")
            + (f"session brightness factors ranged from {min(facs)} to {max(facs)}; " if ff.get("between_sessions") else "")
            + "the scorer saw the corrected planes and all measurements used them; pixels at the detector's "
            "maximum were found before correction and still counted as saturated. " + _later_sentence(project, ses, ff))


def _dark_phrase(sm, ses):
    """Review of 1.26.31: dark images are subtracted only for sessions that had them at their settings; the draft
    said they "were subtracted" whenever a dark folder was given."""
    if not sm.get("dark_folder"):
        return "no dark images were taken, so the camera offset was taken as zero"
    k, n = sum(1 for s in ses if s.get("dark")), len(ses)
    if k == n:
        return "dark images taken with the light off were subtracted"
    if not k:
        return "dark images were given but matched no session's settings, so the camera offset was taken as zero"
    rest = n - k
    return (f"dark images taken with the light off were subtracted for {k} of {n} sessions; the "
            + ("other had none at its settings, so its camera offset was" if rest == 1 else
               f"other {rest} had none at their settings, so their camera offset was") + " taken as zero")


FALLBACK_WORDS = (("nearest day", "the slide images of the nearest imaging day on the same microscope"),
                  ("slide images of", "the slide images of the one other session on the same microscope"),
                  ("average of", "the average of the slide images of several sessions on the same microscope"))


def _fallback_words(project, n):
    """Review of 1.26.31: which slide images stood in, from key.csv's flat_field column. The draft said "the nearest
    session" also for images corrected with the average of several sessions, or with slide images at other settings."""
    try:
        with open(Path(project) / "key" / "key.csv", newline="", encoding="utf-8") as fh:
            hows = [r.get("flat_field", "") for r in csv.DictReader(fh) if not r.get("repeat_of")]
    except OSError:
        hows = []
    kinds = Counter((next((words for start, words in FALLBACK_WORDS if h.startswith(start)), None),
                     h.endswith(" (other settings)")) for h in hows)
    kinds.pop((None, False), None), kinds.pop((None, True), None)
    if not kinds:
        return "the slide images of another session on the same microscope"
    parts = []
    for _, words in FALLBACK_WORDS:
        for other in (False, True):
            k = kinds.get((words, other), 0)
            if k:
                parts.append(words + (" taken at other settings" if other else "") + (f" ({k})" if len(kinds) > 1 else ""))
    return (", ".join(parts[:-1]) + " or " + parts[-1]) if len(parts) > 1 else parts[0]


def _later_sentence(project, ses, ff):
    """Sessions added after scoring began, and images corrected with another session's slides or not at all."""
    out = ""
    late = sum(1 for s in ses if s.get("added_after_scoring_began"))
    if late:
        out += (f"Slide images for {late} later imaging session{'s were' if late != 1 else ' was'} added after "
                "scoring began, without changing the sessions already used. ")
    note = build_note(project) or {}
    if note.get("other"):
        n = note["other"]
        out += (f"{n} image{'s' if n != 1 else ''} from sessions without slide images {'were' if n != 1 else 'was'} "
                "corrected across the field with " + _fallback_words(project, n)
                + (" (their brightness between sessions was not corrected)" if ff.get("between_sessions") else "")
                + "; the pattern of light across the field changes little unless the microscope is realigned. ")
    if note.get("none"):
        n = note["none"]
        out += (f"{n} image{'s' if n != 1 else ''} had no usable slide images and {'were' if n != 1 else 'was'} "
                "used as recorded (listed in key.csv, column flat_field). ")
    return out
