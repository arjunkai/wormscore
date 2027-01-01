"""Review of 1.26.31, part 3: the numbers in the Methods draft (outputs/unblinded/methods_text.md) and the
summary.txt lines that carry them. Each project is set up with counts chosen by hand, and each test reads the
numbers back out of the sentence."""
import datetime as dt
import json
import shutil

import numpy as np
import pytest
import tifffile

from wormscore import autofluor as AF
from wormscore import bleed as B
from wormscore import config as C
from wormscore import flatfield as FF
from wormscore import methods, ranks, scorers
from wormscore.demo import PX_UM, Z_UM, make_demo
from wormscore.files import write_csv
from wormscore.pipeline import inventory, prepare, read_csv
from wormscore.unblind import unblind
from wormscore.shares import share

from test_autofluor import with_blue
from test_results_options import edit_config, write_scores

QUIET = {"log": lambda *a: None}
SYSTEM = "OME-TIFF (instrument not named)"          # what the demo's OME-TIFF files name as their microscope


def today():
    return f"{dt.date.today():%Y-%m-%d}"


def draft(out):
    return (out / "methods_text.md").read_text(encoding="utf-8")


def summary(out):
    return (out / "summary.txt").read_text(encoding="utf-8")


def statistics(out):
    text = draft(out)
    return text[text.index("**Statistics.**"):text.index("## Images per genotype")]


def score_every_image(project, saved="2099-01-01 12:00:00", calls=None):
    """Every coded image scored usable and counted; calls: {code: (neuron 1, neuron 2)}, normal otherwise."""
    calls = calls or {}
    rows = [{"code": r["code"], "usable": "yes", "count_this_image": "yes",
             "n1_call": calls.get(r["code"], ("normal", "normal"))[0],
             "n2_call": calls.get(r["code"], ("normal", "normal"))[1]}
            for r in read_csv(project / "key" / "key.csv")]
    write_scores(project, rows, saved=saved)
    return rows


def dated(folder, dates):
    """Give the scores in folder/scoring the saved times in dates, row by row."""
    for name in ("scores.csv", "score_history.csv"):
        path = folder / "scoring" / name
        rows = read_csv(path)
        for r, d in zip(rows, dates):
            r["saved"] = d
        write_csv(path, rows)


# ------------------------------------------------------------------ a richer project: four genotypes, two left out

GENOTYPES = [{"match": "*control_0[123]*", "genotype": "wt"}, {"match": "*control_0[45]*", "genotype": "a"},
             {"match": "*mutant_0[123]*", "genotype": "b"}, {"match": "*mutant_0[45]*", "genotype": "ab"}]
EXCLUDE = [{"match": "*control_03*", "reason": "damaged"}, {"match": "*mutant_03*", "reason": "out of focus"}]
DL = {"id": "dl", "label": "Dendrite length", "type": "scale", "options": ["full", "partial", "short", "can't tell"],
      "cant_tell": "can't tell"}
IA = {"single_a": "a", "single_b": "b", "double": "ab", "expected_direction": "higher"}
# Scores by genotype, for its first and second animal (codes in order). Neuron 1 "dim" = affected:
# wt 0 of 2, a 1 of 2, b 1 of 2, ab 2 of 2. Dendrite length of neuron 1 (neuron 2 always full), as a level
# 0 full, 1 partial, 2 short: wt 0 and 1, a 1 and 2, b 0 and 2, ab 2 and 2.
AFFECTED = {"wt": (False, False), "a": (True, False), "b": (True, False), "ab": (True, True)}
LENGTH = {"wt": ("full", "partial"), "a": ("partial", "short"), "b": ("full", "short"), "ab": ("short", "short")}


@pytest.fixture(scope="module")
def rich_scan(tmp_path_factory):
    """Ten demo images: control_01-03 are wt, control_04-05 a, mutant_01-03 b, mutant_04-05 ab. Rules leave out
    control_03 (damaged) and mutant_03 (out of focus). By hand: 8 of 10 included, 2 per genotype."""
    p = tmp_path_factory.mktemp("rich") / "p"
    make_demo(p, n_per_group=5, **QUIET)
    edit_config(p, lambda c: c["sources"][0].update(genotypes=GENOTYPES, exclude=EXCLUDE))
    inventory(p, **QUIET)
    return p


def planned(scan, dst, **plan):
    """A copy of the rich project with a dendrite-length question, an outcome and a rank outcome on it, and the
    analysis plan given, built (so the plan is recorded before scoring), scored as above and unblinded."""
    shutil.copytree(scan, dst)

    def change(c):
        c["scoring"]["neuron_questions"] = [dict(DL)]
        c["unblinding"].update(
            question_outcomes=[{"name": "short dendrite", "questions": ["dl"], "defect_answers": ["short"]}],
            rank_outcomes=[{"name": "dendrite length", "question": "dl"}], **plan)
    edit_config(dst, change)
    prepare(dst, **QUIET)
    by = {}
    for r in sorted(read_csv(dst / "key" / "key.csv"), key=lambda r: r["code"]):
        by.setdefault(r["genotype"], []).append(r)
    assert {g: len(rs) for g, rs in by.items()} == {"wt": 2, "a": 2, "b": 2, "ab": 2}
    rows = [{"code": r["code"], "usable": "yes", "count_this_image": "yes",
             "n1_call": "dim" if AFFECTED[g][i] else "normal", "n2_call": "normal",
             "n1_dl": LENGTH[g][i], "n2_dl": "full"}
            for g, rs in by.items() for i, r in enumerate(rs)]
    write_scores(dst, rows)
    return unblind(dst, finished=True, **QUIET)


@pytest.fixture(scope="module")
def with_reference(rich_scan, tmp_path_factory):
    return planned(rich_scan, tmp_path_factory.mktemp("ref") / "p", reference_genotype="wt", interaction=dict(IA))


@pytest.fixture(scope="module")
def every_pair(rich_scan, tmp_path_factory):
    return planned(rich_scan, tmp_path_factory.mktemp("all") / "p")


def test_included_and_left_out_images_are_counted_as_by_hand(with_reference):
    text = draft(with_reference)
    # 10 files, 2 matched an exclusion rule: 8 of 10
    assert ("Inclusion rules were set before scoring and applied without regard to genotype: 8 of 10 images were "
            "included (the reason for each exclusion is listed in excluded.csv). On ") in text
    # per genotype: wt control_01-02 in, control_03 out; a 04-05 in; b mutant_01-02 in, mutant_03 out; ab 04-05 in
    for g, inc, exc in (("a", 2, 0), ("ab", 2, 0), ("b", 2, 1), ("wt", 2, 1)):
        assert f"| {g} | {SYSTEM} |  | simulated | {inc} | {exc} |" in text
    excluded = read_csv(with_reference.parent / "excluded.csv")
    assert sorted((r["genotype"], r["reason"].rsplit(": ", 1)[1]) for r in excluded) == \
        [("b", "out of focus"), ("wt", "damaged")]
    assert summary(with_reference).startswith("Scored 8 of 8 images.\n")


def test_the_fisher_sentence_with_a_reference_corrects_for_one_test_per_other_genotype(with_reference):
    # four genotypes, each compared with wt: 3 tests
    assert ("The share of affected animals was compared by two-sided Fisher's exact test (each genotype vs wt), only "
            "between animals imaged on the same microscope, with Bonferroni correction for 3 tests.") \
        in statistics(with_reference)
    # by hand: 0/2 vs 1/2 gives p = 1; 0/2 vs 2/2 gives p = 2 x 1/C(4, 2) = 0.3333, times 3 tests capped at 1
    lines = [x for x in summary(with_reference).splitlines() if x.startswith(f"  {SYSTEM} | wt 0/2 vs ")]
    assert lines == [f"  {SYSTEM} | wt 0/2 vs a 1/2: p (fisher two sided) = 1.0, corrected p = 1.0",
                     f"  {SYSTEM} | wt 0/2 vs ab 2/2: p (fisher two sided) = 0.3333, corrected p = 1.0",
                     f"  {SYSTEM} | wt 0/2 vs b 1/2: p (fisher two sided) = 1.0, corrected p = 1.0"]


def test_outcome_and_rank_sentences_correct_for_the_same_three_tests(with_reference):
    text = statistics(with_reference)
    assert "Groups were compared by the same Fisher's exact tests (Bonferroni for 3 tests)." in text
    # 2 animals per group: C(4, 2) = 6 rearrangements, far below 100,000, so every test is exact
    assert ("Genotypes were compared with the Mann-Whitney test on one value per animal, with the _p_-value exact "
            "(every rearrangement of the pooled midranks), Bonferroni-corrected for 3 tests;") in text
    # "short" in neuron 1: wt 0 of 2, a 1 of 2, b 1 of 2, ab 2 of 2
    s = summary(with_reference)
    for g, k in (("a", 1), ("ab", 2), ("b", 1), ("wt", 0)):
        assert f"  {SYSTEM} | {g}: {k}/2 ({share(k, 2)}); left out: 0 no visible neuron, 0 unclear, 0 incomplete" in s


def test_the_interaction_on_one_microscope_is_not_corrected_and_states_the_verdict(with_reference):
    text = statistics(with_reference)
    (t,) = read_csv(with_reference / "interaction_test.csv")
    # product model by hand: a 1/2 and b 1/2 give 1 - 0.5 x 0.5 = 0.75 expected; ab 2/2 observed, higher.
    # Two-sided binomial p for 2 of 2 at 0.75: P(2) = 0.5625, P(1) = 0.375, P(0) = 0.0625, all <= P(2): p = 1
    assert (float(t["expected_double_pct"]), t["double_affected"], t["observed_vs_expected"]) == (75.0, "2/2", "higher")
    assert float(t["p_binomial_two_sided"]) == 1.0
    assert ("The observed share was compared with this value by a two-sided one-sample binomial test, only between "
            "animals imaged on the same microscope. The expected value treats") in text
    assert "Bonferroni-corrected for" not in text[text.index("Genetic interaction"):]      # one microscope: one test
    assert ("The hypothesis counted as supported only if the observed share was significantly higher than expected; "
            "it was higher (not supported (not significant)).") in text


def test_every_pair_of_four_genotypes_is_six_tests(every_pair):
    text = statistics(every_pair)
    # C(4, 2) = 6 pairs
    assert ("The share of affected animals was compared by two-sided Fisher's exact test (every pair of genotypes), "
            "only between animals imaged on the same microscope, with Bonferroni correction for 6 tests.") in text
    assert "Groups were compared by the same Fisher's exact tests (Bonferroni for 6 tests)." in text
    assert "(every rearrangement of the pooled midranks), Bonferroni-corrected for 6 tests;" in text
    assert len(read_csv(every_pair / "fisher_tests.csv")) == 6


def test_planned_pairs_one_sided_are_named_and_counted(rich_scan, tmp_path):
    out = planned(rich_scan, tmp_path / "p", comparisons=[["ab", "a"], ["b", "wt"]], alternative="less")
    text = statistics(out)
    assert ("The share of affected animals was compared by one-sided Fisher's exact test (whether the first genotype "
            "of each pair is less often affected; ab vs a; b vs wt), only between animals imaged on the same "
            "microscope, with Bonferroni correction for 2 tests.") in text
    assert "Groups were compared by the same Fisher's exact tests (Bonferroni for 2 tests)." in text
    assert ("Genotypes were compared with the one-sided Mann-Whitney test (whether the first genotype scores better) "
            "on one value per animal, with the _p_-value exact (every rearrangement of the pooled midranks), "
            "Bonferroni-corrected for 2 tests;") in text
    tests = read_csv(out / "fisher_tests.csv")
    assert [(t["genotype_a"], t["genotype_b"], t["n_tests"]) for t in tests] == [("ab", "a", "2"), ("b", "wt", "2")]
    # one-sided "less": ab 2/2 vs a 1/2 is not less often affected; p = 1. b 1/2 vs wt 0/2: P(b has <= 1) = 1
    assert [float(t["p_fisher_less"]) for t in tests] == [1.0, 1.0]


# ------------------------------------------------------------------ Blinded scoring: names, dates, counts

@pytest.mark.parametrize("knew, said", [
    ("yes", "The person who imaged the animals knew their genotype."),
    ("no", "The person who imaged the animals did not know their genotype."),
    ("No", "The person who imaged the animals did not know their genotype."),
])
def test_the_names_and_the_imaging_answer_fill_the_sentences_and_the_table(fresh_project, knew, said):
    edit_config(fresh_project, lambda c: c.update(blinding={"coded_by": "Ana Ruiz", "scored_by": "Ben Okafor",
                                                            "imager_knew_genotype": knew}))
    (fresh_project / "key" / "coded_on.txt").write_text("2026-02-01\n", encoding="utf-8")
    score_every_image(fresh_project, saved="2026-03-04 10:00:00")
    text = draft(unblind(fresh_project, finished=True, **QUIET))
    assert text.startswith(f"# Methods text (draft; check every statement before use)\n\n**Blinded scoring.** {said} "
                           "Images were then coded")
    assert "On 2026-02-01, Ana Ruiz assigned every included image a random code;" in text
    assert "Ben Okafor scored the coded images on 2026-03-04, seeing no file names" in text
    assert f"| Imaging | {said} |" in text
    assert "| Coding | Ana Ruiz ran the coding step; codes were random (seed kept in the key) |" in text
    assert "| Scoring (outcome assessment) | Blind: Ben Okafor saw coded images only |" in text
    assert "[name]" not in text and "[State whether" not in text


def test_scoring_dates_are_the_first_and_last_saved_and_the_unblinding_day_is_today(fresh_project):
    score_every_image(fresh_project, saved="2026-03-09 16:00:00")
    # the history holds every save, out of order; the first was on 2 March, the last on 9 March
    (fresh_project / "scoring" / "score_history.csv").write_text(
        "code,saved\nW0004,2026-03-05 11:00:00\nW0001,2026-03-02 09:30:00\nW0001,2026-03-09 16:00:00\n"
        "W0002,2026-03-03 10:00:00\n", encoding="utf-8")
    text = draft(unblind(fresh_project, finished=True, **QUIET))
    assert "[name] scored the coded images between 2026-03-02 and 2026-03-09, seeing no file names" in text
    assert f"Codes were linked back to genotypes on {today()}, after 6 images had been scored." in text


def test_one_scoring_day_and_part_of_the_images_scored(fresh_project):
    key = read_csv(fresh_project / "key" / "key.csv")
    rows = [{"code": r["code"], "usable": "yes", "count_this_image": "yes", "n1_call": "normal", "n2_call": "normal"}
            for r in key[:4]]                                       # 4 of the 6 images
    write_scores(fresh_project, rows, saved="2026-03-04 10:00:00")
    out = unblind(fresh_project, finished=True, anyway=True, **QUIET)
    text = draft(out)
    assert "[name] scored the coded images on 2026-03-04, seeing" in text
    assert f"Codes were linked back to genotypes on {today()}, after 4 images had been scored." in text
    s = summary(out)
    assert s.startswith("Scored 4 of 6 images.\n")
    assert f"Unscored: {key[4]['code']}, {key[5]['code']}" in s


def test_images_left_out_after_coding_are_counted_per_reason(fresh_project):
    score_every_image(fresh_project)
    # added by hand after scoring: control_01 and _02 damaged (2 images), mutant_01 blurred (1 image)
    edit_config(fresh_project, lambda c: c["sources"][0].update(exclude=[
        {"match": "*control_0[12]*", "reason": "the animals were damaged"}, {"match": "*mutant_01*", "reason": "blurred"}]))
    out = unblind(fresh_project, finished=True, **QUIET)
    when = "after coding [state whether before or after scoring began]"
    assert ("applied without regard to genotype: 6 of 6 images were included. After the images were coded, 1 image was "
            f"left out because blurred, by an exclusion rule added {when}; 2 images were left out because the animals "
            f"were damaged, by an exclusion rule added {when}. On ") in draft(out)
    s = summary(out)
    assert "WARNING: 3 coded image(s) left out by exclusion rules added after they were coded: " in s
    # counted: 3 - 2 controls and 3 - 1 mutants
    assert f"  {SYSTEM} | control: 1 animals, 0 with a defect; neuron calls: normal 2" in s
    assert f"  {SYSTEM} | mutant: 2 animals, 0 with a defect; neuron calls: normal 4" in s


# ------------------------------------------------------------------ Measurement

def outline_one_cell(project):
    """The draft describes the measurement of outlined cells only when at least one was outlined."""
    from wormscore.server import Project
    Project(project).save_rois("W0001", [{"type": "ellipse", "label": "Neuron 1", "cx": 192, "cy": 192, "rx": 8, "ry": 8,
                                          "source": "drawn"}])


@pytest.mark.parametrize("px, gap, width", [(3, 2.0, 4.0), (5, 1.5, 3.0)])
def test_the_measurement_sentence_gives_the_filter_and_ring_the_build_used(fresh_project, px, gap, width):
    if (px, gap, width) != (3, 2.0, 4.0):         # the defaults are what the demo was built with
        edit_config(fresh_project, lambda c: c.setdefault("measurement", {}).update(
            median_filter_px=px, background_ring_gap_um=gap, background_ring_width_um=width))
        prepare(fresh_project, **QUIET)
    score_every_image(fresh_project)
    outline_one_cell(fresh_project)
    text = draft(unblind(fresh_project, finished=True, **QUIET))
    assert (f"For each scored region, background was the median "
            f"of a ring starting {gap} um outside the region and {width} um wide, excluding other regions.") in text
    assert f"highest mean after a median filter ({px} x {px} pixels)." in text


def test_a_filter_size_changed_by_hand_after_scoring_is_not_reported_as_used(fresh_project):
    # review of 1.26.31: the draft read these from config.json at Unblind
    score_every_image(fresh_project)          # built and measured with 3 x 3 pixels and a 2 + 4 um ring
    outline_one_cell(fresh_project)
    edit_config(fresh_project, lambda c: c.setdefault("measurement", {}).update(
        median_filter_px=5, background_ring_gap_um=1.5, background_ring_width_um=3.0))
    text = draft(unblind(fresh_project, finished=True, **QUIET))
    assert ("For each scored region, background was the median of a "
            "ring starting 2.0 um outside the region and 4.0 um wide") in text and "after a median filter (3 x 3 pixels)." in text
    assert ("[The measurement settings in config.json were changed after the last Build (median_filter_px 3 -> 5, "
            "background_ring_gap_um 2.0 -> 1.5, background_ring_width_um 4.0 -> 3.0): the values above are the "
            "Build's;") in text


# ------------------------------------------------------------------ hidden repeats and a second scorer

def test_repeat_agreement_and_kappa_in_the_draft_are_as_by_hand(fresh_project):
    edit_config(fresh_project, lambda c: c.setdefault("reliability", {}).update(repeat_fraction=0.25))
    prepare(fresh_project, reassign=True, **QUIET)
    key = read_csv(fresh_project / "key" / "key.csv")
    a, b = sorted((r for r in key if r.get("repeat_of")), key=lambda r: r["code"])
    calls = {a["repeat_of"]: ("normal", "dim"), a["code"]: ("normal", "dim"),
             b["repeat_of"]: ("missing", "normal"), b["code"]: ("dim", "normal")}
    score_every_image(fresh_project, calls=calls)
    out = unblind(fresh_project, finished=True, **QUIET)
    # Neuron-call pairs (original, repeat): (normal, normal), (dim, dim), (missing, dim), (normal, normal): 3 of 4.
    # Linear weights on normal 0, dim 1, missing 2: 1 - |i - j| / 2. Observed (1 + 1 + 0.5 + 1) / 4 = 0.875.
    # Originals 0, 1, 2, 0 (shares .5 .25 .25), repeats 0, 1, 1, 0 (shares .5 .5 0); expected
    # .5 x (.5 + .5 x .5) + .25 x (.5 x .5 + .5) + .25 x (.5 x .5) = .625. Kappa (.875 - .625) / (1 - .625) = 0.667.
    # Both animals are affected in both scorings: 2 of 2, kappa undefined (no kappa given).
    assert ("Agreement between each repeat and its original (same scorer), as percent agreement and Cohen's kappa "
            "(linear weights for ordered answers): usable 2/2 (100.0%); animal affected (primary) 2/2 (100.0%); "
            "neuron call 3/4 (75.0%, weighted kappa 0.667).") in draft(out)
    s = summary(out)
    assert "Scorer consistency: 2 hidden repeats, 2 scored with their original" in s
    assert "  neuron call: 3/4 same (75.0%), kappa 0.667 (linear-weighted)" in s


@pytest.fixture
def package(fresh_project, tmp_path):
    pkg = tmp_path / "for_sam"
    scorers.export_package(fresh_project, "Sam K", pkg, fraction=0.5, **QUIET)
    return json.loads((pkg / "config.json").read_text(encoding="utf-8"))["scorer_package"]["order"], pkg


def test_the_second_scorers_package_size_count_scored_and_agreement(fresh_project, package):
    codes, pkg = package
    # 3 images per genotype x 50% = 1.5, rounded to 2; two genotypes: 4 images
    assert len(codes) == 4
    rows = [{"code": c, "usable": "yes", "count_this_image": "yes", "cells_seen": "2", "n1_call": "normal",
             "n2_call": "dim" if i == 0 else "normal"} for i, c in enumerate(codes[:3])]       # 3 of the 4 scored
    write_scores(pkg, rows, saved="2026-03-05 10:00:00")
    scorers.import_scores(fresh_project, pkg, **QUIET)
    score_every_image(fresh_project, saved="2026-03-01 10:00:00")       # the first scorer: all normal
    out = unblind(fresh_project, finished=True, **QUIET)
    # 3 images scored by both: 6 neuron pairs, one differs (normal vs dim): 5 of 6. One of 3 animals affected for
    # the second scorer, none for the first: 2 of 3. The first scorer gave one answer only, so the expected
    # agreement equals the observed one and kappa is 0 for both.
    assert ("A second scorer (Sam K) was given 4 of the included images (50% of each genotype, chosen at random) and "
            "scored 3 of them on 2026-03-05, blind to genotype,") in draft(out)
    assert ("Agreement between scorers: usable 3/3 (100.0%); animal affected (primary) 2/3 (66.7%, kappa 0.0); "
            "neuron call 5/6 (83.3%, weighted kappa 0.0).") in draft(out)
    s = summary(out)
    assert "  Sam K: 3 images scored by both (package of 4, 50% of each genotype)" in s
    assert "  Sam K | neuron call: 5/6 same (83.3%), kappa 0.0 (linear-weighted)" in s


def test_a_package_scored_in_full_over_two_days(fresh_project, package):
    codes, pkg = package
    write_scores(pkg, [{"code": c, "usable": "yes", "count_this_image": "yes", "cells_seen": "2", "n1_call": "normal",
                        "n2_call": "normal"} for c in codes])
    dated(pkg, ["2026-03-06 09:00:00", "2026-03-05 10:00:00", "2026-03-06 15:00:00", "2026-03-05 11:00:00"])
    scorers.import_scores(fresh_project, pkg, **QUIET)
    score_every_image(fresh_project, saved="2026-03-01 10:00:00")
    text = draft(unblind(fresh_project, finished=True, **QUIET))
    assert ("A second scorer (Sam K) was given 4 of the included images (50% of each genotype, chosen at random) and "
            "scored all of them between 2026-03-05 and 2026-03-06, blind to genotype,") in text


# ------------------------------------------------------------------ rank tests: exact or Monte Carlo

RANK_CFG = {"scoring": {"neuron_questions": [dict(DL)]},
            "unblinding": {"reference_genotype": "wt", "rank_outcomes": [{"name": "dendrite length", "question": "dl"}]}}


def rank_draft(groups):
    """The rank sentence for animals with these values per genotype, each compared with wt on one microscope."""
    cfg = C.merge(C.DEFAULTS, RANK_CFG)
    ro = cfg["unblinding"]["rank_outcomes"][0]
    table = [{"outcome": ro["name"], "system": "A", "genotype": g, "animals": len(v), "median": 1,
              "question_type": "scale"} for g, v in groups.items()]
    tests = ranks.tests(table, {("A", g): v for g, v in groups.items()}, ro, "wt")
    (sentence,) = ranks.methods_sentences(cfg, tests, tables=table)
    return tests, sentence


WT10, A10, B9 = [0] * 5 + [1] * 5, [1] * 5 + [2] * 5, [0] * 3 + [2] * 6


def test_rank_p_values_are_exact_up_to_100000_rearrangements():
    tests, text = rank_draft({"wt": WT10, "b": B9})
    # 10 and 9 animals: C(19, 9) = 92,378 rearrangements, not over 100,000
    assert [(t["p_method"], t["rearrangements"]) for t in tests] == [("exact", 92_378)]
    assert ("with the _p_-value exact (every rearrangement of the pooled midranks), Bonferroni-corrected for 1 test;"
            in text)


def test_rank_p_values_are_monte_carlo_above_100000_rearrangements():
    tests, text = rank_draft({"wt": WT10, "a": A10})
    # 10 and 10 animals: C(20, 10) = 184,756 rearrangements, over 100,000
    assert [(t["p_method"], t["rearrangements"], t["seed"]) for t in tests] == [("Monte Carlo", 100_000, 1404)]
    assert ("with the _p_-value from 100,000 random rearrangements of the pooled midranks (seed 1404), "
            "Bonferroni-corrected for 1 test;") in text


def test_rank_p_values_of_both_kinds_state_the_rule():
    tests, text = rank_draft({"wt": WT10, "a": A10, "b": B9})
    assert sorted(t["p_method"] for t in tests) == ["Monte Carlo", "exact"]
    assert ("with the _p_-value exact when there were at most 100,000 rearrangements of the pooled midranks, otherwise "
            "from 100,000 random rearrangements (seed 1404), Bonferroni-corrected for 2 tests;") in text



def test_a_test_with_every_value_equal_does_not_change_exact_wording():
    # review of 1.26.31: wt and c all 0 give p = 1 with no rearrangement; wt and b, C(13, 4) = 715 rearrangements, exact.
    # The draft said "exact when there were at most 100,000 ..., otherwise from 100,000 random rearrangements".
    tests, text = rank_draft({"wt": [0] * 4, "c": [0] * 4, "b": [0] * 3 + [2] * 6})
    assert sorted(t["p_method"] for t in tests) == ["all values equal", "exact"]
    assert ("with the _p_-value exact (every rearrangement of the pooled midranks), Bonferroni-corrected for 2 tests;"
            in text)


# ------------------------------------------------------------------ flat-field, bleed-through, autofluorescence

def ome(path, chans, names):
    tifffile.imwrite(path, np.stack(chans).astype(np.uint16), photometric="minisblack", ome=True,
                     metadata={"axes": "CZYX", "PhysicalSizeX": PX_UM, "PhysicalSizeY": PX_UM, "PhysicalSizeZ": Z_UM,
                               "Channel": {"Name": names}})


@pytest.fixture(scope="module")
def two_images(tmp_path_factory):
    p = tmp_path_factory.mktemp("ff") / "p"
    make_demo(p, n_per_group=1, **QUIET)
    inventory(p, **QUIET)
    return p


DAYS = {"day1": "2026-03-01", "day2": "2026-03-02", "day3": "2026-03-03"}


def three_sessions(folder, size, monkeypatch):
    """Slide images of three days (the demo writes no dates, so each file's day is given by its name):
    day 1, two images, left half 1000 and right half 3000 (mean 2000, so the dimmest light is 1000 / 2000 = 50%
    of the mean); day 2 even at 1000; day 3 even at 4000."""
    folder.mkdir()
    half = np.full((2, size, size), 1000.0)
    half[:, :, size // 2:] = 3000.0
    bf = np.full((2, size, size), 1800.0)
    for name, plane in (("day1_a", half), ("day1_b", half), ("day2", np.full_like(half, 1000.0)),
                        ("day3", np.full_like(half, 4000.0))):
        ome(folder / f"{name}.ome.tif", [plane, bf], ["GFP", "Brightfield"])
    real = FF._images

    def with_days(folder, cfg, log, skipped, *how):
        return [{**r, "key": r["key"][:2] + (DAYS[r["where"].split(".")[0].split("_")[0]],)}
                for r in real(folder, cfg, log, skipped, *how)]
    monkeypatch.setattr(FF, "_images", with_days)
    return folder


def test_the_flat_field_sentence_gives_sessions_images_light_and_factors(two_images, tmp_path, monkeypatch):
    p = tmp_path / "p"
    shutil.copytree(two_images, p)
    FF.measure(p, three_sessions(tmp_path / "slides", 64, monkeypatch), **QUIET)
    monkeypatch.undo()
    prepare(p, **QUIET)
    text = methods.flat_field_sentence(p, C.load(p))
    # 3 sessions, 2 + 1 + 1 = 4 slide images. Brightness 2000, 1000, 4000; the median 2000 over each: factors
    # 1.0, 2.0 and 0.5. The demo's images are 384 pixels wide and the slides 64: both images used as recorded.
    assert ("each imaging session (3 sessions, 4 reference images; no dark images were taken, so the camera offset was "
            "taken as zero). The reference light across the field ranged down to 50.0% of its mean; session brightness "
            "factors ranged from 0.5 to 2.0; the scorer saw") in text
    assert text.endswith("2 images had no usable slide images and were used as recorded (listed in key.csv, column "
                         "flat_field). ")
    assert [s["factor"] for s in FF.summary(p)["sessions"]] == [1.0, 2.0, 0.5]


def test_images_corrected_with_an_average_of_sessions_are_not_said_to_use_the_nearest(two_images, tmp_path,
                                                                                      monkeypatch):
    p = tmp_path / "p"
    shutil.copytree(two_images, p)
    FF.measure(p, three_sessions(tmp_path / "slides", 384, monkeypatch), **QUIET)
    monkeypatch.undo()
    prepare(p, **QUIET)
    # the demo's images carry no date, so each is corrected with the average of the three sessions
    assert {r["flat_field"] for r in read_csv(p / "key" / "key.csv")} == {"average of 3 sessions"}
    text = methods.flat_field_sentence(p, C.load(p))
    # found in this review (fixed in review #30): the sentence said "the nearest session" for these too
    assert ("2 images from sessions without slide images were corrected across the field with the average of the "
            "slide images of several sessions on the same microscope (their brightness between sessions was not "
            "corrected);") in text
    assert "nearest" not in text


def test_the_bleed_through_sentence_gives_the_median_and_range_of_the_controls(tmp_path):
    p = tmp_path / "p"
    make_demo(p, n_per_group=1, identity=True, **QUIET)
    controls = tmp_path / "controls"
    controls.mkdir()
    for k, pct in enumerate((2, 3, 7)):
        # mCherry: background 10, a 10 x 10 block 500 above it, one brighter pixel (left out as the highest);
        # GFP: background 100 plus pct% of the mCherry signal (2% of 500 = 10, 3% = 15, 7% = 35)
        src = np.full((2, 40, 40), 10.0)
        src[:, :10, :10] = 510.0
        src[0, 0, 0] = 511.0
        tgt = 100.0 + pct / 100 * (src - 10.0)
        tgt[0, 0, 0] = 300.0
        ome(controls / f"control_{k}.ome.tif", [np.round(tgt), src, np.full_like(src, 1800.0)],
            ["GFP", "mCherry", "Brightfield"])
    B.measure(p, controls, "identity-only", **QUIET)
    text = methods.bleed_sentence(p)
    # median of 2, 3 and 7 is 3 (the mean would be 4)
    assert ("mCherry into the GFP channel was 3.0% of the mCherry signal (median of 3 identity-only control images, "
            "range 2.0 to 7.0%).") in text
    assert "signal was low" not in text            # 500 grey levels above background


def test_the_autofluorescence_paragraph_counts_the_regions_flagged(tmp_path):
    p = tmp_path / "p"
    make_demo(p, n_per_group=2, **QUIET)
    with_blue(p, {"demo_control_01.ome.tif"})       # only this image's cell also glows in the blue channel
    inventory(p, **QUIET)
    prepare(p, **QUIET)
    score_every_image(p)
    unblind(p, finished=True, anyway=True, **QUIET)
    AF.check(p, **QUIET)
    text = draft(p / "outputs" / "unblinded")
    # no regions were drawn, so each of the 4 images is checked at its first suggested cell; one of them glows
    assert ("Regions at or above 3.0 were flagged as possibly gut autofluorescence (1 of 4 regions; control, 1 of 2; "
            "mutant, 0 of 2).") in text
