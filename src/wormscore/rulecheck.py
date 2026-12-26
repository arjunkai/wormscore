"""How the genotype rules sort the scanned images, and what looks wrong with them.

A rule that matches no image used to say nothing: its images took the next rule's genotype, or UNKNOWN, and
only Project settings, opened again after Scan data, showed the counts. No code's genotype is read here.
While a project is scored blind the home page and the scan's log name no genotype: they get one plain sentence.
"""
from collections import Counter
from functools import lru_cache
from pathlib import Path

from . import config as C
from .files import UNREADABLE, plural, read_csv

UNKNOWN = "UNKNOWN"
WHILE_BLIND = ("The rules in Project settings leave some images without a match, or hold one that matches nothing. "
               "Look at them there before you unblind.")
WHILE_BLIND_HERE = "Some images match no rule, or a rule matches no image: check the spelling."      # in Project settings itself


def check(sources, rows):
    """{"genotypes": {genotype: images}, "warnings": [sentence, ...]} for scanned rows (inventory.csv)."""
    genotypes, warnings = Counter(), []
    for s in sources:
        rels = [r.get("relative_path") or "" for r in rows if r.get("source") == s.get("name")]
        rels = [rel for rel in rels if not any(C.matches(x["match"], rel) for x in s.get("exclude", []))]
        if not rels:
            continue
        rules, used, none = s.get("genotypes", []), set(), 0
        for rel in rels:
            i = next((i for i, rule in enumerate(rules) if C.matches(rule["match"], rel)), None)
            if i is None:
                none += s.get("default_genotype", UNKNOWN) == UNKNOWN
            else:
                used.add(i)
            genotypes[C.genotype_for(s, rel)] += 1
        if none:
            warnings.append(f"{plural(none, 'image')} in \"{s.get('name')}\" {'match' if none != 1 else 'matches'} no "
                            f"genotype rule and {'count' if none != 1 else 'counts'} as {UNKNOWN}. Write the rules in "
                            "Project settings.")
        for i, rule in enumerate(rules):
            if i in used:
                continue
            taken = any(C.matches(rule["match"], rel) for rel in rels)
            warnings.append(f"The genotype rule {rule['match']} for {rule['genotype']} "
                            + ("is never used: rules above it take every image it matches. Put it above them in "
                               "Project settings." if taken else
                               "matches no image. Check its spelling in Project settings."))
    return {"genotypes": dict(sorted(genotypes.items())), "warnings": warnings}


def unread(manifest, names=True):
    """One sentence on the image files Scan data could not read, or "". names=False: how many, not which."""
    files = [r.get("relative_path") or "" for r in manifest if r.get("role") in UNREADABLE]
    if not files:
        return ""
    one = len(files) == 1
    which = (": " + ", ".join(files[:3]) + (f" and {len(files) - 3} more" if len(files) > 3 else "")) if names else ""
    return (f"{plural(len(files), 'image file')} could not be read (empty, cut off, damaged or in use) and "
            f"{'is' if one else 'are'} left out{which}. Copy {'it' if one else 'them'} again from the microscope, then scan "
            "again. " + ("Each is listed" if not one else "It is listed") + " in outputs/manifest.csv.")


@lru_cache(maxsize=32)
def _unread_in(manifest, _time, names):
    return unread(read_csv(manifest), names)


def unread_of(project):
    """unread() for a project's last scan; names no file while it is scored blind."""
    from .browse import browse_state
    f = Path(project) / "outputs" / "manifest.csv"
    if not f.is_file():
        return ""
    return _unread_in(str(f), f.stat().st_mtime_ns, browse_state(project)[0] != "locked")


def named_or_blind(project, found):
    """found as it is, or without any genotype between Build blind set and Unblind."""
    from .browse import browse_state
    if browse_state(project)[0] != "locked":
        return found
    return {"genotypes": {}, "warnings": [WHILE_BLIND] if found["warnings"] else []}


@lru_cache(maxsize=32)
def _of_files(config, inventory, _config_time, _inventory_time):
    return check(C.load(Path(config).parent)["sources"], read_csv(inventory))


def of_project(project):
    """check() for a project, or None before Scan data. Worked out again only when a file changed, since the
    home page asks every second or two."""
    config, inv = Path(project) / "config.json", Path(project) / "outputs" / "inventory.csv"
    if not inv.is_file():
        return None
    return named_or_blind(project, _of_files(str(config), str(inv), config.stat().st_mtime_ns, inv.stat().st_mtime_ns))
