"""Simulations behind three limits the Methods draft states (review of 1.26.31). Not part of the test suite,
because each takes minutes. Run from the repository root:

    python tools/review_simulations.py worst        # "worst" roll-up with neurons unseen (docs/METHODS.md)
    python tools/review_simulations.py interaction  # likelihood-ratio interaction test, few affected animals
    python tools/review_simulations.py bleed        # bleed-through slope on photon-count images

worst: same levels in both genotypes (50%, 30%, 20% of neurons at the three levels), 40% of one genotype's
neurons unseen, two neurons per animal, 400 runs per group size, seed 1. Printed: the share of runs with the
two-sided Mann-Whitney p < 0.05. Result with wormscore 1.26.31 + review fixes: 0.0975 at 30 animals per
group, 0.1875 at 60.

interaction: product model true, both single mutants 5% affected, double 1 - 0.95^2, 20 animals per
genotype, 2,000 runs, numpy seed 1. Printed: the share of runs with the two-sided likelihood-ratio
p < 0.05. Result: 0.0895 (and 0.057 at 20% affected and 30 animals).

bleed: 30 Gaussian cells (sigma 4 pixels) in a 5 x 200 x 200 stack, Poisson counts with a background of 0.5,
labelled channel peaking at 5, 20, 100 and 1,000 counts, other channel 2% of it, numpy seed 0. Printed: the
measured bleed-through %. Result: 8.98, 5.36, 2.66, 1.91.
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from wormscore import ranks, stats  # noqa: E402


def worst(n, reps=400, seed=1, levels=(0.5, 0.3, 0.2), unseen=0.4):
    random.seed(seed)
    top = len(levels) - 1

    def animal(p_unseen):
        seen = [random.choices(range(len(levels)), levels)[0] for _ in range(2) if random.random() >= p_unseen]
        if len(seen) == 2:
            return max(seen)
        return top if top in seen else None
    hits = 0
    for _ in range(reps):
        a = [v for v in (animal(unseen) for _ in range(n)) if v is not None]
        b = [v for v in (animal(0.0) for _ in range(n)) if v is not None]
        hits += ranks.mann_whitney(a, b)["p"] < 0.05
    return hits / reps


def interaction(p, n, reps=2000, seed=1):
    import numpy as np
    rng = np.random.default_rng(seed)
    pd = 1 - (1 - p) ** 2
    hits = 0
    for _ in range(reps):
        ka, kb, kd = rng.binomial(n, p), rng.binomial(n, p), rng.binomial(n, pd)
        hits += stats.likelihood_ratio_interaction(ka, n, kb, n, kd, n, "product")[1] < 0.05
    return hits / reps


def bleed(peaks=(5, 20, 100, 1000), seed=0):
    import numpy as np
    from wormscore import bleed as B
    rng = np.random.default_rng(seed)
    out = []
    for peak in peaks:
        yy, xx = np.mgrid[:200, :200]
        cells = np.zeros((200, 200))
        for cy, cx in rng.integers(20, 180, size=(30, 2)):
            cells += np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2 * 4 ** 2))
        lam = np.broadcast_to(peak * cells / cells.max(), (5, 200, 200))
        out.append(round(B.slope(rng.poisson(lam + 0.5), rng.poisson(0.02 * lam + 0.5))[0], 2))
    return out


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "worst":
        for n in (30, 60):
            print(f"worst roll-up, {n} animals per group: {worst(n)}")
    elif what == "interaction":
        print(f"likelihood ratio, 5% affected, 20 per genotype: {interaction(0.05, 20)}")
        print(f"likelihood ratio, 20% affected, 30 per genotype: {interaction(0.2, 30)}")
    elif what == "bleed":
        print(f"bleed-through measured for a true 2%, peaks 5, 20, 100, 1000 counts: {bleed()}")
    else:
        print(__doc__)
