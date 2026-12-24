"""Whether the results still belong to the scores, genotypes and settings they were made from.

Unblinding writes a checksum of each into outputs/unblinded/made_from.json. The home page compares them, so
results made before a change are not shown as if they were current. Checksums, not file times, which copying a
project can change. Projects unblinded before this file existed say nothing until they are unblinded again.
"""
import hashlib
import json
from pathlib import Path

from .files import read_csv

MADE_FROM = "made_from.json"


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _file(path):
    return _sha(path.read_bytes()) if path.is_file() else ""


def made_from(project, cfg):
    """{what, as the home page names it: checksum}."""
    p = Path(project)
    key = p / "key" / "key.csv"
    rows = sorted((r["code"], r.get("genotype", ""), r.get("repeat_of") or "") for r in read_csv(key)) if key.is_file() else []
    settings = [cfg["scoring"], cfg["unblinding"], cfg["measurement"], cfg["reliability"],
                [[s.get("name"), s.get("exclude", [])] for s in cfg["sources"]]]
    others = sorted((p / "scorers").glob("*/scoring/scores.csv")) if (p / "scorers").is_dir() else []
    return {"scores": _file(p / "scoring" / "scores.csv"),
            "outlines": _file(p / "scoring" / "roi_measurements.csv"),
            "genotypes": _sha(json.dumps(rows).encode()),
            "criteria or analysis settings": _sha(json.dumps(settings, sort_keys=True).encode()),
            "second scorer's scores": _sha("".join(f.parent.parent.name + _file(f) for f in others).encode())}


def record(project, cfg, out):
    (Path(out) / MADE_FROM).write_text(json.dumps(made_from(project, cfg), indent=1) + "\n", encoding="utf-8")


def changed_since(project, cfg):
    """What changed since the results were made, e.g. ["scores"]; [] if nothing did or it is not known."""
    f = Path(project) / "outputs" / "unblinded" / MADE_FROM
    try:
        then = json.loads(f.read_text(encoding="utf-8"))
        now = made_from(project, cfg)
    except (OSError, ValueError, KeyError):
        return []
    return [k for k, v in now.items() if k in then and then[k] != v]
