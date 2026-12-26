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


def _file(path):
    return _sha(path.read_bytes()) if path.is_file() else ""


def _scores(path):
    """The answers without the time each was saved: the same answers saved again change no result."""
    if not path.is_file():
        return ""
    rows = [{k: v for k, v in r.items() if k != "saved"} for r in read_csv(path)]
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


def made_from(project, cfg):
    """{what, as the home page names it: checksum}."""
    p = Path(project)
    key = p / "key" / "key.csv"
    rows = sorted((r["code"], r.get("genotype", ""), r.get("repeat_of") or "") for r in read_csv(key)) if key.is_file() else []
    settings = [*(_set(cfg[k], DEFAULTS[k]) for k in ("scoring", "unblinding", "measurement", "reliability")),
                [[s.get("name"), s.get("exclude", [])] for s in cfg["sources"]]]
    others = sorted((p / "scorers").glob("*/scoring/scores.csv")) if (p / "scorers").is_dir() else []
    bleed = _bleed(p)
    return {"scores": _scores(p / "scoring" / "scores.csv"),
            "outlines": _file(p / "scoring" / "roi_measurements.csv"),
            "genotypes": _sha(json.dumps(rows).encode()),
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
    return [k for k, v in now.items() if (then[k] != v if k in then else k == BLEED and _bleed_after_unblind(project))]
