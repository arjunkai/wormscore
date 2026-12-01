"""Open image: one microscope file on its own, in the Browse images viewer, without making a project (1.28.0).

The home page's Open image... button (or `wormscore open FILE`) reads the file as Scan data would and shows each
image in it with both display ranges, the suggested cells, 3D and measuring, as Browse images does before a build.
Nothing is saved.

Blinding: a file inside an image folder of a project on the home page's list is checked against that project, on
every request as Browse is:
- while the project is scored blind (between Build blind set and Unblind, or with its key away), the file does not
  open, so this cannot get around the Browse lock;
- otherwise each image viewed is recorded in that project, as Browse images records it (log.md and
  outputs/browsed_images.csv), and the next Build and the Methods draft say so.
A project that is not on the list is not known to wormscore, so a file of it opens unrecorded, as in Fiji.
"""
import copy
import datetime as dt
import hashlib
import os
import threading
import time
from collections import OrderedDict
from pathlib import Path

from . import config as C
from .browse import BROWSED, Browse, browse_state, make_handler, write_view
from .files import read_csv
from .server import LocalServer

SESSION_TAG = "(Open image)"     # ends the session column of browsed_images.csv for views made here
FORMATS = ("*.lif", "*.czi", "*.nd2", "*.oib", "*.oif", "*.oir", "*.tif", "*.tiff")
LOCKED = ("{file} is in an image folder of {project}, which is being scored blind, so it does not open here. "
          "It opens again after Unblind.")


def base_config(name):
    """The default settings, as a new project has them, named after the file."""
    cfg = C.apply_identity(copy.deepcopy(C.DEFAULTS), None)
    cfg["project_name"] = name
    cfg["sources"] = []
    return cfg


def read_file(path):
    """Every image in the file as Scan data reads it (readers.images_in), with the default (GFP) settings."""
    from . import readers as R
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"{path} is not a file.")
    try:
        found = R.images_in(path, base_config(path.name))
    except (Exception, SystemExit) as exc:
        raise ValueError(f"wormscore could not read {path.name}: {R._no_formula(str(exc)[:200]) or type(exc).__name__}")
    if not found:
        raise ValueError(f"wormscore found no image in {path.name}.")
    return found


def fluorescence_channels(img):
    """[(index, name, role)] of the channels that are not brightfield."""
    names = img["channel_names"]
    return [(i, (names[i] if i < len(names) else "") or f"Channel {i + 1}", role)
            for i, role in enumerate(img["channel_roles"]) if role != "BF"]


def choices(path):
    """What the home page asks before opening: the channel to show, when the file has more than one fluorescence
    channel. {"name", "channels": [{"index", "name", "found"}], "suggested"} (channels empty when there is nothing
    to ask)."""
    from . import readers as R
    imgs = read_file(path)
    fl = fluorescence_channels(imgs[0])
    if not fl:
        raise ValueError(f"{Path(path).name} has no fluorescence channel to show (only brightfield).")
    marker = R.pick(imgs[0]["channel_roles"], "MARKER")
    chans = [{"index": i, "name": name, "found": "Read as the GFP reporter" if i == marker else ""} for i, name, _ in fl]
    chans.sort(key=lambda c: c["index"] != marker)
    return {"name": Path(path).name, "channels": chans if len(fl) > 1 else [],
            "suggested": marker if marker is not None else fl[0][0]}


def marker_settings(name, found_as_gfp):
    """The reporter settings for the channel shown: a preset whose names match the channel's (mCherry, YFP...),
    GFP when the reader found it as GFP, otherwise the channel's own name drawn in white."""
    low = (name or "").lower()
    best, length = None, 0
    for key, pr in C.PRESETS.items():
        for word in [key, pr.get("label", ""), *(pr.get("dye_names") or []), *(pr.get("channel_name_prefixes") or [])]:
            w = word.split("/")[-1].lower()
            if w and w in low and len(w) > length:
                best, length = key, len(w)
    if best:
        return C.resolve_marker({"preset": best})
    out = copy.deepcopy(C.DEFAULTS["marker"])
    if not found_as_gfp:
        out.update(label=name or "Reporter", color=[1, 1, 1])
    return out


def _norm(p):
    try:
        return os.path.normcase(str(Path(p).resolve()))
    except OSError:
        return os.path.normcase(str(Path(p).absolute()))


def owners(path, projects):
    """[(project folder, source, the file's path relative to that source's folder)] for the projects whose image
    folders hold the file. The copy wormscore reads (path) and the original (original_path) both count."""
    f = _norm(path)
    out = []
    for proj in projects:
        try:
            cfg = C.load(proj)
        except (Exception, SystemExit):
            continue
        for src in cfg.get("sources") or []:
            roots = {_norm(r) for r in (src.get("path"), src.get("original_path")) if r}
            root = next((r for r in roots if f.startswith(r.rstrip("\\/") + os.sep)), None)
            if root:
                out.append((Path(proj), src, os.path.relpath(f, root)))
                break
    return out


class SingleImage(Browse):
    """One file in the Browse viewer. Images are F1, F2... in the order of the file."""
    single = True

    def __init__(self, path, channel=None, projects=()):
        from . import readers as R
        self.image_file = Path(path)
        imgs = read_file(self.image_file)
        fl = fluorescence_channels(imgs[0])
        if not fl:
            raise SystemExit(f"{self.image_file.name} has no fluorescence channel to show (only brightfield).")
        marker = R.pick(imgs[0]["channel_roles"], "MARKER")
        if channel is None:
            channel = marker if marker is not None else fl[0][0]
        channel = int(channel)
        if channel not in [i for i, _, _ in fl]:
            raise SystemExit(f"{self.image_file.name} has no fluorescence channel {channel + 1}.")
        self.channel = channel
        self.channel_name = dict((i, n) for i, n, _ in fl)[channel]
        self.cfg = base_config(self.image_file.name)
        self.cfg["marker"] = marker_settings(self.channel_name, channel == marker)
        self.path = self.image_file
        self.lock = threading.Lock()
        self.last_seen = time.time()
        self.can_start = False
        self.id = hashlib.sha256(f"image:{_norm(self.image_file)}:{channel}".encode()).hexdigest()[:16]
        self.session = f"{dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {SESSION_TAG}"
        self.viewed, self.cache, self.corr = set(), OrderedDict(), None
        self.owners = [{"project": p, "source": src, "rel": rel, "logged": set()}
                       for p, src, rel in owners(self.image_file, projects)]
        state, why = self.lock_state()
        if state == "locked":
            raise SystemExit(why)
        width = max(1, len(str(len(imgs))))
        self.items = {}
        for n, img in enumerate(imgs, start=1):
            s = {**img, "local_path": str(self.image_file), "file": self.image_file.name, "relative_path": self.image_file.name,
                 "source": "", "genotype": "", "identity_channel": None,
                 "marker_channel": channel if channel < len(img["channel_roles"]) else None,
                 "bf_channel": R.pick(img["channel_roles"], "BF")}
            note = "" if s["marker_channel"] is not None else f"This image has no channel {channel + 1}."
            item_id = f"F{n:0{width}d}"
            self.items[item_id] = {"id": item_id, "coded": False, "row": s, "img": s, "note": note}
        # the projects a view is recorded in: after unblinding, not one whose blind set holds every image of the file
        self.recorded_in = [C.load(o["project"])["project_name"] for o in self.owners
                            if browse_state(o["project"])[0] != "after"
                            or not all(_coded(o["project"], self.project_row(o, it["row"])) for it in self.items.values())]

    # ------------------------------------------------------------ what Browse asks
    def state(self):
        return "single"

    def lock_state(self):
        """Locked while any project holding the file is scored blind; open otherwise."""
        for o in self.owners:
            state, _ = browse_state(o["project"])
            if state == "locked":
                name = C.load(o["project"])["project_name"]
                return "locked", LOCKED.format(file=self.image_file.name, project=name)
        return "before", ""

    def autofluor(self):
        return {}

    def info(self, it):
        s = it["row"]
        n_z, z = int(s.get("n_z") or 0), float(s.get("z_step_um") or 0)
        rows = [("File", s["file"]), ("Folder", str(self.image_file.parent)), ("Image in file", s.get("location_in_file", "")),
                ("Channel shown", f"{self.channel_name} (channel {self.channel + 1})"),
                ("Microscope", s.get("model") or s.get("system", "")), ("Settings", s.get("settings", "")),
                ("Objective", s.get("objective", "")), ("Pixel size", f"{float(s.get('pixel_um') or 0):.3f} µm"),
                ("Planes", f"{n_z}, {z:g} µm apart" if z else str(n_z)), ("Acquired", s.get("acquired", "")),
                ("Notes", "; ".join([it["note"], *s.get("flags", [])]).strip("; "))]
        return [{"k": k, "v": str(v)} for k, v in rows if str(v) != ""]

    def render(self, item_id, s):
        if s.get("marker_channel") is None:
            raise ValueError(self.items[item_id]["note"])
        return super().render(item_id, s)

    # ------------------------------------------------------------ the record
    def project_row(self, o, s):
        """The image as the project's scan lists it (for its genotype), or as its settings would list it."""
        inv = o["project"] / "outputs" / "inventory.csv"
        src = o["source"].get("name", "")
        for r in (read_csv(inv) if inv.is_file() else []):
            if r.get("source") == src and _same_rel(r.get("relative_path", ""), o["rel"]) \
                    and r.get("location_in_file") == s.get("location_in_file"):
                return r
        return {"genotype": C.genotype_for(o["source"], o["rel"]), "source": src, "file": self.image_file.name,
                "location_in_file": s.get("location_in_file", ""), "relative_path": o["rel"], "system": s.get("system", "")}

    def record_view(self, item_id):
        """Each image viewed is written down once per session in every project on the list that holds the file:
        before its build, and after Unblind for images not in its blind set (as Browse images does)."""
        with self.lock:
            if item_id in self.viewed:
                return
            s = self.items[item_id]["row"]
            for o in self.owners:
                state = browse_state(o["project"])[0]
                if state == "locked":
                    raise SystemExit(LOCKED.format(file=self.image_file.name, project=o["project"].name))
                row = self.project_row(o, s)
                if state == "after" and _coded(o["project"], row):
                    continue
                when = "after" if state == "after" else "before"
                write_view(o["project"], self.session, row, when, o["logged"], "open image",
                           f"Images opened on their own with Open image (file name visible), "
                           + ("before the blind set was built" if when == "before"
                              else "after unblinding, for images not in the blind set")
                           + f" (each image viewed is listed in outputs/{BROWSED}).")
            self.viewed.add(item_id)


def _same_rel(a, b):
    return os.path.normcase(a.replace("/", os.sep)) == os.path.normcase(b.replace("/", os.sep))


def _coded(project, row):
    """Whether the project's key holds this image (an inventory row; one made from settings is never coded)."""
    key = Path(project) / "key" / "key.csv"
    if not row.get("local_path") or not key.is_file():
        return False
    where = (os.path.normcase(row["local_path"]), row.get("location_in_file"))
    return any((os.path.normcase(r.get("local_path", "")), r.get("location_in_file")) == where for r in read_csv(key))


def make_server(path, channel=None, projects=(), port=8765):
    b = SingleImage(path, channel, projects)
    srv = LocalServer(("127.0.0.1", port), make_handler(b))
    srv.project = b
    return srv


def serve(path, channel=None, port=8765, open_browser=True, log=print):
    from .home import load_settings
    try:
        srv = make_server(path, channel, load_settings().get("recent") or [], port)
    except ValueError as exc:
        raise SystemExit(str(exc))
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    b = srv.project
    log(f"Showing {b.image_file.name} ({b.channel_name}) at {url}  (Ctrl+C to stop). Nothing is saved.")
    if b.recorded_in:
        log(f"The file is in {', '.join(b.recorded_in)}: each image viewed is recorded there.")
    if open_browser:
        import webbrowser
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
