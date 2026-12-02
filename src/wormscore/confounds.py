"""Two things that can differ between genotypes besides the genotype (1.27.0), reported at Unblind (summary.txt and
the Methods draft) and, for the imaging days, in the imaging settings report. Each is one line, shown only when it
applies.

- Imaging day. Images taken at the same settings on different days can still differ (laser power drifts, mounting,
  worm age). When the genotypes of a settings group share no imaging day, day and genotype cannot be told apart for
  brightness. The day is Scan data's acquired_day (inventory.csv); a project scanned before a reader read dates
  says so.
- Stack edge. A brightest spot that is sharpest in the first or last plane may be cut off by the stack, which can
  look like a missing or dim cell (auto_measurements.csv best_z_at_stack_edge, candidate 1). Reported by genotype
  when it happens at all.

Both count the usable, counted images of the results (saturation.counted_rows), never hidden repeats."""
from collections import defaultdict
from pathlib import Path

from .files import read_csv
from .nomenclature import as_markdown as gmd


def days_by_genotype(rows, day_of):
    """{genotype: sorted days} for rows (dicts with genotype), the day of each from day_of(row) ("" if unknown);
    a genotype with any image of unknown day maps to None."""
    out = defaultdict(set)
    unknown = set()
    for r in rows:
        day = day_of(r)
        if day:
            out[r.get("genotype", "")].add(day)
        else:
            unknown.add(r.get("genotype", ""))
    return {g: (None if g in unknown and not out.get(g) else sorted(out[g])) for g in sorted(set(out) | unknown)}


def separate_days(by_genotype):
    """Whether two or more genotypes all have recorded days and no day is shared by any two of them."""
    known = {g: set(d) for g, d in by_genotype.items() if d}
    if len(known) < 2 or len(known) < len(by_genotype):
        return False
    seen = set()
    for days in known.values():
        if seen & days:
            return False
        seen |= days
    return True


def _days(days):
    return days[0] if len(days) == 1 else f"{days[0]} to {days[-1]}" if len(days) > 3 else ", ".join(days)


def days_text(by_genotype):
    """'double: 2026-10-16 | hlh-16: 2026-10-30' (genotype names hold semicolons, so they are kept apart with |)."""
    return " | ".join(f"{g}: {_days(d) if d else 'date not recorded'}" for g, d in by_genotype.items())


DAYS_WHY = "day-to-day differences (laser power, mounting) are not controlled for brightness in that group"


def inventory_days(project):
    """{(local_path, location_in_file): acquired_day} from inventory.csv (the day as Scan data read it)."""
    inv = Path(project) / "outputs" / "inventory.csv"
    if not inv.is_file():
        return {}
    return {(r.get("local_path"), r.get("location_in_file")): (r.get("acquired_day") or (r.get("acquired") or "")[:10])
            for r in read_csv(inv)}


def day_lines(project, rows, scanned_with=""):
    """(summary lines, Methods sentence) for the settings groups whose genotypes share no imaging day."""
    days = inventory_days(project)
    day_of = lambda r: days.get((r.get("local_path"), r.get("location_in_file"))) or (r.get("acquired") or "")[:10]
    groups = defaultdict(list)
    for r in rows:
        groups[r.get("settings_group", "")].append(r)
    split, unknown = [], []
    for g, rs in sorted(groups.items()):
        by = days_by_genotype(rs, day_of)
        if len(by) < 2:
            continue
        if any(d is None for d in by.values()):
            unknown.append(g)
        elif separate_days(by):
            split.append((g, by))
    lines = [f"WARNING: group {g}: genotypes imaged on different days ({days_text(by)}); {DAYS_WHY}." for g, by in split]
    if unknown:
        when = f" (scanned with wormscore {scanned_with})" if scanned_with else ""
        lines.append(f"Imaging days of group{'s' if len(unknown) > 1 else ''} {', '.join(unknown)}: date not recorded at "
                     f"Scan data{when}, so whether the genotypes were imaged on the same days is not known.")
    sentence = ""
    if split:
        each = "; ".join(f"in settings group {g}, " + ", ".join(f"{gmd(geno)} on {_days(d)}" for geno, d in by.items())
                         for g, by in split)
        sentence = (f"The genotypes compared were imaged on different days ({each}), so day-to-day differences in "
                    "the microscope or mounting were not controlled for brightness.")
    return ([""] + lines if lines else []), sentence


def stack_shape_line(shapes, rows, n_neurons):
    """One warning for every settings group whose counted stacks differ in shape (planes x z-step), only when a sum over
    planes is reported: an outlined region's stack_sum_minus_bg (per_neuron.csv). shapes: {group: Counter of shapes}."""
    mixed = [(g, s) for g, s in sorted(shapes.items()) if len(s) > 1]
    summed = any(r.get(f"n{i}_roi_stack_sum_minus_bg") not in ("", None) for r in rows for i in range(1, n_neurons + 1))
    if not (mixed and summed):
        return []
    each = "; ".join(f"group {g} ({', '.join(f'{k}: {v}' for k, v in dict(s).items())})" for g, s in mixed)
    return ["  WARNING: stack_sum_minus_bg adds up the planes, so compare it only between stacks of the same shape "
            f"(planes x z-step um); these groups mix shapes: {each}."]


def edge_line(project, rows):
    """The summary line on brightest spots sharpest in the first or last plane, by genotype, or [] when none is."""
    f = Path(project) / "outputs" / "auto_measurements.csv"
    if not f.is_file():
        return []
    edge = {r["code"]: r.get("best_z_at_stack_edge") for r in read_csv(f) if r.get("candidate") == "1"}
    tally = defaultdict(lambda: [0, 0])
    for r in rows:
        v = edge.get(r["code"])
        if v in (None, ""):
            continue
        t = tally[r.get("genotype", "")]
        t[0] += v == "True"
        t[1] += 1
    if not any(t[0] for t in tally.values()):
        return []
    each = " | ".join(f"{g}: {a} of {n}" for g, (a, n) in sorted(tally.items()))
    return ["", f"Brightest spot sharpest in the first or last plane (the stack may cut the cell off, which can look "
                f"like a missing or dim cell), by genotype: {each}."]
