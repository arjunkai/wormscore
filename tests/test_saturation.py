"""1.27.0: spots and regions at the detector maximum were counted (saturated_px_mip) but never reported. Unblind's
summary and the Methods draft now say, per settings group and genotype, how many brightest spots and outlined regions
reached it, and that brightness differences in that group are underestimated; the imaging settings report shows the
same count."""
import csv

from wormscore import report as RP
from wormscore import saturation as S
from wormscore.files import read_csv
from wormscore.server import Project
from wormscore.unblind import unblind

QUIET = lambda *a: None


def rows_for(group, genotype, n, codes):
    return [{"code": c, "settings_group": group, "genotype": genotype} for c in codes[:n]]


def test_counts_by_group_and_genotype_from_the_brightest_spot_and_the_outlined_regions(tmp_path):
    """BAG group J: 26 of 32 hlh-16 brightest spots at the maximum, none of the 15 double mutants'."""
    (tmp_path / "outputs").mkdir()
    hlh = [f"H{i:02d}" for i in range(32)]
    dbl = [f"D{i:02d}" for i in range(15)]
    with open(tmp_path / "outputs" / "auto_measurements.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["code", "candidate", "saturated_px_mip"])
        for k, c in enumerate(hlh):
            w.writerow([c, "1", 119 if k < 26 else 0])
            w.writerow([c, "2", 40])                     # only the brightest spot is counted
        for c in dbl:
            w.writerow([c, "1", 0])
    rows = rows_for("J", "hlh-16", 32, hlh) + rows_for("J", "double", 15, dbl)
    rows[0]["n1_roi_saturated_px_mip"] = "12"
    rows[1]["n1_roi_saturated_px_mip"] = "0"
    got = {r["genotype"]: r for r in S.by_group(tmp_path, rows, 2)}
    assert (got["hlh-16"]["spots_at_max"], got["hlh-16"]["spots"]) == (26, 32)
    assert (got["double"]["spots_at_max"], got["double"]["spots"]) == (0, 15)
    assert (got["hlh-16"]["regions_at_max"], got["hlh-16"]["regions"]) == (1, 2) and got["double"]["regions"] == 0
    lines = S.summary_lines(list(got.values()))
    assert "  group J | hlh-16: brightest spot at the maximum in 26 of 32 images; outlined regions 1 of 2" in lines
    assert "  group J | double: brightest spot at the maximum in 0 of 15 images" in lines
    assert any(x.startswith("WARNING: in group J") and "underestimated" in x and "still measures brighter" in x for x in lines)
    sentence = S.methods_sentence(list(got.values()))
    assert sentence.startswith("In settings group J, the brightest spot reached the detector maximum in 0 of 15 double "
                               "images and 26 of 32 _hlh-16_ images")      # genotypes in alphabetical order, as the summary
    assert "underestimated" in sentence


def test_nothing_at_the_maximum_says_so_and_adds_no_warning():
    rows = [{"settings_group": "A", "genotype": "x", "spots": 4, "spots_at_max": 0, "regions": 0, "regions_at_max": 0}]
    lines = S.summary_lines(rows)
    assert "  No brightest spot or outlined region reached the detector maximum." in lines
    assert not any("WARNING" in x for x in lines) and S.methods_sentence(rows) == ""
    assert S.summary_lines([]) == []


def test_only_counted_images_are_counted():
    rows = [{"code": "W1", "score_usable": "yes", "score_count_this_image": "yes"},
            {"code": "W2", "score_usable": "no", "score_count_this_image": "yes"},
            {"code": "W3", "score_usable": "yes", "score_count_this_image": "no"},
            {"code": "W4", "score_usable": "yes", "score_count_this_image": "yes", "repeat_of": "W1"},
            {"code": "W5", "score_usable": "yes", "score_count_this_image": "yes", "left_out_after_scoring": "rule"}]
    assert [r["code"] for r in S.counted_rows(rows)] == ["W1"]


def test_unblind_and_the_report_warn_when_brightest_spots_reach_the_maximum(fresh_project):
    p = fresh_project
    pr = Project(p)
    for d in sorted(p.joinpath("blind").iterdir()):
        pr.save_score(d.name, {"usable": "yes", "cells_seen": "2", "n1_call": "normal", "n2_call": "dim",
                               "confidence": "sure", "flag_answers": {}, "count_this_image": "yes"})
    auto = p / "outputs" / "auto_measurements.csv"
    rows = read_csv(auto)
    key = {r["code"]: r for r in read_csv(p / "key" / "key.csv")}
    first_geno = sorted({k["genotype"] for k in key.values()})[0]
    for r in rows:
        if r["candidate"] == "1" and key.get(r["code"], {}).get("genotype") == first_geno:
            r["saturated_px_mip"] = "50"
    with open(auto, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    unblind(p, finished=True, anyway=True, log=QUIET)
    summary = (p / "outputs" / "unblinded" / "summary.txt").read_text(encoding="utf-8")
    assert "Pixels at the detector maximum, by settings group and genotype (usable, counted images):" in summary
    assert "underestimated" in summary and f"| {first_geno}: brightest spot at the maximum in" in summary
    methods = (p / "outputs" / "unblinded" / "methods_text.md").read_text(encoding="utf-8")
    assert "reached the detector maximum" in methods and "underestimated" in methods
    page = RP.html(RP.build(p))
    assert "Detector maximum (counted images)" in page and "underestimated" in page
    csv_rows = list(csv.DictReader(RP.csv_text(RP.build(p)).splitlines()))
    assert {r["brightest_spot_saturated_px"] for r in csv_rows if r["genotype"] == first_geno} == {"50"}
