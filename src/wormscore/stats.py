"""Results tables written at unblinding: one row per neuron, penetrance, Fisher's exact tests.

The animal is the unit: each counted, usable image is one animal. A neuron is "affected" when
its call is one of the configured defect calls (default: dim or missing). Tests compare the
share of animals with at least one affected neuron, only between genotypes imaged on the
same microscope, because calls made on different microscopes are not interchangeable.
"""
import math
import re
from collections import Counter, defaultdict
from itertools import combinations
from statistics import median

from scipy.optimize import minimize
from scipy.stats import binomtest, chi2, fisher_exact, norm

from .ranks import LEFT_BEHIND, drop_left_columns, mark_left, unlisted_answers
from .shares import wilson_bounds

ROI_COLS = ("area_um2", "mean_best_minus_bg", "stack_sum_minus_bg", "saturated_px_mip")
POOLED = "all microscopes"
CROSS_WARNING = "microscopes differ between genotypes"


def wilson(k, n, z=1.959964):
    """95% Wilson score interval for k of n, in percent, for the tables (one decimal)."""
    bounds = wilson_bounds(k, n, z)
    return tuple(round(b, 1) for b in bounds) if bounds else ("", "")


def group_key(r, pool):
    return (POOLED if pool else r["system"], r["genotype"])


def microscopes(rows, genotype):
    """'system: n; system: n' for one genotype's animals, for tables that pool microscopes."""
    c = Counter(r["system"] for r in rows if r["genotype"] == genotype)
    return "; ".join(f"{k}: {v}" for k, v in sorted(c.items()))


def neuron_calls(row, cfg):
    return [row.get(f"score_n{i}_call", "") for i in range(1, len(cfg["scoring"]["neurons"]) + 1)]


def per_neuron_rows(rows, cfg):
    """Long table for plotting (for example SuperPlots): one row per animal and neuron."""
    from .flatfield import imaging_date
    out = []
    defect, listed = cfg["scoring"]["defect_calls"], cfg["scoring"]["calls"]
    for r in rows:
        for i, (name, call) in enumerate(zip(cfg["scoring"]["neurons"], neuron_calls(r, cfg)), start=1):
            out.append({
                "code": r["code"], "genotype": r["genotype"], "system": r["system"],
                "settings_group": r["settings_group"], "imaging_date": imaging_date(r.get("acquired")),
                "n_z": r["n_z"], "z_step_um": r["z_step_um"], "neuron": name, "call": call,
                "affected": "" if not call or call not in listed else int(call in defect),
                **{f"roi_{c}": r.get(f"n{i}_roi_{c}", "") for c in ROI_COLS},
                **{oc["name"]: (neuron_state(r, i, oc) if outcome_scope(cfg, oc) == "neuron" else outcome_state(r, cfg, oc))
                   for oc in cfg["unblinding"]["question_outcomes"]},
                **rank_columns(r, i, cfg),
                **({"outlined_after_unblinding": r["outlined_after_unblinding"]} if "outlined_after_unblinding" in r else {}),
            })
    return out


def rank_columns(row, i, cfg):
    """For each rank outcome (1.4.0): the neuron's own answer and the animal's value, so figures
    can show every neuron while the tests use one value per animal. Nothing if none is set."""
    ros = cfg["unblinding"].get("rank_outcomes") or []
    if not ros:
        return {}
    from . import ranks
    out = {}
    for ro in ros:
        q, where = ranks.questions(cfg)[ro["question"]]
        v, why = ranks.animal_value(row, cfg, ro)
        if where == "side":         # 1.14.0: both sides' answers, on every neuron's row like the animal value
            for s in ranks.SIDES:
                out[f"{ro['name']} ({s})"] = row.get(f"score_{s}_{q['id']}", "")
        else:
            out[ro["name"]] = row.get(f"score_a_{q['id']}" if where == "animal" else f"score_n{i}_{q['id']}", "")
        out[f"{ro['name']} (animal value)"] = ranks._num(v) if v is not None else f"left out: {why}"
    return out


def penetrance(rows, cfg, defect=None, pool=False):
    """Per microscope and genotype: animals with 0, 1, 2, ... affected neurons, and the share
    with at least one. Animals with any neuron left uncalled are counted separately, and so are animals with a
    call the criteria no longer have (ranks.unlisted_answers); a group with one gets no share.
    defect: calls that count as affected (default: scoring.defect_calls).
    pool: one row per genotype over all microscopes, with the microscopes listed."""
    defect = cfg["scoring"]["defect_calls"] if defect is None else defect
    n_neurons = len(cfg["scoring"]["neurons"])
    groups, behind = defaultdict(list), defaultdict(list)
    for r in rows:
        key, left = group_key(r, pool), unlisted_answers(r, cfg, [])
        groups[key] += [] if left else [neuron_calls(r, cfg)]
        behind[key] += [left] if left else []
    table = []
    for (system, geno), animals in sorted(groups.items()):
        complete = [a for a in animals if all(a)]
        k = [sum(c in defect for c in a) for a in complete]
        row = {"system": system, "genotype": geno, "animals": len(complete),
               "animals_incomplete": len(animals) - len(complete)}
        for j in range(n_neurons + 1):
            row[f"animals_{j}_affected"] = k.count(j)
        affected = sum(1 for x in k if x)
        row["animals_any_affected"] = affected
        row["penetrance_pct"] = round(100 * affected / len(complete), 1) if complete else ""
        for i, name in enumerate(cfg["scoring"]["neurons"]):
            row[f"{name}_affected_pct"] = (round(100 * sum(a[i] in defect for a in complete) / len(complete), 1)
                                           if complete else "")
        if pool:
            row["microscopes"] = microscopes(rows, geno)
        mark_left(row, behind[(system, geno)])
        table.append(row)
    drop_left_columns(table)
    return table


def with_ci(table):
    """Adds the 95% Wilson interval of each row's share of affected animals."""
    for row in table:
        low_high = ("", "") if row.get(LEFT_BEHIND) else wilson(row["animals_any_affected"], row["animals"])
        row["ci95_low_pct"], row["ci95_high_pct"] = low_high
    return table


def cross_warning(*rows):
    """The warning text if the compared pooled rows draw on more than one microscope."""
    systems = {part.rsplit(":", 1)[0].strip() for r in rows for part in r["microscopes"].split(";")}
    return CROSS_WARNING if len(systems) > 1 else ""


def p_column(test, alternative):
    return f"p_{test}_two_sided" if alternative == "two-sided" else f"p_{test}_{alternative}"


def planned_pairs(table, reference="", comparisons=()):
    """(system, row_a, row_b) for every comparison between rows of the same "system" that have
    animals: the planned comparisons if given, otherwise each genotype against the reference if
    one is set, otherwise every pair. Shared by Fisher's exact and the Mann-Whitney tests."""
    by_system = defaultdict(list)
    for row in table:
        if row["animals"] and not row.get(LEFT_BEHIND):
            by_system[row["system"]].append(row)
    pairs = []
    for system, rs in sorted(by_system.items()):
        named = {r["genotype"]: r for r in rs}
        if comparisons:
            pairs += [(system, named[a], named[b]) for a, b in comparisons if a in named and b in named]
            continue
        ref = [r for r in rs if r["genotype"] == reference]
        if reference:
            pairs += [(system, ref[0], r) for r in rs if ref and r is not ref[0]]
        else:
            pairs += [(system, a, b) for a, b in combinations(rs, 2)]
    return pairs


def fisher_tests(pen, reference="", comparisons=(), alternative="two-sided"):
    """Fisher's exact test on animals with vs without an affected neuron, between rows of the
    same "system" (one microscope, or all microscopes for a pooled table).
    comparisons: the planned [genotype_a, genotype_b] pairs; otherwise every genotype against
    the reference genotype if one is set, otherwise every pair. alternative "greater" tests
    whether genotype_a is more often affected than genotype_b. Bonferroni: each p is multiplied
    by the number of tests (max 1)."""
    pairs = planned_pairs(pen, reference, comparisons)
    tests = []
    for system, a, b in pairs:
        ya, yb = a["animals_any_affected"], b["animals_any_affected"]
        _, p = fisher_exact([[ya, a["animals"] - ya], [yb, b["animals"] - yb]], alternative=alternative)
        test = {"system": system, "genotype_a": a["genotype"], "genotype_b": b["genotype"],
                "a_affected": f"{ya}/{a['animals']}", "b_affected": f"{yb}/{b['animals']}",
                p_column("fisher", alternative): float(f"{p:.4g}"),
                "p_bonferroni": float(f"{min(1.0, p * len(pairs)):.4g}"), "n_tests": len(pairs)}
        if "microscopes" in a:
            test |= {"microscopes_a": a["microscopes"], "microscopes_b": b["microscopes"],
                     "warning": cross_warning(a, b)}
        tests.append(test)
    return tests


# ------------------------------------------------------------- per-neuron question outcomes

def neuron_state(row, i, oc):
    """Neuron i under a question outcome: defect, normal, unclear, not_visible or unanswered."""
    call = row.get(f"score_n{i}_call", "")
    if call in oc.get("not_visible_calls", ["missing"]):
        return "not_visible"
    answers = [row.get(f"score_n{i}_{q}", "") for q in oc["questions"]]
    if any(a in oc["defect_answers"] for a in answers):
        return "defect"
    if not call or "" in answers:
        return "unanswered"
    if any(a in oc.get("unclear_answers", []) for a in answers):
        return "unclear"
    return "normal"


def side_state(row, side, oc):
    """One side under an outcome built from questions asked for each side (1.14.0): defect, normal,
    unclear or unanswered. A side has no call, so it is never "not visible"."""
    answers = [row.get(f"score_{side}_{q}", "") for q in oc["questions"]]
    if any(a in oc["defect_answers"] for a in answers):
        return "defect"
    if "" in answers:
        return "unanswered"
    return "unclear" if any(a in oc.get("unclear_answers", []) for a in answers) else "normal"


def animal_state(states, unclear_rule):
    """Defective if any neuron is. Unclear neurons are dropped (exclude_neuron) or drop the
    animal (exclude_animal). Animals with no assessed neuron are left out."""
    if "defect" in states:
        return "defect"
    if "unanswered" in states:
        return "incomplete"
    if "unclear" in states and unclear_rule == "exclude_animal":
        return "unclear"
    if "normal" in states:
        return "normal"
    return "unclear" if "unclear" in states else "not_visible"


def is_animal_outcome(cfg, oc):
    """True if the outcome is built from questions asked once per animal (wormscore 1.4.0)."""
    return outcome_scope(cfg, oc) == "animal"


def outcome_scope(cfg, oc):
    """How the outcome's questions are asked: "neuron", "side" (1.14.0) or "animal"."""
    sc = cfg["scoring"]
    for where in ("animal", "side"):
        ids = {q["id"] for q in sc.get(f"{where}_questions") or []}
        if oc["questions"] and all(q in ids for q in oc["questions"]):
            return where
    return "neuron"


def outcome_state(row, cfg, oc):
    """The animal under a question outcome: defect, normal, unclear, not_visible or incomplete."""
    if is_animal_outcome(cfg, oc):
        answers = [row.get(f"score_a_{q}", "") for q in oc["questions"]]
        if any(a in oc["defect_answers"] for a in answers):
            return "defect"
        if "" in answers:
            return "incomplete"
        return "unclear" if any(a in oc.get("unclear_answers", []) for a in answers) else "normal"
    if outcome_scope(cfg, oc) == "side":
        from .ranks import SIDES
        return animal_state([side_state(row, s, oc) for s in SIDES], oc.get("unclear", "exclude_neuron"))
    n_neurons = len(cfg["scoring"]["neurons"])
    states = [neuron_state(row, i, oc) for i in range(1, n_neurons + 1)]
    return animal_state(states, oc.get("unclear", "exclude_neuron"))


UNASSESSED_COLUMN = "animals_with_neuron_not_assessed"


def partly_assessed(row, cfg, oc):
    """Review of 1.26.31: whether a neuron (or side) of this animal was not assessed: not visible, or unclear
    (left out under exclude_neuron). An animal is defective if any assessed neuron is, so one with fewer
    neurons assessed has fewer chances to be: 30% defective neurons give 51% of animals with both seen and
    39% with each neuron unseen 40% of the time. Always False for questions asked once per animal."""
    scope = outcome_scope(cfg, oc)
    if scope == "animal":
        return False
    if scope == "side":
        from .ranks import SIDES
        states = [side_state(row, s, oc) for s in SIDES]
    else:
        states = [neuron_state(row, i, oc) for i in range(1, len(cfg["scoring"]["neurons"]) + 1)]
    return any(s in ("not_visible", "unclear") for s in states)


def outcome_table(rows, cfg, oc, pool=False):
    """Same layout as penetrance(): per microscope and genotype, animals assessed and defective,
    plus the animals left out and why. pool: one row per genotype over all microscopes."""
    groups, partly, behind = defaultdict(list), defaultdict(int), defaultdict(list)
    for r in rows:
        left = unlisted_answers(r, cfg, oc["questions"], calls=outcome_scope(cfg, oc) == "neuron")
        if left:
            groups[group_key(r, pool)]
            behind[group_key(r, pool)].append(left)
            continue
        state = outcome_state(r, cfg, oc)
        groups[group_key(r, pool)].append(state)
        partly[group_key(r, pool)] += state in ("defect", "normal") and partly_assessed(r, cfg, oc)
    table = []
    for (system, geno), animals in sorted(groups.items()):
        n = animals.count("defect") + animals.count("normal")
        table.append({"outcome": oc["name"], "system": system, "genotype": geno, "animals": n,
                      "animals_any_affected": animals.count("defect"),
                      "penetrance_pct": round(100 * animals.count("defect") / n, 1) if n else "",
                      "left_out_no_visible_neuron": animals.count("not_visible"),
                      "left_out_unclear": animals.count("unclear"),
                      "animals_incomplete": animals.count("incomplete"),
                      UNASSESSED_COLUMN: partly[(system, geno)],
                      **({"microscopes": microscopes(rows, geno)} if pool else {})})
        mark_left(table[-1], behind[(system, geno)])
    drop_left_columns(table)
    if not any(r[UNASSESSED_COLUMN] for r in table):      # the column only when some animal had one
        for r in table:
            del r[UNASSESSED_COLUMN]
    return table


def unassessed_parts(table, name=str):
    """'control 0 of 3, mutant 2 of 3' (per microscope when there are several), from an outcome table. name:
    how a genotype is written (nomenclature.as_markdown in the Methods draft)."""
    systems = {r["system"] for r in table}
    return ", ".join((f"{r['system']} | " if len(systems) > 1 else "") + f"{name(r['genotype'])} {r[UNASSESSED_COLUMN]} of "
                     f"{r['animals']}" for r in table if r["animals"])


# ------------------------------------------------------------- genetic interaction

# Expected share of affected double mutants from the two single-mutant shares. The models are
# those of Mani et al. 2008 (PNAS 105:3461) applied to the share of unaffected animals
# (W = 1 - penetrance): product W_ab = W_a * W_b; additive W_ab = W_a + W_b - 1; min W_ab = min(W_a, W_b).
EXPECTED = {
    "product": lambda a, b: 1 - (1 - a) * (1 - b),
    "additive": lambda a, b: min(1.0, a + b),
    "min": lambda a, b: max(a, b),
}


def _loglik(k, n, p):
    p = min(max(p, 1e-12), 1 - 1e-12)
    return k * math.log(p) + (n - k) * math.log(1 - p)


def likelihood_ratio_interaction(ka, na, kb, nb, kd, nd, model, alternative="two-sided"):
    """Likelihood-ratio test of a genetic interaction model that fits all three genotypes at once,
    so the sampling error of the two single-mutant shares is taken into account (the one-sample
    binomial test treats them as exact, which makes it reject a true model too often).
    H0: the double's share is EXPECTED[model](Pa, Pb), with Pa and Pb fitted together with it.
    H1: three free shares. G = 2 (logL1 - logL0) is compared with chi-square, 1 df; for a
    one-sided alternative the signed root of G is compared with the normal distribution.
    Returns (G, p)."""
    f = EXPECTED[model]
    l1 = _loglik(ka, na, ka / na) + _loglik(kb, nb, kb / nb) + _loglik(kd, nd, kd / nd)

    def neg(x):
        a, b = (min(max(v, 0.0), 1.0) for v in x)
        return -(_loglik(ka, na, a) + _loglik(kb, nb, b) + _loglik(kd, nd, f(a, b)))
    starts = [(ka / na, kb / nb)] + [(a, b) for a in (0.02, 0.3, 0.7) for b in (0.02, 0.3, 0.7)]
    l0 = -min(minimize(neg, s, method="Powell", bounds=[(0, 1), (0, 1)],
                       options={"xtol": 1e-10, "ftol": 1e-12}).fun for s in starts)
    g = max(0.0, 2 * (l1 - l0))
    if alternative == "two-sided":
        return g, float(chi2.sf(g, 1))
    diff = kd / nd - f(ka / na, kb / nb)
    z = math.copysign(math.sqrt(g), diff) if diff else 0.0
    return g, float(norm.sf(z) if alternative == "greater" else norm.cdf(z))


def wild_type_affected(pen, ia, reference):
    """{microscope: "k/n"} where the reference genotype, when it is not one of the three genotypes tested, has
    affected animals. Mani et al.'s models are relative to the wild type and the test takes it as unaffected,
    so a wild type with affected animals makes the expected value differ from theirs (review of 1.26.31)."""
    if not ia or not reference or reference in (ia["single_a"], ia["single_b"], ia["double"]):
        return {}
    return {r["system"]: f"{r['animals_any_affected']}/{r['animals']}" for r in pen
            if r["genotype"] == reference and r["animals"] and r["animals_any_affected"]}


def interaction_tests(pen, ia, alternative="two-sided"):
    """Test of the observed double-mutant penetrance against the value the chosen model expects
    from the two singles, within each "system" (microscope, or all microscopes for a pooled table)
    that has all three genotypes. Bonferroni if more than one qualifies. alternative "greater":
    is the double above the expected value? ia["test"]: "binomial" (default; one-sample binomial
    test against the expected value, treating the singles' shares as exact) or "likelihood_ratio"
    (fits all three genotypes, see likelihood_ratio_interaction)."""
    test = ia.get("test", "binomial")
    by_system = defaultdict(dict)
    for row in pen:
        if row["animals"] and not row.get(LEFT_BEHIND):
            by_system[row["system"]][row["genotype"]] = row
    found = [(s, g) for s, g in sorted(by_system.items())
             if all(ia[k] in g for k in ("single_a", "single_b", "double"))]
    tests = []
    for system, g in found:
        a, b, d = (g[ia[k]] for k in ("single_a", "single_b", "double"))
        pa, pb = a["animals_any_affected"] / a["animals"], b["animals_any_affected"] / b["animals"]
        expected = EXPECTED[ia["model"]](pa, pb)
        k, n = d["animals_any_affected"], d["animals"]
        if test == "likelihood_ratio":
            g, p = likelihood_ratio_interaction(a["animals_any_affected"], a["animals"], b["animals_any_affected"],
                                                b["animals"], k, n, ia["model"], alternative)
        else:
            p = binomtest(k, n, expected, alternative=alternative).pvalue
        tests.append({
            "system": system, "outcome": ia["outcome"], "model": ia["model"],
            "single_a": ia["single_a"], "single_a_affected": f"{a['animals_any_affected']}/{a['animals']}",
            "single_b": ia["single_b"], "single_b_affected": f"{b['animals_any_affected']}/{b['animals']}",
            "double": ia["double"], "double_affected": f"{k}/{n}",
            "expected_double_pct": round(100 * expected, 1), "observed_double_pct": round(100 * k / n, 1),
            "observed_vs_expected": "higher" if k / n > expected else "lower" if k / n < expected else "equal",
            **({"likelihood_ratio_g": float(f"{g:.4g}")} if test == "likelihood_ratio" else {}),
            p_column(test, alternative): float(f"{p:.4g}"),
            "p_bonferroni": float(f"{min(1.0, p * len(found)):.4g}"), "n_tests": len(found),
            **({"microscopes_single_a": a["microscopes"], "microscopes_single_b": b["microscopes"],
                "microscopes_double": d["microscopes"], "warning": cross_warning(a, b, d)} if "microscopes" in d else {})})
    return tests


# ------------------------------------------------------------- scorer consistency (hidden repeats)

def _weight(weighted, k):
    """Agreement weight for category indexes i, j. weighted: True or "linear" (one step apart is
    partial agreement), "quadratic", or False / "none" (only the same answer agrees)."""
    if k > 2 and weighted in (True, "linear"):
        return lambda i, j: 1 - abs(i - j) / (k - 1)
    if k > 2 and weighted == "quadratic":
        return lambda i, j: 1 - ((i - j) / (k - 1)) ** 2
    return lambda i, j: float(i == j)


def kappa(pairs, categories, weighted=False):
    """Cohen's kappa for (first, second) pairs of answers. weighted: linear weights for ordered
    categories (one step apart counts as partial agreement), or "quadratic" / "none". '' if
    undefined (no pairs, or every answer the same, so chance agreement is already complete)."""
    pairs = [(a, b) for a, b in pairs if a in categories and b in categories]
    n, k = len(pairs), len(categories)
    if not n:
        return ""
    idx = {c: i for i, c in enumerate(categories)}
    w = _weight(weighted, k)
    po = sum(w(idx[a], idx[b]) for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[x] * cb[y] * w(idx[x], idx[y]) for x in categories for y in categories) / n ** 2
    return round((po - pe) / (1 - pe), 3) if pe < 1 else ""


def kappa_type(weighted, k):
    if k > 2 and weighted in (True, "linear"):
        return "linear-weighted"
    return "quadratic-weighted" if k > 2 and weighted == "quadratic" else "unweighted"


def _interval(boot, draws):
    """(low, high) of a bootstrap, or ("", "") when kappa was undefined in more than 10% of the draws."""
    boot = sorted(x for x in boot if x != "")
    if len(boot) < 0.9 * draws:
        return "", ""
    return boot[int(0.025 * (len(boot) - 1))], boot[int(round(0.975 * (len(boot) - 1)))]


def image_interval(pairs, groups, categories, weighted=False, draws=2000, seed=0):
    """Review of 1.26.31: a 95% bootstrap interval for kappa that resamples images (all neuron pairs of an image
    together), for pairs that come several to an image. groups: the image of each pair. Resampling the neuron
    pairs one by one treats the neurons of an image as independent, which gives too narrow an interval when
    they are scored alike."""
    import random
    by = {}
    for p, g in zip(pairs, groups):
        by.setdefault(g, []).append(p)
    images = list(by.values())
    if not images:
        return "", ""
    rng = random.Random(seed)
    m = len(images)
    return _interval([kappa([p for _ in range(m) for p in images[rng.randrange(m)]], categories, weighted)
                      for _ in range(draws)], draws)


def extra_agreement(pairs, categories, weighted=False, draws=2000, seed=0):
    """Optional statistics that help read kappa when one answer is much more common than the
    others (then kappa can be low even with high agreement; Feinstein & Cicchetti 1990):
    a 95% bootstrap interval for kappa (pairs resampled, fixed seed so it is reproducible),
    PABAK (prevalence-adjusted bias-adjusted kappa, from exact agreement) and Gwet's AC1."""
    import random
    n, k = len(pairs), len(categories)
    out = {"kappa_ci95_low": "", "kappa_ci95_high": "", "pabak": "", "gwet_ac1": ""}
    if not n or k < 2:
        return out
    po = sum(a == b for a, b in pairs) / n
    out["pabak"] = round((k * po - 1) / (k - 1), 3)
    share = {c: (sum(a == c for a, _ in pairs) + sum(b == c for _, b in pairs)) / (2 * n) for c in categories}
    pe = sum(p * (1 - p) for p in share.values()) / (k - 1)
    out["gwet_ac1"] = round((po - pe) / (1 - pe), 3) if pe < 1 else ""
    rng = random.Random(seed)
    boot = [kappa([pairs[rng.randrange(n)] for _ in range(n)], categories, weighted) for _ in range(draws)]
    out["kappa_ci95_low"], out["kappa_ci95_high"] = _interval(boot, draws)    # none if undefined in over 10%
    return out


def agreement_row(measure, pairs, categories, weighted=False, extra=False, groups=None):
    """groups: the image of each pair, for pairs that come several to an image (neuron calls); then the extra
    statistics also give an interval that resamples images (image_interval)."""
    keep = [i for i, (a, b) in enumerate(pairs) if a in categories and b in categories]
    groups = [groups[i] for i in keep] if groups is not None else None
    pairs = [pairs[i] for i in keep]
    same = sum(a == b for a, b in pairs)
    row = {"measure": measure, "pairs": len(pairs), "same_answer": same,
           "percent_agreement": round(100 * same / len(pairs), 1) if pairs else "",
           "kappa": kappa(pairs, categories, weighted),
           "kappa_type": kappa_type(weighted, len(categories)),
           **(extra_agreement(pairs, categories, weighted) if extra else {})}
    if extra and groups is not None:
        row["kappa_ci95_low_by_image"], row["kappa_ci95_high_by_image"] = image_interval(pairs, groups, categories,
                                                                                        weighted)
    return row


def measure_said(measure, cfg):
    """The name of an agreement measure as a sentence has it (reliability.csv and between_scorers.csv keep theirs). There "(primary)"
    is the first definition of affected. Beside a primary outcome that is a question it said, in the same text, that both are primary."""
    if cfg["unblinding"].get("primary_outcome") in (None, "", "calls"):
        return measure
    first, second = (" (first definition)", " (second definition)") if cfg["unblinding"]["secondary_defect_calls"] else ("", "")
    return measure.replace(" (primary)", first).replace(" (secondary)", second) if measure.startswith("animal affected") else measure


def matched_neurons(a, b, cfg):
    """Neuron numbers in b matching neurons 1..n of a: by the recorded side when both images name
    every neuron's side with no side twice, otherwise by number."""
    n = len(cfg["scoring"]["neurons"])
    sides = lambda r: [r.get(f"score_n{i}_side", "") for i in range(1, n + 1)]
    sa, sb = sides(a), sides(b)
    if cfg["scoring"]["sides"] and all(sa) and all(sb) and len(set(sa)) == n and set(sa) == set(sb):
        return [sb.index(x) + 1 for x in sa]
    return list(range(1, n + 1))


def as_numbered(a, b, cfg):
    """(b with its answers under the numbers its neurons have in a, {number in a: number in b} where the two differ), so a
    list of differences sets each neuron beside itself, as the agreement tables do (matched_neurons)."""
    at = matched_neurons(a, b, cfg)
    other = {i: j for i, j in enumerate(at, start=1) if i != j}
    if not other:
        return b, {}
    place, cell = {str(j): i for i, j in enumerate(at, start=1)}, re.compile(r"score_n(\d+)_(.+)")
    return {(f"score_n{place[m[1]]}_{m[2]}" if (m := cell.fullmatch(k)) and m[1] in place else k): v for k, v in b.items()}, other


def numbered_otherwise(field, a, other, cfg, whose):
    """' (left; Sam's Neuron 2)' behind an answer about a neuron that has another number in the second row, else ''."""
    m = re.match(r"score_n(\d+)_", field)
    j = other.get(int(m[1])) if m else None
    return f" ({a[f'score_n{m[1]}_side']}; {whose} {cfg['scoring']['neurons'][j - 1]})" if j else ""


def reliability(pairs, cfg):
    """Agreement between each hidden repeat and its original, both scored by the same person.
    pairs: (original row, repeat row) from merged.csv, both scored."""
    sc, un = cfg["scoring"], cfg["unblinding"]
    rel = cfg.get("reliability", {})
    ex, cw = bool(rel.get("extra_statistics")), rel.get("call_weights", "linear")
    n = len(sc["neurons"])
    rows = [agreement_row("usable", [(a.get("score_usable"), b.get("score_usable")) for a, b in pairs],
                          ["yes", "no"], extra=ex)]
    both = [(a, b) for a, b in pairs if a.get("score_usable") == "yes" and b.get("score_usable") == "yes"]

    def affected(r, defect):
        calls = neuron_calls(r, cfg)
        return "" if not all(calls) or unlisted_answers(r, cfg, []) else ("yes" if any(c in defect for c in calls) else "no")
    rows.append(agreement_row("animal affected (primary)",
                              [(affected(a, sc["defect_calls"]), affected(b, sc["defect_calls"])) for a, b in both],
                              ["no", "yes"], extra=ex))
    if un["secondary_defect_calls"]:
        d = un["secondary_defect_calls"]
        rows.append(agreement_row("animal affected (secondary)",
                                  [(affected(a, d), affected(b, d)) for a, b in both], ["no", "yes"], extra=ex))
    calls, images = [], []
    for k, (a, b) in enumerate(both):
        for i, j in zip(range(1, n + 1), matched_neurons(a, b, cfg)):
            calls.append((a.get(f"score_n{i}_call", ""), b.get(f"score_n{j}_call", "")))
            images.append(k)
    rows.append(agreement_row("neuron call", calls, sc["calls"], weighted=cw, extra=ex, groups=images))
    if sc["count_question"]["options"]:      # 1.14.0: a form can ask no count per image
        rows.append(agreement_row("cells seen", [(a.get("score_cells_seen"), b.get("score_cells_seen")) for a, b in both],
                                  sc["count_question"]["options"], weighted=True, extra=ex))
    for oc in un["question_outcomes"]:
        rows.append(agreement_row(oc["name"], [(outcome_state(a, cfg, oc), outcome_state(b, cfg, oc)) for a, b in both],
                                  ["normal", "defect"], extra=ex))
    from . import ranks
    for ro in un.get("rank_outcomes") or []:
        # Scales whose animal value is a level: weighted kappa on that level. Counts and means are
        # not categories, so they get no kappa here.
        q, where = ranks.questions(cfg)[ro["question"]]
        if q["type"] != ranks.SCALE or ranks.rollup(q, ro, where) == "mean":
            continue
        lv = ranks.levels(q, ro)
        level = lambda r: (lambda v: "" if v[0] is None else lv[v[0]])(ranks.animal_value(r, cfg, ro))
        rows.append(agreement_row(ro["name"], [(level(a), level(b)) for a, b in both], lv, weighted=True, extra=ex))
    return rows


# ------------------------------------------------------------- measured check of dim calls

def dim_check(rows, cfg):
    """Each counted neuron with a measured region: signal / noise = background-subtracted mean in
    the sharpest plane / robust SD of the background ring. Per settings group and call: how many
    are below the cutoff set before scoring. Calls are the scorer's and are never changed."""
    k = cfg["unblinding"]["dim_cutoff_sd"]
    groups = defaultdict(list)
    for r in rows:
        for i in range(1, len(cfg["scoring"]["neurons"]) + 1):
            mean, sd = r.get(f"n{i}_roi_mean_best_minus_bg", ""), r.get(f"n{i}_roi_background_sd_best_plane", "")
            try:
                snr = float(mean) / float(sd)
            except (TypeError, ValueError, ZeroDivisionError):
                continue
            if snr == snr:      # not nan
                groups[(r["settings_group"], r["system"], r.get(f"score_n{i}_call", ""))].append(snr)
    out = []
    for (grp, system, call), v in sorted(groups.items()):
        out.append({"settings_group": grp, "system": system, "call": call, "neurons_measured": len(v),
                    "below_cutoff": sum(x < k for x in v), "cutoff_sd": k,
                    "signal_to_noise_median": round(median(v), 2),
                    "signal_to_noise_min": round(min(v), 2), "signal_to_noise_max": round(max(v), 2)})
    return out


def dim_check_skipped(rows, cfg):
    """Drawn regions dim_check could not use: a measured mean but no usable background noise
    (a ring with zero spread, common in 8-bit or low-count images). They are counted so they are
    not left out silently."""
    skipped = 0
    for r in rows:
        for i in range(1, len(cfg["scoring"]["neurons"]) + 1):
            mean, sd = r.get(f"n{i}_roi_mean_best_minus_bg", ""), r.get(f"n{i}_roi_background_sd_best_plane", "")
            try:
                m = float(mean)
            except (TypeError, ValueError):
                continue
            if str(sd).strip() == "":        # review of 1.26.31: not measured (outlined before the cutoff was set)
                continue
            try:
                ok = m == m and float(m / float(sd)) == float(m / float(sd))
            except (TypeError, ValueError, ZeroDivisionError):
                ok = False
            skipped += m == m and not ok
    return skipped


def dim_check_unmeasured(rows, cfg):
    """Review of 1.26.31: drawn regions with a measured mean but no noise measurement at all, because they were
    outlined before the dim cutoff was set (the noise is measured only with a cutoff). They were reported as
    "robust SD 0"."""
    n = 0
    for r in rows:
        for i in range(1, len(cfg["scoring"]["neurons"]) + 1):
            mean, sd = r.get(f"n{i}_roi_mean_best_minus_bg", ""), r.get(f"n{i}_roi_background_sd_best_plane", "")
            try:
                m = float(mean)
            except (TypeError, ValueError):
                continue
            n += m == m and str(sd).strip() == ""
    return n


NOT_ANSWERED = "(not answered)"
# Built-in questions; their ids start with "_", which the form builder never gives (_new_id: a letter first)
CONFIDENCE = {"id": "_confidence", "label": "Confidence", "options": ["sure", "fairly sure", "unsure"]}


def answered_questions(cfg):
    """1.26.31: every question asked besides the calls, as (question, kind, asked for, merged.csv column):
    the count asked for each image, each neuron's side and extra questions, each side's questions, the
    animal's, and the confidence. kind is "image", "neuron", "side" or "animal"; asked for is "image", the
    neuron's name, "left" or "right", or "animal"."""
    sc = cfg["scoring"]
    out = []
    count = sc.get("count_question") or {}
    if count.get("options"):                      # [] (1.14.0): no count is asked
        out.append(({"id": "_count", "label": count.get("label") or "Cells seen", "options": list(count["options"])},
                    "image", "image", "score_cells_seen"))
    side = {"id": "_side", "label": "Side", "options": list(sc.get("sides") or [])}
    for i, name in enumerate(sc["neurons"], start=1):
        if sc.get("sides"):
            out.append((side, "neuron", name, f"score_n{i}_side"))
        out += [(q, "neuron", name, f"score_n{i}_{q['id']}") for q in sc["neuron_questions"]]
    out += [(q, "side", s, f"score_{s}_{q['id']}") for q in sc.get("side_questions") or [] for s in ("left", "right")]
    out += [(q, "animal", "animal", f"score_a_{q['id']}") for q in sc.get("animal_questions") or []]
    return out + [(CONFIDENCE, "image", "image", "score_confidence")]


def _answer_order(answers, listed):
    """The form's answers in its order, then others (numbers by value: a count's 2 before 10), blank last."""
    def num(a):
        m = re.fullmatch(r"(\d{1,6})(\+?)", a)          # a count, "10+" after "10"
        return (0, int(m.group(1)), m.group(2)) if m else (1, 0, a)
    rest = sorted((a for a in answers if a not in listed and a != NOT_ANSWERED), key=num)
    return [a for a in listed if a in answers] + rest + ([NOT_ANSWERED] if NOT_ANSWERED in answers else [])


def question_answers(rows, cfg):
    """1.26.31: how often each answer was given to each question besides the calls, by microscope and
    genotype. Descriptive only, never tested: until then the answers to questions not named as an outcome
    were only in merged.csv. One row per microscope, genotype, question, what it was asked for and answer;
    "(not answered)" is a blank (skipped by the form, or left empty)."""
    groups = defaultdict(list)
    for r in rows:
        groups[(r["system"], r["genotype"])].append(r)
    out = []
    for (system, geno), rs in sorted(groups.items()):
        for q, kind, where, col in answered_questions(cfg):
            skip = set(q.get("skip_when_calls") or []) if kind == "neuron" else set()
            call = col.replace("score_n", "").split("_")[0] if skip else ""
            # review of 1.26.31: an answer to a question the call skips is not counted (left from before)
            got = Counter(NOT_ANSWERED if skip and r.get(f"score_n{call}_call") in skip
                          else (r.get(col) or "").strip() or NOT_ANSWERED for r in rs)
            for ans in _answer_order(got, q.get("options") or []):
                out.append({"system": system, "genotype": geno, "question": q.get("label") or q["id"],
                            "question_id": q["id"], "asked": kind, "asked_for": where, "answer": ans,
                            "images": got[ans], "of_images": len(rs)})
    return out


def tested_questions(cfg):
    """The ids of questions that a planned outcome tests (question_outcomes or rank_outcomes)."""
    un = cfg["unblinding"]
    return ({q for oc in un["question_outcomes"] for q in oc["questions"]}
            | {ro["question"] for ro in un.get("rank_outcomes") or []})
