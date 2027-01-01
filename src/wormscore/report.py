"""Imaging settings report: a printable page (and a CSV) that shows, for each settings group, what all its images
share and what differs, and then every image with its settings, so a reader can check that compared images were
taken at the same microscope settings.

It is made from the project's records, not by reading the files again: Scan data's inventory.csv (what the
reader got from each original file), the key (codes, genotypes and settings groups) and, after unblinding,
merged.csv (whether each image is counted). A value an older scan did not record says so, with the version that
scanned (scan settings have their own column since 1.26.23).

Blinding: the report names files and genotypes, so it is made only when Browse images works (browse_state):
before the blind set is built and after Unblind. Never in between, and never in a second scorer's package.
Browse serves it (browse.py); the command line saves it to files (wormscore report). The scoring server has no
route to it."""
import csv
import datetime as dt
import io
import json
import re
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

from . import __version__
from . import checkreading as CR
from . import config as C
from . import readers as R
from .files import read_csv
from .nomenclature import as_html as gene
from .pages import app_theme, esc, logo_svg, page

CSV_FIELDS = ["settings_group", "microscope", "code", "genotype", "file", "location_in_file", "relative_path",
              "acquired", "objective", "settings", "scan_settings", "zoom", "pixel_um", "z_step_um", "planes", "width",
              "height", "bits", "counted", "brightest_spot_saturated_px", "note"]
SCAN_NAMES = ((r"Hz$", "Scan speed"), (r"^pinhole", "Pinhole"), (r"^frame avg", "Frame averaging"),
              (r"^line acc", "Line accumulation"), (r"^frame acc", "Frame accumulation"), (r"^WLL", "White light laser"),
              (r" mode$", "Detector mode"), (r"^binning", "Binning"))
NOT_RECORDED = "not recorded"


class Locked(SystemExit):
    """The project is scored blind (or has not been scanned): no report."""


# ------------------------------------------------------------------ reading the records

def scan_record(project):
    """(wormscore version, date) of the last Scan data, from log.md ("" when not found)."""
    log = Path(project) / "log.md"
    version, day, inside = "", "", False
    for line in (log.read_text(encoding="utf-8").splitlines() if log.is_file() else []):
        if line.startswith("## "):
            inside = line[20:].strip() == "inventory" or "inventory" in line[20:].split(" (")[0]
            if inside:
                day, version = line[3:13], ""
        elif inside and line.startswith("- Software: "):
            text = line[12:].strip()
            try:
                version = json.loads(text).get("wormscore", "")
            except ValueError:
                found = re.search(r"wormscore (\S+)", text)
                version = found.group(1) if found else ""
    return version, day


def _round_zoom(z):
    """Zoom as the vendor shows it: two decimals, half up (readers.leica_images since 1.26.25), so an older scan's
    1.40658585923625 reads 1.41."""
    if z in (None, ""):
        return ""
    try:
        return f"{float(Decimal(str(z).strip()).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)):g}"
    except (InvalidOperation, ValueError):
        return str(z)


def _num(text):
    try:
        return float(str(text).replace("%", "").split()[0])
    except (ValueError, IndexError):
        return None


def _scan_kind(piece):
    for pattern, name in SCAN_NAMES:
        if re.search(pattern, piece, re.I):
            return name
    return re.sub(r"[\d.]+", "#", piece)


def _image(row, inv, cfg):
    """One image's values for the report, from its key row (or None before the build) and inventory record."""
    s = inv or {}
    r = row or s
    fmt = s.get("format", "")
    settings = r.get("settings", s.get("settings", ""))
    parts = CR.reporter_parts(settings, fmt, s.get("system") or r.get("system", ""), s.get("camera_fields", ""))
    scan = s.get("scan_settings")
    n_z = r.get("n_z") or s.get("n_z") or ""
    return {
        "code": row.get("code", "") if row else "", "genotype": r.get("genotype", ""),
        "file": r.get("file") or s.get("file", ""), "location": r.get("location_in_file", ""),
        "relative_path": s.get("relative_path", ""), "format": fmt,
        "acquired": r.get("acquired") or s.get("acquired") or "",
        "acquired_day": s.get("acquired_day") or "",
        "system": r.get("system", ""), "microscope": s.get("model") or r.get("system", ""),
        "settings": settings, "parts": {what: value for what, value, _ in parts}, "part_keys": {what: key for what, _, key in parts},
        "scan": scan, "objective": " ".join(str(r.get("objective") or s.get("objective") or "").split()),
        "zoom": _round_zoom(s.get("zoom")), "pixel_um": str(r.get("pixel_um") or s.get("pixel_um") or ""),
        "z_step_um": str(r.get("z_step_um") or s.get("z_step_um") or ""), "planes": str(n_z),
        "width": str(s.get("width", "")), "height": str(s.get("height", "")), "bits": str(s.get("bits", "")),
        "counted": "", "note": "",
    }


def _counted(m):
    """Whether a coded image is counted in the results (unblind.py: usable, counted for its animal, not left out
    by an exclusion rule), in words."""
    if m is None or not m.get("score_saved"):
        return "Not scored"
    if m.get("left_out_after_scoring"):
        return f"No: left out ({m['left_out_after_scoring']})"
    if m.get("score_usable") != "yes":
        return "No: not usable"
    if m.get("score_count_this_image") != "yes":
        return "No: not counted for this animal"
    return "Yes"


def build(project, groups=None):
    """The report's content as a dict. groups: settings-group labels to keep (all when empty). Raises Locked
    when the project is scored blind or not scanned."""
    from .browse import LOCKED_WHY, browse_state
    from .inclusion import include_reason
    from .pipeline import load_images
    p = Path(project)
    state, why = browse_state(p)
    if state not in ("before", "after"):
        raise Locked(why or LOCKED_WHY)
    cfg = C.load(p)
    inv_file = p / "outputs" / "inventory.csv"
    with open(inv_file, encoding="utf-8") as fh:
        columns = next(csv.reader(fh), [])
    images = load_images(p)
    place = lambda r: (r.get("local_path"), r.get("location_in_file"))
    by_place = {place(s): s for s in images}
    version, scan_day = scan_record(p)
    version = Counter(s.get("scanned_with") for s in images if s.get("scanned_with")).most_common(1)[0][0] \
        if any(s.get("scanned_with") for s in images) else version
    entries, left, repeats, sat = [], [], 0, []
    if state == "after":
        key = read_csv(p / "key" / "key.csv")
        merged_file = p / "outputs" / "unblinded" / "merged.csv"
        merged = {m["code"]: m for m in read_csv(merged_file)} if merged_file.is_file() else {}
        auto = p / "outputs" / "auto_measurements.csv"
        spot_sat = {a["code"]: a.get("saturated_px_mip", "") for a in read_csv(auto) if a.get("candidate") == "1"} \
            if auto.is_file() else {}
        from . import saturation
        sat = saturation.by_group(p, saturation.counted_rows(list(merged.values())), len(cfg["scoring"]["neurons"]))
        letters = {(g["system"], g["settings"]): g["settings_group"] for g in read_csv(p / "key" / "settings_groups.csv")} \
            if (p / "key" / "settings_groups.csv").is_file() else {}
        for r in key:
            if r.get("repeat_of"):
                repeats += 1
                continue
            img = _image(r, by_place.get(place(r)), cfg)
            img["counted"] = _counted(merged.get(r["code"])) if merged else ""
            img["spot_sat"] = spot_sat.get(r["code"], "")
            label = r.get("settings_group") or letters.get((r.get("system"), r.get("settings")), "?")
            entries.append((label, img))
        coded = {place(r) for r in key}
        why_left = {place(x): x.get("reason", "") for x in read_csv(p / "outputs" / "excluded.csv")} \
            if (p / "outputs" / "excluded.csv").is_file() else {}
        for s in images:
            if place(s) not in coded:
                img = _image(None, s, cfg)
                img["note"] = why_left.get(place(s)) or include_reason(s, cfg) or "scanned after the blind set was built"
                left.append(img)
    else:
        combos = {}
        for s in images:
            reason = include_reason(s, cfg)
            img = _image(None, s, cfg)
            if reason:
                img["note"] = reason
                left.append(img)
                continue
            combos.setdefault((s["system"], s["settings"]), []).append(img)
        for n, combo in enumerate(sorted(combos), start=1):
            entries += [(f"S{n}", img) for img in combos[combo]]
    by_label = {}
    for label, img in entries:
        by_label.setdefault(label, []).append(img)
    all_labels = sorted(by_label, key=lambda x: (len(x), x))
    wanted = [g for g in (groups or []) if g]
    unknown = [g for g in wanted if g not in by_label]
    if unknown:
        raise ValueError(f"No settings group {', '.join(unknown)}. This project has: {', '.join(all_labels) or 'none'}.")
    labels = [g for g in all_labels if not wanted or g in wanted]
    has_scan = "scan_settings" in columns
    return {
        "state": state, "project_name": cfg["project_name"], "made": dt.datetime.now(),
        "scanned_with": version, "scan_day": scan_day, "has_scan_column": has_scan,
        "has_acquired_column": "acquired" in columns, "counted_known": state == "after" and any(i["counted"] for _, i in entries),
        "all_groups": [(g, len(by_label[g]), by_label[g][0]["microscope"]) for g in all_labels],
        "groups": [dict(_group(g, by_label[g], version, has_scan), saturation=[s for s in sat if s["settings_group"] == g])
                   for g in labels],
        "left": left if not wanted else [], "repeats": repeats if not wanted else 0, "selected": wanted,
    }


# ------------------------------------------------------------------ what a group shares

def _not_recorded_at_scan(version):
    return f"not recorded at Scan data (scanned with wormscore {version})" if version else \
        "not recorded at Scan data (scanned with an older wormscore)"


ACQUIRED_SINCE = "1.26.18"      # Leica start times are read since 1.26.18 (CHANGELOG); the other readers read theirs before
OBJECTIVE_SINCE = "1.26.23"     # a TCS SP5's objective (LAS AF files) since 1.26.23


def older_scan(version, since):
    """Whether Scan data ran with a wormscore older than `since`, the version that began to read a value (or with one
    that did not say): then a value missing from the records may be one that version did not read, not one the file
    lacks."""
    def parts(v):
        return [int(x) for x in re.findall(r"\d+", v or "")[:3]]
    return not version or parts(version) < parts(since)


IN_FILES = "not recorded in the files"


def _none(v):
    """1.28.0: a value that was not recorded is shown muted, so it reads as absent and not as data."""
    return ' class="none"' if str(v).startswith(NOT_RECORDED) else ""


def _span(values, unit=""):
    nums = [_num(v) for v in values]
    if all(n is not None for n in nums) and len(set(values)) > 1:
        pick = lambda n: next(v for v, x in zip(values, nums) if x == n)
        return f"{pick(min(nums))} to {pick(max(nums))}{unit}"
    distinct = list(dict.fromkeys(values))
    shown = ", ".join(distinct[:4]) + (f" and {len(distinct) - 4} more" if len(distinct) > 4 else "")
    return f"{len(distinct)} values: {shown}{unit}"


def _group(label, imgs, version, has_scan):
    imgs = sorted(imgs, key=lambda i: (i["genotype"], i["code"], i["file"], i["location"]))
    first = imgs[0]
    fields = [("Microscope", lambda i: i["microscope"], ""), ("Objective", lambda i: i["objective"], "")]
    part_names = list(dict.fromkeys(k for i in imgs for k in i["parts"]))
    fields += [(name, (lambda i, n=name: i["parts"].get(n, "")), "") for name in part_names]
    scan_kinds = []
    if has_scan:
        for i in imgs:
            i["scan_parts"] = {_scan_kind(x): x for x in (i["scan"] or "").split("; ") if x}
            scan_kinds += [k for k in i["scan_parts"] if k not in scan_kinds]
        fields += [(kind, (lambda i, k=kind: i["scan_parts"].get(k, "")), "") for kind in scan_kinds]
    fields += [("Zoom", lambda i: i["zoom"], ""), ("Pixel size", lambda i: i["pixel_um"], " µm"),
               ("Z-step", lambda i: i["z_step_um"], " µm"), ("Planes", lambda i: i["planes"], ""),
               ("Image size", lambda i: f"{i['width']} x {i['height']} pixels" if i["width"] else "", ""),
               ("Bit depth", lambda i: i["bits"], "")]
    shared, differs = [], []
    for name, get, unit in fields:
        values = [get(i) for i in imgs]
        if not any(values):
            if name == "Objective":          # said once, instead of an empty column
                shared.append((name, _not_recorded_at_scan(version) if older_scan(version, OBJECTIVE_SINCE) else IN_FILES))
            continue
        missing = sum(1 for v in values if not v)
        have = [v for v in values if v]
        if len(set(have)) == 1 and not missing:
            shared.append((name, have[0] + unit if name not in ("Planes",) else have[0]))
            continue
        text = _span(have, unit) if len(set(have)) > 1 else have[0] + unit
        if missing:
            text += f"; {NOT_RECORDED} for {missing} image{'s' if missing != 1 else ''}"
        genos = sorted({i["genotype"] for i in imgs})
        by_geno = []
        if len(genos) > 1 and len(set(have)) > 1 and all(_num(v) is not None for v in have):
            for g in genos:
                vs = [get(i) for i in imgs if i["genotype"] == g and get(i)]
                if vs:
                    by_geno.append((g, _span(vs, unit) if len(set(vs)) > 1 else vs[0] + unit))
        differs.append((name, text, by_geno))
    scan_note = ""
    if not has_scan:
        scan_note = _not_recorded_at_scan(version)
        shared.append(("Scan", scan_note))
    days = sorted({i["acquired"][:10] for i in imgs if i["acquired"]})
    acquired = (days[0] if len(days) == 1 else f"{days[0]} to {days[-1]}") if days else \
        _not_recorded_at_scan(version) if older_scan(version, ACQUIRED_SINCE) else IN_FILES
    if not days:
        shared.insert(1, ("Acquired", acquired))
    from . import confounds
    days_by = confounds.days_by_genotype(imgs, lambda i: i.get("acquired_day") or i["acquired"][:10])   # as Unblind
    columns = part_names + ([k for k in scan_kinds if any(n == k for n, *_ in differs)] if has_scan else [])
    vendor = "Leica LAS AF" if first["format"] == "Leica LIF" and first["microscope"] != first["system"] else first["format"]
    check = ""
    if vendor in CR.VENDOR:
        software, how, where = CR.VENDOR[vendor]
        places = [f"{name}: {where[first['part_keys'][name]]}" for name in part_names
                  if first["part_keys"].get(name) and where.get(first["part_keys"][name])]
        if any(i["zoom"] for i in imgs) and where.get("zoom"):
            places.append(f"Zoom: {where['zoom']}")
        check = f"To check a row in {software}: {how}" + (f" {'; '.join(places)}." if places else "")
    return {"label": label, "images": imgs, "shared": shared, "differs": differs, "acquired": acquired,
            "genotypes": Counter(i["genotype"] for i in imgs).most_common(), "columns": columns,
            "show_zoom": any(i["zoom"] for i in imgs), "show_acquired": bool(days), "check": check,
            "show_objective": any(i["objective"] for i in imgs),
            "days": days_by, "separate_days": confounds.separate_days(days_by),
            "microscope": first["microscope"], "settings": first["settings"]}


# ------------------------------------------------------------------ CSV

def csv_text(rep):
    """Every image of the report, one row each (the groups shown, then the images not in a group)."""
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_FIELDS, lineterminator="\n")
    w.writeheader()
    clean = lambda v: R._no_formula(str(v)) if v is not None else ""
    for g in rep["groups"]:
        for i in g["images"]:
            w.writerow({k: clean(v) for k, v in _csv_row(g["label"], i, rep).items()})
    for i in rep["left"]:
        w.writerow({k: clean(v) for k, v in _csv_row("", i, rep).items()})
    return buf.getvalue()


def csv_name(rep):
    """imaging_settings_<project>[_group_J].csv, in letters, digits and _ only."""
    groups = "_".join(_group_name(g).replace(" ", "_") for g in rep["selected"])
    name = re.sub(r"[^A-Za-z0-9]+", "_", f"imaging_settings_{rep['project_name']}_{groups}").strip("_")[:100]
    return f"{name}.csv"


def _csv_row(label, i, rep):
    scan = i["scan"] if rep["has_scan_column"] else _not_recorded_at_scan(rep["scanned_with"])
    return {"settings_group": label, "microscope": i["microscope"], "code": i["code"], "genotype": i["genotype"],
            "file": i["file"], "location_in_file": i["location"], "relative_path": i["relative_path"],
            "acquired": i["acquired"], "objective": i["objective"], "settings": i["settings"], "scan_settings": scan or "",
            "zoom": i["zoom"], "pixel_um": i["pixel_um"], "z_step_um": i["z_step_um"], "planes": i["planes"],
            "width": i["width"], "height": i["height"], "bits": i["bits"], "counted": i["counted"],
            "brightest_spot_saturated_px": i.get("spot_sat", ""),
            "note": i["note"] if not label else ""}


# ------------------------------------------------------------------ page

CSS = """
.picker { display: flex; align-items: center; gap: var(--space-sm); font-size: var(--text-sm); color: var(--muted); }
.picker { min-width: 0; max-width: 100%; }
.picker select { font: inherit; color: var(--text); background: var(--panel); border: 1px solid var(--line-input);
  border-radius: var(--radius-sm); padding: 5px 8px; min-width: 0; max-width: min(340px, 100%); }
.intro { margin: var(--space-lg) 0 0; color: var(--muted); font-size: var(--text-sm); max-width: 90ch; }
.notice { margin: var(--space-md) 0 0; padding: var(--space-sm) var(--space-md); border: 1px solid var(--warn);
  background: var(--warn-soft); border-radius: var(--radius-sm); font-size: var(--text-sm); max-width: none; }
.overview td, .overview th { white-space: nowrap; }
.overview td.wrap { white-space: normal; }
.group { margin-top: var(--space-2xl); }
.group h2 { margin: 0; display: flex; align-items: baseline; gap: var(--space-md); flex-wrap: wrap; }
.group h2 .what { font-weight: 400; color: var(--muted); font-size: var(--text-md); }
.counts { margin: var(--space-xs) 0 var(--space-md); color: var(--muted); font-size: var(--text-sm); }
.facts { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: var(--space-lg) var(--space-2xl);
  padding: var(--space-md) 0; border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); margin-bottom: var(--space-md); }
.facts h3 { margin: 0 0 var(--space-xs); font-size: var(--text-xs); color: var(--muted); font-weight: 600; }
.facts dl { display: grid; grid-template-columns: max-content minmax(0, 1fr); gap: 2px var(--space-md); margin: 0; font-size: var(--text-sm); }
.facts dt { color: var(--muted); }
.facts dd { margin: 0; overflow-wrap: anywhere; }
.facts dd .by { display: block; color: var(--muted); font-size: var(--text-xs); }
.facts p { font-size: var(--text-sm); margin: 0; }
.check { color: var(--muted); font-size: var(--text-xs); margin: 0 0 var(--space-md); max-width: none; }
/* how many brightest spots reached the detector maximum (counted images), one genotype a line */
.sat { margin: 0 0 var(--space-md); font-size: var(--text-sm); }
.sat h3 { margin: 0 0 var(--space-xs); font-size: var(--text-xs); font-weight: 600; color: var(--muted); }
.notice.sat h3 { color: var(--text); }
.notice.sat li span { color: var(--text); font-weight: 500; }      /* never grey on the tinted notice */
.sat ul { margin: 0; padding: 0; list-style: none; display: grid; gap: 2px; }
.sat li span { color: var(--muted); margin-right: var(--space-sm); }
.sat p { margin: var(--space-xs) 0 0; }
.sat.quiet { color: var(--muted); }
.imgs { font-variant-numeric: tabular-nums; }
.imgs td { white-space: nowrap; }
.imgs td.file, .imgs td.wrap { white-space: normal; }
.imgs td.file { overflow-wrap: anywhere; min-width: 12rem; }
.imgs td.geno { min-width: 10rem; }      /* genotype names are long; wrapped to five lines they hid the rows */
.imgs td.file span { display: block; color: var(--muted); font-size: var(--text-xs); }
.imgs td.no { color: var(--warn); }
.imgs td.same { color: var(--muted); }      /* the same in every image of the group: what differs reads first */
.facts dd.none, .imgs td.none { color: var(--muted); }      /* not recorded: absent, not data */
.sat strong { font-weight: 600; font-variant-numeric: tabular-nums; }
.imgs th.n, .imgs td.n { text-align: right; padding-right: 14px; }
.imgs thead th { white-space: nowrap; }      /* one line of column titles, each on one line */
.foot { margin-top: var(--space-xl); color: var(--muted); font-size: var(--text-xs); max-width: 100ch; }
.wide { overflow-x: auto; }       /* a wide table scrolls in its own box, never the page */
@media (max-width: 900px) { .facts { grid-template-columns: 1fr; } }
@media (max-width: 720px) { .picker { flex: 1 1 100%; } .picker select { flex: 1; width: 100%; max-width: none; } }
@media print {
  @page { size: A4 landscape; }
  .group { break-before: page; margin-top: 0; }
  .group.first { break-before: auto; margin-top: 14pt; }
  .facts { break-inside: avoid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }
  .wide { overflow: visible; }
  .imgs td.no { color: #111; }
  .imgs td.obj { padding-right: 10pt; min-width: 9em; }
  .imgs td.geno { min-width: 11em; }
  .imgs td.file { min-width: 12em; }
  .notice { border-color: var(--line-strong); background: none; font-size: 8.5pt; }
  .intro { max-width: none; }
  .intro, .counts, .facts dl, .facts p { font-size: 8.5pt; }
  .check, .foot { font-size: 8pt; }
}
"""

SCRIPT = r"""
document.getElementById("print")?.addEventListener("click", () => window.print());
document.getElementById("group")?.addEventListener("change", e => {
  const v = e.target.value; location.search = v ? "?group=" + encodeURIComponent(v) : "";
});
"""


def _when(d):
    return f"{d.day} {d:%B %Y} at {d:%H:%M}"


def html(rep, theme="light", csv_href="report.csv", picker=False):
    """The report page. csv_href: the CSV's address (None for none). picker: a choice of group (Browse only)."""
    groups = rep["groups"]
    sel = rep["selected"]
    title = "Imaging settings" + (f", group{'s' if len(sel) > 1 else ''} {', '.join(sel)}" if sel and rep["state"] == "after"
                                  else f", {', '.join(sel)}" if sel else "")
    n = sum(len(g["images"]) for g in groups)
    scanned = (f" (wormscore {rep['scanned_with']}" + (f", {rep['scan_day']}" if rep["scan_day"] else "") + ")"
               if rep["scanned_with"] else "")
    made = (f"Made by wormscore {__version__} on {_when(rep['made'])}. The values are what Scan data read from the "
            f"original files{scanned}.")
    if rep["state"] == "after":
        stage = "Codes and genotypes are shown because the project is unblinded."
    else:
        stage = ("The blind set is not built yet, so the groups are numbered S1, S2 as Build will form them; "
                 "Build gives each a letter.")
    tools = ['<button type="button" class="btn primary" id="print">Save as PDF</button>']
    if csv_href:
        tools.append(f'<a class="btn" href="{esc(csv_href)}" download="{esc(csv_name(rep))}">Download CSV</a>')
    pick = ""
    if picker and len(rep["all_groups"]) > 1:
        opts = [f'<option value=""{"" if sel else " selected"}>All groups</option>'] + [
            f'<option value="{esc(g)}"{" selected" if sel == [g] else ""}>{esc(_group_name(g))}: {k} image{"s" if k != 1 else ""}, '
            f'{esc(m)}</option>' for g, k, m in rep["all_groups"]]
        pick = f'<label class="picker">Show <select id="group">{"".join(opts)}</select></label>'
    notices = []
    old = older_scan(rep["scanned_with"], ACQUIRED_SINCE)
    missing = (["acquired dates"] if old and any(not g["show_acquired"] for g in groups) else []) + \
              (["scan settings (scan speed, pinhole, accumulation)"] if not rep["has_scan_column"] else [])
    if missing:
        what = " and ".join(missing)
        notices.append(f"{what[0].upper()}{what[1:]} are not in this project's records: it was scanned with "
                       f"{'wormscore ' + rep['scanned_with'] if rep['scanned_with'] else 'an older wormscore'}. "
                       "Scan data with this version records them.")
    overview = ""
    if len(groups) > 1:
        rows = "".join(f'<tr><td>{esc(_group_name(g["label"]))}</td><td>{esc(g["microscope"])}</td>'
                       f'<td class="wrap">{esc(g["settings"] or "none recorded")}</td><td class="n num">{len(g["images"])}</td></tr>'
                       for g in groups)
        overview = (f'<h2>Settings groups</h2><div class="wide"><table class="overview"><thead><tr><th scope="col">Group</th>'
                    f'<th scope="col">Microscope</th><th scope="col">Reporter settings</th><th scope="col" class="n">Images</th>'
                    f'</tr></thead><tbody>{rows}</tbody></table></div>')
    sections = "".join(_group_html(g, rep, k == 0 and len(groups) == 1) for k, g in enumerate(groups))
    left = _left_html(rep)
    foot = []
    if rep["counted_known"]:
        foot.append("Counted: in the results tables, as Unblind counts images (usable, counted for its animal, "
                    "and not left out by an exclusion rule).")
    elif rep["state"] == "before":
        foot.append("Whether each image is counted is decided at Build blind set and Unblind.")
    if rep["repeats"]:
        foot.append(f"{rep['repeats']} hidden repeat{'s' if rep['repeats'] != 1 else ''} (the same image under a second "
                    "code, to check scoring consistency) are not listed.")
    if rep["state"] == "after":
        foot.append("Codes are the blind codes used during scoring.")
    body = f"""
<main class="doc">
  <header class="masthead">
    <div>
      <div class="brand">{logo_svg(22)}<span>wormscore</span></div>
      <h1>{esc(title)}</h1>
      <p class="byline">{esc(rep["project_name"])} · {n} image{"s" if n != 1 else ""} in {len(groups)} group{"s" if len(groups) != 1 else ""}</p>
    </div>
    <div class="tools no-print">{pick}{"".join(tools)}</div>
  </header>
  <p class="intro">{esc(made)} {esc(stage)}</p>
  {"".join(f'<p class="notice">{esc(t)}</p>' for t in notices)}
  {overview}
  {sections or '<p class="intro">No image is in a settings group yet.</p>'}
  {left}
  {"".join(f'<p class="foot">{esc(t)}</p>' for t in foot)}
</main>"""
    footer = f"Imaging settings · {rep['project_name']}" + (f" · {', '.join(map(_group_name, sel))}" if sel else "")
    return page(f"{title}: {rep['project_name']} - wormscore", body, theme, CSS, SCRIPT, footer_left=footer)


def _group_name(label):
    """A Build letter is a group ("Group J"); before the build the sets are numbered ("Settings S1")."""
    return f"Settings {label}" if re.fullmatch(r"S\d+", label) else f"Group {label}"


def _genotype_counts(g):
    return ", ".join(f"{k} {gene(geno or 'no genotype')}" for geno, k in g["genotypes"])


def _group_html(g, rep, first):
    n = len(g["images"])
    shared = "".join(f"<dt>{esc(k)}</dt><dd{_none(v)}>{esc(v)}</dd>" for k, v in g["shared"]) or "<dt></dt><dd>nothing</dd>"
    if g["differs"]:
        differs = "<dl>" + "".join(
            f"<dt>{esc(k)}</dt><dd>{esc(v)}" + "".join(f'<span class="by">{gene(geno)}: {esc(s)}</span>' for geno, s in by)
            + "</dd>" for k, v, by in g["differs"]) + "</dl>"
    else:
        differs = "<p>Nothing: every value above is the same in all images.</p>"
    after = rep["state"] == "after"
    cols = ([("Code", "")] if after else []) + [("Genotype", ""), ("File and image in file", "")]
    if g["show_acquired"]:
        cols.append(("Acquired", ""))
    cols += [(c, "") for c in g["columns"]]
    if g["show_zoom"]:
        cols.append(("Zoom", "n"))
    cols += [("Pixel (µm)", "n"), ("Z-step (µm)", "n"), ("Planes", "n")] + ([("Objective", "")] if g["show_objective"] else [])
    if rep["counted_known"]:
        cols.append(("Counted", ""))
    head = "".join(f'<th scope="col"{f" class={chr(34)}{c}{chr(34)}" if c else ""}>{esc(t)}</th>' for t, c in cols)
    # what differs stands out: a column with one value in every image is muted, one that changes keeps full text
    shared_names = {k for k, _ in g["shared"]}
    def same(name, joined=False):
        return (" same" if joined else ' class="same"') if name in shared_names else ""
    rows = []
    for i in g["images"]:
        cells = ([f"<td>{esc(i['code'])}</td>"] if after else []) + [
            f'<td class="wrap geno">{gene(i["genotype"])}</td>', f'<td class="file">{esc(i["file"])}<span>{esc(i["location"])}</span></td>']
        if g["show_acquired"]:
            cells.append(f"<td>{esc(i['acquired'][:10])}</td>" if i["acquired"][:10] else f'<td class="none">{NOT_RECORDED}</td>')
        for c in g["columns"]:
            v = i["parts"].get(c) if c in i["parts"] else i.get("scan_parts", {}).get(c, "")
            cells.append(f"<td{same(c)}>{esc(v or '')}</td>")
        if g["show_zoom"]:
            cells.append(f'<td class="n{same("Zoom", True)}">{esc(i["zoom"])}</td>')
        cells += [f'<td class="n{same("Pixel size", True)}">{esc(i["pixel_um"])}</td>',
                  f'<td class="n{same("Z-step", True)}">{esc(i["z_step_um"])}</td>',
                  f'<td class="n{same("Planes", True)}">{esc(i["planes"])}</td>'] + \
            ([f'<td class="wrap obj{same("Objective", True)}">{esc(i["objective"])}</td>'] if g["show_objective"] else [])
        if rep["counted_known"]:
            cells.append(f'<td class="wrap{" no" if i["counted"] != "Yes" else ""}">{esc(i["counted"])}</td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    check = f'<p class="check">{esc(g["check"])}</p>' if g["check"] else ""
    return f"""
<section class="group{" first" if first else ""}">
  <h2>{esc(_group_name(g["label"]))} <span class="what">{esc(g["microscope"])}</span></h2>
  <p class="counts">{n} image{"s" if n != 1 else ""}: {_genotype_counts(g)}.{_acquired_text(g)}</p>
  <div class="facts">
    <div><h3>Same in all {n} images</h3><dl>{shared}</dl></div>
    <div><h3>Differs</h3>{differs}</div>
  </div>
  {_days_html(g)}
  {_saturation_html(g)}
  {check}
  <div class="wide"><table class="imgs"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>
</section>"""


def _acquired_text(g):
    """' Acquired 2026-10-16 to 2026-10-30.'"""
    # the days of each genotype are listed one a line in the Imaging days notice when they differ (genotype names
    # hold semicolons, so a list run into this line could not be read)
    return f" Acquired {esc(g['acquired'])}." if g["show_acquired"] else ""


def _days_html(g):
    """A group whose genotypes share no imaging day (confounds.py)."""
    if not g.get("separate_days"):
        return ""
    from . import confounds
    each = "".join(f"<li><span>{gene(geno)}</span> {esc(confounds._days(d))}</li>" for geno, d in g["days"].items())
    why = confounds.DAYS_WHY.replace("in that group", "in this group")
    return (f'<div class="notice sat"><h3>Imaging days</h3><ul>{each}</ul>'
            f'<p>The genotypes were imaged on different days, so {esc(why)}.</p></div>')


def _bold_counts(text):
    """The text, escaped, with each "26 of 32" in bold."""
    return re.sub(r"(\d+ of \d+)", r"<strong>\1</strong>", esc(text))


def _saturation_html(g):
    """After unblinding: how many brightest spots and outlined regions reached the detector maximum (saturation.py)."""
    from . import saturation
    rows = g.get("saturation") or []
    if not rows:
        return ""
    # one genotype a line: genotype names hold semicolons, so a list run together could not be read
    each = "".join(f"<li><span>{gene(r['genotype'])}</span> {_bold_counts(saturation.line(r))}</li>" for r in rows)
    if saturation.affected(rows):
        caveat = saturation.UNDERESTIMATED.format(where="this group").removeprefix("so ")
        return (f'<div class="notice sat"><h3>Detector maximum (counted images)</h3><ul>{each}</ul>'
                f'<p>{esc(caveat[0].upper() + caveat[1:])}.</p></div>')
    return f'<div class="sat quiet"><h3>Detector maximum (counted images)</h3><ul>{each}</ul></div>'


def _left_html(rep):
    if not rep["left"]:
        return ""
    title = "Not in the blind set" if rep["state"] == "after" else "Left out at Build"
    rows = "".join(f'<tr><td class="wrap">{gene(i["genotype"])}</td><td class="file">{esc(i["file"])}<span>{esc(i["location"])}</span></td>'
                   f'<td class="wrap">{esc(i["microscope"])}</td><td class="wrap">{esc(i["note"])}</td></tr>' for i in rep["left"])
    return (f'<section class="group"><h2>{title} <span class="what">{len(rep["left"])} image'
            f'{"s" if len(rep["left"]) != 1 else ""}</span></h2><div class="wide"><table class="imgs"><thead><tr>'
            f'<th scope="col">Genotype</th><th scope="col">File and image in file</th><th scope="col">Microscope</th>'
            f'<th scope="col">Why</th></tr></thead><tbody>{rows}</tbody></table></div></section>')


def save(project, out_html, groups=None, log=print):
    """wormscore report: the page and its CSV, saved next to each other."""
    rep = build(project, groups)
    out_html = Path(out_html)
    out_csv = out_html.with_suffix(".csv")
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html(rep, "light", csv_href=out_csv.name), encoding="utf-8")
    out_csv.write_text(csv_text(rep), encoding="utf-8-sig", newline="")     # with a BOM: Excel then reads it as UTF-8
    log(f"Saved {out_html} and {out_csv.name}. Open the page in a browser and click Save as PDF.")
    return out_html, out_csv


def served(browse, query, theme=None):
    """(body bytes, content type, file name or None) for Browse's /report: the page, or the CSV with ?format=csv, sent
    with its file name (a name set only in the page was not kept by every browser)."""
    from urllib.parse import parse_qs
    q = parse_qs(query or "")
    groups = [g.strip() for v in q.get("group", []) for g in v.split(",") if g.strip()]
    rep = build(browse.path, groups)
    if q.get("format") == ["csv"]:
        return csv_text(rep).encode("utf-8-sig"), "text/csv; charset=utf-8", csv_name(rep)
    href = "/report?format=csv" + (f"&group={','.join(groups)}" if groups else "")
    return html(rep, theme or app_theme(), csv_href=href, picker=True).encode("utf-8"), "text/html; charset=utf-8", None
