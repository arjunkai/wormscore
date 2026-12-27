"""Whether the results still belong to the scores, genotypes and settings they were made from.

Unblinding writes a checksum of each into outputs/unblinded/made_from.json. The home page compares them, so
results made before a change are not shown as if they were current. Checksums, not file times, which copying a
project can change. Projects unblinded before this file existed say nothing until they are unblinded again.
"""
import hashlib
import json
import re
from pathlib import Path

from .config import DEFAULTS
from .files import read_csv

MADE_FROM = "made_from.json"
BLEED = "bleed-through measurement"            # in the Methods draft only: no result is made from it


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _file(path, text=None):
    return _sha(text.encode() if text else path.read_bytes()) if path.is_file() else ""


def _scores(path, text=None):
    """The answers without the time each was saved: the same answers saved again change no result."""
    if not path.is_file():
        return ""
    rows = [{k: v for k, v in r.items() if k != "saved"} for r in read_csv(path, text)]
    return _sha(json.dumps(sorted(rows, key=lambda r: r.get("code") or ""), sort_keys=True).encode())


def _set(value, default):
    """Only what differs from wormscore's own defaults: a later version that adds a setting changes nothing here."""
    if not isinstance(value, dict) or not isinstance(default, dict):
        return value
    out = {k: _set(v, default.get(k)) for k, v in value.items() if k not in default or v != default[k]}
    return {k: v for k, v in out.items() if k in default or v not in ("", None, [], {})}


def _bleed(project):
    """The bleed-through measured on controls, without the time: measured again with the same result, it says the same. "" for
    a project without any, whose made_from.json stays as it was."""
    from .bleed import results
    got = {k: {x: v for x, v in r.items() if x != "measured"} for k, r in results(project).items()}
    return _sha(json.dumps(got, sort_keys=True).encode()) if got else ""


def _bleed_after_unblind(project):
    """Whether log.md has a bleed-through check below the last Unblind: for results made when there was none yet, or made by
    an earlier version, which kept no checksum of it."""
    from .bleed import LOG_TITLE
    try:
        titles = re.findall(r"^## \d{4}-\d\d-\d\d \d\d:\d\d (.+?)\s*$", (Path(project) / "log.md").read_text(encoding="utf-8"), re.M)
    except OSError:
        return False
    last = lambda t: max((i for i, x in enumerate(titles) if x == t), default=-1)
    return last(LOG_TITLE) > last("unblinded") >= 0


def _genotypes(rows):
    """Each code's genotype, and the image it repeats."""
    return _sha(json.dumps(sorted((r["code"], r.get("genotype", ""), r.get("repeat_of") or "") for r in rows)).encode())


def _only_added(project, then):
    """Whether the key is the one the results were made from (its checksum) but for images added to it since."""
    rows = read_csv(Path(project) / "key" / "key.csv")
    return any(_genotypes([r for r in rows if (r.get("added_on") or "") < at]) == then for at in {r.get("added_on") for r in rows if r.get("added_on")})


def made_from(project, cfg):
    """{what, as the home page names it: checksum}."""
    p = Path(project)
    key = p / "key" / "key.csv"
    settings = [*(_set(cfg[k], DEFAULTS[k]) for k in ("scoring", "unblinding", "measurement", "reliability")),
                [[s.get("name"), s.get("exclude", [])] for s in cfg["sources"]]]
    others = sorted((p / "scorers").glob("*/scoring/scores.csv")) if (p / "scorers").is_dir() else []
    bleed = _bleed(p)
    from .rescan import made_on_another_reporter         # until these are scored again on the reporter there is now
    on = json.dumps(made_on_another_reporter(p)[0], sort_keys=True)
    from .older_neurons import settled                         # what an earlier version saved is compared as it is read
    now, table, outlines = settled(p, cfg), p / "scoring" / "scores.csv", p / "scoring" / "roi_measurements.csv"
    return {"scores": _scores(table, now.get(table)) + (_sha(on.encode()) if on != "{}" else ""),
            "outlines": _file(outlines, now.get(outlines)),
            "genotypes": _genotypes(read_csv(key) if key.is_file() else []),
            "criteria or analysis settings": _sha(json.dumps(settings, sort_keys=True).encode()),
            "second scorer's scores": _sha("".join(f.parent.parent.name + _scores(f) for f in others).encode()),
            **({BLEED: bleed} if bleed else {})}


def record(made, out):
    """made: made_from() taken before the scores were read, so a score saved while the results are being made
    shows as a change."""
    (Path(out) / MADE_FROM).write_text(json.dumps(made, indent=1) + "\n", encoding="utf-8")


def changed_since(project, cfg):
    """What changed since the results were made, e.g. ["scores"]; [] if nothing did or it is not known."""
    f = Path(project) / "outputs" / "unblinded" / MADE_FROM
    try:
        then = json.loads(f.read_text(encoding="utf-8"))
        now = made_from(project, cfg)
    except (OSError, ValueError, KeyError):
        return []
    changed = [k for k, v in now.items() if (then[k] != v if k in then else k == BLEED and _bleed_after_unblind(project))]
    # images were added: it said that the genotypes had changed, which no image's had
    return ["set of images" if k == "genotypes" and _only_added(project, then[k]) else k for k in changed]
