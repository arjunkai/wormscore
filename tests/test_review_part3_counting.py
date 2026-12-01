"""Who is counted, which tests run, and when the analysis plan was set (review of 1.26.31, part 3).

The demo has one microscope and two equal genotypes, so "each genotype against the reference" and "every
pair" give the same tests there, and nothing is ever left out. This file builds a richer project once:
four genotypes (wt, a, b and the double ab) on two microscopes, unequal groups, acquisition dates, hidden
repeats, one stack of another shape, and scores with an image scored unusable, one answered "do not count"
and one left out by an exclusion rule added after coding. Every count below is worked out by hand from
SCORES; p values come from the hypergeometric and binomial sums written here, or from listing every
rearrangement of the animals.
"""
import csv
import json
import re
import shutil
from itertools import combinations
from math import comb

import numpy as np
import pytest
import tifffile

from wormscore import config as C
from wormscore import stats
from wormscore.pipeline import PLAN_LOG, interaction_log_lines, inventory, prepare, read_csv
from wormscore.server import score_fields
from wormscore.unblind import unblind, verdict

QUIET = {"log": lambda *a: None}
BUILT = "2026-03-02 10:00"              # every log.md section Build wrote is dated this
PLANNED = "2026-03-05 09:00"            # a plan saved before scoring (in the variants below)
FIRST_SCORE = "2026-03-10 09:00:30"     # the first score; the others follow a minute apart

# ------------------------------------------------------------------ the project

COUNTS = {"ScopeA": {"wt": 7, "a": 5, "b": 5, "ab": 5}, "ScopeB": {"wt": 3, "a": 3, "b": 3, "ab": 3}}
TALL = "A_wt_03"                        # 12 planes; every other stack has 10

NEURON_QUESTIONS = [
    {"id": "dendrite", "label": "Dendrite intact?", "options": ["yes", "no", "can't tell"], "skip_when_calls": ["missing"]},
    {"id": "length", "label": "Dendrite length", "type": "scale", "options": ["full", "partial", "short"],
     "skip_when_calls": ["missing"]},
    {"id": "branch", "label": "Branches?", "options": ["yes", "no"]},          # asked, never tested
]
ANIMAL_QUESTIONS = [{"id": "moves", "label": "Moves?", "options": ["yes", "no", "can't tell"]}]
OUTCOMES = [{"name": "dendrite defect", "questions": ["dendrite"], "defect_answers": ["no"],
             "unclear_answers": ["can't tell"]},
            {"name": "paralysed", "questions": ["moves"], "defect_answers": ["no"], "unclear_answers": ["can't tell"]}]
RANK = [{"name": "length score", "question": "length", "rollup": "worst", "cutoff": "partial"}]
IA = {"single_a": "a", "single_b": "b", "double": "ab", "outcome": "dendrite defect", "model": "additive",
      "expected_direction": "lower"}
BASE_PLAN = {"reference_genotype": "wt", "question_outcomes": OUTCOMES, "rank_outcomes": RANK, "interaction": IA,
             "primary_outcome": "calls"}

# Each image: "call call | dendrite dendrite | length length | moves" ("-" = not answered; the questions are
# skipped for a missing neuron). branch is "yes" for every neuron that is not missing.
N = "normal normal | yes yes | full full | yes"
SCORES = {
    "A_wt_01": N, "A_wt_02": "dim normal | yes yes | partial full | yes", "A_wt_03": N, "A_wt_04": N,
    "A_wt_05": N, "A_wt_06": N,
    "A_wt_07": "dim dim | no no | short short | no",          # left out by the rule added after coding
    "A_a_01": "dim dim | no yes | short partial | no",
    "A_a_02": "missing normal | - yes | - full | yes",
    "A_a_03": "normal dim | yes no | full short | no",
    "A_a_04": N,
    "A_a_05": "dim dim | no no | short short | no",           # scored unusable
    "A_b_01": "dim normal | yes yes | partial full | yes",
    "A_b_02": "normal dim | yes no | full partial | no",
    "A_b_03": N, "A_b_04": N,
    "A_b_05": "missing missing | - - | - - | no",             # answered "do not count this image"
    "A_ab_01": "dim dim | no no | short short | no",
    "A_ab_02": "missing missing | - - | - - | no",
    "A_ab_03": "dim normal | no yes | short full | no",
    "A_ab_04": "normal dim | yes no | partial short | yes",
    "A_ab_05": "normal normal | no yes | full full | yes",
    "B_wt_01": N, "B_wt_02": N, "B_wt_03": "normal normal | yes yes | full full | -",
    "B_a_01": "dim normal | no yes | short full | no",
    "B_a_02": "normal dim | yes no | full partial | yes",
    "B_a_03": N,
    "B_b_01": "dim normal | yes no | partial short | no",
    "B_b_02": "normal normal | no yes | full full | yes",
    "B_b_03": "normal normal | yes yes | full - | can't tell",     # length left blank for neuron 2
    "B_ab_01": "dim dim | no no | short short | no",
    "B_ab_02": "missing normal | - no | - short | no",
    "B_ab_03": "dim normal | yes yes | partial full | yes",
}
REPEAT = "dim dim | no no | short short | no"     # every hidden repeat; it would change any group it entered
UNUSABLE, NOT_COUNTED, LATE = "A_a_05", "A_b_05", "A_wt_07"

# By hand from SCORES, counted images only (A_a_05, A_b_05, A_wt_07 and the repeats left out).
# (affected animals, animals): an animal is affected if either call is dim or missing.
CALLS = {("ScopeA", "a"): (3, 4),      # a01 dim+dim, a02 missing, a03 dim; a04 normal
         ("ScopeA", "ab"): (4, 5),     # ab01-ab04; ab05 normal
         ("ScopeA", "b"): (2, 4),      # b01, b02
         ("ScopeA", "wt"): (1, 6),     # wt02
         ("ScopeB", "a"): (2, 3), ("ScopeB", "ab"): (3, 3), ("ScopeB", "b"): (1, 3), ("ScopeB", "wt"): (0, 3)}
# dendrite defect: any assessed neuron "no"; a missing neuron is not assessed; both missing = left out
DENDRITE = {("ScopeA", "a"): (2, 4),   # a01, a03; a02 judged on neuron 2 (normal)
            ("ScopeA", "ab"): (4, 4),  # ab01, ab03, ab04, ab05; ab02 has no visible neuron
            ("ScopeA", "b"): (1, 4), ("ScopeA", "wt"): (0, 6),
            ("ScopeB", "a"): (2, 3), ("ScopeB", "ab"): (2, 3), ("ScopeB", "b"): (2, 3), ("ScopeB", "wt"): (0, 3)}
# paralysed: moves "no"; blank = incomplete (B_wt_03); "can't tell" = unclear (B_b_03)
PARALYSED = {("ScopeA", "a"): (2, 4), ("ScopeA", "ab"): (3, 5), ("ScopeA", "b"): (1, 4), ("ScopeA", "wt"): (0, 6),
             ("ScopeB", "a"): (1, 3), ("ScopeB", "ab"): (2, 3), ("ScopeB", "b"): (1, 2), ("ScopeB", "wt"): (0, 2)}
# length score, worst neuron (full 0, partial 1, short 2); a missing neuron is not assessed, so the animal is
# left out unless its other neuron is already short (B_ab_02, kept at 2); B_b_03 is left out as incomplete
LENGTH = {("ScopeA", "a"): [0, 2, 2], ("ScopeA", "ab"): [0, 2, 2, 2], ("ScopeA", "b"): [0, 0, 1, 1],
          ("ScopeA", "wt"): [0, 0, 0, 0, 0, 1], ("ScopeB", "a"): [0, 1, 2], ("ScopeB", "ab"): [1, 2, 2],
          ("ScopeB", "b"): [0, 2], ("ScopeB", "wt"): [0, 0, 0]}
# at or above the cutoff (partial or worse), from LENGTH
CUTOFF = {g: (sum(v >= 1 for v in vals), len(vals)) for g, vals in LENGTH.items()}
GROUPS = sorted(CALLS)


def write_ome(path, model, acquired, n_z, seed):
    """A small two-channel OME-TIFF (GFP, brightfield) naming its microscope and acquisition date."""
    rng = np.random.default_rng(seed)
    data = rng.integers(90, 400, (2, n_z, 48, 48), dtype=np.uint16)
    data[0, n_z // 2, 20:26, 20:26] = 3000
    tifffile.imwrite(path, data, ome=True, photometric="minisblack",
                     metadata={"axes": "CZYX", "PhysicalSizeX": 0.25, "PhysicalSizeY": 0.25, "PhysicalSizeZ": 1.0,
                               "SignificantBits": 16, "Channel": {"Name": ["GFP", "Brightfield"]}})
    with tifffile.TiffFile(path) as f:
        xml = f.ome_metadata
    xml = re.sub(r"(<Image [^>]*>)", rf"\1<AcquisitionDate>{acquired}</AcquisitionDate>", xml, count=1)
    xml = xml.replace("<Image ", f'<Instrument ID="Instrument:0"><Microscope Model="{model}"/></Instrument><Image ', 1)
    tifffile.imwrite(path, data.reshape(-1, 48, 48), description=xml, metadata=None, photometric="minisblack")


def answers(spec):
    calls, dend, length, moves = (p.strip() for p in spec.split("|"))
    row = {"usable": "yes", "count_this_image": "yes", "a_moves": "" if moves == "-" else moves}
    for i, (c, d, l) in enumerate(zip(calls.split(), dend.split(), length.split()), start=1):
        row |= {f"n{i}_call": c, f"n{i}_dendrite": "" if d == "-" else d, f"n{i}_length": "" if l == "-" else l,
                f"n{i}_branch": "" if c == "missing" else "yes"}
    return row


def stem(row):
    return row["file"].split(".")[0]


def save_scores(project, rows):
    fields = score_fields(C.load(project))
    for name in ("scores.csv", "score_history.csv"):
        (project / "scoring").mkdir(exist_ok=True)
        with open(project / "scoring" / name, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)


def edit(project, change):
    path = project / "config.json"
    cfg = json.loads(path.read_text(encoding="utf-8"))
    change(cfg)
    path.write_text(json.dumps(cfg), encoding="utf-8")


def log_section(project, when, title, lines):
    """A log.md section with a date given here (append_log dates it now)."""
    with open(project / "log.md", "a", encoding="utf-8") as fh:
        fh.write(f"\n## {when} {title}\n" + "".join(f"- {x}\n" for x in lines))


def replan(project, when=PLANNED, **unblinding):
    """Change the analysis plan and record it in log.md as the settings page does, dated `when`."""
    edit(project, lambda c: c["unblinding"].update(unblinding))
    log_section(project, when, "analysis settings saved in Project settings", interaction_log_lines(C.load(project), project))


@pytest.fixture(scope="session")
def rich_built(tmp_path_factory):
    """Built, scored, then an exclusion rule added: not unblinded. Copy it before changing anything."""
    project = tmp_path_factory.mktemp("rich")
    data = project / "data"
    data.mkdir()
    seed = 0
    for scope, counts in COUNTS.items():
        for g, k in counts.items():
            for i in range(1, k + 1):
                seed += 1
                name = f"{scope[-1]}_{g}_{i:02d}"
                write_ome(data / f"{name}.ome.tif", scope, f"2026-02-{10 + i:02d}T10:00:00",
                          12 if name == TALL else 10, seed)
    cfg = {"project_name": "rich", "inclusion": {"min_z_extent_um": 2.0}, "reliability": {"repeat_fraction": 0.1},
           "sources": [{"name": "lab", "path": str(data), "original_path": str(data),
                        "genotypes": [{"match": "*_wt_*", "genotype": "wt"}, {"match": "*_ab_*", "genotype": "ab"},
                                      {"match": "*_a_*", "genotype": "a"}, {"match": "*_b_*", "genotype": "b"}]}],
           "scoring": {"neuron_questions": NEURON_QUESTIONS, "animal_questions": ANIMAL_QUESTIONS},
           "unblinding": {"min_scored_worms": 5, **BASE_PLAN}}
    (project / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    inventory(project, **QUIET)
    prepare(project, **QUIET)
    text = (project / "log.md").read_text(encoding="utf-8")
    (project / "log.md").write_text(re.sub(r"^## \d{4}-\d\d-\d\d \d\d:\d\d", "## " + BUILT, text, flags=re.M),
                                    encoding="utf-8")
    key = read_csv(project / "key" / "key.csv")
    assert len(key) == 38 and sum(1 for r in key if r["repeat_of"]) == 4      # 34 images, one repeat per genotype
    rows = []
    for n, r in enumerate(sorted(key, key=lambda r: r["code"])):
        row = {"code": r["code"], **answers(REPEAT if r["repeat_of"] else SCORES[stem(r)]),
               "saved": f"2026-03-10 {9 + n // 60:02d}:{n % 60:02d}:30"}
        if not r["repeat_of"] and stem(r) == UNUSABLE:
            row |= {"usable": "no", "unusable_reason": "damaged animal"}
        if not r["repeat_of"] and stem(r) == NOT_COUNTED:
            row["count_this_image"] = "no"
        rows.append(row)
    assert min(r["saved"] for r in rows) == FIRST_SCORE
    save_scores(project, rows)
    edit(project, lambda c: c["sources"][0].update(exclude=[{"match": f"*{LATE}*", "reason": "wrong strain"}]))
    return project


@pytest.fixture
def rich(rich_built, tmp_path):
    dst = tmp_path / "rich"
    shutil.copytree(rich_built, dst)
    return dst


@pytest.fixture(scope="session")
def base(rich_built, tmp_path_factory):
    """The results of unblinding the project as built (plan set before scoring, unchanged)."""
    dst = tmp_path_factory.mktemp("base") / "rich"
    shutil.copytree(rich_built, dst)
    return unblind(dst, finished=True, **QUIET)


def table(out, name):
    return read_csv(out / name)


def summary(out):
    return (out / "summary.txt").read_text(encoding="utf-8")


def by_group(rows):
    return {(r["system"], r["genotype"]): r for r in rows}


def by_pair(rows):
    return {(r["system"], r["genotype_a"], r["genotype_b"]): r for r in rows}


def by_system(rows):
    return {r["system"]: r for r in rows}


# ------------------------------------------------------------------ independent references

def fisher_p(ya, na, yb, nb, alternative="two-sided"):
    """Fisher's exact test from the hypergeometric sum: X = affected animals of genotype a, with the totals
    fixed. greater: P(X >= ya); less: P(X <= ya); two-sided: tables no likelier than the one observed."""
    k, total = ya + yb, na + nb
    prob = {x: comb(k, x) * comb(total - k, na - x) / comb(total, na) for x in range(max(0, k - nb), min(k, na) + 1)}
    if alternative == "greater":
        return sum(p for x, p in prob.items() if x >= ya)
    if alternative == "less":
        return sum(p for x, p in prob.items() if x <= ya)
    return min(1.0, sum(p for p in prob.values() if p <= prob[ya] * (1 + 1e-7)))


def binomial_p(k, n, p, alternative="two-sided"):
    pmf = [comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(n + 1)]
    if alternative == "greater":
        return sum(pmf[k:])
    if alternative == "less":
        return sum(pmf[:k + 1])
    return min(1.0, sum(x for x in pmf if x <= pmf[k] * (1 + 1e-7)))


def mann_whitney_p(a, b, alternative="two-sided"):
    """Exact permutation p by listing every way to split the pooled animals into groups of len(a) and len(b).
    U counts the (a, b) pairs where a is higher (ties half); "greater" = a scores worse."""
    def u(xs, ys):
        return sum((x > y) + 0.5 * (x == y) for x in xs for y in ys)
    pooled, mid = a + b, len(a) * len(b) / 2
    obs, hits, total = u(a, b), 0, 0
    for pick in combinations(range(len(pooled)), len(a)):
        xs = [pooled[i] for i in pick]
        ys = [pooled[i] for i in range(len(pooled)) if i not in pick]
        v = u(xs, ys)
        hits += {"two-sided": abs(v - mid) >= abs(obs - mid) - 1e-9, "greater": v >= obs - 1e-9,
                 "less": v <= obs + 1e-9}[alternative]
        total += 1
    return hits / total


def frac(text):
    return tuple(int(x) for x in text.split("/"))


def check_fisher_rows(rows, counts, pairs, alternative="two-sided"):
    """rows: one test file's rows, in order; pairs: [(system, genotype_a, genotype_b)] expected, in order."""
    col = "p_fisher_two_sided" if alternative == "two-sided" else f"p_fisher_{alternative}"
    assert [(r["system"], r["genotype_a"], r["genotype_b"]) for r in rows] == pairs
    for r in rows:
        (ya, na), (yb, nb) = counts[(r["system"], r["genotype_a"])], counts[(r["system"], r["genotype_b"])]
        assert (frac(r["a_affected"]), frac(r["b_affected"])) == ((ya, na), (yb, nb))
        p = fisher_p(ya, na, yb, nb, alternative)
        assert float(r[col]) == pytest.approx(p, rel=1e-3, abs=1e-12)
        assert float(r["p_bonferroni"]) == pytest.approx(min(1.0, p * len(pairs)), rel=1e-3, abs=1e-12)
        assert int(r["n_tests"]) == len(pairs)


def mann_whitney_rows(rows):
    return [r for r in rows if r["test"] == "Mann-Whitney, permutation p"]


def cutoff_rows(rows):
    return [r for r in rows if r["test"] == "Fisher's exact, at or above the cutoff"]


def reference_pairs(ref="wt", others=("a", "ab", "b")):
    return [(s, ref, g) for s in ("ScopeA", "ScopeB") for g in others]


# ------------------------------------------------------------------ who is counted

def test_only_usable_counted_images_not_left_out_later_are_in_penetrance(base):
    pen = by_group(table(base, "penetrance.csv"))
    assert sorted(pen) == GROUPS
    for g, (k, n) in CALLS.items():
        assert (int(pen[g]["animals_any_affected"]), int(pen[g]["animals"]), pen[g]["animals_incomplete"]) == (k, n, "0")
    # the three groups an uncounted image would join, row by row (animals with 0, 1, 2 neurons affected):
    # wt: wt02 has one dim neuron; a: a04 none, a02 and a03 one, a01 two; b: b01 and b02 one each
    assert [pen[("ScopeA", "wt")][c] for c in ("animals_0_affected", "animals_1_affected", "animals_2_affected",
                                                 "penetrance_pct", "Neuron 1_affected_pct", "Neuron 2_affected_pct")] \
        == ["5", "1", "0", "16.7", "16.7", "0.0"]                   # 1/6; neuron 1 1/6, neuron 2 0/6
    assert [pen[("ScopeA", "a")][c] for c in ("animals_0_affected", "animals_1_affected", "animals_2_affected",
                                                "penetrance_pct", "Neuron 1_affected_pct", "Neuron 2_affected_pct")] \
        == ["1", "2", "1", "75.0", "50.0", "50.0"]                  # neuron 1: a01, a02; neuron 2: a01, a03
    assert [pen[("ScopeA", "b")][c] for c in ("animals_0_affected", "animals_1_affected", "animals_2_affected",
                                                "penetrance_pct", "Neuron 1_affected_pct", "Neuron 2_affected_pct")] \
        == ["2", "2", "0", "50.0", "25.0", "25.0"]


def test_images_left_out_are_left_out_of_every_test_and_table(base):
    key = {r["code"]: r for r in read_csv(base.parent.parent / "key" / "key.csv")}
    left_out = {c for c, r in key.items() if r["repeat_of"] or stem(r) in (UNUSABLE, NOT_COUNTED, LATE)}
    assert len(left_out) == 4 + 3
    per_neuron = table(base, "per_neuron.csv")
    assert len(per_neuron) == 2 * 31 and not {r["code"] for r in per_neuron} & left_out    # 31 animals, 2 neurons
    fisher = by_pair(table(base, "fisher_tests.csv"))
    assert fisher[("ScopeA", "wt", "a")]["a_affected"] == "1/6" and fisher[("ScopeA", "wt", "a")]["b_affected"] == "3/4"
    assert fisher[("ScopeA", "wt", "b")]["b_affected"] == "2/4"
    oc = {(r["outcome"], r["system"], r["genotype"]): r for r in table(base, "question_outcomes.csv")}
    assert (oc[("paralysed", "ScopeA", "a")]["animals"], oc[("paralysed", "ScopeA", "a")]["animals_any_affected"]) == ("4", "2")
    assert (oc[("paralysed", "ScopeA", "b")]["animals"], oc[("paralysed", "ScopeA", "b")]["animals_any_affected"]) == ("4", "1")
    assert (oc[("paralysed", "ScopeA", "wt")]["animals"], oc[("paralysed", "ScopeA", "wt")]["animals_any_affected"]) == ("6", "0")
    rank = by_group(table(base, "rank_outcomes.csv"))
    assert [(rank[("ScopeA", g)]["animals"], rank[("ScopeA", g)]["left_out_not_assessed"]) for g in ("a", "b", "wt")] \
        == [("3", "1"), ("4", "0"), ("6", "0")]
    rt = by_pair(mann_whitney_rows(table(base, "rank_outcome_tests.csv")))
    assert (rt[("ScopeA", "wt", "a")]["n_a"], rt[("ScopeA", "wt", "a")]["n_b"]) == ("6", "3")
    assert rt[("ScopeA", "wt", "b")]["n_b"] == "4"
    summ = by_group(table(base, "summary_by_genotype.csv"))
    assert [summ[("ScopeA", g)]["animals"] for g in ("a", "b", "wt")] == ["4", "4", "6"]


def test_a_late_exclusion_leaves_out_the_image_and_its_hidden_repeat(rich):
    key = {r["code"]: r for r in read_csv(rich / "key" / "key.csv")}
    rep = next(r for r in sorted(key.values(), key=lambda r: r["code"])
               if r["repeat_of"] and stem(key[r["repeat_of"]]) not in (UNUSABLE, NOT_COUNTED, LATE))
    orig = key[rep["repeat_of"]]
    edit(rich, lambda c: c["sources"][0].update(exclude=[{"match": f"*{stem(orig)}*", "reason": "wrong strain"}]))
    out = unblind(rich, finished=True, **QUIET)
    marked = {r["code"] for r in table(out, "merged.csv") if r["left_out_after_scoring"] == "wrong strain"}
    assert marked == {orig["code"], rep["code"]}
    assert "Scorer consistency: 3 hidden repeats, 3 scored with their original" in summary(out)    # 4 less this one
    pen = by_group(table(out, "penetrance.csv"))
    late_group = ("ScopeA", "wt")                    # A_wt_07 is counted again: its rule was replaced
    for g in GROUPS:
        n = CALLS[g][1] - (g == (orig["system"], orig["genotype"])) + (g == late_group)
        assert int(pen[g]["animals"]) == n, g


def test_merged_csv_holds_each_coded_images_key_and_score_values(base):
    project = base.parent.parent
    key = {r["code"]: r for r in read_csv(project / "key" / "key.csv")}
    scores = {r["code"]: r for r in read_csv(project / "scoring" / "scores.csv")}
    merged = table(base, "merged.csv")
    assert sorted(r["code"] for r in merged) == sorted(key)
    for r in merged:
        for col, value in key[r["code"]].items():
            assert r[col] == value, (r["code"], col)
        for col, value in scores[r["code"]].items():
            if col != "code":
                assert r[f"score_{col}"] == value, (r["code"], col)
        image = key.get(key[r["code"]]["repeat_of"]) or key[r["code"]]       # a repeat shows its original's mark
        assert r["left_out_after_scoring"] == ("wrong strain" if stem(image) == LATE else "")


def test_summary_by_genotype_counts_animals_defects_and_calls(base):
    # neuron calls by hand: ScopeA a = a01 dim dim, a02 missing normal, a03 normal dim, a04 normal normal
    want = {("ScopeA", "a"): (4, 3, {"dim": 3, "missing": 1, "normal": 4}),
            ("ScopeA", "ab"): (5, 4, {"dim": 4, "missing": 2, "normal": 4}),
            ("ScopeA", "b"): (4, 2, {"dim": 2, "normal": 6}),
            ("ScopeA", "wt"): (6, 1, {"dim": 1, "normal": 11}),
            ("ScopeB", "a"): (3, 2, {"dim": 2, "normal": 4}),
            ("ScopeB", "ab"): (3, 3, {"dim": 3, "missing": 1, "normal": 2}),
            ("ScopeB", "b"): (3, 1, {"dim": 1, "normal": 5}),
            ("ScopeB", "wt"): (3, 0, {"normal": 6})}
    rows = by_group(table(base, "summary_by_genotype.csv"))
    assert sorted(rows) == GROUPS
    for g, (animals, defect, calls) in want.items():
        r = rows[g]
        got = {k[len("neuron_calls_"):]: int(v) for k, v in r.items() if k.startswith("neuron_calls_") and v}
        assert (int(r["animals"]), int(r["animals_with_defect"]), got) == (animals, defect, calls), g
    assert "  ScopeA | a: 4 animals, 3 with a defect; neuron calls: " in summary(base)


def test_unblinding_needs_the_planned_minimum_unless_overridden(rich):
    rows = read_csv(rich / "scoring" / "scores.csv")
    save_scores(rich, rows[1:])                              # 37 of 38 coded images scored
    edit(rich, lambda c: c["unblinding"].update(min_scored_worms=38))
    with pytest.raises(SystemExit, match="Only 37 images scored"):
        unblind(rich, finished=True, **QUIET)
    unblind(rich, finished=True, anyway=True, **QUIET)
    last = (rich / "log.md").read_text(encoding="utf-8").rsplit("unblinded\n", 1)[1]
    assert "- 37 images scored at unblinding (below the planned minimum; override used)\n" in last
    edit(rich, lambda c: c["unblinding"].update(min_scored_worms=37))     # exactly the minimum: no override
    unblind(rich, finished=True, **QUIET)
    last = (rich / "log.md").read_text(encoding="utf-8").rsplit("unblinded\n", 1)[1]
    assert "- 37 images scored at unblinding\n" in last


# ------------------------------------------------------------------ which pairs are tested

def test_with_a_reference_each_genotype_is_tested_against_it_within_each_microscope(base):
    # 3 pairs on each of 2 microscopes = 6 tests; wt vs b on ScopeB (0/3 vs 1/3) has p = 1, so 6p caps at 1
    rows = table(base, "fisher_tests.csv")
    check_fisher_rows(rows, CALLS, reference_pairs())
    capped = by_pair(rows)[("ScopeB", "wt", "b")]
    assert float(capped["p_fisher_two_sided"]) == 1.0 and float(capped["p_bonferroni"]) == 1.0
    assert {r["set_before_scoring"] for r in rows} == {"yes"}
    assert {r["outcome_role"] for r in rows} == {"primary"}
    assert {r["late_exclusion"] for r in rows} == {"1 image left out by an exclusion rule added at a time not recorded"}


def test_question_outcome_tests_use_the_same_reference_pairs(base):
    rows = table(base, "question_outcome_tests.csv")
    for name, counts in (("dendrite defect", DENDRITE), ("paralysed", PARALYSED)):
        check_fisher_rows([r for r in rows if r["outcome"] == name], counts, reference_pairs())
    assert {r["outcome_role"] for r in rows} == {"secondary"}


def test_rank_tests_use_the_reference_pairs_and_correct_within_the_outcome(base):
    rows = mann_whitney_rows(table(base, "rank_outcome_tests.csv"))
    pairs = reference_pairs()
    assert [(r["system"], r["genotype_a"], r["genotype_b"]) for r in rows] == pairs
    for r in rows:
        a, b = LENGTH[(r["system"], r["genotype_a"])], LENGTH[(r["system"], r["genotype_b"])]
        p = mann_whitney_p(a, b)
        assert float(r["p_mann_whitney_two_sided"]) == pytest.approx(p, rel=1e-3)
        assert float(r["p_bonferroni"]) == pytest.approx(min(1.0, 6 * p), rel=1e-3)
        assert (int(r["n_tests"]), int(r["n_a"]), int(r["n_b"])) == (6, len(a), len(b))
        assert r["p_method"] == "exact"
    # one test below the cap, so the factor 6 shows: wt vs ab on ScopeA
    t = by_pair(rows)[("ScopeA", "wt", "ab")]
    assert 6 * float(t["p_mann_whitney_two_sided"]) < 1 and float(t["p_bonferroni"]) > float(t["p_mann_whitney_two_sided"])


def test_the_cutoff_share_is_tested_for_the_reference_pairs(base):
    # partial or worse: ScopeA wt 1/6 (wt02), a 2/3, b 2/4, ab 3/4; ScopeB wt 0/3, a 2/3, b 1/2, ab 3/3
    assert CUTOFF == {("ScopeA", "a"): (2, 3), ("ScopeA", "ab"): (3, 4), ("ScopeA", "b"): (2, 4), ("ScopeA", "wt"): (1, 6),
                      ("ScopeB", "a"): (2, 3), ("ScopeB", "ab"): (3, 3), ("ScopeB", "b"): (1, 2), ("ScopeB", "wt"): (0, 3)}
    check_fisher_rows(cutoff_rows(table(base, "rank_outcome_tests.csv")), CUTOFF, reference_pairs())
    rows = by_group(table(base, "rank_outcomes.csv"))
    for g, (k, n) in CUTOFF.items():
        assert (rows[g]["cutoff"], int(rows[g]["animals_at_or_above_cutoff"]), float(rows[g]["pct_at_or_above_cutoff"])) \
            == ("partial or worse", k, round(100 * k / n, 1))


def test_per_neuron_rows_carry_the_rank_answer_and_the_animal_value(base):
    key = {r["code"]: stem(r) for r in read_csv(base.parent.parent / "key" / "key.csv") if not r["repeat_of"]}
    rows = {(key[r["code"]], r["neuron"]): r for r in table(base, "per_neuron.csv")}
    # A_a_02: neuron 1 missing (length not asked), neuron 2 full: left out, not assessed
    assert [(rows[("A_a_02", n)]["call"], rows[("A_a_02", n)]["affected"], rows[("A_a_02", n)]["length score"],
             rows[("A_a_02", n)]["length score (animal value)"], rows[("A_a_02", n)]["dendrite defect"])
            for n in ("Neuron 1", "Neuron 2")] == [("missing", "1", "", "left out: not_assessed", "not_visible"),
                                                   ("normal", "0", "full", "left out: not_assessed", "normal")]
    # B_ab_02: neuron 2 short, the worst level, so the animal is kept at 2
    assert rows[("B_ab_02", "Neuron 2")]["length score (animal value)"] == "2"
    assert rows[("A_ab_04", "Neuron 1")]["length score (animal value)"] == "2"       # partial, short: worst 2
    assert rows[("A_wt_03", "Neuron 1")]["n_z"] == "12" and rows[("A_wt_01", "Neuron 1")]["imaging_date"] == "2026-02-11"


def test_rank_table_medians_quartiles_levels_and_animals_left_out(base):
    rows = by_group(table(base, "rank_outcomes.csv"))
    for g, vals in LENGTH.items():
        r = rows[g]
        q1, med, q3 = np.percentile(vals, [25, 50, 75])          # numpy's linear rule (as QUARTILE.INC)
        assert (float(r["q1"]), float(r["median"]), float(r["q3"])) == pytest.approx((q1, med, q3)), g
        assert int(r["animals"]) == len(vals)
        assert [float(r[f"pct_level_{j}_{name}"]) for j, name in enumerate(("full", "partial", "short"))] == \
            pytest.approx([round(100 * vals.count(j) / len(vals), 1) for j in range(3)])
    assert (rows[("ScopeA", "ab")]["q1"], rows[("ScopeB", "a")]["q3"]) == ("1.5", "1.5")      # 0+0.75*2; 1+0.5*1
    left = {g: (int(rows[g]["left_out_not_assessed"]), int(rows[g]["left_out_incomplete"]),
                int(rows[g]["left_out_unclear"])) for g in GROUPS}
    assert left == {g: (1, 0, 0) if g in (("ScopeA", "a"), ("ScopeA", "ab")) else (0, 1, 0) if g == ("ScopeB", "b")
                    else (0, 0, 0) for g in GROUPS}           # a02, ab02 not assessed; B_b_03 incomplete
    kept = {g: rows[g]["kept_at_worst_with_neuron_unassessed"] for g in GROUPS}
    assert kept == {g: ("1" if g == ("ScopeB", "ab") else "0") for g in GROUPS}                # B_ab_02


def test_without_a_reference_every_pair_is_tested(rich):
    replan(rich, reference_genotype="")
    out = unblind(rich, finished=True, **QUIET)
    pairs = [(s, a, b) for s in ("ScopeA", "ScopeB") for a, b in combinations(["a", "ab", "b", "wt"], 2)]
    check_fisher_rows(table(out, "fisher_tests.csv"), CALLS, pairs)            # 6 pairs x 2 microscopes = 12
    rows = table(out, "question_outcome_tests.csv")
    check_fisher_rows([r for r in rows if r["outcome"] == "dendrite defect"], DENDRITE, pairs)
    assert [(r["system"], r["genotype_a"], r["genotype_b"]) for r in mann_whitney_rows(table(out, "rank_outcome_tests.csv"))] == pairs
    check_fisher_rows(cutoff_rows(table(out, "rank_outcome_tests.csv")), CUTOFF, pairs)


@pytest.mark.parametrize("alternative", ["greater", "less"])
def test_planned_comparisons_alone_are_tested_in_their_direction(rich, alternative):
    # the reference stays set: planned comparisons replace it; 2 pairs x 2 microscopes = 4 tests per outcome
    replan(rich, comparisons=[["ab", "wt"], ["a", "b"]], alternative=alternative)
    out = unblind(rich, finished=True, **QUIET)
    pairs = [(s, a, b) for s in ("ScopeA", "ScopeB") for a, b in (("ab", "wt"), ("a", "b"))]
    check_fisher_rows(table(out, "fisher_tests.csv"), CALLS, pairs, alternative)
    oc = table(out, "question_outcome_tests.csv")
    check_fisher_rows([r for r in oc if r["outcome"] == "dendrite defect"], DENDRITE, pairs, alternative)
    check_fisher_rows([r for r in oc if r["outcome"] == "paralysed"], PARALYSED, pairs, alternative)
    rank = mann_whitney_rows(table(out, "rank_outcome_tests.csv"))
    check_fisher_rows(cutoff_rows(table(out, "rank_outcome_tests.csv")), CUTOFF, pairs, alternative)
    assert [(r["system"], r["genotype_a"], r["genotype_b"]) for r in rank] == pairs
    for r in rank:
        p = mann_whitney_p(LENGTH[(r["system"], r["genotype_a"])], LENGTH[(r["system"], r["genotype_b"])], alternative)
        assert float(r[f"p_mann_whitney_{alternative}"]) == pytest.approx(p, rel=1e-3)
        assert float(r["p_bonferroni"]) == pytest.approx(min(1.0, 4 * p), rel=1e-3)
    # the direction matters: ab 4/5 vs wt 1/6 on ScopeA
    t = by_pair(table(out, "fisher_tests.csv"))[("ScopeA", "ab", "wt")]
    assert float(t[f"p_fisher_{alternative}"]) == pytest.approx(
        {"greater": fisher_p(4, 5, 1, 6, "greater"), "less": fisher_p(4, 5, 1, 6, "less")}[alternative], rel=1e-3)
    # by hand: 5 affected of 11, 5 ab; P(X >= 4) = (C(5,4) C(6,1) + 1) / C(11,5) = 31/462; P(X <= 4) = 461/462
    assert (fisher_p(4, 5, 1, 6, "greater"), fisher_p(4, 5, 1, 6, "less")) == pytest.approx((31 / 462, 461 / 462))
    # and reaches the interaction test: dendrite defect ab 4/4 against 75% on ScopeA, 2/3 against 100% on ScopeB
    it = by_system(table(out, "interaction_test.csv"))
    assert float(it["ScopeA"][f"p_binomial_{alternative}"]) == pytest.approx(binomial_p(4, 4, 0.75, alternative), rel=1e-3)
    assert float(it["ScopeB"][f"p_binomial_{alternative}"]) == pytest.approx(binomial_p(2, 3, 1.0, alternative), abs=1e-9)


def test_the_secondary_definition_is_tested_only_when_asked(rich_built, tmp_path):
    # secondary = missing only: ScopeA wt 0/6, a 1/4 (a02), ab 1/5 (ab02), b 0/4; ScopeB ab 1/3 (B_ab_02), others 0/3
    sec = {("ScopeA", "a"): (1, 4), ("ScopeA", "ab"): (1, 5), ("ScopeA", "b"): (0, 4), ("ScopeA", "wt"): (0, 6),
           ("ScopeB", "a"): (0, 3), ("ScopeB", "ab"): (1, 3), ("ScopeB", "b"): (0, 3), ("ScopeB", "wt"): (0, 3)}
    for test_secondary in (True, False):
        project = tmp_path / str(test_secondary)
        shutil.copytree(rich_built, project)
        replan(project, secondary_defect_calls=["missing"], test_secondary=test_secondary)
        out = unblind(project, finished=True, **QUIET)
        rows = table(out, "fisher_tests.csv")
        check_fisher_rows([r for r in rows if r["definition"] == "primary"], CALLS, reference_pairs())
        if test_secondary:
            check_fisher_rows([r for r in rows if r["definition"] == "secondary"], sec, reference_pairs())
        else:
            assert {r["definition"] for r in rows} == {"primary"}
            assert "The secondary definition is descriptive only (no test)" in summary(out)
        pen = {(r["definition"], r["system"], r["genotype"]): r for r in table(out, "penetrance.csv")}
        # Wilson 95%: 0 of 6 gives 0 to 39.0% and 3 of 3 gives 43.9 to 100% (z = 1.96; e.g. Newcombe 1998)
        wt0, ab3 = pen[("secondary (within one microscope)", "ScopeA", "wt")], pen[("primary", "ScopeB", "ab")]
        assert (wt0["ci95_low_pct"], wt0["ci95_high_pct"], ab3["ci95_low_pct"], ab3["ci95_high_pct"]) == \
            ("0.0", "39.0", "43.9", "100.0")
        for g, (k, n) in sec.items():
            r = pen[("secondary (within one microscope)", *g)]
            assert (int(r["animals_any_affected"]), int(r["animals"])) == (k, n)


# ------------------------------------------------------------------ two microscopes pooled when allowed

def test_pooled_tests_compare_genotypes_over_both_microscopes_when_allowed(rich):
    replan(rich, allow_cross_microscope=["calls", "dendrite defect"])
    out = unblind(rich, finished=True, **QUIET)
    pooled = stats.POOLED
    # calls pooled: wt 1/6 + 0/3, a 3/4 + 2/3, ab 4/5 + 3/3, b 2/4 + 1/3
    calls = {(pooled, "wt"): (1, 9), (pooled, "a"): (5, 7), (pooled, "ab"): (7, 8), (pooled, "b"): (3, 7)}
    rows = table(out, "fisher_tests.csv")
    check_fisher_rows(rows, calls, [(pooled, "wt", g) for g in ("a", "ab", "b")])
    assert {(r["microscopes_a"], r["warning"]) for r in rows} == {("ScopeA: 6; ScopeB: 3", "microscopes differ between genotypes")}
    # dendrite defect pooled: wt 0/9, a 2/4 + 2/3, ab 4/4 + 2/3, b 1/4 + 2/3
    dend = {(pooled, "wt"): (0, 9), (pooled, "a"): (4, 7), (pooled, "ab"): (6, 7), (pooled, "b"): (3, 7)}
    oc = table(out, "question_outcome_tests.csv")
    check_fisher_rows([r for r in oc if r["outcome"] == "dendrite defect"], dend, [(pooled, "wt", g) for g in ("a", "ab", "b")])
    # paralysed is not pooled: still within each microscope
    check_fisher_rows([r for r in oc if r["outcome"] == "paralysed"], PARALYSED, reference_pairs())
    pen = {(r["definition"], r["system"], r["genotype"]): r for r in table(out, "penetrance.csv")}
    assert pen[("primary, pooled over microscopes", pooled, "ab")]["microscopes"] == "ScopeA: 5; ScopeB: 3"
    assert pen[("primary", "ScopeA", "ab")]["animals"] == "5"
    # the interaction on the pooled outcome: a 4/7 + b 3/7 = 1 (additive), ab 6/7 observed; one test
    (t,) = table(out, "interaction_test.csv")
    assert (t["system"], t["double_affected"], t["expected_double_pct"], t["observed_vs_expected"], t["n_tests"]) == \
        (pooled, "6/7", "100.0", "lower", "1")


# ------------------------------------------------------------------ the interaction test

def test_the_interaction_uses_its_question_outcome_and_corrects_for_two_microscopes(base):
    # additive, dendrite defect. ScopeA: a 2/4 + b 1/4 = 75%, ab 4/4 observed, higher.
    # ScopeB: a 2/3 + b 2/3 = 133%, capped at 100%; ab 2/3 observed, lower. Two microscopes: Bonferroni x 2.
    rows = by_system(table(base, "interaction_test.csv"))
    a, b = rows["ScopeA"], rows["ScopeB"]
    assert (a["outcome"], a["single_a_affected"], a["single_b_affected"], a["double_affected"]) == \
        ("dendrite defect", "2/4", "1/4", "4/4")
    assert (a["expected_double_pct"], a["observed_double_pct"], a["observed_vs_expected"]) == ("75.0", "100.0", "higher")
    pa = binomial_p(4, 4, 0.75)                     # 0.0039 + 0.0469 + 0.2109 + 0.3164 = 0.578
    assert float(a["p_binomial_two_sided"]) == pytest.approx(pa, rel=1e-3) and pa == pytest.approx(0.578, abs=1e-3)
    assert float(a["p_bonferroni"]) == 1.0 and a["n_tests"] == "2"            # min(1, 2 x 0.578)
    assert (b["single_a_affected"], b["single_b_affected"], b["double_affected"]) == ("2/3", "2/3", "2/3")
    assert (b["expected_double_pct"], b["observed_double_pct"], b["observed_vs_expected"]) == ("100.0", "66.7", "lower")
    assert float(b["p_binomial_two_sided"]) == 0.0 and float(b["p_bonferroni"]) == 0.0    # 2/3 cannot happen at 100%
    # stated in advance: lower. ScopeA is not significant; ScopeB is significant and lower
    assert (a["hypothesis"], b["hypothesis"]) == ("not supported (not significant)", "supported")
    assert "Result: supported." in summary(base) and "Result: not supported (not significant)." in summary(base)


def test_the_interaction_on_the_calls_can_be_equal_or_lower(rich):
    # calls, additive. ScopeA: a 3/4 + b 2/4 capped at 100%, ab 4/5: lower. ScopeB: a 2/3 + b 1/3 = 100%,
    # ab 3/3: equal. The reference wt has an affected animal on ScopeA (1/6), which the summary names.
    replan(rich, interaction=dict(IA, outcome="calls", expected_direction="higher"))
    out = unblind(rich, finished=True, **QUIET)
    rows = by_system(table(out, "interaction_test.csv"))
    a, b = rows["ScopeA"], rows["ScopeB"]
    assert (a["double_affected"], a["expected_double_pct"], a["observed_vs_expected"]) == ("4/5", "100.0", "lower")
    assert (b["double_affected"], b["expected_double_pct"], b["observed_vs_expected"]) == ("3/3", "100.0", "equal")
    assert float(a["p_binomial_two_sided"]) == 0.0 and float(b["p_binomial_two_sided"]) == pytest.approx(binomial_p(3, 3, 1.0))
    # expected higher: ScopeA is significant the other way; ScopeB (p = 1) is not significant
    assert (a["hypothesis"], b["hypothesis"]) == ("not supported: significant in the other direction",
                                                  "not supported (not significant)")
    assert "WARNING: the reference genotype wt has affected animals (ScopeA: 1/6)." in summary(out)


@pytest.mark.parametrize("p, observed, stated, said", [
    (0.01, "lower", "lower", "supported"),
    (0.01, "higher", "higher", "supported"),
    (0.01, "higher", "lower", "not supported: significant in the other direction"),
    (0.0499, "lower", "higher", "not supported: significant in the other direction"),
    (0.05, "lower", "lower", "not supported (not significant)"),
    (0.01, "lower", "", ""),
])
def test_the_hypothesis_verdict(p, observed, stated, said):
    assert verdict({"p_bonferroni": p, "observed_vs_expected": observed}, {"expected_direction": stated}) == said


def test_a_group_with_no_assessed_animal_is_not_tested():
    pen = [{"system": "S", "genotype": "a", "animals": 4, "animals_any_affected": 2},
           {"system": "S", "genotype": "b", "animals": 0, "animals_any_affected": 0},     # every animal left out
           {"system": "S", "genotype": "c", "animals": 3, "animals_any_affected": 1}]
    (t,) = stats.fisher_tests(pen)
    assert (t["genotype_a"], t["genotype_b"], t["n_tests"]) == ("a", "c", 1)
    assert t["p_fisher_two_sided"] == pytest.approx(fisher_p(2, 4, 1, 3), rel=1e-3)
    assert stats.fisher_tests(pen, reference="b") == []


@pytest.mark.parametrize("model, expected", [("additive", 100.0), ("product", 87.5), ("min", 75.0)])
def test_the_expected_double_share_with_singles_above_one_half(model, expected):
    # a 3/4, b 2/4. additive 0.75 + 0.5 = 1.25, at most 1; product 1 - 0.25 x 0.5 = 0.875; min max(0.75, 0.5)
    pen = [{"system": "S", "genotype": "a", "animals": 4, "animals_any_affected": 3},
           {"system": "S", "genotype": "b", "animals": 4, "animals_any_affected": 2},
           {"system": "S", "genotype": "ab", "animals": 5, "animals_any_affected": 4}]
    (t,) = stats.interaction_tests(pen, {**IA, "model": model})
    assert t["expected_double_pct"] == expected
    assert t["p_binomial_two_sided"] == pytest.approx(binomial_p(4, 5, expected / 100), rel=1e-3, abs=1e-12)


# ------------------------------------------------------------------ warnings

def test_warnings_for_stack_shapes_and_uneven_shares_left_out(base):
    text = summary(base)
    # group A: the 12-plane stack (A_wt_03) and 18 other counted stacks of 10 planes; group B all 10
    # 1.27.0: no region is outlined in this project, so no sum over planes is reported and the stack-shape warning
    # (now one line for all groups) is not given; test_confounds.py tests the line itself
    assert "mix shapes" not in text and "mixes stack shapes" not in text
    # length score: share of animals kept is ScopeA a 3/4, ab 4/5, ScopeB b 2/3, all others 1: 33 points apart
    assert text.count("WARNING: the share of animals left out differs by more than 20 points between groups") == 1
    # dendrite defect: an animal judged on one neuron in ScopeA a (a02) and ScopeB ab (B_ab_02): 0 to 33%
    assert ("WARNING: the share of animals with a neuron not assessed differs by more than 20 points between groups "
            "(ScopeA | a 1 of 4, ScopeA | ab 0 of 4, ScopeA | b 0 of 4, ScopeA | wt 0 of 6, ScopeB | a 0 of 3, "
            "ScopeB | ab 1 of 3, ScopeB | b 0 of 3, ScopeB | wt 0 of 3).") in text
    assert text.count("WARNING: the share of animals with a neuron not assessed") == 1     # not for paralysed
    assert "more than one image counted" not in text


def test_no_uneven_share_warning_when_the_shares_are_within_20_points(rich):
    # the length score answered for every neuron of A_a_02, A_ab_02 and B_b_03: every group keeps every animal
    rows = read_csv(rich / "scoring" / "scores.csv")
    key = {r["code"]: r for r in read_csv(rich / "key" / "key.csv")}
    for r in rows:
        if not key[r["code"]]["repeat_of"] and stem(key[r["code"]]) in ("A_a_02", "A_ab_02", "B_b_03"):
            r |= {"n1_call": "normal", "n2_call": "normal", "n1_length": "full", "n2_length": "full",
                  "n1_dendrite": "yes", "n2_dendrite": "yes"}
    save_scores(rich, rows)
    text = summary(unblind(rich, finished=True, **QUIET))
    assert "share of animals left out differs" not in text


# ------------------------------------------------------------------ question outcomes and the answers section

def test_an_outcome_from_a_question_asked_once_per_animal(base):
    rows = {(r["system"], r["genotype"]): r for r in table(base, "question_outcomes.csv") if r["outcome"] == "paralysed"}
    assert sorted(rows) == GROUPS
    for g, (k, n) in PARALYSED.items():
        assert (int(rows[g]["animals_any_affected"]), int(rows[g]["animals"])) == (k, n), g
    assert (rows[("ScopeB", "wt")]["animals_incomplete"], rows[("ScopeB", "wt")]["left_out_unclear"]) == ("1", "0")
    assert (rows[("ScopeB", "b")]["animals_incomplete"], rows[("ScopeB", "b")]["left_out_unclear"]) == ("0", "1")
    assert rows[("ScopeA", "ab")]["penetrance_pct"] == "60.0"                 # 3 of 5
    dend = {(r["system"], r["genotype"]): r for r in table(base, "question_outcomes.csv") if r["outcome"] == "dendrite defect"}
    for g, (k, n) in DENDRITE.items():
        assert (int(dend[g]["animals_any_affected"]), int(dend[g]["animals"])) == (k, n), g
    assert dend[("ScopeA", "ab")]["left_out_no_visible_neuron"] == "1"           # ab02, both missing


def test_the_summary_says_an_animal_outcome_comes_from_the_question_asked_once_per_animal(base):
    # review of 1.26.31: it said "from the per-neuron questions"
    text = summary(base)
    assert "dendrite defect (from the per-neuron questions; " in text
    assert "paralysed (from the question asked once per animal; " in text


def test_the_answers_section_says_which_questions_a_planned_outcome_tests(base):
    text = summary(base)
    assert "  Dendrite intact? (for each neuron; also tested as a planned outcome):" in text
    assert "  Dendrite length (for each neuron; also tested as a planned outcome):" in text      # the rank outcome
    assert "  Moves? (once per animal; also tested as a planned outcome):" in text
    assert "  Branches? (for each neuron):" in text
    assert "  Side (for each neuron):" in text
    # counted images only: ScopeA b has 4 (b05, not counted, would add a fifth "(not answered)")
    qa = [r for r in table(base, "question_answers.csv")
          if (r["system"], r["genotype"], r["question_id"], r["asked_for"]) == ("ScopeA", "b", "moves", "animal")]
    assert [(r["answer"], r["images"], r["of_images"]) for r in qa] == [("yes", "3", "4"), ("no", "1", "4")]


# ------------------------------------------------------------------ the plan lock

CHANGES = {
    "comparisons": {"comparisons": [["ab", "wt"]]},
    "secondary_defect_calls": {"secondary_defect_calls": ["missing"]},
    "test_secondary": {"test_secondary": True},
    "allow_cross_microscope": {"allow_cross_microscope": ["calls"]},
    "dim_cutoff_sd": {"dim_cutoff_sd": 2},
    "primary_outcome": {"primary_outcome": "dendrite defect"},
    "interaction test": {"interaction": dict(IA, test="likelihood_ratio")},
    "expected_direction": {"interaction": dict(IA, expected_direction="higher")},
    "interaction outcome": {"interaction": dict(IA, outcome="calls")},
    "reference genotype": {"reference_genotype": "a"},
    "question outcome": {"question_outcomes": [dict(OUTCOMES[0], defect_answers=["no", "can't tell"]), OUTCOMES[1]]},
}


@pytest.mark.parametrize("change", CHANGES.values(), ids=CHANGES.keys())
def test_a_plan_setting_changed_by_hand_after_scoring_stops_every_test(rich, change):
    edit(rich, lambda c: c["unblinding"].update(change))
    out = unblind(rich, finished=True, **QUIET)
    for name in ("fisher_tests.csv", "question_outcome_tests.csv", "rank_outcome_tests.csv", "interaction_test.csv"):
        (row,) = table(out, name)
        assert row["note"].startswith("NOT RUN") and "NOT RUN: the analysis plan or reference genotype" in row["note"], name
    assert "Restore it to run the planned tests." in summary(out)
    # the descriptive tables are still written, with the same animals
    pen = {(r["system"], r["genotype"]): r for r in table(out, "penetrance.csv") if r.get("definition", "primary") == "primary"}
    assert {g: (int(r["animals_any_affected"]), int(r["animals"])) for g, r in pen.items()} == CALLS
    assert len(table(out, "rank_outcomes.csv")) == 8 and len(table(out, "question_outcomes.csv")) >= 16


def test_a_plan_never_recorded_before_scoring_is_marked_no(rich):
    text = (rich / "log.md").read_text(encoding="utf-8")
    assert text.count(PLAN_LOG) == 1
    (rich / "log.md").write_text("".join(x for x in text.splitlines(True) if PLAN_LOG not in x), encoding="utf-8")
    out = unblind(rich, finished=True, **QUIET)
    rows = table(out, "fisher_tests.csv")
    check_fisher_rows(rows, CALLS, reference_pairs())             # the tests still run
    for name in ("fisher_tests.csv", "question_outcome_tests.csv", "rank_outcome_tests.csv", "interaction_test.csv"):
        assert {r["set_before_scoring"] for r in table(out, name)} == {"NO (not in log.md before scoring)"}, name
    assert "WARNING: the analysis plan was not recorded in log.md before scoring began." in summary(out)


def test_a_plan_recorded_only_after_the_first_score_is_not_set_before_scoring(rich):
    text = (rich / "log.md").read_text(encoding="utf-8")
    (rich / "log.md").write_text("".join(x for x in text.splitlines(True) if PLAN_LOG not in x), encoding="utf-8")
    log_section(rich, "2026-03-20 10:00", "prepare", interaction_log_lines(C.load(rich), rich))      # after 03-10
    out = unblind(rich, finished=True, **QUIET)
    assert {r["set_before_scoring"] for r in table(out, "fisher_tests.csv")} == {"NO (not in log.md before scoring)"}


def test_a_plan_changed_and_recorded_again_after_scoring_still_stops_the_tests(rich):
    # Build recorded the plan on 03-02; scoring began 03-10; on 03-20 the comparisons were changed by hand and a
    # rebuild that kept the codes recorded the new plan. Only the record from before 03-10 counts.
    edit(rich, lambda c: c["unblinding"].update(comparisons=[["ab", "wt"]]))
    log_section(rich, "2026-03-20 10:00", "prepare", interaction_log_lines(C.load(rich), rich))
    out = unblind(rich, finished=True, **QUIET)
    (row,) = table(out, "fisher_tests.csv")
    assert "NOT RUN: the analysis plan or reference genotype" in row["note"]


def test_a_plan_recorded_in_the_minute_of_the_first_score_counts_as_before(rich):
    # log times are to the minute: a record at 09:00 is before a first score saved at 09:00:30 (no lock section)
    replan(rich, when=FIRST_SCORE[:16], comparisons=[["ab", "wt"]])
    out = unblind(rich, finished=True, **QUIET)
    rows = table(out, "fisher_tests.csv")
    assert [(r["system"], r["genotype_a"], r["genotype_b"]) for r in rows] == [("ScopeA", "ab", "wt"), ("ScopeB", "ab", "wt")]
    assert {r["set_before_scoring"] for r in rows} == {"yes"}


def test_a_plan_recorded_one_minute_after_the_first_score_is_after(rich):
    replan(rich, when="2026-03-10 09:01", comparisons=[["ab", "wt"]])
    out = unblind(rich, finished=True, **QUIET)
    (row,) = table(out, "fisher_tests.csv")
    assert row["note"].startswith("NOT RUN")


# ------------------------------------------------------------------ dim check per settings group

def test_dim_check_counts_below_the_cutoff_per_settings_group(rich):
    replan(rich, dim_cutoff_sd=3)
    key = {stem(r): r["code"] for r in read_csv(rich / "key" / "key.csv") if not r["repeat_of"]}
    # signal / noise: A_wt_01 neuron 1 (normal) 30/10 = 3.0, exactly the cutoff, not below; A_wt_02 neuron 1
    # (dim) 20/10 = 2.0, below; B_a_01 neuron 1 (dim) 50/10 = 5; B_wt_01 neuron 1 (normal) 60/10 = 6;
    # A_b_05 (not counted) 10/10 = 1 is left out
    rois = [("A_wt_01", 30), ("A_wt_02", 20), ("B_a_01", 50), ("B_wt_01", 60), (NOT_COUNTED, 10)]
    with open(rich / "scoring" / "roi_measurements.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["code", "region", "mean_best_minus_bg", "background_sd_best_plane"])
        w.writerows([key[s], "Neuron 1", m, 10] for s, m in rois)
    out = unblind(rich, finished=True, **QUIET)
    got = [(r["settings_group"], r["system"], r["call"], r["neurons_measured"], r["below_cutoff"],
            r["signal_to_noise_median"]) for r in table(out, "dim_check.csv")]
    assert got == [("A", "ScopeA", "dim", "1", "1", "2.0"), ("A", "ScopeA", "normal", "1", "0", "3.0"),
                   ("B", "ScopeB", "dim", "1", "0", "5.0"), ("B", "ScopeB", "normal", "1", "0", "6.0")]
    # the summary's neuron 1 brightness by settings group and call: one counted region in each (A_b_05 left out)
    line = lambda grp, call, v: f"  group {grp} {call.ljust(10)} {v.rjust(10)} [{v}-{v}] (n=1)"
    text = summary(out)
    for grp, call, v in (("A", "dim", "20.0"), ("A", "normal", "30.0"), ("B", "dim", "50.0"), ("B", "normal", "60.0")):
        assert line(grp, call, v) in text
    assert "10.0" not in text.split("median [min-max] (n)")[1].split("\n\n")[0]
    roi = {(r["code"], r["neuron"]): r["roi_mean_best_minus_bg"] for r in table(out, "per_neuron.csv")}
    assert (roi[(key["A_wt_01"], "Neuron 1")], roi[(key["A_wt_01"], "Neuron 2")]) == ("30", "")


# ------------------------------------------------------------------ two images of one animal (stage position)

@pytest.fixture(scope="session")
def lif_built(tmp_path_factory):
    """Leica files: wt.lif holds two series at one stage position (the same animal imaged twice), mut.lif one.
    OME-TIFF records no stage position, so this rule needs a format that does."""
    from test_readers import write_lif
    project = tmp_path_factory.mktemp("lif")
    data = project / "data"
    data.mkdir()
    rng = np.random.default_rng(3)
    stack = lambda: (rng.integers(100, 400, (6, 48, 48)), rng.integers(100, 400, (6, 48, 48)))
    write_lif(data / "wt.lif", [("Series001", stack()), ("Series002", stack())])
    write_lif(data / "mut.lif", [("Series001", stack())])
    cfg = {"project_name": "lif", "inclusion": {"min_z_extent_um": 2.0},
           "sources": [{"name": "lab", "path": str(data), "original_path": str(data),
                        "genotypes": [{"match": "*wt*", "genotype": "wt"}, {"match": "*mut*", "genotype": "mut"}]}],
           "unblinding": {"min_scored_worms": 1}}
    (project / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    inventory(project, **QUIET)
    prepare(project, **QUIET)
    return project


@pytest.mark.parametrize("count_both", [True, False])
def test_two_counted_images_at_one_stage_position_are_warned(lif_built, tmp_path, count_both):
    project = tmp_path / "lif"
    shutil.copytree(lif_built, project)
    key = read_csv(project / "key" / "key.csv")
    wt = sorted((r for r in key if r["genotype"] == "wt"), key=lambda r: r["location_in_file"])
    (mut,) = [r for r in key if r["genotype"] == "mut"]
    assert len(key) == 3 and wt[0]["same_field_group"] == wt[1]["same_field_group"] != mut["same_field_group"]
    assert [r["counted_by_default"] for r in wt] == ["False", "True"]      # the later series is the one kept
    rows = [{"code": r["code"], "usable": "yes", "count_this_image": "yes", "n1_call": "normal", "n2_call": "dim",
             "saved": "2026-03-10 09:00:00"} for r in key]
    if not count_both:
        next(x for x in rows if x["code"] == wt[0]["code"])["count_this_image"] = "no"
    save_scores(project, rows)
    out = unblind(project, finished=True, **QUIET)
    warned = "WARNING: 1 animals have more than one image counted (same stage position)." in summary(out)
    assert warned is count_both
    pen = by_group(table(out, "penetrance.csv"))
    assert pen[(wt[0]["system"], "wt")]["animals"] == ("2" if count_both else "1")
