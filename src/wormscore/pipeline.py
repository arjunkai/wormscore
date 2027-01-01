"""The two batch steps: inventory (what is there) and prepare (blind set + measurements).

inventory -> outputs/manifest.csv   every file in every source folder, with its role
          -> outputs/inventory.csv  one row per raw image: metadata, channel identity, flags
prepare   -> blind/<code>/          images for scoring, named only by code
          -> key/key.csv            code -> paths, location in file, checksum, genotype, settings
          -> outputs/excluded.csv, outputs/auto_measurements.csv, outputs/display_ranges.csv
Both append what they did, with every parameter, to log.md.
"""
import csv
import datetime as dt
import json
import os
import random
import re
import secrets
import shutil
import sys
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from . import __version__
from . import config as C
from . import measure as M
from . import readers as R
from .files import append_log, local_time, now, plural, read_csv, write_csv  # noqa: F401  (re-exported)
from .browse import browse_log_line
from .rescan import (CODED_FILE, PUT_BACK, REPLACED_FILE, held_by, note_other_image, note_other_reporter, note_replaced, replaced_images,
                     scored_blind, worked_on)
from .rescan import CHANNEL_COLUMNS, CHANNELS_FILE, channel_record, next_letter, same_reading, scan_changes  # noqa: F401  (re-exported)
from .scoreform import form_log_lines
from .inclusion import INCOMPLETE, below_minimum, include_reason  # noqa: F401  (moved in 1.26.23; re-exported)


INVENTORY_FIELDS = [
    "source", "genotype", "system", "format", "file", "location_in_file", "relative_path",
    "local_path", "original_path", "file_sha256", "objective", "n_z", "n_t", "width", "height", "pixel_um",
    "z_step_um", "bits", "channel_names", "channel_roles", "marker_channel", "bf_channel", "settings", "zoom",
    "acquired", "acquired_day", "stage_x", "stage_y", "flags", "reader_kind", "reader_index", "reader_axes",
    "pixel_sha256", "scanned_with", "model", "scan_settings",
    # 1.26.24: NIS-Elements' names of a Nikon image's camera values (labels only; readers._nikon_camera_fields)
    "camera_fields",
    # 1.29.1: the pixel size as the file gives it. pixel_um is rounded to 4 decimals, which made areas up to 0.04% off
    "pixel_um_exact",
]


def software_versions():
    import czifile, liffile, oiffile, oirfile, PIL, scipy, tifffile  # noqa: E401
    from importlib.metadata import PackageNotFoundError, version
    try:
        nd2 = version("nd2")          # read from the package record; the reader itself loads only for .nd2 files
    except PackageNotFoundError:
        nd2 = "not installed"
    return {"wormscore": __version__, "python": sys.version.split()[0], "numpy": np.__version__,
            "scipy": scipy.__version__, "pillow": PIL.__version__, "tifffile": tifffile.__version__,
            "liffile": liffile.__version__, "czifile": czifile.__version__, "oiffile": oiffile.__version__,
            "oirfile": oirfile.__version__, "nd2": nd2}


# ------------------------------------------------------------------ inventory

def inventory_fields(cfg):
    """The inventory columns; identity_channel only when an identity channel is configured, so other
    projects' tables keep exactly their columns."""
    if not cfg.get("identity"):
        return INVENTORY_FIELDS
    i = INVENTORY_FIELDS.index("bf_channel") + 1
    return INVENTORY_FIELDS[:i] + ["identity_channel"] + INVENTORY_FIELDS[i:]


def inventory(project, log=print, progress=None):
    project = Path(project)
    from .scorers import refuse_in_package
    refuse_in_package(project, "Scanning")
    from .flatfield import scanned_day
    cfg = C.load(project)
    ident = cfg.get("identity")
    # 1.26.8: progress covers both halves of the scan, the file checksums and then the pixel checksum of
    # each image. It used to cover the first only and stood at 100% for most of the run.
    from .browse import browse_state
    blind, key = browse_state(project)[0] == "locked", project / "key" / "key.csv"
    manifest, images = R.scan(cfg, log=log, progress=(lambda done, total: progress(done, 2 * total)) if progress else None,
                              names=not blind, coded={r["local_path"] for r in read_csv(key)} if key.is_file() else ())
    rows, by_pixels = [], {}
    weights = [max(1, int(img.get("n_z") or 1) * int(img.get("width") or 1) * int(img.get("height") or 1)) for img in images]
    read_so_far, to_read = 0, sum(weights) or 1
    for img, weight in zip(images, weights):
        roles = img["channel_roles"]
        mi, bi = R.pick(roles, "MARKER"), R.pick(roles, "BF")
        ii = R.pick(roles, "IDENTITY") if ident else None
        flags = list(img["flags"])
        if mi is None:
            flags.append(f"{cfg['marker']['label']} channel UNRESOLVED")
        if ident and ii is None:
            flags.append(f"{ident['label']} identity channel UNRESOLVED")
        if bi is None:
            flags.append("no brightfield channel identified")
        try:
            pixels = R.pixel_sha256(img)
        except Exception as exc:  # unreadable pixels are reported, not fatal here
            pixels = ""
            flags.append(f"pixels could not be read ({type(exc).__name__})")
        if pixels in by_pixels:
            flags.append(f"identical pixels to {by_pixels[pixels]}")
        elif pixels:
            by_pixels[pixels] = f"{img['relative_path']} {img['location_in_file']}"
        read_so_far += weight
        if progress:
            progress(to_read + read_so_far, 2 * to_read)
        rk = img["_reader"]
        rows.append({**{k: img.get(k, "") for k in INVENTORY_FIELDS},
                     # 1.26.18: the day as the flat-field correction reads it (also day first with AM/PM)
                     "acquired_day": scanned_day(img.get("acquired", "")),
                     "channel_names": "/".join(img["channel_names"]), "channel_roles": "/".join(roles),
                     "marker_channel": "" if mi is None else mi, "bf_channel": "" if bi is None else bi,
                     **({"identity_channel": "" if ii is None else ii} if ident else {}),
                     "stage_x": "" if img["stage_x"] is None else round(img["stage_x"], 2),
                     "stage_y": "" if img["stage_y"] is None else round(img["stage_y"], 2),
                     "flags": flags, "reader_kind": rk[0], "reader_index": rk[2],
                     "reader_axes": rk[3] if len(rk) > 3 else "", "pixel_sha256": pixels,
                     # 1.26.20: the version that scanned, so a later reading rule can tell an inventory from before it
                     "scanned_with": __version__})
    # Settings that differ from the most common value on the same microscope.
    for system in {r["system"] for r in rows}:
        same = [r for r in rows if r["system"] == system]
        for key in ("objective", "settings", "bits", "pixel_um"):
            mode = Counter(str(r[key]) for r in same).most_common(1)[0][0]
            for r in same:
                if str(r[key]) != mode:
                    r["flags"].append(f"{key} differs from most images on this microscope")
    # 1.26.23: scan speed, pinhole and accumulation change how bright an image is but are not in the settings
    # text (Leica: readers.LEICA_SCAN). An image whose values differ from most images with the same settings
    # is flagged, so the settings group can be checked; the group itself does not change.
    # Each value is compared on its own, among the images that record it, with the value a strict majority of
    # them has (a value an image does not record, or a group split evenly, is not a difference; found by review).
    # 1.26.27: a detector's operating mode ("Counting mode", "Analog mode") is one setting, compared as such
    def scan_parts(text):
        return {"mode" if x.endswith(" mode") else re.sub(r"[\d.]+", "#", x): x for x in text.split("; ") if x}
    for combo in sorted({(r["system"], r["settings"]) for r in rows if r.get("scan_settings")}):
        same = [(r, scan_parts(r["scan_settings"])) for r in rows
                if (r["system"], r["settings"]) == combo and r.get("scan_settings")]
        most = {}
        for kind in {k for _, parts in same for k in parts}:
            values = Counter(parts[kind] for _, parts in same if kind in parts)
            value, n = values.most_common(1)[0]
            if n * 2 > sum(values.values()):
                most[kind] = value
        for r, parts in same:
            theirs = [v for k, v in parts.items() if k in most and v != most[k]]
            if theirs:
                usual = "; ".join(most[k] for k in parts if k in most and parts[k] != most[k])
                r["flags"].append(f"scan settings differ from most images with the same settings ({', '.join(theirs)} "
                                  f"here; most: {usual.replace('; ', ', ')})")
    for r in rows:
        r["flags"] = "; ".join(r["flags"])
    write_csv(project / "outputs" / "manifest.csv", manifest)
    inv_file = project / "outputs" / "inventory.csv"
    before = read_csv(inv_file) if inv_file.is_file() else []
    write_csv(inv_file, rows, inventory_fields(cfg))
    write_csv(project / "outputs" / SCANNED_FILE, [{"local_path": p, **file_marks(s)} for p, s in {i["local_path"]: i["_seen"] for i in images}.items()],
              ["local_path", "size", "modified", "file_id"])
    at = {(i["local_path"], i["location_in_file"]): i for i in images}
    replaced = len(note_replaced(project, before, rows, lambda code, r: built_from(project, code, at[r["local_path"], r["location_in_file"]])))
    roles = Counter(m["role"] for m in manifest)
    rule = ("Channel rule: marker = channel whose metadata matches the configured excitation line, emission "
            "band, dye or channel name (and Leica LUT, if set); if several match, the one channel named by a "
            "configured dye; brightfield = transmitted-light channel. Otherwise UNRESOLVED.")
    if ident:
        rule += (f" Identity channel ({ident['label']}) = a channel that is not the marker and matches the identity "
                 "settings by the same rule.")
    append_log(project, "inventory", [
        f"Software: {json.dumps(software_versions())}",
        f"{len(manifest)} files scanned; roles: {dict(roles)}",
        f"{len(rows)} raw images listed in outputs/inventory.csv; "
        f"{sum(1 for r in rows if r['flags'])} with flags",
        rule,
        *([f"The file{'s' if replaced != 1 else ''} of {plural(replaced, 'coded image')} hold{'' if replaced != 1 else 's'} another "
           f"image now than when {'they were' if replaced != 1 else 'it was'} coded, or {'have' if replaced != 1 else 'has'} "
           f"another name (codes in key/{REPLACED_FILE}, kept from the scorer)."] if replaced else []),
    ])
    log(f"{len(manifest)} files, {len(rows)} raw images." + ("" if scored_blind(project) else        # they say file names and genotypes
        " See outputs/manifest.csv and outputs/inventory.csv."))
    if replaced:
        log(f"Warning: the file{'s' if replaced != 1 else ''} of {plural(replaced, 'coded image')} hold{'' if replaced != 1 else 's'} "
            f"another image now than when {'they were' if replaced != 1 else 'it was'} coded, or {'have' if replaced != 1 else 'has'} "
            "another name. See the Build step before you go on.")
    from .rulecheck import check, named_or_blind
    sorted_by = named_or_blind(project, check(cfg["sources"], rows))
    if sorted_by["genotypes"]:
        log("Images per genotype: " + ", ".join(f"{g} {n}" for g, n in sorted_by["genotypes"].items()) + ".")
    from .rulecheck import unread
    for w in [unread(manifest, names=not blind)] + sorted_by["warnings"]:
        if w:
            log(f"Warning: {w}")
    return rows


# ------------------------------------------------------------------ prepare

def load_images(project):
    """Image records from inventory.csv, ready for reading."""
    out = []
    for r in read_csv(Path(project) / "outputs" / "inventory.csv"):
        img = dict(r)
        for k in ("n_z", "n_t", "width", "height", "bits"):
            img[k] = int(r[k])
        for k in ("pixel_um", "z_step_um"):
            img[k] = float(r[k] or 0)
        for k in ("stage_x", "stage_y"):
            img[k] = float(r[k]) if r[k] != "" else None
        for k in ("marker_channel", "bf_channel"):
            img[k] = int(r[k]) if r[k] != "" else None
        img["identity_channel"] = int(r["identity_channel"]) if r.get("identity_channel", "") != "" else None
        img["channel_roles"] = r["channel_roles"].split("/")
        # extra identity channels (1.23.0): IDENTITY2, IDENTITY3, IDENTITY4 in the roles, set only by projects with them
        if any(x.startswith("IDENTITY") and x[8:].isdigit() for x in img["channel_roles"]):
            img["identity_extra_channels"] = [R.pick(img["channel_roles"], f"IDENTITY{k}") for k in range(2, 2 + 3)]
        img["_reader"] = (r["reader_kind"], r["local_path"], int(r["reader_index"]), r["reader_axes"])
        out.append(img)
    return out


def drop_identical(images, cfg, coded=()):
    """The same image saved inside two files (identical pixels) is kept once: the copy whose path contains the first matching
    duplicate_preference text, then the one that has a code (coded: {(path, location in the file)}), otherwise the shortest path."""
    def rank(s):
        place = s["local_path"], s["location_in_file"]
        return C.duplicate_rank(cfg, s.get("relative_path") or s["local_path"], place in coded) + place
    groups = {}
    for s in images:
        groups.setdefault(s.get("pixel_sha256") or id(s), []).append(s)
    keep, copies = [], []
    for members in groups.values():
        members.sort(key=rank)
        keep.append(members[0])
        for s in members[1:]:
            copies.append({k: s[k] for k in ("system", "genotype", "original_path", "local_path", "location_in_file")}
                          | {"reason": f"identical pixels to {members[0]['relative_path']} "
                                       f"{members[0]['location_in_file']} (same image saved in two files)"})
    return [s for s in images if any(s is k for k in keep)], copies


def same_field_groups(images, tol_um):
    """Images in the same file at the same stage position are the same field imaged again.
    Images without a stage position each get their own group."""
    groups, next_id = {}, 1
    for s in images:
        for t in images:
            if t is s or id(t) not in groups or s["stage_x"] is None or t["stage_x"] is None:
                continue
            if t["local_path"] == s["local_path"] and abs(t["stage_x"] - s["stage_x"]) <= tol_um \
                    and abs(t["stage_y"] - s["stage_y"]) <= tol_um:
                groups[id(s)] = groups[id(t)]
                break
        else:
            groups[id(s)] = next_id
            next_id += 1
    return groups


REPEAT_GAP = 0.15     # a hidden repeat is at least this share of the set away from its original


def pick_repeats(images, fraction, rng):
    """Images to show a second time: the given share of each genotype's images (at least one),
    drawn from images that are counted by default and have no other image of the same field,
    so a repeat carries no flag or default that would tell it apart."""
    sizes = Counter(s["field_group"] for s in images)
    by_geno = {}
    for s in images:
        by_geno.setdefault(s["genotype"], []).append(s)
    picked = []
    for geno in sorted(by_geno):
        members = by_geno[geno]
        ok = sorted((s for s in members if s["counted_by_default"] and sizes[s["field_group"]] == 1),
                    key=lambda s: (s["local_path"], s["location_in_file"]))
        picked += rng.sample(ok, min(len(ok), max(1, round(fraction * len(members)))))
    return picked


def spaced_order(images, repeats, rng):
    """Shuffled images with each repeat inserted at a random place at least REPEAT_GAP of the
    set away from its original (and from every earlier repeat's original)."""
    order = list(images)
    rng.shuffle(order)
    gap = max(2, round(REPEAT_GAP * (len(images) + len(repeats))))
    start = list(order)

    def spaced(seq):
        pos = {id(s): i for i, s in enumerate(seq)}
        return all(abs(pos[id(r)] - pos[id(r["_orig"])]) >= gap for r in repeats if id(r) in pos)
    # 1.21.2: if they do not fit at the planned distance (a small set with many repeats), they are placed
    # as far apart as they fit, and Build warns with the distance reached, instead of stopping.
    while True:
        order, placed = list(start), True
        for r in repeats:
            for _ in range(2000):
                at = rng.randrange(len(order) + 1)
                trial = order[:at] + [r] + order[at:]
                if spaced(trial):
                    order = trial
                    break
            else:
                placed = False
                break
        if placed or gap <= 1:
            return order, gap
        gap -= 1


def _has_files(folder):
    return folder.is_dir() and any(folder.iterdir())


def _size(n):
    return f"{n / 2**30:.1f} GB" if n >= 2**30 else f"{n / 2**20:.0f} MB"


def as_scanned(images, log):
    """Whether the files of these images are the ones the last Scan data read, by their checksums. A build takes the pictures from the
    files as they are now and everything else from the scan: two files that had swapped names since put each other's picture under the
    codes, also under scores given before, and nothing said so."""
    scanned = {s["local_path"]: s["file_sha256"] for s in images if s.get("file_sha256")}
    log(f"Checking {plural(len(scanned), 'image file')} ({_size(sum(Path(p).stat().st_size for p in scanned))}) against the last Scan data...")

    def same(path):
        try:
            return R.sha256(path) == scanned[path]
        except OSError:
            return True                     # the build says which file it cannot read
    with ThreadPoolExecutor(4) as pool:
        return all(list(pool.map(same, scanned)))


def last_built(project):
    """The minute of the last build of every image, from log.md, "" when it has none."""
    f = project / "log.md"
    return max(re.findall(r"^## (\d{4}-\d\d-\d\d \d\d:\d\d) prepare\s*$", f.read_text(encoding="utf-8"), re.M) if f.is_file() else [], default="")


def built_from(project, code, img):
    """Whether this code's picture, on which all work of the project was done, is this image: the last build was before the first score."""
    from .files import score_history
    first = min((local_time(r["saved"]) for r in score_history(project) if r.get("saved")), default="")
    if not (last_built(project) < first if first else not worked_on(project)):
        return False
    try:
        picture = M.unpack16(np.array(Image.open(project / "blind" / code / "mip.png")))
        return np.array_equal(R.read(img, R.pick(img["channel_roles"], "MARKER")).max(0), picture)
    except Exception:       # no such picture, channel or file: not known to be it
        return False


def other_pictures(project, new, key):
    """The codes whose picture is another image in the build under way (its folder: new) than in the one there is. The files are the ones that
    were scanned, so the last build was made from others."""
    out = []
    for d in sorted(new.iterdir()):
        was = project / "blind" / d.name
        if not (was / "mip.png").is_file() or (was / "mip.png").read_bytes() == (d / "mip.png").read_bytes():
            continue
        planes = [json.loads((x / "meta.json").read_text(encoding="utf-8"))["n_z"] for x in (was, d)]
        if planes[0] != planes[1] and str(planes[0]) == key.get(d.name, {}).get("n_z"):
            continue                        # a newer version reads more planes of the same image
        if not np.array_equal(np.array(Image.open(was / "mip.png")), np.array(Image.open(d / "mip.png"))):
            out.append(d.name)
    return out


def aside_stamp(project):
    """The time in the names of what is set aside, a second later while something set aside has that name: a second build within the
    same second could not make its folder, and was refused."""
    now = dt.datetime.now()
    while any((project / f"{where}superseded_{now:%Y%m%d_%H%M%S}{end}").exists() for where, end in (("key/", ""), ("scoring_drafts/", ".json"))):
        now += dt.timedelta(seconds=1)
    return f"{now:%Y%m%d_%H%M%S}"


def other_picture_lines(project, codes, added):
    """The Build log's line about these codes, after note_other_image has kept what was made on their other picture. Unsaved answers of all
    images are set aside: which code has none any more would tell a scorer which these are. added: {code: when it was added}."""
    built, worked, drafts = last_built(project), worked_on(project), project / "scoring_drafts" / "drafts.json"
    when = lambda c: max(built, f"{a[:4]}-{a[4:6]}-{a[6:8]} {a[9:11]}:{a[11:13]}" if (a := added.get(c)) else "")
    note_other_image(project, {c: when(c) for c in codes})
    if drafts.is_file():
        drafts.replace(drafts.with_name(f"superseded_{aside_stamp(project)}.json"))
    n = len(codes)
    return [f"Warning: {plural(n, 'coded image')} show{'' if n != 1 else 's'} another picture now. The last build ({built or 'no date'}) was made from "
            "image files that had swapped names since the scan, or were others." + (
                " Score and outline every image again that was scored or outlined since the first build from such files, also one with answers that were "
                "not saved. Unblinding names only what was scored since the last build, and outlines made on another picture: if there were more such "
                "builds, compare the times (scoring/scores.csv has that of each score, log.md that of each build)." if worked else "")]


SCANNED_FILE = "scanned_files.csv"        # in outputs: what tells the image files apart without reading them, as Scan data saw them


def file_marks(s):
    """Of a file's stat: its size, its full date, and its own number on the drive ("" when the drive has none)."""
    return {"size": str(s.st_size), "modified": str(s.st_mtime_ns), "file_id": f"{s.st_dev}:{s.st_ino}" if s.st_ino else ""}


def unmoved(project, images, log):
    """as_scanned for the first build, right after the scan, without reading every file again. Files that swapped names have each other's date,
    or, when a program gave them all one date, each other's number on the drive. In a project that was copied every number is new, and that
    is no change. After a scan by a version up to 1.30.1, which kept none of this, the checksums tell it."""
    f = project / "outputs" / SCANNED_FILE
    was, now = {r["local_path"]: r for r in read_csv(f)} if f.is_file() else {}, {}
    for path in {s["local_path"] for s in images}:
        if path not in was:
            return as_scanned(images, log)
        try:
            now[path] = file_marks(Path(path).stat())
        except OSError:
            continue                        # the build says which file it cannot read
    numbers = {was[p]["file_id"] for p in now} - {""}
    return all((m["size"], m["modified"]) == (was[p]["size"], was[p]["modified"]) and (m["file_id"] == was[p]["file_id"] or m["file_id"] not in numbers)
               for p, m in now.items())


def missing_files(images):
    """The image files of these records that cannot be found (a drive not connected, a folder moved)."""
    return sorted({s["local_path"] for s in images if not Path(s["local_path"]).is_file()})


def _codes_in_use(project, prefix):
    """Codes that the key may not list but that are taken: those with a saved score or outlines.
    An Add new images that failed in 1.26.12 or earlier could leave coded images in blind/ with no key row;
    they could be scored. A new image must never get such a code (1.26.16, found by review). A folder
    left that way with nothing saved for it is removed when its code is given out."""
    import json
    import re
    taken = set()
    for name in ("scores.json", "rois.json"):
        try:
            taken |= set(json.loads((project / "scoring" / name).read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            pass
    return [c for c in taken if re.fullmatch(re.escape(prefix) + r"\d+", str(c))]


def assign_codes(project, images, reassign, add=False, cfg=None, later=None, undo=None):
    """Random codes. An existing key is reused so codes never change while scoring.
    add: images not yet in the key get new codes after the highest existing one, shuffled
    among themselves with a new seed; existing codes are kept. Returns the images to render,
    with hidden repeats (records with "_orig", the image they repeat) after the images.
    later: a list that collects what this would change in the project (the old key set aside, the new
    seed, drafts set aside) as calls to make once the images are rendered, so a build that fails midway
    leaves the key as it was. Without it they are made here, as before."""
    do = later.append if later is not None else (lambda f: f())
    key_dir = project / "key"
    key_path = key_dir / "key.csv"
    if not key_path.exists():
        # 1.26.3: the key is the only link between codes and images. Without it a build would assign new
        # codes, and the saved scores (or a second scorer's package) would then belong to other images.
        if _has_files(project / "scoring"):
            raise SystemExit("Scores are saved for this blind set, but its key is not in the key folder. Put "
                             "key.csv back in the project's key folder, then build again. Building without it "
                             "would give the images new codes, and the saved scores would belong to other images.")
        if _has_files(project / "scorers"):
            raise SystemExit("A second-scorer package was made from this blind set, but its key is not in the key "
                             "folder. Put key.csv back in the project's key folder, then build again.")
    key_dir.mkdir(exist_ok=True)
    ident = lambda s: (s["local_path"], s["location_in_file"])
    if add:
        if not key_path.exists():
            raise SystemExit("There is no existing key to add images to. Run prepare without --add-new-images.")
        all_codes = [r["code"] for r in read_csv(key_path)]
        old = {(r["local_path"], r["location_in_file"]): r["code"] for r in read_csv(key_path)
               if not r.get("repeat_of")}
        dropped = set(old) - {ident(s) for s in images}
        if dropped:
            raise SystemExit(f"{len(dropped)} image(s) in the existing key no longer pass the inclusion rules or "
                             "are missing. Adding images never removes coded images; restore them or the rules.")
        new = [s for s in images if ident(s) not in old]
        if not new:
            # 1.26.16: an Add new images that was cut off after it wrote the key (the computer shut down)
            lost = [c for c in all_codes if not (project / "blind" / c).is_dir()]
            if lost:
                raise SystemExit(f"{len(lost)} code{'s' if len(lost) != 1 else ''} in the key {'have' if len(lost) != 1 else 'has'} "
                                 "no images in the blind folder: an earlier Add new images was cut off. Choose "
                                 "Rebuild, keeping the current codes, to make them.")
            raise SystemExit("No new images: every included image already has a code.")
        for s in images:
            s["code"] = old.get(ident(s))
        seed = secrets.randbits(32)
        stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        do(lambda: (key_dir / f"seed_added_{stamp}.txt").write_text(f"{seed}\n"))
        random.Random(seed).shuffle(new)
        prefix, width = all_codes[0][0], len(all_codes[0]) - 1
        start = max(int(c[1:]) for c in all_codes + _codes_in_use(project, prefix)) + 1
        for n, s in enumerate(new, start=start):
            s["code"] = f"{prefix}{n:0{width}d}"
            s["added_on"] = stamp
        return new
    if key_path.exists() and not reassign:
        rows = read_csv(key_path)
        old = {(r["local_path"], r["location_in_file"]): r["code"] for r in rows if not r.get("repeat_of")}
        if set(old) != {ident(s) for s in images}:
            raise SystemExit("The included images differ from the existing key, so codes would change.\n"
                             "If nothing has been scored yet, run prepare again with --reassign-codes.\n"
                             "If scoring has started, add the new images with --add-new-images "
                             "(existing codes are kept).")
        for s in images:
            s["code"] = old[ident(s)]
        # Hidden repeats already in the key keep their codes, whatever the setting says now.
        by_code = {s["code"]: s for s in images}
        repeats = [{**by_code[r["repeat_of"]], "code": r["code"], "_orig": by_code[r["repeat_of"]]}
                   for r in rows if r.get("repeat_of")]
        return list(images) + repeats
    scoring = project / "scoring"
    if reassign and scoring.exists() and any(scoring.iterdir()):
        raise SystemExit("scoring/ already has saved scores. Refusing to reassign codes.")
    from .scorers import scorer_ids
    if reassign and key_path.exists() and scorer_ids(project):
        # their scores name these codes and are checked against these images: with new ones they could not be imported
        raise SystemExit("Nothing was changed. A second scorer has a package of this blind set, and their scores can only come back "
                         "to these codes. Use Add new images: the codes there are stay as they are. (If the package will never "
                         f"be used, move {', '.join('scorers/' + s for s in scorer_ids(project))} out of the project first.)")
    stamp = aside_stamp(project)

    def set_aside():
        if key_path.exists():
            old_dir = key_dir / f"superseded_{stamp}"
            old_dir.mkdir()
            for f in ("key.csv", "seed.txt", "settings_groups.csv", "coded_on.txt", CHANNELS_FILE):
                if (key_dir / f).exists():
                    (key_dir / f).rename(old_dir / f)
        # Unsaved answers belong to the old codes; with new codes they would open on other images.
        drafts = project / "scoring_drafts" / "drafts.json"
        if drafts.exists():
            drafts.rename(drafts.with_name(f"superseded_{stamp}.json"))
    def put_back():
        """Undo set_aside and the new seed, when the new images could not be put in place."""
        old_dir = key_dir / f"superseded_{stamp}"
        (key_dir / "seed.txt").unlink(missing_ok=True)
        (key_dir / "coded_on.txt").unlink(missing_ok=True)
        if old_dir.is_dir():
            for f in ("key.csv", "seed.txt", "settings_groups.csv", "coded_on.txt", CHANNELS_FILE):
                if (old_dir / f).exists():
                    (old_dir / f).replace(key_dir / f)
            if not any(old_dir.iterdir()):
                old_dir.rmdir()
        drafts = project / "scoring_drafts" / "drafts.json"
        aside = drafts.with_name(f"superseded_{stamp}.json")
        if aside.exists() and not drafts.exists():
            aside.rename(drafts)
    do(set_aside)
    if undo is not None:
        undo.append(put_back)
    seed = secrets.randbits(32)
    do(lambda: (key_dir / "seed.txt").write_text(f"{seed}\n"))
    # 1.26.21: the day the codes were assigned, for the Methods draft. It was the seed file's modified time
    # only, which a copy to another disk or a restore from a backup can reset (found on a copy of a real
    # project: the draft gave the day of the copy)
    do(lambda: (key_dir / "coded_on.txt").write_text(f"{dt.date.today():%Y-%m-%d}\n"))
    fraction = C.repeat_fraction(cfg) if cfg else 0
    if not fraction:
        order = list(range(len(images)))
        random.Random(seed).shuffle(order)
        width = max(4, len(str(len(images))))
        for n, k in enumerate(order, start=1):
            images[k]["code"] = f"W{n:0{width}d}"
        return list(images)
    rng = random.Random(seed)
    repeats = [{**s, "_orig": s} for s in pick_repeats(images, fraction, rng)]
    order, gap = spaced_order(images, repeats, rng)
    for r in repeats:
        r["_gap"] = gap
    width = max(4, len(str(len(order))))
    for n, s in enumerate(order, start=1):
        s["code"] = f"W{n:0{width}d}"
    return list(images) + repeats


INTERACTION_LOG = "Interaction test set before scoring: "     # written by wormscore 0.3 to 0.4
PLAN_LOG = "Analysis plan set before scoring: "


def interaction_log_lines(cfg, project=None):
    """The analysis plan (tests, definitions, direction, comparisons), recorded so unblinding can
    check that it was chosen before scoring. No plan is recorded as "{}" once log.md holds an earlier
    plan, so a plan cleared before scoring is not read as deleted after it; a project that never had a
    plan records nothing, as before."""
    from .analysis import ref_log_lines, weights_log_lines
    plan = C.analysis_plan(cfg)
    log_path = Path(project) / "log.md" if project else None
    had = bool(log_path and log_path.is_file() and f"\n- {PLAN_LOG}" in log_path.read_text(encoding="utf-8"))
    # 1.15.0: the reference genotype too, which decides which pairs are tested
    return ([PLAN_LOG + json.dumps(plan, sort_keys=True)] if plan or had else []) + ref_log_lines(cfg) \
        + weights_log_lines(cfg)


def identity_log_lines(cfg):
    """What the identity channel did, for log.md (nothing when none is configured)."""
    ident = cfg.get("identity")
    if not ident:
        return []
    extra = cfg.get("identity_extra") or []
    more = ([f"Other identity channels, shown with it and never measured: {', '.join(x['label'] for x in extra)}, "
             "each scaled per image like the identity channel."] if extra else [])
    lo, hi = cfg["display"]["identity_contrast_percentiles"]
    where = (f"found on the {ident['label']} identity channel (median-filtered maximum projection) and the "
             f"{cfg['marker']['label']} reporter measured in those regions" if ident["spots_from"] == "identity"
             else f"found on the {cfg['marker']['label']} reporter, as without an identity channel")
    return [f"Identity channel: {ident['label']}, shown during scoring for finding cells, never measured; displayed "
            f"per image from the {lo}th to the {hi}th percentile of its maximum projection, so its brightness "
            f"cannot hint at the genotype. Suggested cells {where}. Images without it: "
            f"{'left out (identity.required)' if ident['required'] else 'kept, scored on the reporter alone'}."] + more


def saturation_for(img, cfg):
    return cfg["saturation_value"].get(img["system"], 2 ** img["bits"] - 1)


def measuring_px(s, exact=True):
    """The pixel size measurements use: the file's own (1.29.1), or the one rounded to 4 decimals for a blind set
    built before, and for an inventory that does not have the other."""
    return float(s.get("pixel_um_exact") or s["pixel_um"]) if exact else s["pixel_um"]


def read_for_viewer(s, cfg, corr=None, grainy=True):
    """Read one image and make what the viewer shows and measures: the marker stack (raw and
    median-filtered), its projection, brightfield, the identity channel and the suggested cells.
    Build blind set saves these as the coded image; Browse images shows them without saving.
    corr: the project's flat-field correction (1.21.0), applied to the marker stack before anything
    else, or None (the stack as recorded, as before).
    grainy: False for a blind set built before 1.29.1 (blind_set_marks), whose suggestions stay as they are."""
    mc, ident = cfg["measurement"], cfg.get("identity")
    raw = R.read(s, s["marker_channel"])
    sat_mask = None
    if corr is not None:
        # pixels at the detector's maximum, found before correction (corrected values can be above or below it)
        sat_mask = (raw >= saturation_for(s, cfg)).any(0)
        raw, clipped = corr.apply_with_clipped(raw, s)
        sat_mask |= clipped           # above what the coded image can hold: counted as saturated too
    filt = M.median_filter_stack(raw, mc["median_filter_px"])
    mip = raw.max(0)
    bf = M.brightfield_plane(R.read(s, s["bf_channel"]), cfg) if s["bf_channel"] is not None else None
    # Identity channel: shown for display only (8-bit, scaled per image), and, with spots_from
    # "identity", the place where suggested cells are found. The reporter is then measured in
    # those regions, so a dim or missing reporter cell is still found and measured.
    spot_mip = filt.max(0)
    has_identity = ident is not None and s.get("identity_channel") is not None
    id_planes = id_mip = None
    if has_identity:
        iraw = R.read(s, s["identity_channel"])
        if iraw.shape != raw.shape:
            raise SystemExit(f"{s['relative_path']} {s['location_in_file']}: the {ident['label']} identity channel "
                             f"has shape {iraw.shape}, the marker {raw.shape}.")
        id_planes, id_mip = M.identity_display(iraw, cfg)
        if ident["spots_from"] == "identity":
            spot_mip = M.median_filter_stack(iraw, mc["median_filter_px"]).max(0)
        del iraw
    # Extra identity channels (1.23.0, for example NeuroPAL): shown only, each scaled per image like the
    # identity channel, never measured and never used to find cells. None where an image lacks one.
    extra = []
    for k, _ in enumerate(cfg.get("identity_extra") or []):
        ci = (s.get("identity_extra_channels") or [None] * 3)[k]
        if ci is None:
            extra.append(None)
            continue
        xraw = R.read(s, ci)
        if xraw.shape != raw.shape:
            raise SystemExit(f"{s['relative_path']} {s['location_in_file']}: the {cfg['identity_extra'][k]['label']} "
                             f"channel has shape {xraw.shape}, the marker {raw.shape}.")
        extra.append(M.identity_display(xraw, cfg))
        del xraw
    cands = M.candidate_spots(spot_mip, measuring_px(s, grainy), cfg, grainy)
    return {"raw": raw, "filt": filt, "mip": mip, "bf": bf, "has_identity": has_identity,
            "id_planes": id_planes, "id_mip": id_mip, "cands": cands, "sat_mask": sat_mask, "extra": extra}


def viewer_images(v):
    """The image files the viewer reads for one image, from what read_for_viewer returned: (name, a function
    that returns the pixels) for each, so a packed plane is in memory only while it is being encoded."""
    raw = v["raw"]
    out = []
    if v["sat_mask"] is not None:
        out.append(("saturated.png", lambda: v["sat_mask"].astype(np.uint8) * 255))
    out += [(f"planes/z{z:02d}.png", lambda z=z: M.pack16(raw[z])) for z in range(raw.shape[0])]
    out.append(("mip.png", lambda: M.pack16(v["mip"])))
    if v["bf"] is not None:
        out.append(("brightfield.png", lambda: v["bf"]))
    if v["has_identity"]:
        out += [(f"identity/z{z:02d}.png", lambda z=z: v["id_planes"][z]) for z in range(v["id_planes"].shape[0])]
        out.append(("identity_mip.png", lambda: v["id_mip"]))
    for k, x in enumerate(v["extra"], start=2):     # only in projects with extra identity channels
        if x is not None:
            out += [(f"identity{k}/z{z:02d}.png", lambda x=x, z=z: x[0][z]) for z in range(x[0].shape[0])]
            out.append((f"identity{k}_mip.png", lambda x=x: x[1]))
    return out


PNG_THREADS = min(8, os.cpu_count() or 1)


def encode_images(images, put):
    """put(name, picture) for each of viewer_images, several at a time on threads; returns what put
    returned, in the order given. Build blind set saves each picture as a PNG file, Browse images keeps
    the PNG's bytes. Each file is encoded exactly as it was one at a time (the same Pillow call, so the
    same bytes: a test compares them); only the waiting is shared, as Pillow's PNG encoder leaves the
    other threads free to run. On a 2048 x 2048 x 50 stack the planes took about 30 s of a build one at
    a time. An error (a full disk) is raised here once the files being written have ended, and no more
    are started."""
    Image.preinit()                 # Pillow's file formats, registered once before the threads start
    failed = threading.Event()

    def one(name, make):
        if failed.is_set():         # another file failed: start no more (a full disk)
            return None
        try:
            return put(name, Image.fromarray(make()))
        except BaseException:
            failed.set()
            raise

    pool = ThreadPoolExecutor(max_workers=PNG_THREADS)
    try:
        jobs = [pool.submit(one, *job) for job in images]
        for job in jobs:            # wait for all, then raise the first error in the order given
            exc = job.exception()
            if exc is not None:
                raise exc
        return [job.result() for job in jobs]
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


# 1.26.22: which channel of its file each coded image was built from (key/channels.csv; rescan.channel_record).
# A newer reading could name another channel the reporter (or the identity channel or brightfield); the Build
# card then says so before a rebuild (rescan.scan_changes), and the Build log names the codes it changes. In
# key/, not in key.csv, so merged.csv and every other table stay as before. A project built before 1.26.22 has
# no record until its next full build (adding images does not start one: it would cover only the new ones).


CHANNELS_CHANGED = "channels_changed.csv"


def channel_codes(ch, todo):
    """The coded images this rebuild builds from other channels (rescan.scan_changes' channel lines, with or
    without a record), among the images it builds."""
    built = {s["code"] for s in todo}
    return sorted({c for cs in (ch.get("channel_codes") or {}).values() for c in cs} & built)


def other_reporter_lines(project, codes, was, now_on, blind):
    """The Build log's lines about scores and outlines that were made while these images had another reporter channel, named was
    (rescan.note_other_reporter, which keeps them): the calls and the brightness stay in every table as they were, and nothing said so.
    blind: whether the project was scored blind when the build began. Then only that, whatever was scored or outlined: images that changed
    before, or change now, are those of one microscope, and a number, a channel's name or no line would tell which scored ones are among them."""
    scored, outlined = note_other_reporter(project, codes, was, now_on)
    if blind:
        return ["Warning: what was already scored or outlined stays on the reporter it was made on until it is scored, or its outlines saved, "
                "again; unblinding says which images these are."] if worked_on(project) else []
    before = "the reporter before this build"
    return [f"Warning: {plural(n, 'image')} {'were' if n != 1 else 'was'} scored while {name} was shown, {before}. That stays so until "
            f"{'they are' if n != 1 else 'it is'} scored again; unblinding says which." for name, n in sorted(scored.items())] + [
            f"Warning: the outlines of {plural(n, 'image')} were measured on {name}, {before}. They stay so until they are saved again; "
            "unblinding says which." for name, n in sorted(outlined.items())]


def other_reporter(project, changes, todo, repeats=()):
    """(coded images, with their hidden repeats, this rebuild gives another reporter channel; the reporter's name in the
    build before; its names from this one on)."""
    f, codes = project / "key" / CHANNELS_FILE, set(channel_codes(changes, todo))
    rec = {r["code"]: r for r in read_csv(f)} if codes and f.is_file() else {}

    def reporter(r):
        names, k = (r.get("channel_names") or "").split("/"), str(r.get("marker_channel") or "")
        return names[int(k)] if k.isdigit() and int(k) < len(names) and names[int(k)] else k
    now_is = {s["code"]: reporter(channel_record(s)) for s in todo if s["code"] in codes and s["code"] in rec}
    moved = sorted(c for c, name in now_is.items() if reporter(rec[c]) != name)
    from .methods import built_markers
    cfg = C.load(project)
    used = built_markers(project, cfg)[1]
    now_on = {*(now_is[c] for c in moved), *([cfg["marker"]["label"]] if used else [])}
    moved += sorted(r["code"] for r in repeats if r["_orig"]["code"] in moved)
    return moved, (used[0] if used else reporter(rec[moved[0]]) if moved else ""), now_on


def channel_warning(ch, todo):
    """The Build log line about the coded images this rebuild builds from other channels: their number only.
    Review of 1.26.31: it named the codes in log.md, which the scorer can read; a reading changes for one file
    format, so the codes it names are the images of one microscope, which can stand for a genotype. The codes
    go to key/channels_changed.csv instead."""
    n = len(channel_codes(ch, todo))
    if not n:
        return []
    return [f"Warning: {n} coded image{'s are' if n != 1 else ' is'} built from other channels than before, as Scan data "
            f"now reads {'them' if n != 1 else 'it'} (codes in key/{CHANNELS_CHANGED}, kept from the scorer). "
            f"{'Those already scored look' if n != 1 else 'If it was already scored, it looks'} different now."]


BUILDING = "blind_building"     # the coded images of a build under way; moved into blind/ when all are made
PREVIOUS = "blind_previous"     # the blind set a rebuild replaces, for the moment of the exchange


def tidy_unfinished_build(project, log=lambda *a: None):
    """What a build that was cut off left behind (the computer shut down, the app was closed): its
    unfinished images are removed, and a blind set caught in the moment of the exchange is put back."""
    building, previous, blind = project / BUILDING, project / PREVIOUS, project / "blind"
    if previous.is_dir():
        if blind.is_dir():
            shutil.rmtree(previous, ignore_errors=True)     # the exchange was made; only the old copy was left
        else:
            previous.rename(blind)
            log("An earlier build did not finish. The blind set it was replacing is back in place.")
    if building.is_dir():
        shutil.rmtree(building)
        log("An earlier build did not finish. Its unfinished images were removed.")


def _check_space(project, n_images, log):
    """1.26.28: a build makes its coded images next to the blind set before they take its place, so it needs
    room for them. A full drive stopped it only when it ran out, possibly after half an hour (the blind set,
    key and scores stay as they were). With a blind set already there, the size of up to 20 of its coded
    images gives an estimate of the room the images to make need; with less free than that the build says
    so at once and goes on (warn, don't block: the estimate can be off, e.g. when added images are smaller,
    and a build that runs out leaves everything as it was). Found by review: it first stopped the build."""
    import itertools
    try:
        blind = project / "blind"
        if not blind.is_dir() or not n_images:
            return
        codes = list(itertools.islice((e for e in os.scandir(blind) if e.is_dir()), 20))
        if not codes:
            return

        def size(path):
            total = 0
            for e in os.scandir(path):
                total += size(e.path) if e.is_dir(follow_symlinks=False) else e.stat().st_size
            return total
        need = sum(size(e.path) for e in codes) / len(codes) * n_images
        free = shutil.disk_usage(project).free
    except OSError:
        return                    # a drive that cannot say: the build goes on as before
    if free < need:
        gb = _size
        log(f"Warning: the coded images may need about {gb(need)} and the project's drive has {gb(free)} free. "
            "If the build runs out of space, it stops and leaves the blind set, key and scores as they were.")


def _rename(src, dst, tries=10):
    """One rename of a whole folder. On Windows a virus scanner can hold a file for a moment."""
    import time
    for n in range(tries):
        try:
            return src.rename(dst)
        except PermissionError:
            if n == tries - 1:
                raise
            time.sleep(0.3)


def _stopped(exc, run, add):
    """What to tell the user when a build fails after it began to make the coded images. The file is not
    named: next to the progress lines it would show which image a code is. Scan data names it."""
    if isinstance(exc, OSError) and exc.strerror:
        why = exc.strerror
    else:
        why = type(exc).__name__ if isinstance(exc, Exception) else str(exc)
    name = getattr(exc, "filename", None)
    if run["phase"] == "saving":
        return (f"The build stopped while its results were being saved ({why}). Close other programs that have the "
                "project's files open, then build again.")
    kept = ("No image was added: the blind set, key and scores are as they were." if add else
            "The blind set, key and scores are as they were." if run["had_blind"] else "No blind set was made.")
    if run["phase"] == "exchange":
        return (f"The build did not finish: the new coded images could not be put in place ({why}). {kept} Close "
                "other programs that have the project's files open, then build again.")
    if isinstance(exc, SystemExit):
        return f"{why} {kept}"
    if name and (BUILDING in Path(str(name)).parts or getattr(exc, "errno", None) == 28):
        return (f"The build did not finish: the coded images could not be written ({why}). {kept} Check the free "
                "space on the project's drive, then build again.")
    return (f"The build did not finish: an image could not be read ({why}). {kept} Scan data again to see which "
            "file, then build again.")



def by_system(counts):
    """Images per microscope for the step's message: "Zeiss LSM 880: 4, Leica SP8: 2" (log.md keeps the dict)."""
    return ", ".join(f"{k or 'unknown microscope'}: {v}" for k, v in counts.items())

def prepare(project, reassign=False, add=False, log=print):
    """Build the blind set. add=True codes and renders only images not yet in the key, keeping
    every existing code, image, settings-group letter and display range.

    The coded images are made in blind_building/ and take the place of blind/ in one step when all are
    made; the key and the tables are written after that. A build that fails midway (a file that cannot
    be read, a full disk) used to leave a rebuilt project with part of its coded images, or an added
    batch that could not be added again; it now leaves the blind set, the key and the scores as they
    were, and says so. There is no resume: a failed build is run again from the start."""
    project = Path(project)
    run = {"phase": "", "had_blind": (project / "blind").is_dir()}
    try:
        return _build(project, reassign, add, log, run)
    except BaseException as exc:
        if run["phase"] in ("", "done"):
            raise                     # stopped by a check before anything was made: as before
        if run["phase"] in ("making", "exchange"):
            shutil.rmtree(project / BUILDING, ignore_errors=True)
        if isinstance(exc, (Exception, SystemExit)):
            raise SystemExit(_stopped(exc, run, add)) from exc
        raise


def blind_set_marks(project):
    """{"centre", "faint", "grainy"}: whether the blind set was built with the outline rule by pixel centres, the
    Extra bright range (1.29.0), and the second try for grainy cells with the exact pixel size (1.29.1). One built before
    them has none, and keeps it so while its codes are kept: scores and outlines already saved then stay
    comparable with the ones still to come."""
    for f in sorted((Path(project) / "blind").glob("*/meta.json")):
        meta = json.loads(f.read_text(encoding="utf-8"))
        return {"centre": bool(meta.get("outline_rule")), "faint": "faint_range" in meta,
                "grainy": bool(meta.get("spot_rule"))}
    f = Path(project) / "outputs" / "display_ranges.csv"          # blind/ is gone: the table says which it was
    rows = read_csv(f) if f.is_file() else []
    new = any(r.get("faint_high") for r in rows)
    return {"centre": new, "faint": new, "grainy": any(r.get("spot_rule") for r in rows)}


def _build(project, reassign, add, log, run):
    if add and reassign:
        raise SystemExit("Use either --add-new-images or --reassign-codes, not both.")
    from .scorers import refuse_in_package
    refuse_in_package(project, "Building the blind set")
    cfg = C.load(project)
    C.check(cfg)
    tidy_unfinished_build(project, log)
    if not add and not reassign and replaced_images(project):
        # a score, an outline and an unsaved answer belong to the picture they were made on
        codes = [r["code"] for r in replaced_images(project)]
        held = held_by(project, codes)
        if held:
            raise SystemExit(f"Nothing was changed. The files of {plural(len(codes), 'coded image')} hold other images now than "
                             f"when they were coded, or have other names, and {held}. A rebuild could put another picture under a saved "
                             f"score or outline. {PUT_BACK} Until then you can go on scoring: the coded images are as they were.")
    marks = {"centre": True, "faint": True, "grainy": True} if reassign or not (project / "key" / "key.csv").is_file() \
        else blind_set_marks(project)
    images, excluded = [], []
    # 1.26.23: a coded image is not left out for its magnification when the codes are kept
    # (inclusion.include_reason); a rebuild with new codes applies the minimum to every image
    key_file = project / "key" / "key.csv"
    coded = set() if reassign or not key_file.is_file() else {
        (r["local_path"], r["location_in_file"]) for r in read_csv(key_file) if not r.get("repeat_of")}
    # images added to a blind set have the last codes, so what the log tells of them it tells of a code: no name of a genotype, a
    # microscope or an imaging day, and no number that went up with them. The same for a rebuild that keeps their codes
    later = add or (not reassign and key_file.is_file() and scored_blind(project) and any(r.get("added_on") for r in read_csv(key_file)))
    kept = ruled = 0
    for img in load_images(project):
        mine = (img["local_path"], img["location_in_file"]) in coded
        reason = include_reason(img, cfg, mine)
        # each counted on its own: an image can be both (found by review)
        if not reason and mine and C.exclude_rule_for(cfg, img["source"], img["relative_path"]):
            ruled += 1
        if not reason and mine and below_minimum(img["objective"], cfg):
            kept += 1
        if reason:
            excluded.append({k: img[k] for k in ("system", "genotype", "original_path", "local_path",
                                                  "location_in_file")} | {"reason": reason})
        else:
            images.append(img)
    images, copies = drop_identical(images, cfg, coded)
    excluded += copies
    if add:           # the picture of a replaced file, kept under another name, has a code: with a second one the animal counted twice
        made_from = {r["coded_pixel_sha256"] for r in replaced_images(project)} - {""}
        again = [s for s in images if (s["local_path"], s["location_in_file"]) not in coded and s.get("pixel_sha256") in made_from]
        excluded += [{k: s[k] for k in ("system", "genotype", "original_path", "local_path", "location_in_file")}
                     | {"reason": "identical pixels to an image that has a code (its file was replaced since)"} for s in again]
        images = [s for s in images if s not in again]
    write_csv(project / "outputs" / "excluded.csv", excluded or [{"reason": "none excluded"}])
    if kept:
        log(f"Warning: {kept} coded image{'s are' if kept != 1 else ' is'} kept although {'their' if kept != 1 else 'its'} "
            f"objective is below the minimum ({cfg['inclusion']['min_objective_magnification']}x): the minimum decides "
            f"which images are coded, and a rebuild with new codes applies it.")
    if ruled and scored_blind(project):       # no number: it told whether an added image was one the rule fits
        log("Warning: some coded images match an exclusion rule added after they were coded. They stay in the blind set; "
            "unblinding leaves them out and lists them. Before scoring begins, a rebuild with new codes leaves them out of "
            "the blind set.")
    elif ruled:
        log(f"Warning: {ruled} coded image{'s match' if ruled != 1 else ' matches'} an exclusion rule added after "
            f"{'they were' if ruled != 1 else 'it was'} coded. {'They stay' if ruled != 1 else 'It stays'} in the blind set; "
            f"unblinding leaves {'them' if ruled != 1 else 'it'} out and lists {'them' if ruled != 1 else 'it'}. "
            f"Before scoring begins, a rebuild with new codes leaves {'them' if ruled != 1 else 'it'} out of the blind set.")
    if not images:
        raise SystemExit("No images passed the inclusion rules. See outputs/excluded.csv.")
    # only the images this run renders: when adding, coded images keep the planes they were scored on
    coded = {(r["local_path"], r["location_in_file"]) for r in read_csv(project / "key" / "key.csv")} \
        if add and (project / "key" / "key.csv").is_file() else set()
    render = [s for s in images if (s["local_path"], s["location_in_file"]) not in coded]
    # 1.26.3: checked before anything is written. A rebuild deletes blind/ first, so with the image drive
    # not connected it used to leave a project that was being scored without its coded images.
    gone = missing_files(render)
    if gone:
        raise SystemExit(f"{len(gone)} image file{'s' if len(gone) != 1 else ''} cannot be found, for example "
                         f"{gone[0]}. The blind set was not changed. Connect the drive, or correct the folder in Project "
                         "settings, then build again.")
    if not (as_scanned(render, log) if key_file.is_file() else unmoved(project, render, log)):
        raise SystemExit("No build was made: image files were changed, or swapped names, since the last Scan data. Scan data again, then "
                         + ("read the Build step." if key_file.is_file() else "build."))
    _check_space(project, len(render), log)
    from . import flatfield as FF
    corr = FF.load(project, cfg)          # None unless the project turned the correction on (1.21.0)
    # A rebuild that keeps the codes once scoring has begun (or a second-scorer package exists) leaves
    # every coded image corrected as key.csv records it: slide images added since are used only for
    # images added after them. It used to correct every image again with all sessions, so images already
    # scored changed without a word. What cannot be kept (the setting or the measurements changed by hand)
    # is built as the setting now says, with a warning here and in log.md.
    ff_lines, ff_fixed = [], False
    key_file = project / "key" / "key.csv"
    if not add and not reassign and key_file.is_file() and FF.lock_reason(project):
        old_rows = [r for r in read_csv(key_file) if not r.get("repeat_of")]
        if corr is not None:
            ff_fixed = True
            ff_lines = FF.keep_lines(*corr.keep_coded(images, old_rows), named=not later)
        else:
            ff_lines = FF.keep_lines(0, sum(1 for r in old_rows if (r.get("flat_field") or "not corrected")
                                            .startswith("not corrected") is False), named=not later, on=False)
    if corr is not None:
        # never stops the build: images without their own session's slide images use another's, or are
        # used as recorded, each with a warning here, in log.md and in key.csv (column flat_field)
        ff_lines = corr.warnings(render, fixed=ff_fixed, named=not later) + ff_lines
    for line in ff_lines:
        log(line)

    # 1.26.4: a genotype named in the analysis settings that no included image has (a typing mistake in
    # config.json) used to show only at unblinding, as "no comparison possible"
    un = cfg["unblinding"]
    named = {un["reference_genotype"]} | {g for c in un["comparisons"] for g in c} \
        | {un["interaction"].get(k) for k in ("single_a", "single_b", "double")}
    have = {s["genotype"] for s in images}
    plan_lines = [f"Warning: the analysis settings name the genotype {g!r}, which no included image has (genotypes "
                  f"here: {', '.join(sorted(have))}). Tests with it cannot run. Correct it in Project settings "
                  "before scoring." for g in sorted(x for x in named if x and x not in have) if not later]
    for line in plan_lines:
        log(line)

    # 1.26.8: included images that Scan data flagged as read only in part, or with a placeholder pixel size
    for what, text in ((R.FIRST_ONLY, "have a dimension wormscore does not use (a tile scan, a lambda scan): only its "
                        "first entry is in the blind set. To score the others, export each as its own image."),
                       (R.NOT_CALIBRATED, "have no pixel size in the file and are read as 1 um per pixel, so the display "
                        "scale and the suggested cells are not reliable. Calibrate them in NIS-Elements and scan again.")):
        n = sum(what in str(s.get("flags") or "") for s in images)
        if n:
            plan_lines.append(f"Warning: {'some' if later else n} image{'s' if n != 1 or later else ''} {text}")
            log(plan_lines[-1])

    groups = same_field_groups(images, cfg["inclusion"]["same_field_tolerance_um"])
    for s in images:
        s["field_group"] = groups[id(s)]
    for g in set(groups.values()):
        members = [s for s in images if s["field_group"] == g]
        primary = max(members, key=lambda s: (s["n_z"], s["location_in_file"]))
        for s in members:
            s["counted_by_default"] = s is primary

    combos = sorted({(s["system"], s["settings"]) for s in images})
    letters = {}
    if add and (project / "key" / "settings_groups.csv").exists():
        letters = {(r["system"], r["settings"]): r["settings_group"]
                   for r in read_csv(project / "key" / "settings_groups.csv")}
        # 1.26.13: settings that a new scan only words differently (a Leica detector named as the file names
        # it) are the group they were, so added images join the coded images taken at the same settings.
        # The letter moves to the new wording; an added image that reads as the old wording did (a true
        # HyD at the gain of a PMT once written "HyD") is another setting and gets a letter of its own.
        for old, new in (scan_changes(project, cfg)["reworded"] or {}).items():
            if old in letters and new not in letters:
                letters[new] = letters.pop(old)
    for c in combos:
        if c not in letters:
            letters[c] = next_letter(letters)
    # 1.26.3: a rebuild that keeps the codes of a key with added batches keeps what Add new images
    # promised: the batch each image came in (added_on), the settings-group letters and each microscope's
    # display ranges. It used to work them out again over all images, so images already scored could look
    # different and the Methods draft no longer reported the batches.
    kept = {}
    if not add and not reassign and (project / "key" / "key.csv").is_file():
        kept = {r["code"]: r["added_on"] for r in read_csv(project / "key" / "key.csv") if r.get("added_on")}
    if kept and (project / "key" / "settings_groups.csv").exists():
        letters = {(r["system"], r["settings"]): r["settings_group"]
                   for r in read_csv(project / "key" / "settings_groups.csv")}
        for c in combos:
            if c not in letters:
                letters[c] = next_letter(letters)
    # 1.26.7: a scan that reads coded images differently than the key records (see scan_changes). A rebuild
    # that keeps the codes uses the new reading and says what it changes; adding images leaves coded
    # images as they are, so the new ones cannot share their groups until such a rebuild.
    scan_lines = []
    if not reassign and (project / "key" / "key.csv").is_file():
        ch = scan_changes(project, cfg)
        if add and ch["changed"]:
            scan_lines = ["Warning: Scan data now reads the microscope settings of coded images differently, so the "
                          "added images get settings groups of their own. Rebuild, keeping the current codes, to "
                          "put every image in the right group."]
        if not add and ch["letters"]:
            # 1.26.10: a rebuild that keeps the codes keeps each settings group's letter too, from the key.
            # Sorted order (as on a first build) could swap the letters on the rebuild after a warned change.
            letters = dict(ch["letters"])
        # 1.26.22: channel lines get a warning of their own (channel_warning), which names the codes
        said = [l for l, k in zip(ch["lines"], ch["kinds"]) if not k.startswith("channels") and k not in ("ruled", "replaced")]
        if not add and said:
            scan_lines = ["Warning: this build changes what was recorded for coded images, because Scan data now reads "
                          f"them differently: {'; '.join(said)}. Scores are unchanged. Compare brightness only "
                          "within the new settings groups."]
        if not add and ch["replaced"]:       # none of them scored (checked at the start)
            n = len(ch["replaced"])
            scan_lines.append(f"Warning: {plural(n, 'coded image')} {'are' if n != 1 else 'is'} built from the image that is in "
                              f"{'their files' if n != 1 else 'its file'} now, which is another one than before. None was scored or outlined.")
        for line in scan_lines:
            log(line)
    key_changes = []          # the old key set aside, the new seed: made once the images are rendered
    key_undo = []
    todo = assign_codes(project, images, reassign, add, cfg, later=key_changes, undo=key_undo)
    repeats = [s for s in todo if "_orig" in s]
    todo = [s for s in todo if "_orig" not in s]
    if not reassign and not add and (project / "key" / "key.csv").is_file():   # 1.26.22: those built from other channels
        changes = scan_changes(project, cfg)
        for line in channel_warning(changes, todo):
            scan_lines.append(line)
            log(line)
        moved = channel_codes(changes, todo)
        run["reporter"] = (*other_reporter(project, changes, todo, repeats), scored_blind(project))       # read before log.md records this build
        if moved:
            stamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
            f = project / "key" / CHANNELS_CHANGED
            write_csv(f, (read_csv(f) if f.is_file() else []) + [{"code": c, "rebuilt": stamp} for c in moved])
    by_field = {}
    for s in images:
        by_field.setdefault(s["field_group"], []).append(s["code"])
    if add:
        # A new image of a field that already has a code is not counted by default.
        old_fields = {s["field_group"] for s in images if s not in todo}
        for s in todo:
            if s["field_group"] in old_fields:
                s["counted_by_default"] = False

    # The coded images are made in blind_building/ (named "blind" below). blind/ itself is not touched
    # until every image is made.
    blind = project / BUILDING
    blind.mkdir()
    run["phase"] = "making"
    mc = cfg["measurement"]
    ident = cfg.get("identity")
    auto_rows, key_rows, stats, pending = [], [], {}, []
    for n, s in enumerate(sorted(todo, key=lambda s: s["code"]), start=1):
        code, d = s["code"], blind / s["code"]
        (d / "planes").mkdir(parents=True)
        sat = saturation_for(s, cfg)
        v = read_for_viewer(s, cfg, corr, marks["grainy"])
        sat_mask = v["sat_mask"]          # None unless corrected: then saturation is read from this mask
        raw, filt, mip, bf_disp, cands, has_identity = v["raw"], v["filt"], v["mip"], v["bf"], v["cands"], v["has_identity"]
        px = measuring_px(s, marks["grainy"])
        stats.setdefault(s["system"], []).append((float(np.median(mip)), float(np.percentile(mip, 99.9)),
                                                    float(np.percentile(mip, 99))))

        # the planes are saved several at a time (see encode_images); every file is as it was
        pictures = viewer_images(v)
        for folder in sorted({name.split("/")[0] for name, _ in pictures if "/" in name}):
            (d / folder).mkdir(exist_ok=True)
        encode_images(pictures, lambda name, picture: picture.save(d / name))
        s["_extra"] = [x is not None for x in v["extra"]]
        del v, pictures

        exclude = np.zeros(mip.shape, bool)
        for c in cands:
            exclude |= c["mask"]
        cand_meta = []
        for rank, c in enumerate(cands, start=1):
            m = M.measure_region(raw, filt, c["mask"], exclude, px, sat, cfg, sat_mask)
            auto_rows.append({"code": code, "candidate": rank, "y_px": c["y"], "x_px": c["x"],
                              "prominence": round(c["prominence"], 1),
                              **({"spots_found_on": ident["label"] if has_identity and ident["spots_from"] == "identity"
                                  else cfg["marker"]["label"]} if ident else {}), **m})
            ys, xs = np.nonzero(c["mask"])
            cand_meta.append({"rank": rank, "y": c["y"], "x": c["x"],
                              "r": float(max(np.hypot(ys - c["y"], xs - c["x"]).max(), 2.0)),
                              "best_z_at_stack_edge": m["best_z_at_stack_edge"],
                              "saturated": m["saturated_px_mip"] > 0})
        np.savez_compressed(d / "candidates.npz", *[c["mask"] for c in cands])

        flags = []
        others = [c for c in by_field[s["field_group"]] if c != code]
        if others:
            # (this text is in each coded image's meta.json, which the scorer sees: it stays as it is, so a
            # rebuild does not change images already scored)
            flags.append({"id": "repeat", "text": f"Same stage position as {', '.join(others)}: probably the same "
                          f"animal imaged again. Count only one image per animal. Default: "
                          f"{'count this one' if s['counted_by_default'] else 'do not count this one'}."})
        if cand_meta and cand_meta[0]["best_z_at_stack_edge"]:
            flags.append({"id": "edge", "text": "The brightest spot is sharpest in the first or last plane. "
                          "Part of a cell may be outside the stack. Page through the planes."})
        if any(c["saturated"] for c in cand_meta[:2]):
            flags.append({"id": "saturation", "text": "A suggested cell has pixels at the detector's maximum. "
                          "Its peak brightness is underestimated."})
        streaks = M.streak_rows(mip, sat, cfg)
        if streaks:
            flags.append({"id": "streak", "text": f"Horizontal scan-line artifact near row {streaks[0]}. "
                          "Ignore the line when judging brightness."})
        # mip and brightfield are already saved as PNGs (16-bit packing is lossless), so only
        # the paths are kept: holding every image in memory until the end ran out of RAM
        # on projects with many large images.
        if ident and not has_identity:
            flags.append({"id": "no_identity", "text": f"No {ident['label']} channel was recorded for this image, so "
                          f"it shows the {cfg['marker']['label']} channel only."})
        s["_has_identity"] = has_identity
        pending.append((s, d, flags, cand_meta, others, raw.shape, sat))

        extra = {}
        if mc["other_channel_qc"]:
            for ci, role in enumerate(s["channel_roles"]):
                if role == "OTHER":
                    omip = M.median_filter_stack(R.read(s, ci), 3).max(0)
                    extra[f"other_ch{ci}_max"] = int(omip.max())
                    extra[f"other_ch{ci}_p99_9"] = round(float(np.percentile(omip, 99.9)), 1)
        key_rows.append({
            "code": code, "genotype": s["genotype"], "source": s["source"], "system": s["system"],
            "original_path": s["original_path"], "local_path": s["local_path"],
            "location_in_file": s["location_in_file"], "file_sha256": s["file_sha256"], "file": s["file"],
            "objective": s["objective"], "settings_group": letters[(s["system"], s["settings"])],
            "settings": s["settings"], "pixel_um": s["pixel_um"], "z_step_um": s["z_step_um"], "n_z": s["n_z"],
            "acquired": corr.recorded_acquired(s) if corr is not None else s["acquired"], "stage_x_um": "" if s["stage_x"] is None else round(s["stage_x"], 1),
            "stage_y_um": "" if s["stage_y"] is None else round(s["stage_y"], 1),
            "same_field_group": s["field_group"], "counted_by_default": s["counted_by_default"],
            **({"identity_channel_used": has_identity} if ident else {}),
            **(corr.key_columns(s, code=code) if corr is not None else {}),
            **({"added_on": s["added_on"]} if add else {"added_on": kept.get(code, "")} if kept else {}), **extra,
        })
        # without its code: the hidden repeats are copied afterwards, so the codes missing from this list were the repeats, one press
        # on "Show log" away from the scorer
        log(f"Image coded ({n}/{len(todo)})")
        # Free this image's stacks before the next one is read, so two never sit in memory at once.
        del raw, filt, mip, cands, exclude, bf_disp

    # Fixed display ranges, one pair per microscope, computed over all included images.
    # When adding, microscopes already in the project keep their ranges, so images that
    # were already scored look exactly the same.
    ranges = {}
    if add or (kept and (project / "outputs" / "display_ranges.csv").is_file()):
        for r in read_csv(project / "outputs" / "display_ranges.csv"):
            ranges[r["system"]] = {"full": [int(float(r["standard_low"])), int(float(r["standard_high"]))],
                                   "enhanced": [int(float(r["enhanced_low"])), int(float(r["enhanced_high"]))]}
            if marks["faint"] and r.get("faint_high"):
                ranges[r["system"]]["faint"] = [int(float(r["faint_low"])), int(float(r["faint_high"]))]
    for system, vals in stats.items():
        if system in ranges:
            continue
        sat = next(p[6] for p in pending if p[0]["system"] == system)
        lo = round(float(np.median([v[0] for v in vals])))
        hi = round(float(np.median([v[1] for v in vals])))
        ranges[system] = {"full": [0, sat], "enhanced": [lo, max(hi, lo + 1)]}
        if marks["faint"]:      # the same formula with a lower top, for a dim cell or a thin process
            ranges[system]["faint"] = [lo, max(round(float(np.median([v[2] for v in vals]))), lo + 1)]

    for s, d, flags, cand_meta, others, shape, sat in pending:
        mip = M.unpack16(np.array(Image.open(d / "mip.png")))
        bf_disp = np.array(Image.open(d / "brightfield.png")) if (d / "brightfield.png").exists() else None
        r = ranges[s["system"]]
        for name in ("full", "enhanced"):
            g = M.window(mip, *r[name])
            Image.fromarray(g).save(d / f"marker_mip_{name}.png")
            if bf_disp is not None:
                Image.fromarray(M.overlay(g, bf_disp)).save(d / f"overlay_{name}.png")
        meta = {"code": s["code"], "n_z": int(shape[0]), "width": int(shape[2]), "height": int(shape[1]),
                "pixel_um": measuring_px(s, marks["grainy"]), "z_step_um": s["z_step_um"], "display_um_per_px": cfg["display"]["display_um_per_px"],
                "frame_px": cfg["display"]["frame_px"], "has_brightfield": bf_disp is not None,
                "full_range": r["full"], "enhanced_range": r["enhanced"], "saturation_value": sat,
                "flags": flags, "candidates": cand_meta, "same_field_as": others,
                "counted_by_default": s["counted_by_default"]}
        # only in a blind set that began with them, so one built before is rebuilt to the same bytes
        if "faint" in r:
            meta["faint_range"] = r["faint"]
        if marks["centre"]:
            meta["outline_rule"] = "centre"
        if marks["grainy"]:
            meta["spot_rule"] = "grainy"
        if ident:      # only in projects with an identity channel, so other blind sets stay byte-identical
            meta["has_identity"] = s["_has_identity"]
        if cfg.get("identity_extra"):
            meta["identity_extra"] = s["_extra"]
        (d / "meta.json").write_text(json.dumps(meta, indent=1))

    # Hidden repeats: the original's files under the repeat's code. Originals were picked so
    # that their meta.json holds nothing but the code that a repeat would need to change.
    # Their automatic measurements are not copied, so outputs/ shows no pair of identical rows.
    key_by_code = {r["code"]: r for r in key_rows}
    for s in sorted(repeats, key=lambda s: s["code"]):
        orig = s["_orig"]["code"]
        shutil.copytree(blind / orig, blind / s["code"])
        meta = json.loads((blind / orig / "meta.json").read_text())
        (blind / s["code"] / "meta.json").write_text(json.dumps({**meta, "code": s["code"]}, indent=1))
        key_rows.append({**key_by_code[orig], "code": s["code"], "repeat_of": orig})
    if repeats:
        key_rows.sort(key=lambda r: r["code"])

    out = project / "outputs"
    real, key_file = project / "blind", project / "key" / "key.csv"
    chan_file = project / "key" / CHANNELS_FILE
    if add:
        key_before = key_file.read_bytes()
        key_rows = read_csv(key_file) + key_rows
        auto_rows = [r for r in read_csv(out / "auto_measurements.csv") if r.get("code") != "none"] + auto_rows
    for f in (key_file, chan_file, project / "key" / "settings_groups.csv", out / "auto_measurements.csv", out / "display_ranges.csv"):
        if f.exists():       # a table open in Excel is found before anything changes
            try:
                with open(f, "r+b"):
                    pass
            except PermissionError:
                raise SystemExit(f"{f.name} is open in another program (Excel?). Close it, then build again.")
    # Every image is made. Only now does the project change, in an order that never leaves a code that
    # can be scored without its key row, also if the computer stops between two steps.
    if add:
        # the key first: a new code in blind/ without a key row could be scored, and the next Add new
        # images would give that code to another image
        moved = []
        try:
            for change in key_changes:
                change()
            write_csv(key_file, key_rows)
            for d in sorted(blind.iterdir()):
                if (real / d.name).exists():    # left by a failed Add new images of an earlier version: not in the
                    shutil.rmtree(real / d.name)        # key, and nothing saved for it (_codes_in_use skips those)
                _rename(d, real / d.name)
                moved.append(real / d.name)
        except BaseException:
            for d in moved:
                shutil.rmtree(d, ignore_errors=True)
            key_file.write_bytes(key_before)
            raise
        run["phase"] = "saving"
        blind.rmdir()
    else:
        old, swapped = {r["code"]: r for r in (read_csv(key_file) if key_file.is_file() and not reassign else [])}, []
        if old and corr is None and not any("flat_field" in r for r in old.values()):          # a correction changes a picture too
            told = {*moved, *run["reporter"][0], *(r["code"] for r in replaced_images(project))}
            swapped = [c for c in other_pictures(project, blind, old) if not {c, old[c].get("repeat_of")} & told]
        previous = project / PREVIOUS
        if real.exists():
            try:
                _rename(real, previous)
            except OSError:
                raise SystemExit("The blind folder could not be replaced: a file in it is open in another program. "
                                 "Close it, then build again.") from None
        try:
            for change in key_changes:       # new codes: the old key is set aside before the new images are in place
                change()
            _rename(blind, real)
        except BaseException:
            if previous.exists() and not real.exists():
                _rename(previous, real)
            for back in key_undo:           # new codes: the key, seed and drafts that were set aside
                back()
            run["phase"] = "exchange"
            raise
        run["phase"] = "saving"
        shutil.rmtree(previous, ignore_errors=True)
        write_csv(key_file, key_rows)
        for f in (REPLACED_FILE, CODED_FILE):       # the key records the files as they are now
            (project / "key" / f).unlink(missing_ok=True)
        for line in [*(other_reporter_lines(project, *run["reporter"]) if run.get("reporter", ([],))[0] else ()),
                     *(other_picture_lines(project, swapped, kept) if swapped else ())]:
            scan_lines.append(line)
            log(line)
    # 1.26.22: the channels each coded image was built from, right after the key. Adding keeps the record of the
    # coded ones; adding to a project without a record starts none (it would cover the new images only, and the
    # coded ones would lose the identity-channel comparison rescan.scan_changes makes without a record)
    if not add or chan_file.is_file():
        chan = {r["code"]: r for r in read_csv(chan_file)} if add else {}
        for s in todo:
            chan[s["code"]] = {"code": s["code"], **channel_record(s)}
        write_csv(chan_file, [chan[c] for c in sorted(chan)], fields=["code", *CHANNEL_COLUMNS])
    if corr is not None:
        FF.record_build(project, key_rows, corr.used_now)
    write_csv(project / "key" / "settings_groups.csv",
              [{"settings_group": l, "system": c[0], "settings": c[1]} for c, l in letters.items()])
    write_csv(out / "auto_measurements.csv", auto_rows or [{"code": "none"}])
    write_csv(out / "display_ranges.csv", [{"system": k, "standard_low": v["full"][0], "standard_high": v["full"][1],
                                            "enhanced_low": v["enhanced"][0], "enhanced_high": v["enhanced"][1],
                                            **({"faint_low": v["faint"][0], "faint_high": v["faint"][1]} if "faint" in v else {}),
                                            **({"spot_rule": "grainy"} if marks["grainy"] else {})}
                                           for k, v in ranges.items()])
    # log.md: a microscope that came in with added images would tell where those were taken
    told = {k: v for k, v in ranges.items() if not later or k in {r["system"] for r in key_rows if not r.get("added_on")}}
    ranges_told = [f"Display ranges: {json.dumps(told)}"] + (
        ["Of a microscope that came in with images added later, the range is only in outputs/display_ranges.csv."] if later else [])
    if add:
        # not from which microscope or imaging day they are: the codes added last are theirs, and in many labs a genotype
        # was imaged on one microscope or day. The key has it.
        append_log(project, "prepare: images added", [
            f"Software: {json.dumps(software_versions())}",
            f"Added {plural(len(todo), 'image')} to the existing {len(images) - len(todo)}. Existing codes, images, "
            "settings groups and display ranges are unchanged. New codes continue after the highest existing "
            "code and were shuffled among themselves; seed stored in key/ (not in this log). Which codes are "
            "new, and their microscope, is recorded only in the key (added_on and system columns).",
            "Images added after scoring began can be recognised as a later batch by the scorer; if a batch is "
            "one genotype, blinding is weaker for it.",
            *ranges_told,
        ] + identity_log_lines(cfg) + FF.log_lines(project, cfg) + ff_lines + scan_lines + plan_lines + interaction_log_lines(cfg, project)
          + form_log_lines(cfg, project), cfg)
        log(f"Added {plural(len(todo), 'image')}; {len(images)} images in blind/ in total.")
        return ranges
    n_counted = sum(s["counted_by_default"] for s in images)
    per_system = dict(Counter(s["system"] for s in images))
    target = max(2, round(REPEAT_GAP * (len(images) + len(repeats))))
    gap_done = repeats[0].get("_gap") if repeats else target
    if repeats and gap_done is None:    # a kept key: the distance it has (keys built before 1.21.2 always met target)
        num = lambda c: int("".join(ch for ch in c if ch.isdigit()) or 0)
        have = min(abs(num(r["code"]) - num(r["_orig"]["code"])) for r in repeats)
        gap_done = target if have >= target else have
    hidden = [f"Hidden repeats for scorer consistency: {len(repeats)} images shown a second time under new "
              f"codes (repeat_fraction {C.repeat_fraction(cfg)} of each genotype, at least one; each at least "
              f"{gap_done} codes from its original). Which codes "
              "are repeats is recorded only in the key; repeats are never counted in results."] if repeats else []
    if repeats and gap_done < target:     # 1.21.2: placed as far apart as they fit
        warn = (f"Warning: hidden repeats are at least {gap_done} codes from their originals (planned: {target}), "
                "because the set is small for this share of repeats. A scorer may remember an image seen that "
                "recently. To space them further apart, choose a smaller share of hidden repeats.")
        hidden.append(warn[len("Warning: "):])
        log(warn)
    append_log(project, "prepare", [
        f"Software: {json.dumps(software_versions())}",
        f"Included images: {len(images)}{'' if later else f' {per_system}'} ({n_counted} counted by default, "
        f"{len(images) - n_counted} repeats of the same field). Excluded: {len(excluded)} (outputs/excluded.csv).",
        *hidden,
        "Codes assigned by random shuffle; seed stored in key/seed.txt (not in this log, to keep the key sealed).",
        "Settings groups: key/settings_groups.csv." if later else f"Settings groups: {len(letters)} (key/settings_groups.csv).",
        *ranges_told,
    ] + browse_log_line(project) + identity_log_lines(cfg) + FF.log_lines(project, cfg) + ff_lines + scan_lines + plan_lines
      + interaction_log_lines(cfg, project) + form_log_lines(cfg, project), cfg)
    log(f"{len(images)} images in blind/" + ("" if later else f" ({by_system(per_system)})") + (f" plus {len(repeats)} hidden repeats" if repeats else "")
        + f"; {len(excluded)} excluded.")
    return ranges
