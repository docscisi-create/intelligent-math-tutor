"""Answer-equivalence checking (Section 3.5 of the paper).

A student answer a is accepted for a reference r when
  (i)  simplify(a - r) == 0                      (symbolic identity), or
  (ii) |a(x_i) - r(x_i)| <= tol * max(1, |r(x_i)|) at k random points (probabilistic identity test).
For indefinite integrals the test is applied to the derivative of the answer, so any
antiderivative (differing by a constant) is accepted.
"""
from __future__ import annotations

import random

import sympy as sp

K_POINTS = 8
TOL = 1e-8


def _numeric_equal(a, r, var, rng: random.Random, k: int = K_POINTS) -> bool | None:
    fa = sp.lambdify(var, a, "mpmath")
    fr = sp.lambdify(var, r, "mpmath")
    agreed = 0
    tries = 0
    while agreed < k and tries < 6 * k:
        tries += 1
        x0 = rng.uniform(-3, 3)
        try:
            va, vr = complex(fa(x0)), complex(fr(x0))
        except Exception:  # noqa: BLE001 - outside the domain, try another point
            continue
        if any(map(lambda z: z != z or abs(z) == float("inf"), (va, vr))):
            continue
        if abs(va - vr) > TOL * max(1.0, abs(vr)):
            return False
        agreed += 1
    return True if agreed >= max(3, k // 2) else None


def equivalent(answer, reference, var=sp.Symbol("x"), seed: int | None = None) -> tuple[bool, str]:
    """Return (is_equivalent, method)."""
    rng = random.Random(seed)
    try:
        if sp.simplify(answer - reference) == 0:
            return True, "symbolic"
    except Exception:  # noqa: BLE001
        pass
    free = (getattr(answer, "free_symbols", set()) | getattr(reference, "free_symbols", set()))
    if free - {var}:
        return False, "symbolic"
    if not free:
        try:
            return abs(complex(answer) - complex(reference)) <= TOL * max(1.0, abs(complex(reference))), "numeric"
        except Exception:  # noqa: BLE001
            return False, "numeric"
    res = _numeric_equal(answer, reference, var, rng)
    return (bool(res), "numeric") if res is not None else (False, "undecided")


def antiderivative_ok(answer, integrand, var=sp.Symbol("x"), seed=None) -> tuple[bool, str]:
    return equivalent(sp.diff(answer, var), integrand, var, seed)


def diagnose(answer, reference, var=sp.Symbol("x"), kind: str = "derivative") -> str | None:
    """Classify common wrong answers so that feedback can be specific (Shute, 2008)."""
    if answer == 0 or reference == 0:
        return None
    if kind == "limit":
        return "Check whether direct substitution is allowed, then substitute carefully."
    try:
        if sp.simplify(answer + reference) == 0:
            return "Your answer has the opposite sign. Check the sign of each term."
        ratio = sp.simplify(answer / reference)
        if ratio.is_number and ratio != 1:
            return f"Your answer is off by a constant factor ({sp.nsimplify(ratio)}). Check coefficients and the chain rule."
        diff = sp.simplify(answer - reference)
        if diff.is_number:
            return "Your answer differs by a constant. Check constant terms."
    except Exception:  # noqa: BLE001
        return None
    return None


# ------------------------------------------------------------ numeric oracles
def numeric_derivative_check(expr, deriv, var, rng: random.Random, k: int = 5, h: float = 1e-5) -> bool | None:
    import mpmath as mp
    f = sp.lambdify(var, expr, "mpmath")
    g = sp.lambdify(var, deriv, "mpmath")
    mp.mp.dps = 30
    ok = 0
    for _ in range(6 * k):
        x0 = mp.mpf(rng.uniform(-2.5, 2.5))
        try:
            num = mp.diff(f, x0)
            val = g(x0)
            if not (mp.isfinite(num) and mp.isfinite(val)):
                continue
        except Exception:  # noqa: BLE001
            continue
        if abs(complex(num) - complex(val)) > 1e-7 * max(1, abs(complex(val))):
            return False
        ok += 1
        if ok >= k:
            return True
    return None


def numeric_limit_check(expr, var, point, value, direction="") -> bool | None:
    import mpmath as mp
    mp.mp.dps = 40
    f = sp.lambdify(var, expr, "mpmath")
    if point in (sp.oo, -sp.oo):
        s = 1 if point == sp.oo else -1
        samples = [f(mp.mpf(s) * mp.mpf(10) ** k) for k in (6, 8, 10)]
    else:
        p = mp.mpf(sp.N(point, 40))
        sides = {"+": [1], "-": [-1]}.get(direction, [1, -1])
        samples = [f(p + s * mp.mpf(10) ** (-k)) for s in sides for k in (8, 10, 12)]
    try:
        samples = [complex(v) for v in samples]
    except Exception:  # noqa: BLE001
        return None
    if value in (sp.oo, -sp.oo):
        return all(abs(v) > 1e5 for v in samples)
    target = complex(sp.N(value))
    return all(abs(v - target) < 1e-4 * max(1, abs(target)) for v in samples)


def numeric_integral_check(expr, var, lower, upper, value) -> bool | None:
    import mpmath as mp
    mp.mp.dps = 30
    f = sp.lambdify(var, expr, "mpmath")
    try:
        q = mp.quad(f, [mp.mpf(sp.N(lower)), mp.mpf(sp.N(upper))])
        return abs(complex(q) - complex(sp.N(value))) < 1e-8 * max(1, abs(complex(q)))
    except Exception:  # noqa: BLE001
        return None
