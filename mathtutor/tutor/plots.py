"""Interactive Plotly figures returned to the browser as JSON."""
from __future__ import annotations

import json

import numpy as np
import plotly.graph_objects as go
import plotly.io as pio
import sympy as sp

from .i18n import PLOT, t

COLORS = {"f": "#2563eb", "g": "#dc2626", "fill": "rgba(37,99,235,0.18)", "pt": "#16a34a"}


def _sample(expr, var, lo, hi, n=600):
    f = sp.lambdify(var, expr, modules=["numpy"])
    xs = np.linspace(float(lo), float(hi), n)
    with np.errstate(all="ignore"):
        ys = np.asarray(f(xs), dtype=complex) * np.ones_like(xs)
    ys = np.where(np.abs(ys.imag) < 1e-9, ys.real, np.nan).astype(float)
    finite = ys[np.isfinite(ys)]
    if finite.size:
        lo_q, hi_q = np.percentile(finite, [2, 98])
        span = max(hi_q - lo_q, 1e-6)
        ys[(ys < lo_q - 2 * span) | (ys > hi_q + 2 * span)] = np.nan
    return xs, ys


def _layout(fig, title):
    fig.update_layout(title=title, template="plotly_white", margin=dict(l=40, r=20, t=50, b=40),
                      height=360, legend=dict(orientation="h", y=-0.2), hovermode="x unified")
    fig.update_xaxes(zeroline=True, zerolinecolor="#94a3b8")
    fig.update_yaxes(zeroline=True, zerolinecolor="#94a3b8")
    return json.loads(pio.to_json(fig))


def function_and_derivative(expr, deriv, var, lo=-5, hi=5, lang="en"):
    fig = go.Figure()
    xs, ys = _sample(expr, var, lo, hi)
    fig.add_scatter(x=xs, y=ys, name=f"f({var})", line=dict(color=COLORS["f"], width=2.5))
    xs, ys = _sample(deriv, var, lo, hi)
    fig.add_scatter(x=xs, y=ys, name=f"f'({var})", line=dict(color=COLORS["g"], width=2, dash="dash"))
    return _layout(fig, t(PLOT, "fd", lang))


def limit_plot(expr, var, point, value, lang="en"):
    if point.is_finite:
        p = float(point)
        lo, hi = p - 3, p + 3
    else:
        lo, hi = (1, 60) if point == sp.oo else (-60, -1)
    fig = go.Figure()
    xs, ys = _sample(expr, var, lo, hi)
    fig.add_scatter(x=xs, y=ys, name=f"f({var})", line=dict(color=COLORS["f"], width=2.5))
    if value is not None and value.is_finite and value.is_real:
        if point.is_finite:
            fig.add_scatter(x=[float(point)], y=[float(value)], mode="markers", name=t(PLOT, "limit_leg", lang),
                            marker=dict(size=11, color="white", line=dict(color=COLORS["pt"], width=2.5)))
        fig.add_hline(y=float(value), line_dash="dot", line_color=COLORS["pt"])
    return _layout(fig, t(PLOT, "lim", lang))


def integral_plot(expr, var, lower=None, upper=None, lang="en"):
    fig = go.Figure()
    if lower is not None and lower.is_finite and upper.is_finite:
        a, b = float(lower), float(upper)
        pad = max(1.0, 0.3 * abs(b - a))
        xs, ys = _sample(expr, var, min(a, b) - pad, max(a, b) + pad)
        fig.add_scatter(x=xs, y=ys, name=f"f({var})", line=dict(color=COLORS["f"], width=2.5))
        xa, ya = _sample(expr, var, a, b, 300)
        fig.add_scatter(x=np.concatenate([[a], xa, [b]]), y=np.concatenate([[0], ya, [0]]), fill="toself",
                        fillcolor=COLORS["fill"], line=dict(width=0), name=t(PLOT, "area_leg", lang))
        return _layout(fig, t(PLOT, "area", lang))
    anti = sp.integrate(expr, var)
    return function_and_derivative(anti, expr, var, lang=lang)


def plain_plot(expr, var, lo=-6, hi=6, lang="en"):
    fig = go.Figure()
    xs, ys = _sample(expr, var, lo, hi)
    fig.add_scatter(x=xs, y=ys, name=f"f({var})", line=dict(color=COLORS["f"], width=2.5))
    return _layout(fig, t(PLOT, "graph", lang, v=var))


def roots_plot(expr, var, roots, lang="en"):
    real = [float(r) for r in roots if r.is_real]
    lo = min(real + [-5]) - 2
    hi = max(real + [5]) + 2
    fig = go.Figure()
    xs, ys = _sample(expr, var, lo, hi)
    fig.add_scatter(x=xs, y=ys, name="lhs − rhs", line=dict(color=COLORS["f"], width=2.5))
    if real:
        fig.add_scatter(x=real, y=[0] * len(real), mode="markers", name=t(PLOT, "roots_leg", lang),
                        marker=dict(size=10, color=COLORS["pt"]))
    return _layout(fig, t(PLOT, "roots", lang))
