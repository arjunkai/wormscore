"""Review of 1.26.31, Part 4 follow-up: the agreement and effect-size code against the worked examples in the
papers it cites, read in full from copies the owner supplied (2026-11-29): Cohen 1960, Cohen 1968, Byrt et al.
1993 and Vargha & Delaney 2000. Each expected number is printed in the paper, page given."""
import math

import pytest

from wormscore import ranks, stats


def table(cells, cats):
    """(judge A, judge B) pairs from a table of counts: rows are judge B's answer, columns judge A's,
    as the papers print them."""
    return [(a, b) for i, b in enumerate(cats) for j, a in enumerate(cats) for _ in range(cells[i][j])]


THREE = ["1", "2", "3"]
# Cohen 1960, Table 2 (p. 45), N = 200; Cohen 1968, Table 1 (p. 214) is the same table as proportions
COHEN_TABLE_2 = [[88, 14, 18], [10, 40, 10], [2, 6, 12]]


def test_kappa_matches_cohen_1960_table_2():
    """Cohen 1960 p. 45: po = .70, pc = .41, kappa = .492 (and Cohen 1968 p. 214, eq. 4)."""
    assert stats.kappa(table(COHEN_TABLE_2, THREE), THREE) == 0.492


def test_kappa_below_chance_is_negative_cohen_1960_table_1():
    """Cohen 1960 Table 1 (p. 37): po = .29 is below pc = .35, so kappa = (.29 - .35) / .65 < 0."""
    cells = [[50, 26, 24], [24, 4, 32], [6, 30, 4]]       # the table's proportions x 200 (p. 39 takes N = 200)
    assert stats.kappa(table(cells, THREE), THREE) == round((0.29 - 0.35) / 0.65, 3)


@pytest.mark.parametrize("weighted, v", [(True, lambda d: d), ("quadratic", lambda d: d * d)])
def test_weighted_kappa_is_cohen_1968_formula_8(weighted, v):
    """Cohen 1968 eq. 8 (p. 216): kappa_w = 1 - sum(v po) / sum(v pc) with disagreement weights v. The app's
    agreement weights 1 - |i-j|/(k-1) (or squared) are v rescaled (p. 217, footnote 3), so it must give
    eq. 8 with v = |i - j| (or its square) on the same table."""
    cells, n = COHEN_TABLE_2, 200
    rows = [sum(r) for r in cells]
    cols = [sum(cells[i][j] for i in range(3)) for j in range(3)]
    obs = sum(v(abs(i - j)) * cells[i][j] / n for i in range(3) for j in range(3))
    chance = sum(v(abs(i - j)) * rows[i] * cols[j] / n ** 2 for i in range(3) for j in range(3))
    assert stats.kappa(table(cells, THREE), THREE, weighted) == round(1 - obs / chance, 3)


def test_quadratic_weighted_kappa_equals_r_with_equal_marginals():
    """Cohen 1968 p. 218: with the same marginals for both judges and squared-distance weights, kappa_w equals
    the product-moment r of the category numbers."""
    cells = [[10, 3, 1], [3, 8, 2], [1, 2, 6]]                # symmetric, so the marginals are equal
    pairs = table(cells, THREE)
    x, y = [int(a) for a, _ in pairs], [int(b) for _, b in pairs]
    mx, my = sum(x) / len(x), sum(y) / len(y)
    r = sum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(
        sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))
    assert stats.kappa(pairs, THREE, "quadratic") == round(r, 3)


def test_kappa_equals_phi_for_two_answers_with_equal_marginals():
    """Cohen 1960 p. 43: for a 2 x 2 table with the same marginals for both judges, kappa = phi."""
    cells = [[30, 7], [7, 16]]
    a, b, c, d = cells[0][0], cells[0][1], cells[1][0], cells[1][1]
    phi = (a * d - b * c) / math.sqrt((a + b) * (c + d) * (a + c) * (b + d))
    assert stats.kappa(table(cells, ["yes", "no"]), ["yes", "no"]) == round(phi, 3)


YN = ["yes", "no"]
# Byrt et al. 1993, Tables 1-4 (pp. 424): rows observer B yes/no, columns observer A yes/no
BYRT = {1: [[40, 9], [6, 45]], 2: [[80, 10], [5, 5]], 3: [[45, 15], [25, 15]], 4: [[25, 35], [5, 35]]}
# Table 10 (p. 426): kappa and PABAK
BYRT_TABLE_10 = {1: (0.70, 0.70), 2: (0.32, 0.70), 3: (0.13, 0.20), 4: (0.26, 0.20)}


@pytest.mark.parametrize("t", sorted(BYRT))
def test_kappa_and_pabak_match_byrt_1993_table_10(t):
    pairs = table(BYRT[t], YN)
    k, pabak = BYRT_TABLE_10[t]
    assert round(stats.kappa(pairs, YN), 2) == k
    assert round(stats.extra_agreement(pairs, YN, draws=10)["pabak"], 2) == pabak


@pytest.mark.parametrize("t", sorted(BYRT))
def test_kappa_obeys_byrt_appendix_b(t):
    """Byrt et al. Appendix B (p. 429): kappa = (PABAK - PI^2 + BI^2) / (1 - PI^2 + BI^2), with the bias index
    BI = (b - c) / N and the prevalence index PI = (a - d) / N (p. 424-425)."""
    (a, b), (c, d) = BYRT[t]
    n = a + b + c + d
    pabak, bi, pi = 2 * (a + d) / n - 1, (b - c) / n, (a - d) / n
    assert stats.kappa(table(BYRT[t], YN), YN) == round((pabak - pi ** 2 + bi ** 2) / (1 - pi ** 2 + bi ** 2), 3)


def test_effect_size_matches_vargha_delaney_discrete_example():
    """Vargha & Delaney 2000 p. 106: values 1, 2, 3 with shares .1, .6, .3 in population 1 and .3, .6, .1 in
    population 2 give p+ = .45, p- = .13, A12 = (delta + 1) / 2 = .66 (eq. 9) and delta = .32 (eq. 8, Cliff's
    delta; eq. 10: delta = 2A - 1). Ten animals each reproduce the shares exactly."""
    one = [1] + [2] * 6 + [3] * 3
    two = [1] * 3 + [2] * 6 + [3]
    mw = ranks.mann_whitney(one, two)
    assert (mw["a"], mw["cliffs_delta"]) == (0.66, 0.32)
    # eq. 12: A counts ties half, which the rank-sum form (eq. 14) also gives
    direct = sum((x > y) + 0.5 * (x == y) for x in one for y in two) / (len(one) * len(two))
    assert mw["a"] == round(direct, 3)
