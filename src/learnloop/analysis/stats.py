"""The statistics the results need, written out rather than imported."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

SEED = 20260812


@dataclass(frozen=True)
class Estimate:
    """A point estimate with an interval and the n it was computed from."""
    value: float | None
    lo: float | None
    hi: float | None
    n: int
    method: str = ""

    def __str__(self) -> str:
        if self.value is None:
            return "n/a"
        return f"{self.value:.3f} [{self.lo:.3f}, {self.hi:.3f}], n={self.n}"

    def fmt(self, dp: int = 2, pct: bool = False) -> str:
        if self.value is None:
            return "n/a"
        k = 100 if pct else 1
        s = "%" if pct else ""
        return (f"{self.value * k:.{dp}f}{s} "
                f"[{self.lo * k:.{dp}f}, {self.hi * k:.{dp}f}]")


def mean(xs) -> float | None:
    xs = list(xs)
    return sum(xs) / len(xs) if xs else None


def sd(xs, *, sample: bool = True) -> float | None:
    xs = list(xs)
    n = len(xs)
    if n < (2 if sample else 1):
        return None
    m = sum(xs) / n
    var = sum((x - m) ** 2 for x in xs) / (n - 1 if sample else n)
    return math.sqrt(var)


def median(xs) -> float | None:
    xs = sorted(xs)
    n = len(xs)
    if not n:
        return None
    mid = n // 2
    return xs[mid] if n % 2 else (xs[mid - 1] + xs[mid]) / 2


def iqr(xs) -> tuple[float, float] | None:
    xs = sorted(xs)
    if len(xs) < 4:
        return None
    return quantile(xs, 0.25), quantile(xs, 0.75)


def quantile(xs, q: float) -> float:
    xs = sorted(xs)
    if not xs:
        return float("nan")
    if len(xs) == 1:
        return xs[0]
    pos = q * (len(xs) - 1)
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def pearson(xs, ys) -> float | None:
    xs, ys = list(xs), list(ys)
    n = len(xs)
    if n < 3 or n != len(ys):
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx <= 0 or syy <= 0:
        return None
    return sxy / math.sqrt(sxx * syy)


def _ranks(xs) -> list[float]:
    """Average ranks, so ties do not shift the correlation."""
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            out[order[k]] = avg
        i = j + 1
    return out


def spearman(xs, ys) -> float | None:
    xs, ys = list(xs), list(ys)
    if len(xs) < 3 or len(xs) != len(ys):
        return None
    return pearson(_ranks(xs), _ranks(ys))


def correlation_ci(xs, ys, *, kind: str = "pearson", conf: float = 0.95) -> Estimate:
    """Fisher z interval for r, which is the right transform for both."""
    xs, ys = list(xs), list(ys)
    n = len(xs)
    r = pearson(xs, ys) if kind == "pearson" else spearman(xs, ys)
    if r is None or n < 4 or abs(r) >= 1:
        return Estimate(r, None, None, n, f"{kind} (no interval at n={n})")
    z = 0.5 * math.log((1 + r) / (1 - r))
    se = 1 / math.sqrt(n - 3)
    crit = 1.959963985 if abs(conf - 0.95) < 1e-9 else _z_for(conf)
    lo_z, hi_z = z - crit * se, z + crit * se
    back = lambda t: (math.exp(2 * t) - 1) / (math.exp(2 * t) + 1)  # noqa: E731
    return Estimate(r, back(lo_z), back(hi_z), n, f"{kind}, Fisher z interval")


def _z_for(conf: float) -> float:
    """Inverse normal CDF, Acklam's rational approximation. Good to ~1e-9."""
    p = (1 + conf) / 2
    a = (-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00)
    b = (-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01)
    c = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00)
    d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00)
    plow, phigh = 0.02425, 1 - 0.02425
    if p < plow:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p > phigh:
        q = math.sqrt(-2 * math.log(1 - p))
        return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
                ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
           (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)


def cohens_d(a, b) -> float | None:
    """Standardised difference between two independent groups, pooled SD."""
    a, b = list(a), list(b)
    if len(a) < 2 or len(b) < 2:
        return None
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    va = sum((x - ma) ** 2 for x in a) / (len(a) - 1)
    vb = sum((x - mb) ** 2 for x in b) / (len(b) - 1)
    pooled = math.sqrt(((len(a) - 1) * va + (len(b) - 1) * vb) /
                       (len(a) + len(b) - 2))
    return (ma - mb) / pooled if pooled > 0 else None


def hedges_g(a, b) -> float | None:
    """Cohen's d with the small-sample correction. At n=10 this matters."""
    d = cohens_d(a, b)
    if d is None:
        return None
    df = len(list(a)) + len(list(b)) - 2
    return d * (1 - 3 / (4 * df - 1))


def cohens_dz(pairs) -> float | None:
    """Paired effect size: the mean difference over the SD of the differences."""
    diffs = [x - y for x, y in pairs]
    if len(diffs) < 2:
        return None
    s = sd(diffs)
    m = sum(diffs) / len(diffs)
    return m / s if s and s > 0 else None


def bootstrap_ci(xs, statistic, *, reps: int = 10000, conf: float = 0.95,
                 seed: int = SEED) -> Estimate:
    """Percentile bootstrap."""
    xs = list(xs)
    n = len(xs)
    if n < 2:
        return Estimate(statistic(xs) if xs else None, None, None, n, "no interval")
    rng = random.Random(seed)
    draws = []
    for _ in range(reps):
        s = statistic([xs[rng.randrange(n)] for _ in range(n)])
        if s is not None:
            draws.append(s)
    if not draws:
        return Estimate(None, None, None, n, "bootstrap failed")
    draws.sort()
    a = (1 - conf) / 2
    return Estimate(statistic(xs), quantile(draws, a), quantile(draws, 1 - a), n,
                    f"percentile bootstrap, {reps} reps")


def paired_diff_ci(pairs, *, reps: int = 10000, conf: float = 0.95,
                   seed: int = SEED) -> Estimate:
    """Bootstrap interval on the mean of within-unit differences."""
    diffs = [x - y for x, y in pairs]
    return bootstrap_ci(diffs, lambda v: sum(v) / len(v) if v else None,
                        reps=reps, conf=conf, seed=seed)


def proportion_ci(k: int, n: int, *, conf: float = 0.95) -> Estimate:
    """Wilson interval, preferred over the normal approximation at small n."""
    if n <= 0:
        return Estimate(None, None, None, 0, "Wilson")
    p = k / n
    z = _z_for(conf)
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return Estimate(p, max(0.0, centre - half), min(1.0, centre + half), n, "Wilson")


def diff_proportions_ci(k1: int, n1: int, k2: int, n2: int, *,
                        conf: float = 0.95) -> Estimate:
    """Newcombe's hybrid-score interval on p1 - p2, built from two Wilson intervals."""
    if n1 <= 0 or n2 <= 0:
        return Estimate(None, None, None, 0, "Newcombe")
    a = proportion_ci(k1, n1, conf=conf)
    b = proportion_ci(k2, n2, conf=conf)
    p1, p2 = k1 / n1, k2 / n2
    lo = (p1 - p2) - math.sqrt((p1 - a.lo) ** 2 + (b.hi - p2) ** 2)
    hi = (p1 - p2) + math.sqrt((a.hi - p1) ** 2 + (p2 - b.lo) ** 2)
    return Estimate(p1 - p2, max(-1.0, lo), min(1.0, hi), n1 + n2,
                    "Newcombe hybrid score")


def kappa(a, b, categories=None) -> float | None:
    """Cohen's kappa over ANY category set."""
    bad = {"ERROR", "UNPARSED", "", None}
    pairs = [(x, y) for x, y in zip(a, b) if x not in bad and y not in bad]
    if categories is not None:
        cats = list(categories)
        pairs = [(x, y) for x, y in pairs if x in cats and y in cats]
    else:
        cats = sorted({x for x, _ in pairs} | {y for _, y in pairs})
    n = len(pairs)
    if n < 2 or not cats:
        return None
    po = sum(1 for x, y in pairs if x == y) / n
    ca = {c: sum(1 for x, _ in pairs if x == c) for c in cats}
    cb = {c: sum(1 for _, y in pairs if y == c) for c in cats}
    pe = sum((ca[c] / n) * (cb[c] / n) for c in cats)
    if pe >= 1.0:
        return 1.0 if po >= 1.0 else 0.0
    return round((po - pe) / (1 - pe), 4)


def agreement(a, b, categories=None) -> tuple[float | None, int]:
    """(raw agreement, n) over the same usable pairs ``kappa`` scores."""
    bad = {"ERROR", "UNPARSED", "", None}
    pairs = [(x, y) for x, y in zip(a, b) if x not in bad and y not in bad]
    if categories is not None:
        cats = set(categories)
        pairs = [(x, y) for x, y in pairs if x in cats and y in cats]
    if not pairs:
        return None, 0
    return round(sum(1 for x, y in pairs if x == y) / len(pairs), 4), len(pairs)


def kappa_ci(a, b, categories=None, *, reps: int = 5000,
             conf: float = 0.95, seed: int = SEED) -> Estimate:
    """Bootstrap interval on kappa, resampling the annotated units."""
    bad = {"ERROR", "UNPARSED", "", None}
    pairs = [(x, y) for x, y in zip(a, b) if x not in bad and y not in bad]
    if categories is not None:
        cats = set(categories)
        pairs = [(x, y) for x, y in pairs if x in cats and y in cats]
    if len(pairs) < 4:
        return Estimate(kappa(a, b, categories), None, None, len(pairs),
                        "too few pairs for an interval")
    rng = random.Random(seed)
    n = len(pairs)
    draws = []
    for _ in range(reps):
        s = [pairs[rng.randrange(n)] for _ in range(n)]
        k = kappa([x for x, _ in s], [y for _, y in s], categories)
        if k is not None:
            draws.append(k)
    if not draws:
        return Estimate(kappa(a, b, categories), None, None, n, "bootstrap failed")
    draws.sort()
    al = (1 - conf) / 2
    return Estimate(kappa(a, b, categories), quantile(draws, al),
                    quantile(draws, 1 - al), n, "percentile bootstrap")


def normalised_entropy(weights) -> float | None:
    """Shannon entropy of a share vector over log(k). 1 is a perfect split."""
    w = [max(0.0, float(x)) for x in weights]
    total = sum(w)
    if total <= 0 or len(w) < 2:
        return None
    h = 0.0
    for x in w:
        p = x / total
        if p > 0:
            h -= p * math.log(p)
    return h / math.log(len(w))


def gini(weights) -> float | None:
    w = sorted(max(0.0, float(x)) for x in weights)
    n = len(w)
    total = sum(w)
    if n < 2 or total <= 0:
        return None
    cum = sum((i + 1) * x for i, x in enumerate(w))
    return (2 * cum) / (n * total) - (n + 1) / n


def expected_calibration_error(bins) -> float | None:
    """ECE over (n, mean_stated_confidence, measured_accuracy) triples."""
    total = sum(n for n, _s, _a in bins)
    if not total:
        return None
    return sum(n * abs(s - a) for n, s, a in bins) / total
