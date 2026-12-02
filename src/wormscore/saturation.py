"""Pixels at the detector maximum (1.27.0), counted by settings group and genotype for Unblind's summary, the Methods
draft and the imaging settings report.

Scan data and Build already count, for each suggested spot and each outlined region, the pixels of its projection that
reached the detector maximum (saturated_px_mip, measure.py). Nothing said so in the results. A spot that reaches the
maximum is clipped there, so it measures dimmer than it is: when the brighter genotype's spots are clipped, a
difference in brightness between genotypes is underestimated. Which genotype measures brighter still holds; the size
of the difference does not.

Counted here: the usable, counted images of the results (unblind.py), never hidden repeats. "Brightest spot" is the
first suggested spot (S1, auto_measurements.csv candidate 1); "outlined regions" are the regions the scorer drew for
each neuron (merged.csv n<i>_roi_saturated_px_mip)."""
from collections import defaultdict
from pathlib import Path

from .files import read_csv
from .nomenclature import as_markdown as gmd


def counted_rows(merged_rows):
    """The images Unblind counts: usable, counted for their animal, not left out by a later rule, not hidden repeats."""
    return [r for r in merged_rows if not r.get("repeat_of") and r.get("score_usable") == "yes"
            and r.get("score_count_this_image") == "yes" and not r.get("left_out_after_scoring")]


def _at_max(value):
    try:
        return float(value) > 0
    except (TypeError, ValueError):
        return None          # not measured


def by_group(project, rows, n_neurons):
    """[{settings_group, genotype, spots, spots_at_max, regions, regions_at_max}] for counted rows (merged.csv rows),
    sorted by group and genotype. A group with no measurement at all is left out."""
    f = Path(project) / "outputs" / "auto_measurements.csv"
    spot = {r["code"]: r.get("saturated_px_mip") for r in read_csv(f) if r.get("candidate") == "1"} if f.is_file() else {}
    tally = defaultdict(lambda: [0, 0, 0, 0])
    for r in rows:
        t = tally[(r.get("settings_group", ""), r.get("genotype", ""))]
        hit = _at_max(spot.get(r["code"]))
        if hit is not None:
            t[0] += 1
            t[1] += hit
        for i in range(1, n_neurons + 1):
            hit = _at_max(r.get(f"n{i}_roi_saturated_px_mip"))
            if hit is not None:
                t[2] += 1
                t[3] += hit
    return [{"settings_group": g, "genotype": geno, "spots": t[0], "spots_at_max": t[1], "regions": t[2],
             "regions_at_max": t[3]} for (g, geno), t in sorted(tally.items()) if t[0] or t[2]]


def _part(n_at, n, what):
    return f"{what} {n_at} of {n}" if n else ""


def line(row):
    """'brightest spot at the maximum in 26 of 32 images; outlined regions 10 of 64'."""
    parts = []
    if row["spots"]:
        parts.append(f"brightest spot at the maximum in {row['spots_at_max']} of {row['spots']} images")
    if row["regions"]:
        parts.append(f"outlined regions {row['regions_at_max']} of {row['regions']}")
    return "; ".join(parts)


UNDERESTIMATED = ("so brightness differences between genotypes in {where} are underestimated: the brighter genotype "
                  "still measures brighter, but the size of the difference is not reliable")


def affected(rows):
    """The settings groups where any brightest spot or outlined region reached the maximum."""
    return sorted({r["settings_group"] for r in rows if r["spots_at_max"] or r["regions_at_max"]})


def summary_lines(rows):
    """The lines for summary.txt."""
    if not rows:
        return []
    out = ["", "Pixels at the detector maximum, by settings group and genotype (usable, counted images):"]
    out += [f"  group {r['settings_group']} | {r['genotype']}: {line(r)}" for r in rows]
    groups = affected(rows)
    if groups:
        where = f"group{'s' if len(groups) > 1 else ''} {', '.join(groups)}"
        out.append(f"WARNING: in {where}, spots or regions reached the detector maximum, " + UNDERESTIMATED.format(
            where="that group" if len(groups) == 1 else "those groups") + ".")
    else:
        out.append("  No brightest spot or outlined region reached the detector maximum.")
    return out


def methods_sentence(rows):
    """The Methods draft's sentence, or "" when nothing reached the maximum."""
    groups = affected(rows)
    if not groups:
        return ""
    parts = []
    for g in groups:
        each = [r for r in rows if r["settings_group"] == g]
        spots = [f"{r['spots_at_max']} of {r['spots']} {gmd(r['genotype'])} images" for r in each if r["spots"]]
        regions = [f"{r['regions_at_max']} of {r['regions']} {gmd(r['genotype'])} regions" for r in each if r["regions"]]
        said = []
        if spots:
            said.append("the brightest spot reached the detector maximum in " + _list(spots))
        if regions:
            said.append(("outlined regions in " if spots else "outlined regions reached it in ") + _list(regions))
        parts.append(f"in settings group {g}, " + "; ".join(said))
    text = "; ".join(parts)
    return (f"{text[0].upper()}{text[1:]}, "
            + UNDERESTIMATED.format(where="that group" if len(groups) == 1 else "those groups") + ".")


def _list(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]
