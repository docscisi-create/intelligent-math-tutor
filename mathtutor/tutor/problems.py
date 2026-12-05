"""Parametric problem generators, one per skill and difficulty level d in {1, 2, 3}."""
from __future__ import annotations

import random

import sympy as sp

x = sp.Symbol("x")
L = sp.latex


def _nz(rng, lo=-5, hi=5):
    v = 0
    while v == 0:
        v = rng.randint(lo, hi)
    return v


def _poly(rng, deg):
    return sum(_nz(rng, -6, 6) * x**k for k in range(deg, -1, -1) if k == deg or rng.random() < 0.7)


_TRIG = [sp.sin, sp.cos, sp.exp]


def generate(skill: str, level: int, rng: random.Random) -> dict:
    """Return {'skill','level','prompt','latex','kind','expr',...}. The reference answer is
    computed with SymPy at check time, so the generator never stores a hand-written key."""
    a, b, c = _nz(rng, 1, 6), _nz(rng, -5, 5), _nz(rng, -5, 5)
    if skill == "limit_direct":
        f = _poly(rng, level) if level < 3 else rng.choice(_TRIG)(a * x) + b
        p = rng.randint(-3, 3)
        return dict(kind="limit", expr=f, point=sp.Integer(p),
                    latex=rf"\lim_{{x\to {p}}} \left({L(f)}\right)")
    if skill == "limit_indeterminate":
        if level == 1:
            r = rng.randint(-4, 4)
            f = sp.expand((x - r) * (x + b)) / (x - r)
            p = r
        elif level == 2:
            f, p = sp.sin(a * x) / x, 0
        else:
            f, p = (sp.exp(a * x) - 1) / x, 0
        f = sp.sympify(f)
        return dict(kind="limit", expr=f, point=sp.Integer(p),
                    latex=rf"\lim_{{x\to {p}}} {L(f)}")
    if skill == "deriv_power":
        f = _poly(rng, level + 1) + (b * sp.sqrt(x) if level == 3 else 0)
        return dict(kind="derivative", expr=f, latex=rf"\frac{{d}}{{dx}}\left({L(f)}\right)")
    if skill == "deriv_product_quotient":
        g = rng.choice(_TRIG)(x)
        f = (a * x**level) * g if rng.random() < 0.5 or level == 1 else (a * x + b) / (x**2 + abs(c))
        return dict(kind="derivative", expr=f, latex=rf"\frac{{d}}{{dx}}\left({L(f)}\right)")
    if skill == "deriv_chain":
        inner = a * x**level + b
        f = rng.choice([sp.sin, sp.cos, sp.exp, lambda u: u**rng.randint(2, 5), sp.log])(inner)
        if isinstance(f, sp.log):
            f = sp.log(x**2 + abs(c))
        return dict(kind="derivative", expr=f, latex=rf"\frac{{d}}{{dx}}\left({L(f)}\right)")
    if skill == "integral_basic":
        f = _poly(rng, level) + (rng.choice(_TRIG)(x) if level >= 2 else 0)
        return dict(kind="integral", expr=f, latex=rf"\int \left({L(f)}\right)\,dx")
    if skill == "integral_substitution":
        n = rng.randint(1, 3)
        f = rng.choice([
            2 * a * x * sp.cos(a * x**2),
            2 * x * sp.exp(x**2),
            (2 * x + b) * (x**2 + b * x) ** n,
        ])
        f = sp.simplify(f)
        return dict(kind="integral", expr=f, latex=rf"\int {L(f)}\,dx")
    raise KeyError(skill)


def reference_answer(problem: dict):
    k, f = problem["kind"], problem["expr"]
    if k == "derivative":
        return sp.diff(f, x)
    if k == "limit":
        return sp.limit(f, x, problem["point"])
    if k == "integral":
        return sp.integrate(f, x)
    raise KeyError(k)
