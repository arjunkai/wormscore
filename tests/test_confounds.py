"""1.27.0: lines Unblind adds only when they apply, found by checking the BAG project's results: genotypes of a settings
group imaged on different days, brightest spots sharpest at the stack's edge, one stack-shape warning for all groups
(and only when a sum over planes is reported), no "0 of 0" dim-check sentence; and Browse reads the scores of projects
that keep them in scoring/scores.csv."""
import csv

from wormscore import browse as B
from wormscore import confounds as CF
from wormscore import methods
from wormscore import report as RP
from wormscore import config as C
from wormscore.files import read_csv
from wormscore.server import Project
from wormscore.unblind import unblind

QUIET = lambda *a: None


def score_all(project):
    p = Project(project)
    for d in sorted(project.joinpath("blind").iterdir()):
        p.save_score(d.name, {"usable": "yes", "cells_seen": "2", "n1_call": "normal", "n2_call": "dim",
                              "confidence": "sure", "flag_answers": {}, "count_this_image": "yes"})


def rewrite(path, change):
    rows = read_csv(path)
    for r in rows:
        change(r)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return rows


def test_genotypes_imaged_on_separate_days_are_found():
    """BAG group J: every double mutant on 16 October, every hlh-16 on 30 October."""
    rows = [{"genotype": "double", "d": "2026-10-16"}] * 3 + [{"genotype": "hlh-16", "d": "2026-10-30"}] * 4
    by = CF.days_by_genotype(rows, lambda r: r["d"])
    assert by == {"double": ["2026-10-16"], "hlh-16": ["2026-10-30"]} and CF.separate_days(by)
    assert CF.days_text(by) == "double: 2026-10-16 | hlh-16: 2026-10-30"
    shared = rows + [{"genotype": "hlh-16", "d": "2026-10-16"}]           # one day in common: day and genotype can be told apart
    assert not CF.separate_days(CF.days_by_genotype(shared, lambda r: r["d"]))
    assert not CF.separate_days(CF.days_by_genotype(rows[:3], lambda r: r["d"]))      # one genotype: nothing to compare
    unknown = CF.days_by_genotype(rows + [{"genotype": "x", "d": ""}], lambda r: r["d"])
    assert unknown["x"] is None and not CF.separate_days(unknown)


def test_unblind_says_when_the_genotypes_share_no_imaging_day_and_when_spots_sit_at_the_stack_edge(fresh_project):
    p = fresh_project
    score_all(p)
    key = {r["code"]: r for r in read_csv(p / "key" / "key.csv")}
    genos = sorted({r["genotype"] for r in key.values()})
    day = {g: f"2026-10-{16 + 14 * k:02d}" for k, g in enumerate(genos)}
    rewrite(p / "outputs" / "inventory.csv", lambda r: r.update(acquired_day=day.get(r["genotype"], "")))
    first = genos[0]
    rewrite(p / "outputs" / "auto_measurements.csv", lambda r: r.update(
        best_z_at_stack_edge="True" if r["candidate"] == "1" and key.get(r["code"], {}).get("genotype") == first else "False"))
    unblind(p, finished=True, anyway=True, log=QUIET)
    summary = (p / "outputs" / "unblinded" / "summary.txt").read_text(encoding="utf-8")
    group = sorted({r["settings_group"] for r in key.values()})[0]
    assert f"WARNING: group {group}: genotypes imaged on different days ({first}: 2026-10-16 | " in summary
    assert "day-to-day differences (laser power, mounting) are not controlled for brightness in that group" in summary
    edge = [x for x in summary.splitlines() if x.startswith("Brightest spot sharpest in the first or last plane")]
    assert len(edge) == 1 and f"{first}: " in edge[0] and " of " in edge[0]
    methods_text = (p / "outputs" / "unblinded" / "methods_text.md").read_text(encoding="utf-8")
    assert "were imaged on different days" in methods_text and f"{first} on 2026-10-16" in methods_text
    # the settings report says the same, one genotype a line
    page = RP.html(RP.build(p))
    assert "Imaging days" in page and "The genotypes were imaged on different days" in page


def test_nothing_is_said_when_it_does_not_apply(fresh_project):
    p = fresh_project
    score_all(p)
    unblind(p, finished=True, anyway=True, log=QUIET)
    summary = (p / "outputs" / "unblinded" / "summary.txt").read_text(encoding="utf-8")
    assert "imaged on different days" not in summary
    assert "first or last plane" not in summary or "0 of" in summary
    assert "mix shapes" not in summary          # no outlined region, so no sum over planes is reported


def test_the_dim_check_sentence_never_says_0_of_0():
    """BAG's draft (made by an older version) said '0 of 0 measured neurons ... fell below the cutoff'."""
    cfg = C.merge(C.DEFAULTS, {"unblinding": {"dim_cutoff_sd": 3}})
    (sentence,) = methods.dim_sentence(cfg, [{"call": cfg["scoring"]["calls"][0], "below_cutoff": 0, "neurons_measured": 0}])
    assert "0 of 0" not in sentence and "could not be made" in sentence


def test_browse_reads_scores_kept_in_scores_csv(fresh_project):
    """Projects scored with early versions keep their scores in scoring/scores.csv only."""
    p = fresh_project
    score_all(p)
    unblind(p, finished=True, anyway=True, log=QUIET)
    (p / "scoring" / "scores.json").unlink(missing_ok=True)
    code = sorted(r["code"] for r in read_csv(p / "key" / "key.csv"))[0]
    with open(p / "scoring" / "scores.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["code", "saved", "usable", "n1_call", "notes"])
        w.writerow([code, "2026-10-31T13:24:14", "yes", "normal", ""])
    score, _ = B.Browse(p).saved(code)
    assert score == {"saved": "2026-10-31T13:24:14", "usable": "yes", "n1_call": "normal"}


def test_one_stack_shape_line_for_all_groups_and_only_when_a_sum_over_planes_is_reported():
    from collections import Counter
    shapes = {"A": Counter({"10 x 1.0": 18, "12 x 1.0": 1}), "B": Counter({"10 x 1.0": 9}),
              "C": Counter({"20 x 0.5": 2, "30 x 0.5": 3})}
    outlined = [{"n1_roi_stack_sum_minus_bg": "1234.5"}]
    (line,) = CF.stack_shape_line(shapes, outlined, 2)
    assert line == ("  WARNING: stack_sum_minus_bg adds up the planes, so compare it only between stacks of the same shape "
                    "(planes x z-step um); these groups mix shapes: group A (10 x 1.0: 18, 12 x 1.0: 1); "
                    "group C (20 x 0.5: 2, 30 x 0.5: 3).")
    assert CF.stack_shape_line(shapes, [{"n1_roi_stack_sum_minus_bg": ""}], 2) == []     # nothing outlined: not reported
    assert CF.stack_shape_line({"B": shapes["B"]}, outlined, 2) == []                     # no group mixes shapes
