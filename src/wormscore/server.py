"""Local scoring app. Listens only on 127.0.0.1, so nothing leaves this computer.

Serves the blind image set and saves scores and drawn regions. It never reads the
key/ folder and never sends brightness numbers to the page, so the numbers cannot
influence the calls while scoring.
"""
import csv
import datetime as dt
import hashlib
import io
import json
import re
import socket
import sys
import threading
import time
from functools import cached_property
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import config as C, neurons, older_neurons
from .files import DRAFTS, OUTLINED_LATE, append_log, bytes_of, differs_from_saved, first_revealed, history_files, history_for, patiently, text_of

STATIC = Path(__file__).resolve().parent / "static"
STATIC_FILES = {"app.js": "text/javascript; charset=utf-8", "form.js": "text/javascript; charset=utf-8", "terms.js": "text/javascript; charset=utf-8", "style.css": "text/css; charset=utf-8",
                "form.css": "text/css; charset=utf-8", "geist.woff2": "font/woff2",
                "icon.svg": "image/svg+xml",
                "icon-192.png": "image/png", "icon-512.png": "image/png",
                "manifest.webmanifest": "application/manifest+json"}
CODE = re.compile(r"^W\d{4,6}$")
LOCAL_HOSTS = ("127.0.0.1", "localhost")


class LocalServer(ThreadingHTTPServer):
    """An HTTP server that owns its port alone. Python's default lets a second server bind a
    port that is already in use on Windows, which would split requests between two servers.
    On macOS and Linux address reuse only lets a restart take the port back at once (a closed
    server's connections block it for about a minute otherwise); a second live server is
    still refused there."""
    allow_reuse_address = sys.platform != "win32"
    request_queue_size = 128          # Python's 5 are not enough for two pages that open at once: Windows turned a script or a picture away

    def server_bind(self):
        if sys.platform == "win32" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()
ROI_FIELDS = ["code", "region", "source", "area_um2", "peak_raw", "peak_filtered", "mean_mip",
              "background_mip", "peak_minus_bg", "mean_mip_minus_bg", "best_z", "n_z",
              "best_z_at_stack_edge", "mean_best_plane", "background_best_plane", "mean_best_minus_bg",
              "integrated_best_minus_bg", "stack_sum_minus_bg", "saturated_px_mip", "ring_px", "user_bg_mip",
              "user_bg_best_plane", "mean_mip_minus_user_bg", "mean_best_minus_user_bg"]


def score_fields(cfg):
    sc = cfg["scoring"]
    fields = ["code", "saved", "usable", "unusable_reason", "count_this_image", "cells_seen"]
    for i in range(1, len(sc["neurons"]) + 1):
        fields.append(f"n{i}_call")
        if sc["sides"]:
            fields.append(f"n{i}_side")
        fields += [f"n{i}_{q['id']}" for q in sc["neuron_questions"]]
    # 1.14.0: for each side, left then right (nothing is added for a form without such questions)
    fields += [f"{s}_{q['id']}" for q in sc.get("side_questions") or [] for s in ("left", "right")]
    fields += [f"a_{q['id']}" for q in sc.get("animal_questions") or []]      # 1.4.0: once per animal
    return fields + ["confidence", "display_preset_when_saved", "flag_answers", "notes"]


def scores_of(project):
    """The saved scores by code. 1.26.3: when scores.json is gone (deleted, or lost by a file-sync program) but scores.csv is still
    there, they are read from it, so the next save does not write scores.csv again with that one score only, and the
    list still shows what is scored."""
    f, table = (Path(project) / "scoring" / n for n in ("scores.json", "scores.csv"))
    if f.exists():
        return older_neurons.under_its_list(project, json.loads(text_of(f)))
    out = {}
    if table.is_file():
        with open(table, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                code = r.pop("code", None) or ""
                if not CODE.match(code):
                    continue
                s = {k: unsafe_cell(v) for k, v in r.items() if k and v is not None}
                try:
                    s["flag_answers"] = json.loads(s.get("flag_answers") or "{}")
                except ValueError:
                    s["flag_answers"] = {}
                out[code] = s
    return out


def score_row(code, s):
    """One saved score as a row of scores.csv and score_history.csv."""
    return {k: safe_cell(v) for k, v in {**s, "code": code, "flag_answers": json.dumps(s.get("flag_answers", {}))}.items()}


def score_table(cfg, scores):
    """scores.csv's text: each saved score with the answers the criteria in cfg ask for."""
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, fieldnames=score_fields(cfg), extrasaction="ignore")
    w.writeheader()
    w.writerows(score_row(c, scores[c]) for c in sorted(scores))
    return out.getvalue()


def safe_cell(v):
    """Stop spreadsheet programs from running text typed into the app as a formula."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


def unsafe_cell(v):
    """The text safe_cell wrote, as it was typed."""
    if isinstance(v, str) and v[:1] == "'" and v[1:2] in ("=", "+", "-", "@", "\t", "\r"):
        return v[1:]
    return v


class ScoreRefused(ValueError):
    """A score with an answer the scoring criteria do not have (review of 1.26.31: scores were stored unchecked)."""


def checked_score(body, cfg):
    """The score as it will be stored: every answer of the form checked against the answers it allows, and the
    answer to a per-neuron question that the neuron's call skips cleared, as the page clears it (a page restored
    from a draft, or an older page, could send one). Raises ScoreRefused."""
    from .scorers import form_answers
    from .stats import CONFIDENCE
    if not isinstance(body, dict):
        raise ScoreRefused("The score is not filled in.")
    sc = cfg["scoring"]
    allowed = form_answers(cfg)
    if sc.get("sides"):
        # the page offers "side ?" (unknown) besides the sides set in the criteria
        allowed |= {f"n{i}_side": set(sc["sides"]) | {"", "unknown"} for i in range(1, len(sc["neurons"]) + 1)}
    allowed["confidence"] = set(CONFIDENCE["options"]) | {""}
    for k, ok in allowed.items():
        v = body.get(k, "")
        if not isinstance(v, str) or v not in ok:
            raise ScoreRefused(f"{v!r} for {k} is not an answer the scoring criteria allow. Reload the page.")
    for k in ("unusable_reason", "notes", "display_preset_when_saved"):
        if not isinstance(body.get(k, ""), (str, type(None))) or len(body.get(k) or "") > 5000:
            raise ScoreRefused(f"{k} is not an answer the scoring criteria allow. Reload the page.")
    flags = body.get("flag_answers", {})
    if not isinstance(flags, dict) or not all(isinstance(a, str) and isinstance(b, (str, bool)) for a, b in flags.items()):
        raise ScoreRefused("flag_answers is not an answer the scoring criteria allow. Reload the page.")
    out = dict(body)
    for i in range(1, len(sc["neurons"]) + 1):
        for q in sc["neuron_questions"]:
            if out.get(f"n{i}_call") in (q.get("skip_when_calls") or []):
                out[f"n{i}_{q['id']}"] = ""
    return out


class FileBusy(Exception):
    """A results file another program holds open (Excel locks a CSV it shows)."""


def check_writable(*paths):
    """Find a locked file before anything is written, so a save is all or nothing."""
    for p in paths:
        if p.exists():
            try:
                with open(p, "r+b"):
                    pass
            except PermissionError:
                raise FileBusy(f"{p.name} is open in another program (Excel?). Close it, then save again.")


BODY_LIMIT = 16 * 1024 * 1024    # bytes: a score or a page of outlines is far smaller
BODY_TIMEOUT = 30                # seconds to wait for the rest of a request


def read_body_first(handler, limit=BODY_LIMIT):
    """Review of 1.26.31: read the whole request body before any answer that depends on it. The servers answered
    some requests (another project's window, an unknown address) from the headers alone and closed with the body
    unread; when the body came in a second send, as http.client and a busy browser send it, Windows reset the
    connection and the page got "lost connection" (WinError 10053) instead of the answer. Called after the checks
    that need only the headers (a local Host, a JSON body, a local origin), so a request from elsewhere is never
    read. A body over the limit, which no page of the app sends, is refused (413) unread; a sender that stops
    halfway gives up after BODY_TIMEOUT. One request per connection (HTTP/1.0), so the body is kept in memory for
    the handler to read. Returns False when the request was refused."""
    import io
    try:
        n = int(handler.headers.get("Content-Length") or 0)
    except ValueError:
        n = -1
    if n < 0 or n > limit:
        handler.close_connection = True
        handler.send_error(413)
        return False
    handler.connection.settimeout(BODY_TIMEOUT)
    handler.rfile = io.BytesIO(handler.rfile.read(n) if n else b"")
    return True


HEAVY_LOCK = threading.RLock()


def heavy_imports():
    """numpy, Pillow and the measurement code (which loads scipy) are needed only to measure
    regions. Loading them here, not when this file is imported, keeps them out of the app
    window's start (home.py imports this file); the window loads them in the background.

    Only one thread loads them at a time. The background preload and the first project status
    (scorers -> pipeline -> measure) used to load them at the same moment, and the import then
    sometimes failed with "cannot import name 'measure' from 'wormscore'"."""
    with HEAVY_LOCK:
        import numpy
        from PIL import Image, ImageDraw
        from . import measure
        from . import pipeline, scorers  # noqa: F401  (loaded here so no other thread loads them first)
    return numpy, Image, ImageDraw, measure


def first_save_imports():
    """What the first save of a project needs on top of that: it records the criteria and the analysis plan, and the plan's code
    loads scipy.stats. That was done at the first Save, which took 2 to 7 seconds; now in the background, as soon as a window is open."""
    heavy_imports()
    with HEAVY_LOCK:
        from . import analysis, criteriafile, inclusion, ranks, stats  # noqa: F401


def centre_mask(roi, h, w):
    """The pixels whose centre is inside a drawn region. Pixel x covers x to x + 1 on the page (its centre is
    x + 0.5), as in ImageJ, which decides by the centre too (OvalRoi.contains, PolygonFiller)."""
    np, _, _, _ = heavy_imports()
    out = np.zeros((h, w), bool)
    if roi["type"] == "ellipse":
        cx, cy, rx, ry = (float(roi[k]) for k in ("cx", "cy", "rx", "ry"))
        if rx <= 0 or ry <= 0:
            return out
        x, y = (np.arange(w) + 0.5 - cx) / rx, (np.arange(h) + 0.5 - cy) / ry
        return x[None, :] ** 2 + y[:, None] ** 2 <= 1
    pts = np.array(roi["points"], float).reshape(-1, 2)
    xs = np.arange(w) + 0.5
    for (x1, y1), (x2, y2) in zip(pts, np.roll(pts, -1, axis=0)):
        if y1 == y2:
            continue
        ys = np.arange(h) + 0.5
        rows = np.nonzero((ys >= min(y1, y2)) & (ys < max(y1, y2)))[0]     # each side crosses a row once
        at = x1 + (ys[rows] - y1) * (x2 - x1) / (y2 - y1)
        out[rows] ^= xs[None, :] >= at[:, None]
    return out


def roi_mask(roi, h, w, cands, rule=""):
    """The pixels of a region. rule: the blind set's meta.json "outline_rule". A blind set built before the rule
    has none: the pixels under the line count as inside too, so its regions are half a pixel larger all round
    (a circle of radius 8 pixels: 10% more area), and a project never mixes the two.
    An outline found from a click ("clicked", 1.30.0) follows the pixels' edges and holds exactly the pixels found,
    in any blind set, as an accepted suggestion does."""
    np, Image, ImageDraw, _ = heavy_imports()
    if roi["type"] == "candidate":
        return cands[f"arr_{roi['rank'] - 1}"]
    if rule == CENTRE or roi.get("clicked"):
        return centre_mask(roi, h, w)
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    if roi["type"] == "ellipse":
        cx, cy, rx, ry = roi["cx"], roi["cy"], roi["rx"], roi["ry"]
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=1)
    else:
        d.polygon([tuple(p) for p in roi["points"]], fill=1)
    return np.array(im, bool)


CENTRE = "centre"        # meta.json "outline_rule" of a blind set whose drawn regions hold the pixels centred in them


def picture_of(path):
    """A picture file's pixels. The file is read patiently: one held for a moment by a virus scanner or a sync program
    failed the image, or the saving of its outlines (1.30.0)."""
    import io
    np, Image, _, _ = heavy_imports()
    return np.array(Image.open(io.BytesIO(bytes_of(path))))


def saturated_mask(d):
    """A flat-field corrected image's saturated pixels (saturated.png, 1.21.0), or None."""
    f = Path(d) / "saturated.png"
    return picture_of(f) > 0 if f.is_file() else None


def click_asked(body, meta):
    """What the page asked with a click, checked: {"x", "y", "view", "z", "channel"}, or None when it is not a place in
    this image (the page sends no such thing)."""
    x, y, view, z = body.get("x"), body.get("y"), body.get("view", "mip"), body.get("z", 0)
    number = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    if not number(x) or not number(y) or not (0 <= x < meta["width"] and 0 <= y < meta["height"]):
        return None                                  # not a number (NaN) fails both comparisons
    if view not in ("mip", "plane") or isinstance(z, bool) or not isinstance(z, int) or not 0 <= z < meta["n_z"]:
        return None
    if body.get("channel", "reporter") not in ("reporter", "identity", "both"):
        return None
    return {"x": x, "y": y, "view": view, "z": z, "channel": body.get("channel", "reporter")}


def cell_clicked(read_plane, meta, asked, cfg):
    """The outline of the cell at a click (measure.cell_at), as a region the page can keep, or None when no cell stands
    out there. It is found on what the page shows: the projection or the plane, of the reporter or of the identity
    channel (with both shown, the one suggested cells are found on). read_plane(channel, z) gives one plane.
    Only the planes' pixels around the click are filtered. No brightness is sent to the page."""
    from concurrent.futures import ThreadPoolExecutor
    np, _, _, M = heavy_imports()
    size = cfg["measurement"]["median_filter_px"]
    ident, channel = cfg.get("identity"), asked["channel"]
    if channel == "both":
        channel = "identity" if ident and ident.get("spots_from") == "identity" else "reporter"
    if not meta.get("has_identity"):
        channel = "reporter"
    y, x = int(asked["y"]), int(asked["x"])
    pad = int(np.ceil(M.click_window_um(cfg) / meta["pixel_um"])) + 2 + int(size)
    y0, x0 = max(0, y - pad), max(0, x - pad)
    near = lambda z: np.array(read_plane(channel, z)[y0:y + pad + 1, x0:x + pad + 1])
    if asked["view"] == "plane":
        stack = near(asked["z"])[None]
    else:
        with ThreadPoolExecutor(max_workers=4) as pool:
            stack = np.stack(list(pool.map(near, range(meta["n_z"]))))
    mask, _ = M.cell_at(M.median_filter_stack(stack, size).max(0), meta["pixel_um"], y - y0, x - x0, cfg)
    if mask is None:
        return None
    clicked = {"x": round(float(asked["x"]), 1), "y": round(float(asked["y"]), 1), "view": asked["view"],
               **({"z": asked["z"]} if asked["view"] == "plane" else {}),
               **({"channel": channel} if meta.get("has_identity") else {})}
    return {"type": "polygon", "points": [[px + x0, py + y0] for px, py in M.outline_of(mask)], "source": "click",
            "clicked": clicked}


def filtered_near(raw, masks, size):
    """The median-filtered stack, worked out only around the regions (1.26.9). The filtered values are
    read only inside the regions, and a filtered pixel depends only on the pixels within the filter's
    width of it, so filtering a rectangle around the regions (wider than them by the filter's width, or up
    to the image edge) gives exactly the values that filtering every plane in full gives there. Outside
    the rectangle the result is zero and is never read. Filtering a whole 2048 x 2048 x 50 stack took most
    of the time of saving outlines."""
    np, _, _, M = heavy_imports()
    filt = np.zeros_like(raw)
    if not masks:
        return filt
    union = np.logical_or.reduce(masks)
    ys, xs = np.nonzero(union.any(1))[0], np.nonzero(union.any(0))[0]
    pad = int(size) + 1
    y0, y1 = max(0, ys[0] - pad), min(raw.shape[1], ys[-1] + 1 + pad)
    x0, x1 = max(0, xs[0] - pad), min(raw.shape[2], xs[-1] + 1 + pad)
    filt[:, y0:y1, x0:x1] = M.median_filter_stack(raw[:, y0:y1, x0:x1], size)
    return filt


def measure_regions(code, raw, cands, meta, rois, cfg, sat_mask=None):
    """Measure drawn or suggested regions on one image stack. cands maps "arr_<rank-1>" to the
    suggested cells' masks. Used when a scorer saves regions, and by Browse images (not saved)."""
    np, _, _, M = heavy_imports()
    h, w = raw.shape[1:]
    masks = {r["label"]: roi_mask(r, h, w, cands, meta.get("outline_rule")) for r in rois}
    cells = {k: m for k, m in masks.items() if k != "background" and m.any()}
    filt = filtered_near(raw, list(cells.values()), cfg["measurement"]["median_filter_px"])
    exclude = np.zeros((h, w), bool)
    for m in cells.values():
        exclude |= m
    user_bg = masks.get("background")
    rows = []
    for label, m in cells.items():
        r = M.measure_region(raw, filt, m, exclude, meta["pixel_um"], meta["saturation_value"], cfg, sat_mask)
        if user_bg is not None and user_bg.any():
            bz = r["best_z"]
            r["user_bg_mip"] = float(np.median(raw.max(0)[user_bg]))
            r["user_bg_best_plane"] = float(np.median(raw[bz][user_bg]))
            r["mean_mip_minus_user_bg"] = round(r["mean_mip"] - r["user_bg_mip"], 2)
            r["mean_best_minus_user_bg"] = round(r["mean_best_plane"] - r["user_bg_best_plane"], 2)
        source = next((x.get("source", "drawn") for x in rois if x["label"] == label), "drawn")
        rows.append({"code": code, "region": label, "source": source, **r})
    return rows


class Project:
    def __init__(self, path):
        self.path = Path(path)
        self.cfg = C.load(self.path)
        self.blind = self.path / "blind"
        self.scoring = self.path / "scoring"
        self.lock = threading.Lock()
        # Windows cannot replace a file while it is read. The page reads scores and drafts while they are
        # saved, so reading and replacing a file take turns (a draft was lost in 2 of 1,200 moves).
        self.files = threading.RLock()
        # The order in which requests to save outlines arrived, and per code the latest one written.
        # Outlines are measured outside the lock, so two saves of one code (two scoring windows) can
        # finish in the other order; the one that arrived earlier is then not written over the later one.
        self.roi_arrived = 0
        self.roi_written = {}
        self.roi_order = threading.Lock()
        self.last_seen = time.time()   # the desktop app closes only after the page has gone quiet
        self.unsaved = {}              # what the page says is not saved on its image: {"answers", "outlines"} (desktop.py asks)
        self.pages = neurons.pages(self.path, self.cfg["scoring"]["neurons"])       # the lists that pages opened before can have
        # Sent back by the page with every request, so a scoring window left open from another
        # project can never save into this one (both would use the same port).
        self.id = hashlib.sha256(str(self.path.resolve()).lower().encode()).hexdigest()[:16]
        if not self.blind.is_dir() and (self.path / "blind_previous").is_dir():
            # 1.26.16: a rebuild cut off (the computer shut down) in the moment it exchanged the blind set
            (self.path / "blind_previous").rename(self.blind)
        if not self.blind.is_dir():
            raise SystemExit(f"No blind/ folder in {self.path}. Run 'wormscore prepare' first.")

    @property
    def neurons_id(self):
        return neurons.list_id(self.cfg["scoring"]["neurons"], self.pages)

    def shown(self):
        """What the page shows of the settings, and which neurons it has."""
        return {"neurons_id": self.neurons_id,
                "marker": self.cfg["marker"]["label"], "marker_color": C.marker_color(self.cfg),
                "identity": ({"label": self.cfg["identity"]["label"], "color": C.identity_color(self.cfg)}
                             if self.cfg.get("identity") else None),
                **C.identity_extra_page(self.cfg), "scoring": self.cfg["scoring"]}

    @cached_property
    def edition(self):
        """What a page has of this project, by a short name: the criteria, what the channels are called, the images built. A page that
        was open while they changed (a browser tab stays open, and connects again by itself) has another one: nothing is saved from
        it, and it loads the new ones."""
        built = sorted((d.name, self.image_version(d.name)) for d in self.blind.iterdir() if (d / "meta.json").exists())
        return hashlib.sha256(json.dumps([self.shown(), built], sort_keys=True).encode()).hexdigest()[:12]

    def load(self, name, default):
        with self.files:
            if name == "scores.json":
                return scores_of(self.path)
            f = self.scoring / name
            return json.loads(text_of(f)) if f.is_file() else default

    def save(self, name, obj):
        self.scoring.mkdir(exist_ok=True)
        tmp = self.scoring / (name + ".tmp")
        with self.files:
            tmp.write_text(json.dumps(obj, indent=1), encoding="utf-8")
            patiently(lambda: tmp.replace(self.scoring / name))

    def read_drafts(self):
        """The drafts file. A file that is there and cannot be opened is an error, not "no drafts": writing
        after it would drop every other image's draft."""
        with self.files:
            try:
                return json.loads(text_of(self.path / DRAFTS / "drafts.json"))
            except (FileNotFoundError, ValueError):
                return {}

    def drafts(self):
        try:
            return self.read_drafts()
        except OSError:
            return {}

    def draft_of(self, code, drafts, scores):
        """The unsaved answers of one image, or None when there are none, or they are what is saved."""
        d = drafts.get(code)
        return d if d and (code not in scores or differs_from_saved(d.get("values") or {}, scores[code])) else None

    def set_draft(self, code, values, shown=None):
        """Keep (values, and the range they were given on) or drop (None) the unsaved answers for one image. Answers that are the saved ones are not
        kept: the copy written while a slow first Save ran stayed behind, and the image said it was never saved.
        Returns whether a copy is kept."""
        with self.files:
            d = self.read_drafts()
            saved = self.load("scores.json", {}).get(code) if values is not None else None
            if values is None or (saved and not differs_from_saved(values, saved)):
                if code not in d:
                    return False
                d.pop(code)
            else:
                d[code] = {"values": values, "at": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), **({"range": shown} if shown else {}),
                           **older_neurons.listed(self.path, self.cfg["scoring"]["neurons"], True)}
            folder = self.path / DRAFTS
            folder.mkdir(exist_ok=True)
            tmp = folder / "drafts.json.tmp"
            tmp.write_text(json.dumps(d, indent=1), encoding="utf-8")
            patiently(lambda: tmp.replace(folder / "drafts.json"))
            return code in d

    def meta(self, code):
        return json.loads(text_of(self.blind / code / "meta.json"))

    def image_version(self, code):
        """Part of every image address: a new build or another project on this port gets new
        addresses, so the browser never shows a cached picture of a different image."""
        stamp = (self.blind / code / "meta.json").stat().st_mtime_ns
        return hashlib.sha256(f"{self.id}:{stamp}".encode()).hexdigest()[:12]

    def save_score(self, code, body):
        checked = checked_score(body, self.cfg)      # in place: the caller names the stored score from body
        body.clear()
        body.update(checked)
        check_writable(self.scoring / "scores.json", self.scoring / "scores.csv", *[*history_files(self.path).values()][-1:])
        hist, new, before = history_for(self.path, score_fields(self.cfg))
        scores = self.load("scores.json", {})
        if not scores and not self.cfg.get("scorer_package"):
            # The first score locks the form: record the one the scorer is answering, before the
            # score's own time stamp, so unblinding can check nothing changed after it.
            from .scoreform import record_first_score
            first_save_imports()          # loaded already, or waited for: never by two threads at once
            try:
                record_first_score(self.path, self.cfg)
            except OSError:
                pass
        body.update(neurons.left_beside(self.path, scores.get(code, {}), self.cfg["scoring"]["neurons"], score_fields(self.cfg)))
        body["saved"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        scores[code] = body
        self.save("scores.json", scores)
        self.set_draft(code, None)
        with open(self.scoring / "scores.csv", "w", newline="", encoding="utf-8") as fh:
            fh.write(score_table(self.cfg, scores))
        if before and not self.cfg.get("scorer_package"):
            append_log(self.path, "score history goes on in a new file", [
                f"scoring/{hist.name}: every save of a score from here on. The criteria ask for other answers than the columns of {before.name}, "
                "which stays as it is."])
        with open(hist, "a", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=score_fields(self.cfg), extrasaction="ignore")
            if new:
                w.writeheader()
            w.writerow(score_row(code, body))
        return body["saved"]

    def measure_rois(self, code, rois):
        import io
        np, _, _, M = heavy_imports()
        meta = self.meta(code)
        d = self.blind / code
        raw = np.stack([M.unpack16(picture_of(d / "planes" / f"z{z:02d}.png")) for z in range(meta["n_z"])])
        cands = np.load(io.BytesIO(bytes_of(d / "candidates.npz")))
        return measure_regions(code, raw, cands, meta, rois, self.cfg, saturated_mask(d))

    def cell_clicked(self, code, body):
        """cell_clicked for a coded image; "bad" when the request names no place in it."""
        M = heavy_imports()[3]
        meta, d = self.meta(code), self.blind / code
        asked = click_asked(body, meta)
        if asked is None:
            return "bad"
        return cell_clicked(lambda ch, z: picture_of(d / "identity" / f"z{z:02d}.png") if ch == "identity"
                            else M.unpack16(picture_of(d / "planes" / f"z{z:02d}.png")), meta, asked, self.cfg)

    ROI_FILES = ("rois.json", "roi_measurements.json", "roi_measurements.csv")

    def note_outlined_late(self, code, before, rois):
        """Outlines keep no time, so nothing told the ones drawn, changed or removed once the genotypes were revealed
        from the ones made blind. Those are named here ({code: time}); a project never unblinded gets no such file."""
        if before == rois or self.cfg.get("scorer_package") or not first_revealed(self.path):
            return
        late = self.load(OUTLINED_LATE, {})
        late[code] = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.save(OUTLINED_LATE, late)

    def roi_ticket(self):
        """A number for a request to save outlines, in the order the requests arrive."""
        with self.roi_order:
            self.roi_arrived += 1
            return self.roi_arrived

    def rois_version(self, code, rois=None):
        """A short name for the outlines now saved for a code, worked out from rois.json (nothing more is
        stored). A scoring window keeps the one it loaded or last saved; if another window has saved
        other outlines since, the names differ. The same outlines always give the same name. Given the
        outlines just read, it names those, so a save landing between two reads cannot pair old outlines
        with the new name."""
        rois = older_neurons.plain((self.load("rois.json", {}).get(code) if rois is None else rois) or [])
        return hashlib.sha256(json.dumps(rois, sort_keys=True).encode()).hexdigest()[:12]

    NOT_READ = object()

    def score_version(self, code, score=NOT_READ):
        """The same for the score saved for a code (rois_version for outlines): a short name worked out
        from scores.json, nothing more stored. Each save has its own time, so each save gets a new name.
        Given the score just read (None: no score), it names that one, so a save landing between two
        reads cannot pair the old score with the new name (found by review)."""
        if score is self.NOT_READ:
            score = self.load("scores.json", {}).get(code)
        return hashlib.sha256(json.dumps(score, sort_keys=True).encode()).hexdigest()[:12]

    def save_rois_in_order(self, code, rois, rows, ticket):
        """Write the outlines unless a request that arrived later has already written this code's
        (call with the lock held). Returns whether they were written. The last click wins whatever
        order the measuring finishes in; a later request that fails writes nothing, so an earlier
        one is still saved."""
        if self.roi_written.get(code, 0) > ticket:
            return False
        self.save_rois(code, rois, rows)
        self.roi_written[code] = ticket
        return True

    def save_rois(self, code, rois, rows=None):
        """rows: the regions' measurements if they were already made (the server measures before it
        takes the lock that saves share, so a score can be saved meanwhile); None measures here."""
        check_writable(*(self.scoring / n for n in self.ROI_FILES))
        if rows is None:
            rows = self.measure_rois(code, rois) if rois else []
        all_rois, rois = self.load("rois.json", {}), older_neurons.plain(rois)
        self.note_outlined_late(code, older_neurons.plain(all_rois.get(code) or []), rois)     # first: a save cut off here must not hide it
        all_rois[code] = older_neurons.outlined(self.path, self.cfg["scoring"]["neurons"], all_rois.get(code) or [], rois)
        self.save("rois.json", all_rois)
        meas = self.load("roi_measurements.json", {})
        meas[code] = rows
        self.save("roi_measurements.json", meas)
        fields = ROI_FIELDS + (["background_sd_best_plane"] if C.dim_cutoff(self.cfg) else [])
        with open(self.scoring / "roi_measurements.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            for c in sorted(meas):
                w.writerows(meas[c])


def relabelled(rois, names):
    """The outlines with other names for their neurons ({name: new name})."""
    return [{**r, "label": names.get(r["label"], r["label"])} for r in rois] if names else rois


def make_handler(project):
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

        def send_file(self, path, ctype):
            data = bytes_of(path)
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store" if ctype.startswith("text") else "max-age=3600")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def local_request(self):
            """Only answer requests addressed to this computer. A web page on another site that
            tries to reach the app through a DNS trick arrives with a different Host header."""
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
            return host in LOCAL_HOSTS

        def other_project(self):
            """A page from another project's scoring window, left open on this port."""
            sent = self.headers.get("X-Wormscore-Project")
            if sent and sent != project.id:
                self.send_json({"ok": False, "error": "other project"}, 409)
                return True
            return False

        def failed(self, exc):
            """Say what went wrong instead of dropping the connection, which the page would show as
            "lost connection". Only the error type and a file name inside the project are sent."""
            if isinstance(exc, FileBusy):
                return self.send_json({"ok": False, "error": str(exc)}, 423)
            name = Path(exc.filename).name if isinstance(exc, OSError) and exc.filename else ""
            why = exc.strerror if isinstance(exc, OSError) and exc.strerror else type(exc).__name__
            if sys.stderr:      # None in the windowed app
                sys.stderr.write(f"wormscore scoring server error: {type(exc).__name__}: {exc}\n")
            where = f": {name}" if name else ""
            self.send_json({"ok": False, "error": f"wormscore could not do that ({why}{where})."}, 500)

        def do_GET(self):
            try:
                self.get()
            except (ConnectionError, BrokenPipeError):
                pass
            except Exception as exc:
                self.failed(exc)

        def do_POST(self):
            try:
                self.post()
            except (ConnectionError, BrokenPipeError):
                pass
            except Exception as exc:
                self.failed(exc)

        def get(self):
            if not self.local_request():
                return self.send_error(403)
            if self.other_project():
                return
            project.last_seen = time.time()
            parts = [p for p in self.path.split("?")[0].split("/") if p]
            if parts == ["api", "ping"]:
                return self.send_json({"ok": True, "edition": project.edition, "revealed": bool(first_revealed(project.path))})
            if not parts:
                return self.send_file(STATIC / "index.html", "text/html; charset=utf-8")
            if parts[0] == "static" and len(parts) == 2 and parts[1] in STATIC_FILES:
                return self.send_file(STATIC / parts[1], STATIC_FILES[parts[1]])
            if parts[0] == "favicon.ico":
                return self.send_file(STATIC / "icon.svg", "image/svg+xml")
            if parts[0] == "img" and 3 <= len(parts) <= 4 and CODE.match(parts[1]) \
                    and all(re.fullmatch(r"[A-Za-z0-9_.]+", p) and ".." not in p for p in parts[2:]):
                p = (project.blind / parts[1]).joinpath(*parts[2:])
                if p.suffix == ".png" and p.is_file() and project.blind.resolve() in p.resolve().parents:
                    return self.send_file(p, "image/png")
            if parts[0] == "criteria" and len(parts) == 2:
                from .scoreform import image_file
                f = image_file(project.path, "criteria/" + parts[1])
                if f is not None and f.is_file():
                    return self.send_file(f, "image/png" if f.suffix == ".png" else "image/jpeg")
            if parts == ["api", "config"]:
                return self.send_json({"project_name": project.cfg["project_name"], "project_id": project.id,
                                       "can_start": getattr(project, "can_start", False), "edition": project.edition, **project.shown(),
                                       "has_home": bool(getattr(project, "show_home", None)),
                                       "revealed": bool(first_revealed(project.path)),        # a score saved now is not blind
                                       "neurons_known": sorted(project.pages),
                                       "min_scored": project.cfg["unblinding"]["min_scored_worms"]})
            if parts == ["api", "worms"]:
                from .ranks import unlisted_answers
                scores, rois, drafts = project.load("scores.json", {}), project.load("rois.json", {}), project.drafts()
                worms = []
                order = (project.cfg.get("scorer_package") or {}).get("order") or []
                rank = {c: i for i, c in enumerate(order)}
                for d in sorted(project.blind.iterdir(), key=lambda d: (rank.get(d.name, len(rank)), d.name)):
                    if not (d / "meta.json").exists():
                        continue
                    meta = json.loads(text_of(d / "meta.json"))
                    saved = scores.get(d.name, {})
                    answered = saved.get("flag_answers", {})
                    worms.append({"code": d.name, "scored": d.name in scores, "has_roi": bool(rois.get(d.name)),
                                  "draft": project.draft_of(d.name, drafts, scores) is not None,
                                  # a call or an answer that was renamed or removed since: to score again
                                  "left": bool(unlisted_answers({f"score_{k}": v for k, v in saved.items() if isinstance(v, str)}, project.cfg)),
                                  "unanswered_flags": len([f for f in meta["flags"] if f["id"] not in answered])})
                return self.send_json({"worms": worms})
            if parts[:2] == ["api", "worm"] and len(parts) == 3 and CODE.match(parts[2]) \
                    and (project.blind / parts[2]).is_dir():
                code = parts[2]
                rois = older_neurons.plain(project.load("rois.json", {}).get(code, []))
                score = project.load("scores.json", {}).get(code)
                draft = project.draft_of(code, project.drafts(), {code: score} if score else {})
                got = older_neurons.lists(project.path, project.cfg["scoring"]["neurons"], True)
                if draft and (said := older_neurons.said_of(older_neurons.as_score(draft), got)):
                    draft = {**draft, "said": said}
                return self.send_json({"meta": project.meta(code), "img_v": project.image_version(code), "score": score,
                                       "rois": rois, "rois_v": project.rois_version(code, rois),
                                       "score_v": project.score_version(code, score), "draft": draft})
            if parts[:2] == ["api", "worm"] and len(parts) == 4 and parts[3] == "rois-version" and CODE.match(parts[2])                     and (project.blind / parts[2]).is_dir():
                # which outlines are saved now: a window asks when it is looked at again
                return self.send_json({"version": project.rois_version(parts[2])})
            if parts[:2] == ["api", "worm"] and len(parts) == 4 and parts[3] == "score-version" and CODE.match(parts[2]) \
                    and (project.blind / parts[2]).is_dir():
                return self.send_json({"version": project.score_version(parts[2])})
            self.send_error(404)

        def post(self):
            # Saves must come from the app's own page: a local Host, a JSON body (other sites
            # cannot send one without a permission check this server never grants), and, if the
            # browser says where the request came from, that origin must be this server.
            origin = self.headers.get("Origin")
            if not self.local_request() or self.headers.get("Content-Type", "").split(";")[0] != "application/json" \
                    or (origin and origin.split("://")[-1].rsplit(":", 1)[0] not in LOCAL_HOSTS):
                return self.send_error(403)
            if not read_body_first(self):
                return
            if self.other_project():
                return
            if not self.headers.get("X-Wormscore-Project"):
                # review of 1.26.31: a save that names no project was accepted; every page request names its
                # project once the page has loaded, so a request without one is not this project's page
                return self.send_json({"ok": False, "error": "other project"}, 409)
            project.last_seen = time.time()
            parts = [p for p in self.path.split("/") if p]
            if parts == ["api", "unsaved"]:
                said = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                project.unsaved.update({k: said.get(k) is True for k in ("answers", "outlines")})
                return self.send_json({"ok": True})
            if parts == ["api", "home"]:
                go = getattr(project, "show_home", None)        # set by home.py: the project's own page comes to the front
                if go:
                    go()
                return self.send_json({"ok": bool(go)})
            if len(parts) != 4 or parts[:2] != ["api", "worm"] or not CODE.match(parts[2]) \
                    or not (project.blind / parts[2]).is_dir():
                return self.send_error(404)
            code, what = parts[2], parts[3]
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            except json.JSONDecodeError:
                return self.send_error(400)
            # What was not saved in a page with other criteria comes with the list of neurons that page had. One that is not known here (the list
            # was changed by hand, or by another version) could put a call on another neuron: nothing is taken from it, nor from a page
            # of a version up to 1.30.1, which does not say what it has.
            had = body.get("neurons_id") if isinstance(body, dict) else None
            if self.headers.get("X-Wormscore-Edition") != project.edition or had not in (None, project.neurons_id, *project.pages):
                return self.send_json({"ok": False, "error": "changed"}, 409)
            now = project.pages.get(had, {})            # {neuron: its name now}
            if what == "cell":
                # 1.30.0: the outline of the cell clicked. Read only, so no lock; the answer is a shape, never a number
                found = project.cell_clicked(code, body) if isinstance(body, dict) else "bad"
                return self.send_error(400) if found == "bad" else self.send_json({"ok": True, "region": found})
            if what == "rois":
                # 1.26.9: measured before the lock is taken (reading and measuring a large stack takes
                # seconds), so saving a score or a draft never waits for it. Only the writing is locked.
                sent = body.get("rois", [])
                rois = relabelled(sent, now)
                ticket = project.roi_ticket()       # before measuring: the order of the clicks
                check_writable(*(project.scoring / n for n in project.ROI_FILES))
                rows = project.measure_rois(code, rois) if rois else []
                # Two windows that save one after the other ("loaded": the version the page got with the
                # image or with its last save). Outlines keep no history, so other outlines saved since
                # this window loaded its own are not replaced unless the scorer said so ("replace": the
                # page asked); the save is then told it replaced them. Scores keep every save in
                # score_history.csv, so a score is saved and told instead.
                loaded, told = body.get("loaded"), {}
                with project.lock:
                    there = relabelled(project.load("rois.json", {}).get(code) or [], {b: a for a, b in now.items()})
                    before = project.rois_version(code, there) if isinstance(loaded, str) else None
                    # a later click already saved (overlapping saves): that is said as before, not asked
                    conflict = before is not None and before not in (loaded, project.rois_version(code, sent)) \
                        and body.get("replace") is not True and project.roi_written.get(code, 0) <= ticket
                    written = not conflict and project.save_rois_in_order(code, rois, rows, ticket)
                    if written and before is not None:
                        told["version"] = project.rois_version(code)
                        if before not in (loaded, told["version"]):
                            told["replaced"] = True
                if conflict:
                    return self.send_json({"ok": False, "conflict": True})
                if not written:
                    # another window saved this code's outlines after this click, and finished first
                    return self.send_json({"ok": False, "superseded": True})
                # Only confirm the save; the numbers stay in the CSV, not on screen.
                return self.send_json({"ok": True, "n_regions": len(rois), **told})
            with project.lock:
                if what == "score":
                    # As for outlines: the later save wins, and is told when it replaced a score saved since its
                    # window loaded the image ("loaded"). "loaded" is not part of the score, so it is not stored.
                    loaded, told = body.pop("loaded", None), {}
                    before = project.score_version(code) if isinstance(loaded, str) else None
                    try:
                        saved = project.save_score(code, body)
                    except ScoreRefused as exc:
                        return self.send_json({"ok": False, "error": str(exc)}, 400)
                    if before is not None:
                        told["version"] = project.score_version(code, body)     # the score just written
                        if before != loaded:
                            told["replaced"] = True
                    if first_revealed(project.path):
                        told["not_blind"] = True
                    return self.send_json({"ok": True, "saved": saved, **told})
                if what == "draft":
                    values, kept = body.get("values"), False
                    if now and isinstance(values, dict):
                        values = neurons.still_asked(values, [*now.values()], project.cfg["scoring"]["neurons"])
                    if body.get("discard") is True:
                        project.set_draft(code, None)
                    elif isinstance(values, dict) and len(values) <= 200 and all(
                            isinstance(k, str) and isinstance(v, str) and len(k) <= 100 and len(v) <= 2000
                            for k, v in values.items()):
                        kept = project.set_draft(code, values, body["range"] if body.get("range") in ("full", "enhanced", "faint") else None)
                    else:
                        return self.send_error(400)
                    return self.send_json({"ok": True, "kept": kept})
            self.send_error(404)

    return Handler


def make_server(project_path, port=8765):
    project = Project(project_path)
    srv = LocalServer(("127.0.0.1", port), make_handler(project))
    srv.project = project
    return srv


def serve(project_path, port=8765, open_browser=True, log=print):
    srv = make_server(project_path, port)
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    log(f"Scoring app running at {url}  (Ctrl+C to stop)")
    if open_browser:
        import webbrowser
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    preload = threading.Timer(1, first_save_imports)          # while the first image is looked at
    preload.daemon = True
    preload.start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
