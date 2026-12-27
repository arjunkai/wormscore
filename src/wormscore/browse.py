"""Browse images: look at images with their file names and genotypes, in the scoring viewer,
without scoring them. Nothing is saved from it except a record of what was viewed.

When it works (browse_state):
- before the blind set is built: every scanned image, read from its file when opened (nothing
  is written to disk). Each image viewed is recorded (log.md, outputs/browsed_images.csv), and
  the next Build and the Methods draft say so, because seeing genotypes before the scoring
  criteria are fixed should be on record (ARRIVE 2.0 item 5).
- after unblinding: coded images with their code, genotype and file, plus the images left out.
- never between Build blind set and Unblind, and never in a second scorer's package. The lock
  is checked here on every request, not only by the home screen's button.

A separate server from the scoring one (server.py), which never sends genotypes or file names.
"""
import csv
import datetime as dt
import hashlib
import io
import json
import re
import threading
import time
from collections import OrderedDict
from http.server import SimpleHTTPRequestHandler
from pathlib import Path

from . import __version__
from . import config as C
from .files import append_log, bytes_of, patiently, read_csv, text_of
from .server import (LOCAL_HOSTS, STATIC, STATIC_FILES, LocalServer, cell_clicked, click_asked, heavy_imports,
                     measure_regions, picture_of, read_body_first, saturated_mask)

ITEM = re.compile(r"^[WF]\d{4,6}$")        # W = a code (after unblinding), F = a scanned image
BROWSED = "browsed_images.csv"
BROWSED_FIELDS = ["viewed", "session", "genotype", "source", "file", "location_in_file", "relative_path", "system"]
LOCKED_WHY = ("Browsing is off while this project is scored blind: it shows file names and genotypes. "
              "It opens again after Unblind.")
PACKAGE_WHY = "This is a second scorer's package. It is scored blind, so browsing is off."
KEY_AWAY_WHY = ("Browsing is off: this project has a blind set, but its key is not in the key folder. "
                "Put the key back and unblind to browse again.")
CACHE_SIZE = 3


def browse_state(project):
    """('before' | 'after' | 'locked' | 'none', why). Reads file names and times only."""
    p = Path(project)
    from .scorers import package_info
    if package_info(p):
        return "locked", PACKAGE_WHY
    key = p / "key" / "key.csv"
    if not key.is_file():
        # Labs often move the key away while scoring, to keep it sealed. A blind set or saved
        # scores without a key means blind scoring, so browsing stays off.
        blind = p / "blind"
        if (blind.is_dir() and any(blind.iterdir())) or (p / "scoring").is_dir():
            return "locked", KEY_AWAY_WHY
        if not (p / "outputs" / "inventory.csv").is_file():
            return "none", "Run Scan data first."
        return "before", ""
    summary = p / "outputs" / "unblinded" / "summary.txt"
    # A rebuild or added images after unblinding rewrite the key, which locks browsing again. Review of 1.26.31:
    # unblinding records the key's checksum, which a copy or a touched file does not change; file times are
    # compared only for projects unblinded before (a copy that changes times could open or close browsing).
    stamp = p / "outputs" / "unblinded" / KEY_STAMP
    if stamp.is_file():
        # 1.30.0: a file held for a moment by a virus scanner or a sync program is waited for, up to a second; it read
        # as "scored blind", or failed the request. One held for longer keeps browsing off, and is named.
        try:
            same = text_of(stamp).strip() == key_checksum(key)
            built = built_since_unblinding(p)
        except OSError as exc:
            name = Path(exc.filename).name if exc.filename else "a file of the project"
            return "locked", (f"Browsing is off for now: {name} could not be read. If another program has it open, close it "
                              "there, then try again.")
        return ("after", "") if same and summary.is_file() and not built else ("locked", LOCKED_WHY)
    if summary.is_file() and summary.stat().st_mtime_ns >= key.stat().st_mtime_ns:
        return "after", ""
    return "locked", LOCKED_WHY


KEY_STAMP = "key_sha256.txt"


def built_since_unblinding(project):
    """Whether log.md records a Build (or Add new images) after its last unblinding: a new blind set, even if
    the key came out the same. Read in the log's order, which copying a project does not change."""
    log_path = Path(project) / "log.md"
    last = ""
    for line in (text_of(log_path).splitlines() if log_path.is_file() else []):
        if line.startswith("## "):
            title = line[20:].strip()
            if title == "unblinded":
                last = "unblinded"
            elif title.startswith("prepare") and last:
                last = "built"
    return last == "built"


def stamp_key(project, out=None):
    """Records the key as it is now as the one that was unblinded: at Unblind, and when a genotype rule is changed afterwards. That is
    no new blind set, but Browse said "off while this project is scored blind", with the results on the page."""
    out = Path(out or Path(project) / "outputs" / "unblinded")        # out: the results while they are being written
    (out / KEY_STAMP).write_text(key_checksum(Path(project) / "key" / "key.csv") + "\n", encoding="utf-8")


def key_checksum(key):
    """SHA-256 of key.csv's bytes."""
    return hashlib.sha256(bytes_of(key)).hexdigest()


def browsed_summary(project):
    """(images, sessions, first day, last day) viewed before the build, or None if never browsed."""
    f = Path(project) / "outputs" / BROWSED
    if not f.is_file():
        return None
    rows = [r for r in read_csv(f) if r.get("viewed")]
    if not rows:
        return None
    days = sorted(r["viewed"][:10] for r in rows)
    images = {(r["source"], r["relative_path"], r["location_in_file"]) for r in rows}
    return len(images), len({r["session"] for r in rows}), days[0], days[-1]


def browsed_how(project):
    """(which tools the views were made with, what they showed) for the record: "Browse images" with file names and
    genotypes, "Open image" (1.28.0, single.py) with file names, or both."""
    f = Path(project) / "outputs" / BROWSED
    sessions = {r["session"] for r in read_csv(f) if r.get("viewed")} if f.is_file() else set()
    single = {x for x in sessions if x.endswith("(Open image)")}
    if single and single == sessions:
        return "Open image", "file names"
    return ("Browse images and Open image" if single else "Browse images"), "file names and genotypes"


def browse_log_line(project):
    """The line Build adds to log.md when images were browsed before it (none otherwise)."""
    b = browsed_summary(project)
    if not b:
        return []
    n, k, first, last = b
    tools, shown = browsed_how(project)
    span = first if first == last else f"{first} to {last}"
    return [f"Viewed openly before this build ({tools}, {span}): {n} image{'s' if n != 1 else ''} in "
            f"{k} session{'s' if k != 1 else ''}, with {shown} visible "
            f"(outputs/{BROWSED})."]


class Browse:
    single = False               # True for one file opened on its own (single.SingleImage)
    centre = True                # outlines measured by pixel centres (server.roi_mask), as a new blind set's are
    grainy = True                # suggested cells and pixel size as in a new blind set (pipeline.blind_set_marks)

    def __init__(self, path):
        self.path = Path(path)
        self.cfg = C.load(self.path)
        if (self.path / "blind").is_dir():       # its other images are measured as its coded ones are
            from .pipeline import blind_set_marks
            marks = blind_set_marks(self.path)
            self.centre, self.grainy = marks["centre"], marks["grainy"]
        self.lock = threading.Lock()
        self.last_seen = time.time()
        self.can_start = False
        self.id = hashlib.sha256(("browse:" + str(self.path.resolve()).lower()).encode()).hexdigest()[:16]
        self.session = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.viewed = set()          # images recorded in this session
        self.logged = set()          # states whose log.md line this session has written
        self.cache = OrderedDict()   # rendered images, newest last (memory only)
        # Flat-field correction (1.21.0): images not yet coded are shown as Build would make them.
        # One without a reference session (Build would stop) is shown as recorded.
        from . import flatfield as FF
        try:
            self.corr = FF.load(self.path, self.cfg)
        except SystemExit:
            self.corr = None
        state, why = browse_state(self.path)
        if state in ("locked", "none"):
            raise SystemExit(why)
        self.items = self.list_items()

    # ------------------------------------------------------------ what can be browsed
    def state(self):
        return browse_state(self.path)[0]

    def list_items(self):
        from .pipeline import include_reason, load_images
        cfg, p = self.cfg, self.path
        images = load_images(p) if (p / "outputs" / "inventory.csv").is_file() else []
        where = lambda r: (r["local_path"], r["location_in_file"])
        items = []
        if self.state() == "after":
            key = sorted(read_csv(p / "key" / "key.csv"), key=lambda r: r["code"])
            by_place = {where(s): s for s in images}
            # 1.26.27: images an exclusion rule added after coding leaves out of the results say so, as in merged.csv
            from .unblind import excluded_after_scoring
            late = excluded_after_scoring(p, cfg, [r for r in key if not r.get("repeat_of")])
            for r in key:
                orig = r.get("repeat_of") or r["code"]
                gone = late.get(orig)          # the reason; "" when the rule gives none
                note = f"Hidden repeat of {r['repeat_of']}" if r.get("repeat_of") else ""
                if orig in late:
                    note = "; ".join(filter(None, [note, f"Left out of the results: {gone or 'an exclusion rule'}"]))
                items.append({"id": r["code"], "coded": True, "row": r, "img": by_place.get(where(r)), "note": note})
            coded = {where(r) for r in key}
            left = {where(r): r["reason"] for r in read_csv(p / "outputs" / "excluded.csv")
                    if r.get("local_path")} if (p / "outputs" / "excluded.csv").is_file() else {}
            rest = [s for s in images if where(s) not in coded]
        else:
            left, rest = {}, images
        width = max(4, len(str(len(rest))))
        for n, s in enumerate(rest, start=1):
            reason = left.get(where(s)) or include_reason(s, cfg)
            items.append({"id": f"F{n:0{width}d}", "coded": False, "row": s, "img": s,
                          "note": f"Left out: {reason}" if reason else ""})
        return {it["id"]: it for it in items}

    def autofluor(self):
        """After unblinding: the gut autofluorescence check's regions by code (1.22.0, shown here since 1.25.0),
        or {} if it has not run. A code whose outlines changed since has None. Read again whenever a file it is made from
        changes, as the check may run while Browse is open."""
        from . import autofluor as AF
        out = self.path / "outputs" / "unblinded"
        f = out / AF.RESULTS
        if self.state() != "after" or not f.is_file():
            return {}
        stamp = [x.stat().st_mtime_ns if x.is_file() else 0 for x in (f, out / AF.SUMMARY, out / "merged.csv",
                 self.path / "scoring" / "rois.json", self.path / "outputs" / "auto_measurements.csv")]
        if getattr(self, "_af", (None,))[0] != stamp:
            by_code = {}
            for r in read_csv(f):
                by_code.setdefault(r.get("code", ""), []).append(r)
            by_code.update({c: None for c in AF.older(self.path, AF.summary(self.path) or {}) if c in by_code})
            self._af = (stamp, by_code)
        return self._af[1]

    def scores(self):
        """The saved scores by code, for the list: read once, not once for each image."""
        try:
            return json.loads(text_of(self.path / "scoring" / "scores.json"))
        except (AttributeError, OSError, ValueError):          # one image on its own has no project
            return {}

    def regroup(self, code):
        """What the home page needs to write a genotype rule for one image's file: its folder in the settings, a pattern that fits this file and
        no other (a [ in its name stands for itself: "worm [1].czi" as a rule is "worm 1.czi"), and how many images the file holds."""
        path = lambda x: ((x.get("img") or {}).get("relative_path") or x["row"].get("relative_path") or x["row"].get("file") or "").replace("\\", "/")
        it = self.items.get(code)
        if not it or not path(it):
            return None
        source, name = it["row"].get("source", ""), it["row"].get("file") or path(it)
        here = [x for x in self.items.values() if x["row"].get("source", "") == source]
        alone = {path(x) for x in here if (x["row"].get("file") or path(x)) == name} == {path(it)}
        return {"source": source, "file": name, "match": (name if alone else path(it)).replace("[", "[[]"),
                "images": len({x["row"].get("location_in_file", "") for x in here if path(x) == path(it)})}

    def summary(self, it, scores=None):
        r = it["row"]
        out = {"code": it["id"], "coded": it["coded"], "genotype": r.get("genotype", ""),
               "file": r.get("file", ""), "location": r.get("location_in_file", ""), "note": it["note"]}
        got = (scores or {}).get(it["id"]) if it["coded"] else None          # coded: the project is unblinded, or Browse would be off
        if got:
            out["calls"] = ["not usable"] if got.get("usable") == "no" else \
                [got[k] for k in (f"n{i}_call" for i in range(1, len(self.cfg["scoring"]["neurons"]) + 1)) if got.get(k)]
        flagged = [x for x in self.autofluor().get(it["id"]) or [] if x.get("possibly_gut_autofluorescence") == "True"]
        if it["coded"] and flagged:
            out["autofluor"] = len(flagged)
        return out

    def autofluor_line(self, item_id):
        """The info panel's line on the gut autofluorescence check, or None if this code was not checked."""
        rows = self.autofluor().get(item_id, [])
        if rows is None:
            return "Checked before its outlines changed. Run the check again on the home page."
        if not rows:
            return None
        flagged = [x for x in rows if x.get("possibly_gut_autofluorescence") == "True"]
        ch = rows[0].get("channel", "")
        if not flagged:
            return f"Not flagged ({ch} channel)"
        names = ", ".join(x.get("region", "") for x in flagged)
        return f"Possibly, in {names} ({ch} channel)"

    def info(self, it):
        r, s = it["row"], it["img"] or it["row"]
        n_z = int(s.get("n_z") or 0)
        z = float(s.get("z_step_um") or 0)
        rows = [("Code", it["id"]) if it["coded"] else None,
                ("Genotype", r.get("genotype", "")),
                ("File", r.get("file", "")),
                ("Image in file", r.get("location_in_file", "")),
                ("Path", s.get("relative_path", "")) if s.get("relative_path") != r.get("file") else None,
                ("Microscope", s.get("model") or r.get("system", "")),
                ("Settings group", r.get("settings_group", "")) if it["coded"] else None,
                ("Settings", r.get("settings", "")),
                ("Objective", r.get("objective", "")),
                ("Pixel size", f"{float(s.get('pixel_um') or 0):.3f} µm"),
                ("Planes", f"{n_z}, {z:g} µm apart" if z else str(n_z)),
                ("Acquired", r.get("acquired", "")),
                ("Included", it["note"] or ("Yes" if not it["coded"] else
                                            "Yes" if r.get("counted_by_default") == "True" else
                                            "Yes (another image of this field is counted by default)")),
                ("Gut autofluorescence", self.autofluor_line(it["id"]) or "") if it["coded"] else None]
        return [{"k": k, "v": str(v)} for k, v in filter(None, rows) if str(v) != ""]

    # ------------------------------------------------------------ images
    def get(self, item_id):
        """meta, image version and the files' bytes (or a folder) for one image."""
        it = self.items[item_id]
        d = self.path / "blind" / item_id
        # 1.27.0: a coded image whose blind set folder is gone (deleted after unblinding to save space) is shown from its
        # original file, as images not in the blind set are; it opened nothing before
        if it["coded"] and ((d / "meta.json").is_file() or it["img"] is None):
            meta = json.loads(text_of(d / "meta.json"))
            v = hashlib.sha256(f"{self.id}:{(d / 'meta.json').stat().st_mtime_ns}".encode()).hexdigest()[:12]
            return {"meta": meta, "dir": d, "v": v}
        with self.lock:
            if item_id in self.cache:
                self.cache.move_to_end(item_id)
                return self.cache[item_id]
        got = self.render(item_id, it["img"])
        with self.lock:
            self.cache[item_id] = got
            while len(self.cache) > CACHE_SIZE:
                self.cache.popitem(last=False)
        return got

    def render(self, item_id, s):
        np, Image, _, M = heavy_imports()
        from .pipeline import encode_images, measuring_px, read_for_viewer, saturation_for, viewer_images
        if s.get("marker_channel") is None:
            raise ValueError(f"The {self.cfg['marker']['label']} channel of this image could not be identified, "
                             "so it cannot be shown.")
        if not float(s.get("pixel_um") or 0) > 0:      # 1.30.0: it said "division by zero"
            raise ValueError("This image gives no pixel size, and without one nothing in it can be found or measured. "
                             "Save it again with its pixel size in micrometres, then open it")
        cfg = self.cfg
        v = read_for_viewer(s, cfg, self.corr, self.grainy)
        raw, mip = v["raw"], v["mip"]
        sat = saturation_for(s, cfg)

        def png(name, picture):
            buf = io.BytesIO()
            picture.save(buf, format="PNG")
            return buf.getvalue()
        # the same list of files Build saves, encoded the same way (several at a time), kept in memory
        images = viewer_images(v)
        files = dict(zip([name for name, _ in images], encode_images(images, png)))
        del images
        # Build sets one Enhanced range per microscope from every included image. Before the build
        # there is none yet, so Enhanced uses the same formula on this image alone (and says so).
        lo = round(float(np.median(mip)))
        hi = round(float(np.percentile(mip, 99.9)))
        faint = round(float(np.percentile(mip, 99)))
        cands = []
        for rank, c in enumerate(v["cands"], start=1):
            ys, xs = np.nonzero(c["mask"])
            cands.append({"rank": rank, "y": c["y"], "x": c["x"],
                          "r": float(max(np.hypot(ys - c["y"], xs - c["x"]).max(), 2.0))})
        meta = {"code": item_id, "n_z": int(raw.shape[0]), "width": int(raw.shape[2]), "height": int(raw.shape[1]),
                "pixel_um": measuring_px(s, self.grainy), "z_step_um": s["z_step_um"],
                "display_um_per_px": cfg["display"]["display_um_per_px"], "frame_px": cfg["display"]["frame_px"],
                "has_brightfield": v["bf"] is not None, "full_range": [0, sat], "enhanced_range": [lo, max(hi, lo + 1)],
                "faint_range": [lo, max(faint, lo + 1)], **({"outline_rule": "centre"} if self.centre else {}),
                "enhanced_this_image": True, "saturation_value": sat, "flags": [], "candidates": cands,
                "same_field_as": [], "counted_by_default": True}
        if cfg.get("identity"):
            meta["has_identity"] = v["has_identity"]
        if cfg.get("identity_extra"):
            meta["identity_extra"] = [x is not None for x in v["extra"]]
        masks = {f"arr_{i}": c["mask"] for i, c in enumerate(v["cands"])}
        return {"meta": meta, "files": files, "masks": masks, "v": hashlib.sha256(f"{self.id}:{self.session}".encode()).hexdigest()[:12]}

    def file(self, item_id, name):
        got = self.get(item_id)
        if "files" in got:
            return got["files"].get(name)
        p = (got["dir"] / name)
        if p.suffix == ".png" and p.is_file() and got["dir"].resolve() in p.resolve().parents:
            return bytes_of(p)
        return None

    def measure(self, item_id, rois):
        np, Image, _, M = heavy_imports()
        got = self.get(item_id)
        meta = got["meta"]
        if "files" in got:
            raw = np.stack([M.unpack16(np.array(Image.open(io.BytesIO(got["files"][f"planes/z{z:02d}.png"]))))
                            for z in range(meta["n_z"])])
            cands = got["masks"]
            sat_mask = (np.array(Image.open(io.BytesIO(got["files"]["saturated.png"]))) > 0
                        if "saturated.png" in got["files"] else None)
        else:
            d = got["dir"]
            raw = np.stack([M.unpack16(picture_of(d / "planes" / f"z{z:02d}.png")) for z in range(meta["n_z"])])
            cands = np.load(io.BytesIO(bytes_of(d / "candidates.npz")))
            sat_mask = saturated_mask(d)
        return measure_regions(item_id, raw, cands, meta, rois, self.cfg, sat_mask)

    def cell_clicked(self, item_id, body):
        """The outline of the cell clicked (server.cell_clicked), read from the pictures shown; "bad" as there."""
        np, Image, _, M = heavy_imports()
        got = self.get(item_id)
        asked = click_asked(body, got["meta"])
        if asked is None:
            return "bad"

        def read_plane(channel, z):
            name = f"{'identity' if channel == 'identity' else 'planes'}/z{z:02d}.png"
            a = np.array(Image.open(io.BytesIO(got["files"][name]))) if "files" in got else picture_of(got["dir"] / name)
            return a if channel == "identity" else M.unpack16(a)
        return cell_clicked(read_plane, got["meta"], asked, self.cfg)

    def saved(self, item_id):
        """After unblinding: the scorer's saved answers and regions for a code (read only)."""
        if not self.items[item_id]["coded"]:
            return None, []
        def load(name):
            try:
                return json.loads(text_of(self.path / "scoring" / name))
            except (OSError, ValueError):
                return {}
        score = load("scores.json").get(item_id)
        if score is None:
            # 1.27.0: projects scored with early versions keep their scores in scoring/scores.csv only; Browse said
            # "No score was saved" for every code of them
            from .files import read_scores
            f = self.path / "scoring" / "scores.csv"
            row = next((r for r in (read_scores(f) if f.is_file() else []) if r.get("code") == item_id), None)
            if row:
                score = {k: v for k, v in row.items() if k != "code" and v not in ("", None)}
                score.setdefault("saved", "")
        return score, load("rois.json").get(item_id, [])

    # ------------------------------------------------------------ the record
    def record_view(self, item_id):
        """Each image that is not coded is written down once per session, before it is shown:
        before the build, and after Unblind (newly scanned images may be coded later)."""
        it = self.items[item_id]
        if it["coded"]:
            return
        state = self.state()
        if state not in ("before", "after"):
            return
        with self.lock:
            if item_id in self.viewed:
                return
            when = ("before the blind set was built" if state == "before"
                    else "after unblinding, for images not in the blind set")
            write_view(self.path, self.session, it["img"], state, self.logged, "browse images",
                       f"Images viewed with file names and genotypes visible, {when} "
                       f"(each image viewed is listed in outputs/{BROWSED}).")
            # only now: if the write failed, the next request tries again and shows nothing until it works
            self.viewed.add(item_id)

    def lock_state(self):
        """('before' | 'after' | 'locked' | 'none', why), checked on every request."""
        return browse_state(self.path)


def write_view(project, session, s, state, logged, title, line):
    """Append one viewed image to the project's outputs/browsed_images.csv, and the session's line to log.md the
    first time in each state (logged: the states already written). Build and the Methods draft read the file."""
    out = Path(project) / "outputs"
    out.mkdir(exist_ok=True)
    if state not in logged:
        append_log(project, title, [f"Software: wormscore {__version__}", line])
        logged.add(state)
    f = out / BROWSED
    new = not f.exists()
    with patiently(lambda: open(f, "a", newline="", encoding="utf-8")) as fh:
        w = csv.DictWriter(fh, fieldnames=BROWSED_FIELDS, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerow({"viewed": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "session": session,
                    **{k: s.get(k, "") for k in BROWSED_FIELDS[2:]}})


def make_handler(b):
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send_json(self, obj, status=200):
            body = json.dumps(obj).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def send_bytes(self, data, ctype, attachment=None):
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            if attachment:      # 1.27.0: a download, saved under this name (an ASCII name, and the full one as UTF-8)
                from urllib.parse import quote
                plain = re.sub(r'[^A-Za-z0-9._ -]+', "_", attachment)
                self.send_header("Content-Disposition", f"attachment; filename=\"{plain}\"; filename*=UTF-8''{quote(attachment)}")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def send_page_error(self, text):
            from .pages import app_theme, esc, page
            body = f'<main class="doc"><h1>Not available</h1><p>{esc(text)}</p></main>'
            self.send_bytes(page("Not available - wormscore", body, app_theme()).encode("utf-8"), "text/html; charset=utf-8")

        def local_request(self):
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
            return host in LOCAL_HOSTS

        def other_project(self):
            """A page from another project's window, left open on this port."""
            sent = self.headers.get("X-Wormscore-Project")
            if sent and sent != b.id:
                self.send_json({"ok": False, "error": "other project"}, 409)
                return True
            return False

        def refused(self):
            """The project is now being scored blind (or its key is away)."""
            state, why = b.lock_state()
            if state not in ("before", "after"):
                self.send_json({"ok": False, "error": why or LOCKED_WHY}, 423)
                return True
            return False

        def failed(self, exc):
            name = Path(exc.filename).name if isinstance(exc, OSError) and exc.filename else ""
            msg = str(exc) if isinstance(exc, (ValueError, SystemExit)) else \
                f"{exc.strerror}: {name}" if name and exc.strerror else type(exc).__name__
            self.send_json({"ok": False, "error": f"wormscore could not do that ({msg})."}, 500)

        def do_GET(self):
            try:
                self.get()
            except (ConnectionError, BrokenPipeError):
                pass
            except (Exception, SystemExit) as exc:
                self.failed(exc)

        def do_POST(self):
            try:
                self.post()
            except (ConnectionError, BrokenPipeError):
                pass
            except (Exception, SystemExit) as exc:
                self.failed(exc)

        def get(self):
            if not self.local_request():
                return self.send_error(403)
            if self.other_project():
                return
            b.last_seen = time.time()
            parts = [p for p in self.path.split("?")[0].split("/") if p]
            if parts == ["api", "ping"]:
                return self.send_json({"ok": True})
            if not parts:
                return self.send_bytes((STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
            if parts[0] == "static" and len(parts) == 2 and parts[1] in STATIC_FILES:
                return self.send_bytes((STATIC / parts[1]).read_bytes(), STATIC_FILES[parts[1]])
            if parts[0] == "favicon.ico":
                return self.send_bytes((STATIC / "icon.svg").read_bytes(), "image/svg+xml")
            if self.refused():
                return
            # 1.27.0: the imaging settings report and an image's full metadata, as pages of their own (report.py,
            # metadata.py). Only here, after the lock check above; the scoring server has neither.
            if parts == ["report"] and not b.single:
                from . import report
                try:
                    data, ctype, name = report.served(b, self.path.split("?", 1)[1] if "?" in self.path else "")
                except ValueError as exc:
                    return self.send_page_error(str(exc))
                return self.send_bytes(data, ctype, name)
            if len(parts) == 2 and parts[0] == "metadata" and parts[1].removesuffix(".txt") in b.items:
                from . import metadata
                item_id = parts[1].removesuffix(".txt")
                try:
                    if parts[1].endswith(".txt"):
                        data, name = metadata.text_for(b, item_id)
                        return self.send_bytes(data, "text/plain; charset=utf-8", name)
                    return self.send_bytes(metadata.page_for(b, item_id).encode("utf-8"), "text/html; charset=utf-8")
                except ValueError as exc:
                    return self.send_page_error(str(exc))
            if parts == ["api", "config"]:
                cfg = b.cfg
                return self.send_json({"mode": "browse", "stage": b.state(), "project_name": cfg["project_name"],
                                       "project_id": b.id, "can_start": b.can_start,
                                       "has_home": bool(getattr(b, "show_home", None)),
                                       "marker": cfg["marker"]["label"], "marker_color": C.marker_color(cfg),
                                       "identity": ({"label": cfg["identity"]["label"], "color": C.identity_color(cfg)}
                                                    if cfg.get("identity") else None),
                                       # review of 1.26.31: without it the page drew every extra channel white
                                       **C.identity_extra_page(cfg),
                                       "scoring": cfg["scoring"], "min_scored": 0,
                                       # 1.28.0: one file opened on its own (single.py), and the projects that record it
                                       "single": b.single, "recorded_in": getattr(b, "recorded_in", [])})
            if parts == ["api", "worms"]:
                scores = b.scores()
                return self.send_json({"worms": [b.summary(it, scores) for it in b.items.values()]})
            if len(parts) == 3 and parts[:2] == ["api", "worm"] and parts[2] in b.items:
                b.record_view(parts[2])      # written down before anything about it is sent
                got = b.get(parts[2])
                score, rois = b.saved(parts[2])
                return self.send_json({"meta": got["meta"], "img_v": got["v"], "info": b.info(b.items[parts[2]]),
                                       "score": score, "rois": rois, "draft": None})
            if parts[0] == "img" and 3 <= len(parts) <= 4 and parts[1] in b.items \
                    and all(re.fullmatch(r"[A-Za-z0-9_.]+", p) and ".." not in p for p in parts[2:]):
                b.record_view(parts[1])      # an image asked for directly is recorded too
                data = b.file(parts[1], "/".join(parts[2:]))
                if data is not None:
                    return self.send_bytes(data, "image/png")
            self.send_error(404)

        def post(self):
            origin = self.headers.get("Origin")
            if not self.local_request() or self.headers.get("Content-Type", "").split(";")[0] != "application/json" \
                    or (origin and origin.split("://")[-1].rsplit(":", 1)[0] not in LOCAL_HOSTS):
                return self.send_error(403)
            if not read_body_first(self):
                return
            if self.other_project() or self.refused():
                return
            b.last_seen = time.time()
            parts = [p for p in self.path.split("/") if p]
            if parts == ["api", "home"]:
                go = getattr(b, "show_home", None)        # set by home.py: the project's own page comes to the front
                try:
                    code = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}").get("regroup")
                except (AttributeError, json.JSONDecodeError):
                    return self.send_error(400)
                ask = b.regroup(code) if isinstance(code, str) else None
                if go:
                    go(ask) if ask else go()
                return self.send_json({"ok": bool(go)})
            # Measuring, and the outline of a cell clicked, are all this page can ask for; nothing is saved.
            if len(parts) != 4 or parts[:2] != ["api", "worm"] or parts[2] not in b.items \
                    or parts[3] not in ("measure", "cell"):
                return self.send_error(404)
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            except json.JSONDecodeError:
                return self.send_error(400)
            if parts[3] == "cell":
                found = b.cell_clicked(parts[2], body) if isinstance(body, dict) else "bad"
                return self.send_error(400) if found == "bad" else self.send_json({"ok": True, "region": found})
            rois = body.get("rois")
            if not isinstance(rois, list) or len(rois) > 20:
                return self.send_error(400)
            return self.send_json({"ok": True, "rows": b.measure(parts[2], rois)})

    return Handler


def make_server(project_path, port=8765):
    b = Browse(project_path)
    srv = LocalServer(("127.0.0.1", port), make_handler(b))
    srv.project = b
    return srv


def serve(project_path, port=8765, open_browser=True, log=print):
    srv = make_server(project_path, port)
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    log(f"Browse images running at {url}  (Ctrl+C to stop). File names and genotypes are visible.")
    if open_browser:
        import webbrowser
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
