"""What a new Scan data would change for images that already have a code (1.26.7).

Kept apart from pipeline.py because the home page asks every few seconds, and this loads no image library.
"""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from . import config as C
from .files import read_csv, write_csv


def _saturation(row, cfg):
    """As pipeline.saturation_for, from an inventory.csv row."""
    return cfg["saturation_value"].get(row["system"], 2 ** int(row["bits"]) - 1)


def _group_letter(i):
    return chr(ord("A") + i) if i < 26 else f"G{i}"


def next_letter(letters):
    """The first settings-group letter no group has yet. Counting the groups (as before 1.26.10) gave a
    letter already in use when the letters had a gap, which a new scan can leave by merging two groups."""
    i = 0
    while _group_letter(i) in letters.values():
        i += 1
    return _group_letter(i)


LEICA_GAIN = re.compile(r"^[^;]*? gain (?=-?\d)")
OBJECTIVE_NUMBER = re.compile(r"\d+\.\d+(?=x/)|(?<=x/)\d+\.\d+")     # the two numbers of "40.0x/1.2000000000000002"


def tidy_number(text):
    """A number without the noise of how a program stored it: "40.0" is "40" and "1.2000000000000002" is
    "1.2". A number written as a person would ("1.40") is left as it is."""
    text = str(text)
    m = re.fullmatch(r"-?\d+\.(\d+)", text.strip())
    if m and (len(m.group(1)) > 6 or not m.group(1).strip("0")):
        short = repr(round(float(text), 6))
        return short[:-2] if short.endswith(".0") else short
    return text


def same_reading(system, settings):
    """One text for settings that 1.26.13 writes in another way than earlier versions, with the same
    meaning, so that a project scanned before and after is not split by the wording alone:
    - Leica: the detector is named as the file names it ("PMT gain 625.0"); it was always "HyD gain".
    - the objective of an OME-TIFF (in a flat-field session's text): "40.0x/1.2000000000000002" is "40x/1.2".
    Used only to compare; what is recorded is the text as Scan data read it."""
    settings = str(settings or "")
    if str(system or "").startswith("Leica"):
        settings = LEICA_GAIN.sub("HyD gain ", settings, count=1)
    return OBJECTIVE_NUMBER.sub(lambda m: tidy_number(m.group(0)), settings)


def reworded(pairs):
    """{(system, settings in the key): (system, settings as now scanned)} for coded images whose settings
    a new scan only words differently, or None if the scan changes more than the wording. It is only
    wording if each text in the key became exactly one text now and the reverse: "HyD gain 500" in the
    key that is now "PMT gain 500" for some images and "HyD gain 500" for others was two detectors
    (1.26.16; the two then shared a group when images were added, found by review)."""
    now, was = {}, {}
    for r, s in pairs:
        old, new = (r["system"], r["settings"]), (s["system"], s["settings"])
        if old[0] != new[0] or same_reading(*old) != same_reading(*new):
            return None
        now.setdefault(old, set()).add(new)
        was.setdefault(new, set()).add(old)
    if any(len(v) != 1 for v in now.values()) or any(len(v) != 1 for v in was.values()):
        return None
    return {old: next(iter(new)) for old, new in now.items() if old != next(iter(new))}


# 1.26.22: which channel of its file each coded image was built from (key/channels.csv, written by the build)
CHANNELS_FILE = "channels.csv"
CHANNEL_COLUMNS = ("channel_names", "channel_roles", "marker_channel", "identity_channel", "bf_channel")
ROLE_COLUMNS = CHANNEL_COLUMNS[1:]


def channel_record(s):
    """The channels an image is built from, as key/channels.csv holds them (all text). s: an inventory
    row or a build's image record (channel_names and channel_roles as text or lists)."""
    out = {}
    for k in CHANNEL_COLUMNS:
        v = s.get(k)
        out[k] = "/".join(v) if isinstance(v, list) else "" if v is None else str(v)
    return out


def _used(rec, by_name):
    """The channels a coded image is drawn from: every role but OTHER (OTHER channels feed only quality-check
    numbers, never the coded image), each with its position, or (by_name) its channel's name; None when the
    file does not name every channel used."""
    roles = (rec.get("channel_roles") or "").split("/")
    names = (rec.get("channel_names") or "").split("/")
    used = [(i, r) for i, r in enumerate(roles) if r and r != "OTHER"]
    if not by_name:
        return sorted((r, i) for i, r in used)
    if len(names) != len(roles) or not all(names[i] for i, _ in used):
        return None
    return sorted((r, names[i]) for i, r in used)


def channels_differ(rec, s):
    """True when a new reading would build a coded image from other channels than its record (rec, a row of
    key/channels.csv): another channel as the reporter, the identity channel, brightfield or an extra identity
    channel. A difference both by position and by channel name (when the file names its channels): a channel
    read in addition (positions move, names stay) or one only renamed (names change, positions stay) is not."""
    now = channel_record(s)
    if _used(rec, False) == _used(now, False):
        return False
    a, b = _used(rec, True), _used(now, True)
    return a is None or b is None or a != b


def _which(pairs_rec):
    """ "its reporter and identity channels" (one image), or "the reporter channel of 2, the identity
    channel of 1" (several)."""
    counts = Counter()
    for c, s in pairs_rec:
        now = channel_record(s)
        moved = [name for col, name in (("marker_channel", "reporter"), ("identity_channel", "identity"),
                                        ("bf_channel", "brightfield")) if (c.get(col) or "") != now[col]]
        for name in moved or ["extra identity"]:
            counts[name] += 1
    names = [k for k in ("reporter", "identity", "brightfield", "extra identity") if counts[k]]
    if len(pairs_rec) == 1:
        return "its " + (names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]) +             f" channel{'s' if len(names) != 1 else ''}"
    return ", ".join(f"the {k} channel of {counts[k]}" for k in names)


def locked_codes(project):
    """(originals with a saved score, their own or a hidden repeat's; codes in a second-scorer package), for the
    Build card's channel lines. Anything unreadable counts as nothing, so the card never fails on it."""
    project = Path(project)
    scored, packaged = set(), set()
    try:
        repeat_of = {r["code"]: r.get("repeat_of") or r["code"] for r in read_csv(project / "key" / "key.csv")}
        if (project / "scoring" / "scores.csv").is_file():
            scored = {repeat_of.get(r.get("code"), r.get("code")) for r in read_csv(project / "scoring" / "scores.csv")}
    except (OSError, KeyError, ValueError):
        pass
    for f in (project / "scorers").glob("*/package.json") if (project / "scorers").is_dir() else []:
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
            packaged |= set(rec.get("originals") or []) | set(rec.get("order") or [])
        except (OSError, ValueError, AttributeError, TypeError):
            continue
    return scored, packaged


# The coded images whose file holds another image now than when they were coded: two files that swapped names, or a
# file that was replaced. Written by Scan data, only while there are any, and in the key folder: to whoever renamed
# two files, the codes would tell which images they are.
REPLACED_FILE = "replaced_images.csv"
# What each coded image was made from (the checksum of its pixels), for the codes whose file is not the one of the build any more: it
# got more images, was replaced, or was not there at the last scan. The inventory has the pixels of today, and only the scan
# before it had these. Kept through every scan until a rebuild, and there only while a file differs.
CODED_FILE = "coded_pixels.csv"


def note_replaced(project, before, rows, shown=lambda code, row: False):
    """Called by Scan data with the inventory it replaces and the new one. An image is known by the checksum of its
    pixels, so a file that only got more images (a Leica .lif), or was saved again with other details, is not one of
    these. Where the coded pixels' checksum is not known (an earlier version scanned the changed file), the file's own
    checksum tells it if the file holds a single image, and nothing is said otherwise. Until this record existed two
    files that swapped names after scoring kept their old genotypes, and a rebuild put each other's picture under the
    saved scores, without a word. shown: whether a code's picture is the image that is at its place now (pipeline.inventory): a version up
    to 1.30.1 built from files that had swapped names since the scan, and the key has the checksum of the scan."""
    project = Path(project)
    key_path, record, kept = (project / "key" / f for f in ("key.csv", REPLACED_FILE, CODED_FILE))
    if not key_path.is_file():
        return []
    place = lambda r: (r.get("local_path"), r.get("location_in_file"))
    known = {r["code"]: r["pixel_sha256"] for r in read_csv(kept)} if kept.is_file() else {}
    was, now = {place(r): r for r in before}, {place(r): r for r in rows}
    in_file = Counter(r.get("local_path") for r in rows)
    at = {r["pixel_sha256"]: f"{r.get('relative_path')} {r.get('location_in_file')}" for r in rows if r.get("pixel_sha256")}
    out, keep = [], []
    for r in read_csv(key_path):
        if r.get("repeat_of"):
            continue
        old, s = was.get(place(r), {}), now.get(place(r))
        coded = known.get(r["code"]) or (old.get("pixel_sha256", "") if old.get("file_sha256") == r.get("file_sha256") else "")
        if s is None:                  # not at its place: only known to be renamed when its pixels are found elsewhere
            other = bool(coded) and coded in at
        elif not r.get("file_sha256") or not s.get("pixel_sha256") or (s.get("file_sha256") == r["file_sha256"] and r["code"] not in known):
            other = False
        else:
            other = coded != s["pixel_sha256"] if coded else in_file[r.get("local_path")] == 1
            if other and r["code"] not in known and shown(r["code"], s):
                other, coded = False, s["pixel_sha256"]
        if coded and (s is None or s.get("file_sha256") != r.get("file_sha256") or s.get("pixel_sha256") not in ("", coded)):
            keep.append({"code": r["code"], "pixel_sha256": coded})
        if other:
            out.append({"code": r["code"], "local_path": r.get("local_path"), "location_in_file": r.get("location_in_file"),
                        "coded_file_sha256": r.get("file_sha256"), "coded_pixel_sha256": coded,
                        "coded_image_is_now": at.get(coded, ""), "place_is": "empty" if s is None else "another image"})
    for f, found in ((record, out), (kept, keep)):
        if found:
            write_csv(f, found)
        else:
            f.unlink(missing_ok=True)
    return out


def replaced_images(project):
    """note_replaced's record: [{code, local_path, coded_image_is_now, ...}], [] when there is none."""
    f = Path(project) / "key" / REPLACED_FILE
    return read_csv(f) if f.is_file() else []


def scored_blind(project):
    """Whether the project is scored blind now. Then no line may change with which image was just scored: "1 of them is already
    scored" came up on the Build card on saving an image, so that code was the one whose file had been replaced."""
    from .browse import browse_state
    return browse_state(project)[0] == "locked"


def worked_on(project):
    """The images (originals) that have a score, outlines or unsaved answers, their own or a hidden repeat's: work that belongs to their picture."""
    from .files import DRAFTS, text_of
    project, codes = Path(project), set(locked_codes(project)[0])
    try:
        repeat_of = {r["code"]: r.get("repeat_of") or r["code"] for r in read_csv(project / "key" / "key.csv")}
    except (OSError, KeyError):
        repeat_of = {}
    for f in (project / "scoring" / "rois.json", project / DRAFTS / "drafts.json"):
        try:
            codes |= {repeat_of.get(c, c) for c, got in json.loads(text_of(f)).items() if got}
        except (OSError, ValueError, AttributeError):
            pass
    return codes


def held_by(project, codes):
    """What a rebuild would put other pictures under, of these codes: "1 of them is already scored or outlined", "" for nothing. While the
    project is scored blind only that scoring has begun, or that a second scorer has a package, whichever images it is."""
    worked, packaged = worked_on(project), locked_codes(project)[1]
    if scored_blind(project):
        return "scoring has begun" if worked else "a second scorer has a package" if packaged else ""
    return " and ".join(f"{k} of them {'are' if k != 1 else 'is'} {what}" for k, what in (
        (len(set(codes) & worked), "already scored or outlined"), (len(set(codes) & packaged), "in a second scorer's package")) if k)


# The old names first: a rule for the names of now would leave the genotypes as they are, since the key has the names of the build.
PUT_BACK = ("Put the files back as they were, with their old names, and Scan data again. If the old names were wrong, change the genotype "
            "rules after that (Project settings, with a reason).")


# What was scored, or outlined, while an image had another reporter channel than it has since a rebuild: its calls, or its brightness,
# are that channel's. In the key folder, as channels_changed.csv is: a newer reading changes some images only, those of one
# microscope, and which of the scored codes are among them can stand for a genotype. So the scoring page neither writes nor reads
# it, and "stamp" tells whether the score or the outlines were saved again since: the score's time, the outlines' numbers.
OTHER_REPORTER = "made_on_another_reporter.csv"


def _stamps(project):
    from .server import scores_of
    f, table = (project / "scoring" / n for n in ("roi_measurements.json", "roi_measurements.csv"))
    drawn = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    for r in read_csv(table) if table.is_file() and not f.is_file() else []:
        drawn.setdefault(r["code"], []).append(r)
    # without the neuron's name, which a renaming changes
    numbers = lambda rows: sorted(json.dumps({k: v for k, v in r.items() if k not in ("code", "region")}, sort_keys=True) for r in rows)
    return {"score": {c: s.get("saved") or "" for c, s in scores_of(project).items()},
            "outlines": {c: hashlib.sha256("".join(numbers(rows)).encode()).hexdigest()[:16] for c, rows in drawn.items() if rows}}


def _noted(project):
    """({code: (the reporter then, whether the image has it back)} of the scores, the same of the outlines), as the last such rebuild noted it."""
    f = Path(project) / "key" / OTHER_REPORTER
    if not f.is_file():
        return {}, {}
    now, rows = _stamps(Path(project)), read_csv(f)
    return tuple({r["code"]: (r["reporter"], bool(r.get("back"))) for r in rows if r["made"] == what and now[what].get(r["code"]) == r["stamp"]}
                 for what in ("score", "outlines"))


def made_on_another_reporter(project):
    """({code: the reporter then} of the scores, the same of the outlines): what is still from before a rebuild that changed the reporter."""
    return tuple({c: name for c, (name, back) in made.items() if not back} for made in _noted(project))


def _measured_here(project, codes):
    """Those of these codes whose outlines give the saved numbers again when they are measured on the picture there is now: they were made on it."""
    from .server import Project
    p, out = Project(project), set()
    drawn, saved = p.load("rois.json", {}), p.load("roi_measurements.json", {})
    for c in codes:
        try:
            rows = {r["region"]: r for r in json.loads(json.dumps(p.measure_rois(c, drawn[c])))}
        except Exception:       # an outline or a picture that cannot be read: not known to be made on it
            continue
        was = {r["region"]: r for r in saved.get(c) or ()}
        if was and rows.keys() == was.keys() and all(rows[n][k] == v for n, r in was.items() for k, v in r.items() if k in rows[n]):
            out.add(c)
    return out


def note_other_reporter(project, codes, was, now_on):
    """Called by a rebuild that gives these images another reporter channel than was. What an earlier rebuild left on another one stays
    as it is; where the image has that channel back (now_on: the names of the reporter from here on) it is kept as such and not told, for the
    next rebuild. A version up to 1.30.1 kept nothing at a rebuild. Its builds in log.md tell what was shown when an image was scored, to the
    minute; outlines have no time, and are measured again where more than one channel comes in question. Returns [{reporter: how many of these images' scores}, the same of their outlines]."""
    from .files import local_time
    from .methods import _markers_of, builds
    held, stamps, rows = _noted(project), _stamps(project), []
    made, last = [], None
    for when, title, got, body in builds(project):
        if title == "prepare":          # other channels under the same settings: a newer version read the files otherwise
            made.append((when, _markers_of(got)[0] or got["marker"]["label"], _markers_of(got) == last and "built from other channels than before" in body))
            last = _markers_of(got)

    def shown(names, others):
        """The reporter of the first of these builds. others: whether one after it read the channels otherwise, which log.md gives no name."""
        return names[0] if len({*names}) > 1 else f"{was} or another channel" if others else was
    of = lambda builds: shown([name for _, name, _ in builds], any(read for *_, read in builds[1:]))
    at = lambda t: max((i for i, (when, *_) in enumerate(made) if when <= local_time(t)[:16]), default=0)
    first = {"score": {c: of(made[at(t):]) if made else was for c, t in stamps["score"].items() if c in codes},
             "outlines": {c: was for c in codes if c in stamps["outlines"]}}
    names, others = [n for n in dict.fromkeys(name for _, name, _ in made) if n not in now_on], any(read for *_, read in made[1:])
    if others or len({name for _, name, _ in made}) > 1:
        here = _measured_here(project, [c for c in first["outlines"] if c not in held[1]])
        first["outlines"] = {c: " or ".join(names) if len(names) > 1 else was for c in first["outlines"] if c not in here}
    for what, then in zip(("score", "outlines"), held):
        then = {**{c: (v, False) for c, v in first[what].items()}, **then}
        rows += [{"code": c, "made": what, "reporter": v, "stamp": stamps[what][c], "back": "yes" if (v in now_on if c in codes else back) else ""}
                 for c, (v, back) in sorted(then.items())]
    if rows:
        write_csv(project / "key" / OTHER_REPORTER, rows)
    else:
        (project / "key" / OTHER_REPORTER).unlink(missing_ok=True)
    return [Counter(r["reporter"] for r in rows if r["made"] == what and r["code"] in codes and not r["back"]) for what in ("score", "outlines")]


# What was scored or outlined while a code showed another image than it does since a rebuild: a version up to 1.30.1 built the pictures from files
# that had swapped names since the scan. In the key folder: the codes tell which images those are. "stamp" as above: once it is another, the
# image was scored, or its outlines saved, on the picture there is now.
OTHER_IMAGE = "made_on_another_image.csv"


def _on_another_image(project):
    f, now = project / "key" / OTHER_IMAGE, None
    for r in read_csv(f) if f.is_file() else []:
        now = now or _stamps(project)
        if now[r["made"]].get(r["code"]) == r["stamp"]:
            yield r["code"], r["made"], r["stamp"]


def made_on_another_image(project):
    """{code: ["outlines", "score"]}: what is still from before a rebuild that gave the code another picture."""
    out = {}
    for c, what, _ in _on_another_image(Path(project)):
        out.setdefault(c, set()).add(what)
    return {c: sorted(made) for c, made in sorted(out.items())}


def note_other_image(project, since):
    """Called by a rebuild after which codes show another image: {code: when the one before was made}. A score from before that was given on
    another one again, or on this one; outlines have no time, so their numbers tell whether they were made on this one."""
    from .files import local_time
    now = _stamps(project)
    here = _measured_here(project, [c for c in since if c in now["outlines"]])
    rows = {r for r in _on_another_image(project) if r[1] == "score" or r[0] not in since}
    rows |= {(c, "score", now["score"][c]) for c, built in since.items() if c in now["score"] and local_time(now["score"][c]) >= built}
    rows |= {(c, "outlines", now["outlines"][c]) for c in since if c in now["outlines"] and c not in here}
    if rows:
        write_csv(project / "key" / OTHER_IMAGE, [dict(zip(("code", "made", "stamp"), r)) for r in sorted(rows)])


_scan_changes = {}


_uncoded = {}


def uncoded(project, cfg):
    """Whether the last Scan data found images that Build would take and that have no code yet. Never how many: while a project is
    scored blind no number may say what was added. An image the last build left out (a copy of another one) is not new."""
    from .inclusion import include_reason, typed
    project = Path(project)
    files = [project / "key" / "key.csv", project / "outputs" / "inventory.csv", project / "outputs" / "excluded.csv", project / "config.json"]
    if not files[0].is_file() or not files[1].is_file():
        return False
    stamp = tuple((f.stat().st_mtime_ns, hashlib.blake2b(f.read_bytes(), digest_size=16).digest()) if f.is_file() else None for f in files)
    if _uncoded.get(str(project), (None,))[0] != stamp:
        place = lambda r: (r.get("local_path"), r.get("location_in_file"))
        known = {place(r) for f in (files[0], files[2]) if f.is_file() for r in read_csv(f)}
        _uncoded[str(project)] = stamp, any(place(r) not in known and not include_reason(typed(r), cfg) for r in read_csv(files[1]))
    return _uncoded[str(project)][1]


def scan_changes(project, cfg=None):
    """1.26.7: what the next build would change for images that already have a code, because Scan data
    now reads them differently than the key records (a newer wormscore reads more of the microscope
    settings and the bit depth, or the markers changed). Nothing changes for a project until it scans
    again, and then never silently: the Build card, the Build log and log.md say what changes.

    Returns {"lines": sentences, "letters": {(system, settings): letter} or None, "changed": bool}.
    letters keeps each settings group's letter where most of its images stay together, so only images
    that really change group are named. It holds counts and group letters only, never a genotype."""
    project = Path(project)
    key_path, inv_path = project / "key" / "key.csv", project / "outputs" / "inventory.csv"
    none = {"lines": [], "kinds": [], "letters": None, "changed": False, "reworded": {}, "channel_codes": {}, "replaced": []}
    if not key_path.is_file() or not inv_path.is_file():
        return none
    # the files' contents, not only their times: two writes within one tick of the clock (GitHub's Windows
    # machines; FAT32 and exFAT keep times to 2 seconds) kept the result of the first (1.26.18)
    stamp = tuple((p.stat().st_mtime_ns, hashlib.blake2b(p.read_bytes(), digest_size=16).digest())
                  for p in (key_path, inv_path, project / "config.json", project / "key" / CHANNELS_FILE,
                            project / "key" / REPLACED_FILE) if p.is_file())
    chan_file = project / "key" / CHANNELS_FILE
    if _scan_changes.get(str(project), (None,))[0] == stamp:
        return _scan_changes[str(project)][1]
    cfg = cfg or C.load(project)
    images = {(s["local_path"], s["location_in_file"]): s for s in read_csv(inv_path)}
    rows = [r for r in read_csv(key_path) if not r.get("repeat_of") and (r["local_path"], r["location_in_file"]) in images]
    pairs = [(r, images[(r["local_path"], r["location_in_file"])]) for r in rows]
    rec = {r["code"]: r for r in read_csv(chan_file)} if chan_file.is_file() else {}    # 1.26.22
    out = {**none, "lines": [], "kinds": [], "channel_codes": {}}
    # 1.26.13: settings that are only worded differently (reworded) are not a change
    out["reworded"] = reworded(pairs)
    out["changed"] = out["reworded"] is None
    if pairs:      # also when nothing changed: a rebuild that keeps the codes takes its letters from the key (1.26.10)
        members = {}
        for r, s in pairs:
            members.setdefault((s["system"], s["settings"]), []).append(r["settings_group"])
        letters = {}
        for combo in sorted(members, key=lambda c: (-len(members[c]), c)):
            for old, _ in sorted(Counter(members[combo]).items(), key=lambda x: (-x[1], x[0])):
                if old not in letters.values():
                    letters[combo] = old
                    break
        i = 0
        for combo in sorted(members):
            while combo not in letters:
                if _group_letter(i) not in letters.values():
                    letters[combo] = _group_letter(i)
                i += 1
        out["letters"] = letters
        moves = Counter((r["settings_group"], letters[(s["system"], s["settings"])]) for r, s in pairs)
        out["lines"] += [f"{n} coded image{'s' if n != 1 else ''} move{'' if n != 1 else 's'} from settings group {a} to {b}"
                         for (a, b), n in sorted(moves.items()) if a != b]
        # review of 1.26.31: a new reading of the microscope's name, or of a whole group's settings, keeps the
        # letters, so no line said it; a rebuild that keeps the codes then wrote the new values into key.csv and
        # the Methods draft's settings table without a word
        if out["reworded"] is None:
            renamed = Counter((r["system"], s["system"]) for r, s in pairs if r["system"] != s["system"])
            out["lines"] += [f"the microscope of {n} coded image{'s' if n != 1 else ''} is now read as \"{b}\" "
                             f"(was \"{a}\")" for (a, b), n in sorted(renamed.items())]
            moved_from = {a for (a, b), n in moves.items() if a != b}      # a move line already says those groups changed
            resettled = Counter(r["settings_group"] for r, s in pairs if r["system"] == s["system"]
                                and same_reading(r["system"], r["settings"]) != same_reading(s["system"], s["settings"])
                                and r["settings_group"] == letters[(s["system"], s["settings"])]
                                and r["settings_group"] not in moved_from)
            out["lines"] += [f"the recorded settings of {n} coded image{'s' if n != 1 else ''} in settings group {g} "
                             "are read differently (same group)" for g, n in sorted(resettled.items())]
    levels = Counter()
    for r, s in pairs:
        meta = project / "blind" / r["code"] / "meta.json"
        try:
            was = json.loads(meta.read_text())["saturation_value"]
        except (OSError, ValueError, KeyError):
            continue
        if was != _saturation(s, cfg):
            levels[(was, _saturation(s, cfg))] += 1
    sizes = Counter((float(r["pixel_um"]), float(s["pixel_um"] or 0)) for r, s in pairs
                    if r.get("pixel_um") not in (None, "") and abs(float(r["pixel_um"]) - float(s["pixel_um"] or 0)) > 1e-9)
    out["lines"] += [f"the pixel size of {n} coded image{'s' if n != 1 else ''} changes from {a:g} to {b:g} um"
                     for (a, b), n in sorted(sizes.items())]
    # review of 1.26.31: the z-step is named in the Methods draft and decides the z extent
    steps = Counter((float(r["z_step_um"]), float(s["z_step_um"] or 0)) for r, s in pairs
                    if r.get("z_step_um") not in (None, "") and abs(float(r["z_step_um"]) - float(s["z_step_um"] or 0)) > 1e-9)
    out["lines"] += [f"the z-step of {n} coded image{'s' if n != 1 else ''} changes from {a:g} to {b:g} um"
                     for (a, b), n in sorted(steps.items())]
    out["lines"] += [f"the saturation level of {n} coded image{'s' if n != 1 else ''} changes from {a} to {b}"
                     for (a, b), n in sorted(levels.items())]
    # 1.26.18: a Micro-Manager z-stack described only in its companion file is now read whole
    planes = Counter((int(r["n_z"]), int(s["n_z"])) for r, s in pairs
                     if str(r.get("n_z") or "").isdigit() and str(s.get("n_z") or "").isdigit() and int(r["n_z"]) != int(s["n_z"]))
    out["lines"] += [f"the number of planes of {n} coded image{'s' if n != 1 else ''} changes from {a} to {b}"
                     for (a, b), n in sorted(planes.items())]
    # 1.26.23: the objective of an image saved by LAS AF (TCS SP5) is read; it is named in the Methods draft
    # and decides the minimum magnification
    objs = Counter(" ".join(s["objective"].split()) for r, s in pairs
                   if not (r.get("objective") or "").strip() and (s.get("objective") or "").strip())
    if objs:
        from .inclusion import below_minimum
        n = sum(objs.values())
        low = sum(1 for r, s in pairs if not (r.get("objective") or "").strip() and (s.get("objective") or "").strip()
                  and below_minimum(s.get("objective"), cfg))
        out["lines"].append(f"the objective of {n} coded image{'s' if n != 1 else ''} is now read from the file "
                            f"({'; '.join(sorted(objs))})" + (
                                f"; {low} below the minimum ({cfg['inclusion']['min_objective_magnification']}x) "
                                f"stay{'s' if low == 1 else ''} in, as {'it was' if low == 1 else 'they were'} coded "
                                f"before it was read" if low else ""))
    # review of 1.26.31: an objective read differently (not only newly read) is named in the Methods draft too
    other = Counter((" ".join(r["objective"].split()), " ".join(s["objective"].split())) for r, s in pairs
                    if (r.get("objective") or "").strip() and (s.get("objective") or "").strip()
                    and " ".join(r["objective"].split()) != " ".join(s["objective"].split()))
    out["lines"] += [f"the objective of {n} coded image{'s' if n != 1 else ''} is now read as {b} (was {a})"
                     for (a, b), n in sorted(other.items())]
    # 1.26.23: a coded image the inclusion rules now leave out (a newer reading, or a rule changed): a rebuild
    # that keeps the codes stops ("The included images differ from the existing key"), and the card said
    # nothing about it before
    left = Counter()
    try:
        from .inclusion import include_reason, typed       # not pipeline: it loads the image libraries
        for r, s in pairs:
            reason = " ".join(include_reason(typed(s), cfg, coded=True).split()).rstrip(".")
            if reason:
                left[reason] += 1
    except (KeyError, ValueError, TypeError):
        left = Counter()            # an inventory the build could not read either: the build says so
    out["kinds"] = ["rebuild"] * len(out["lines"])      # each of these a rebuild that keeps the codes applies
    replaced = replaced_images(project)
    if replaced:
        n = len(replaced)
        out["lines"].append(f"the file{'s' if n != 1 else ''} of {n} coded image{'s' if n != 1 else ''} hold{'' if n != 1 else 's'} "
                            f"another image now than when {'they were' if n != 1 else 'it was'} coded, or "
                            f"{'have' if n != 1 else 'has'} another name (files that swapped names, were replaced or were renamed)")
        out["kinds"].append("replaced")
        out["replaced"] = sorted(r["code"] for r in replaced)
    out["lines"] += [f"{n} coded image{'s' if n != 1 else ''} no longer pass{'' if n != 1 else 'es'} the inclusion "
                     f"rules: {reason}" for reason, n in sorted(left.items())]
    out["kinds"] += ["left"] * len(left)
    # 1.26.27: a coded image an exclusion rule added since matches stays coded (include_reason), and the card
    # says so: before scoring, a rebuild with new codes is what leaves it out of the blind set (found by review)
    ruled = sum(1 for _, s in pairs if s.get("source") and C.exclude_rule_for(cfg, s["source"], s.get("relative_path") or ""))
    if ruled:
        out["lines"].append(f"{ruled} coded image{'s match' if ruled != 1 else ' matches'} an exclusion rule added "
                            f"after {'they were' if ruled != 1 else 'it was'} coded")
        out["kinds"].append("ruled")
    # 1.26.22: a scan that names other channels of a coded image's file as the reporter, the identity channel
    # or brightfield than the build used (key/channels.csv). Before, nothing compared them, so a rebuild after
    # a newer reading could show a scored image's other channel without a word.
    differ = [(r["code"], rec[r["code"]], s) for r, s in pairs if r["code"] in rec and channels_differ(rec[r["code"]], s)]
    if differ:
        n = len(differ)
        out["lines"].append(f"{n} coded image{'s' if n != 1 else ''} would be built from other channels than before, "
                            f"as Scan data now reads {'them' if n != 1 else 'it'} ({_which([(c, s) for _, c, s in differ])})")
        out["kinds"].append("channels")
        out["channel_codes"][out["lines"][-1]] = sorted(code for code, _, _ in differ)
    if cfg.get("identity"):
        # built before 1.26.22 (or added to such a project): only whether each image had an identity channel is
        # recorded (key.csv), so that is what is compared for images without a record
        old = [(r, s) for r, s in pairs if r["code"] not in rec]
        gained = sorted(r["code"] for r, s in old if r.get("identity_channel_used") == "False" and s.get("identity_channel"))
        lost = sorted(r["code"] for r, s in old if r.get("identity_channel_used") == "True" and not s.get("identity_channel"))
        for codes, text in ((gained, "now finds an identity channel in {n} coded image{s} built without one"),
                            (lost, "no longer finds the identity channel of {n} coded image{s} built with one")):
            if codes:
                out["lines"].append("Scan data " + text.format(n=len(codes), s="s" if len(codes) != 1 else ""))
                out["kinds"].append("channels-unrecorded")
                out["channel_codes"][out["lines"][-1]] = codes
    # 1.26.18: dates written day first with AM/PM have a flat-field day only from a new scan (acquired_day)
    if isinstance(cfg.get("flat_field"), dict):
        from .flatfield import DAY_COLUMN, acquired_day
        # the key's imaging_session names the day the build used ("system, 2009-07-20, settings ..."): an
        # image built from a scan that already read the day is not counted again
        from .flatfield import summary
        lacks = lambda r, s: s.get(DAY_COLUMN) and f", {s[DAY_COLUMN]}" not in (r.get("imaging_session") or "")
        # 1.26.18: Leica images have a date at all only from a new scan; the line stays until the slide
        # images are read with theirs (the flat-field summary says so), also after a rebuild
        read = bool((summary(project) or {}).get("leica_days"))
        leica = 0 if read else sum(1 for r, s in pairs if s.get("format") == "Leica LIF" and lacks(r, s))
        zone = lambda a: (a or "")[-6:] if (a or "")[-6:-5] in ("+", "-") else ""
        # 1.26.20: a time written in UTC (Zeiss, FV3000 2.x, OME) is given in the computer's time zone; the
        # line stays until the slide images are read the same way (the flat-field summary says so)
        from .readers import UTC_FORMATS
        # (only such a time gets an offset in these formats; the build has not used its day yet, also after a
        # rebuild, until the slide images are read the same way: found by review)
        now_local = lambda r, s: s.get("format") in UTC_FORMATS and zone(s.get("acquired"))
        # the build corrected the image with another day's slide images ("nearest day, 2026-03-06")
        elsewhere = lambda r, s: (r.get("flat_field") or "same session") != "same session" and s.get(DAY_COLUMN)             and s[DAY_COLUMN] not in (r.get("flat_field") or "")
        other_zone = lambda r, s: zone(r.get("acquired")) and zone(r["acquired"]) != zone(s.get("acquired"))
        utc = 0 if (summary(project) or {}).get("utc_days") else sum(
            1 for r, s in pairs if now_local(r, s) and not other_zone(r, s) and (lacks(r, s) or elsewhere(r, s)))
        # (a date with a time zone is never one written day first)
        days = sum(1 for r, s in pairs if s.get("format") != "Leica LIF" and not zone(s.get("acquired")) and lacks(r, s)
                   and s[DAY_COLUMN] != acquired_day(r.get("acquired", "")))
        if leica:
            out["lines"] += [f"the flat-field imaging day of {leica} coded Leica image{'s' if leica != 1 else ''} is now "
                             f"read from the file; choose the slide images again so theirs are read the same way"]
            out["kinds"].append("slides")
        # 1.26.20: a Zeiss laser scanning microscope's scan zoom is read (before, a detector's: 1). An image
        # whose zoom the slide images were not read with: slide images of its settings and objective at
        # another zoom, none at its own; until they are chosen again (the summary then says scan_zoom), also
        # after a rebuild. Counted from the sessions, not the value, so a zoom that did not change is never
        # counted (found by review)
        from .flatfield import session_key
        sessions = [] if (summary(project) or {}).get("scan_zoom") else (summary(project) or {}).get("sessions") or []

        def other_zoom(s, among=None):
            system, settings, _ = session_key({k: v for k, v in s.items() if k != DAY_COLUMN})
            plain = " | ".join(x for x in (str(s.get("settings") or ""), str(s.get("objective") or "")) if x)
            mine = [x for x in (sessions if among is None else among) if x.get("system") == system]
            return not any(x.get("settings") == settings for x in mine) and any(
                x.get("settings") != settings and (not plain or x.get("settings") == plain
                                                    or str(x.get("settings")).startswith(plain + " | "))
                for x in mine)
        zoomed = sum(1 for r, s in pairs if s.get("format") in ("Zeiss CZI", "Olympus FluoView") and other_zoom(s))
        # 1.26.25: a Leica zoom is read to the two decimals LAS X shows; until the slide images are read the same
        # way (the summary then says leica_zoom), also after a rebuild
        # only after a new scan read them so (found by review: a project measured before 1.26.25 has the very
        # split this fixes, and its card would have said so without any change)
        from .flatfield import leica_zoom_from_scan
        held_ = summary(project) or {}
        leica_zoomed = 0 if held_.get("leica_zoom") or not leica_zoom_from_scan(project) else sum(
            1 for r, s in pairs if s.get("format") == "Leica LIF" and other_zoom(s, held_.get("sessions") or []))
        if leica_zoomed:
            out["lines"] += [f"the flat-field zoom of {leica_zoomed} coded Leica image{'s' if leica_zoomed != 1 else ''} "
                             f"is now read to two decimals, as LAS X shows it; choose the slide images again so "
                             f"theirs are read the same way"]
            out["kinds"].append("slides")
        if zoomed:
            out["lines"] += [f"the flat-field zoom of {zoomed} coded image{'s' if zoomed != 1 else ''} is now the "
                             f"scan zoom; choose the slide images again so theirs are read the same way"]
            out["kinds"].append("slides")
        # 1.26.23: an image saved by LAS AF (a TCS SP5; Scan data names its model) now has its objective and zoom,
        # which are part of its flat-field session; until the slide images are read the same way (the summary
        # then says lasaf_objective), also after a rebuild
        held = summary(project) or {}
        lasaf = 0 if not held.get("sessions") or held.get("lasaf_objective") else sum(
            1 for r, s in pairs if s.get("format") == "Leica LIF" and s.get("model")
            and ((s.get("objective") or "").strip() or (s.get("zoom") or "").strip()))
        if lasaf:
            out["lines"] += [f"the flat-field objective and zoom of {lasaf} coded Leica image{'s' if lasaf != 1 else ''} "
                             f"(LAS AF) are now read from the file; choose the slide images again so theirs are read "
                             f"the same way"]
            out["kinds"].append("slides")
        if utc:
            out["lines"] += [f"the flat-field imaging day of {utc} coded image{'s' if utc != 1 else ''} changes: the file "
                             f"records the time in UTC, now read in this computer's time zone; choose the slide images "
                             f"again so theirs are read the same way"]
            out["kinds"].append("slides")
        # a Leica (or UTC) date is given in the time zone of the computer that runs Scan data (found by
        # review): a scan elsewhere can move an image to the day before or after
        moved = sum(1 for r, s in pairs if s.get("format") in ("Leica LIF",) + UTC_FORMATS
                    and zone(r.get("acquired")) and zone(s.get("acquired"))
                    and zone(r["acquired"]) != zone(s["acquired"]) and s.get(DAY_COLUMN)
                    and s[DAY_COLUMN] != acquired_day(r["acquired"]))
        if moved:
            out["lines"] += [f"the flat-field imaging day of {moved} coded image{'s' if moved != 1 else ''} changes: "
                             f"this computer is in another time zone than the one that ran Scan data before; scan there, "
                             f"or choose the slide images again"]
            out["kinds"].append("zone")
        if days:      # review of 1.26.31: also Nikon dates read day first by the frame clock, OME 2008-09 dates
            out["lines"] += [f"the flat-field imaging day of {days} coded image{'s' if days != 1 else ''} is now read "
                             f"from {'their' if days != 1 else 'its'} date (a date written day first, or one not read before); before "
                             f"scoring begins, this can change {'their' if days != 1 else 'its'} flat-field correction; choose "
                             f"the slide images again so theirs are read the same way"]
            out["kinds"].append("day")
    # 1.26.23: "left" (a coded image no longer passes the inclusion rules: a rebuild that keeps the codes
    # would stop until the image or the rule is restored); 1.26.27: "ruled" (a coded image matches an
    # exclusion rule added since: it stays coded and unblinding leaves it out, so nothing stops)
    # 1.26.21: kinds says what each line asks for, for the Build card: "rebuild" (a rebuild that keeps the
    # codes applies it, and the line goes); "slides" (it stays, also after a rebuild, until the slide images
    # are chosen again, which rebuilds the blind set itself); "day" (a rebuild applies it with the nearest
    # day's slide images; choosing them again gives the day its own); "zone" (a rebuild would apply the
    # other time zone's day: scan on the computer that scanned before)
    assert len(out["kinds"]) == len(out["lines"])
    _scan_changes[str(project)] = (stamp, out)
    return out


def scan_change_lines(project, changes):
    """1.26.21: scan_changes' lines as the Build card shows them: every line, each a sentence with its own
    next step (scan_changes' kinds). Once scoring has begun, choosing the slide images again is no longer
    offered and a rebuild keeps every coded image's flat-field correction as recorded
    (Correction.keep_coded), so a line about the flat-field day or zoom asks for nothing and is left out
    (the Build log still says which images keep their correction)."""
    from .flatfield import lock_reason
    steps = {
        "rebuild": "Rebuild, keeping the current codes, to use it.",
        "slides": "Choose the slide images again to use it (Flat-field correction, Sessions, Start again).",
        "day": "Choose the slide images again to use it (Flat-field correction, Sessions, Start again). "
               "A rebuild alone uses it with the nearest day's slide images.",
        "zone": "Scan again on the computer that scanned before, or choose the slide images again. "
                "Do not rebuild before that.",
        "left": "Until every coded image passes again, a rebuild that keeps the codes, and Add new images, would "
                "stop. If a setting caused this, setting it back lets the build go on.",
        "ruled": "They keep their codes, and unblinding leaves them out and lists them.",
    }
    if "ruled" in changes["kinds"]:
        if changes["lines"][changes["kinds"].index("ruled")].startswith("1 ") and not scored_blind(project):       # one image (found by review)
            steps["ruled"] = "It keeps its code, and unblinding leaves it out and lists it."
        if not lock_reason(project):
            steps["ruled"] += " Before scoring begins, Rebuild with NEW codes leaves " + (
                "it" if steps["ruled"].startswith("It") else "them") + " out of the blind set."
    # 1.26.23: while a coded image no longer passes, a rebuild that keeps the codes stops (choosing the slide
    # images again ends in one too), so every other step waits for it (found by review)
    if "left" in changes["kinds"]:
        for kind in ("rebuild", "slides", "day", "zone"):
            steps[kind] = "Once every coded image passes the inclusion rules again: " + steps[kind][:1].lower() + steps[kind][1:]
        if not lock_reason(project):
            steps["left"] += " Before scoring begins, Rebuild with NEW codes builds without them."
    locked = None
    out = []
    lefts = changes["kinds"].count("left")       # the "left" step is said once, after the last such line
    for line, kind in zip(changes["lines"], changes["kinds"]):
        if kind == "left":
            lefts -= 1
            if lefts:
                out.append(f"{line[:1].upper()}{line[1:]}.")
                continue
        if kind == "ruled" and scored_blind(project):      # a number told whether the added image was one the rule fits
            line = "some coded images match an exclusion rule added after they were coded"
        if kind == "replaced":
            held = held_by(project, changes["replaced"])
            out.append(f"{line[:1].upper()}{line[1:]}. " + (
                f"{held[:1].upper()}{held[1:]}, so a rebuild stops: it could put another picture under a saved score or outline. {PUT_BACK}"
                if held else steps["rebuild"]))
            continue
        if kind.startswith("channels"):
            # 1.26.22: a rebuild always uses the new reading; the line says how many of these images are already
            # scored or in a second scorer's package (counts only, and none while blind), as those would change
            codes = set(changes.get("channel_codes", {}).get(line, []))
            scored, packaged = locked_codes(project)
            ns, np_ = len(codes & scored), len(codes & packaged)
            step = steps["rebuild"]
            one = len(codes) == 1
            if scored_blind(project):
                ns, np_ = 0, 0
                step += (" Images already scored could look different then." if scored else "") + (
                    " A second scorer's package could then no longer be imported." if packaged else "") + (
                    " Build will list the codes in key/channels_changed.csv, which the scorer does not see." if scored or packaged else "")
            if ns:
                step += " It is already scored and would look different." if one else                     f" {ns} of them {'are' if ns != 1 else 'is'} already scored and would look different."
            if np_:
                step += (" It is" if one else f" {np_} {'are' if np_ != 1 else 'is'}") +                     " in a second scorer's package, which could then no longer be imported."
            if ns or np_:
                step += " Build will list the codes in key/channels_changed.csv, which the scorer does not see."
            out.append(f"{line[:1].upper()}{line[1:]}. {step}")
            continue
        if kind not in ("rebuild", "left", "ruled"):
            if locked is None:
                locked = bool(lock_reason(project))
            if locked:
                continue
        what = line
        for cut in ("; before scoring begins,", "; choose the slide images again", "; scan there,"):
            what = what.split(cut)[0]
        out.append(f"{what[:1].upper()}{what[1:]}. {steps[kind]}")
    return out
