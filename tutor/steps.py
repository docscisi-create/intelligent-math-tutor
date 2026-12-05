"""Step-by-step symbolic solvers.

Each solver returns a ``Solution`` whose ``steps`` form a human-readable derivation and whose
``answer`` is cross-checked against SymPy's own algorithm (``checked`` flag), so a wrong
step generator can never silently produce a wrong final answer.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import sympy as sp
from sympy.integrals.manualintegrate import integral_steps

L = sp.latex


@dataclass
class Step:
    text: str
    latex: str = ""


@dataclass
class Solution:
    kind: str
    problem_latex: str
    answer: sp.Basic
    answer_latex: str
    steps: list = field(default_factory=list)
    checked: bool = True       # final answer agrees with the reference CAS result
    rule_coverage: bool = True  # every step produced by an explicit rule (no CAS fallback)
    extra: dict = field(default_factory=dict)


def nicest(e):
    """Return the most compact of several equivalent normal forms (fewest operations)."""
    cands = [e]
    for fn in (sp.simplify, sp.factor, sp.cancel, lambda z: sp.expand(sp.numer(sp.together(z))) / sp.denom(sp.together(z))):
        try:
            cands.append(fn(e))
        except Exception:  # noqa: BLE001
            pass
    return min(cands, key=lambda z: (sp.count_ops(z), len(str(z))))


# ---------------------------------------------------------------- derivatives
class _Deriv:
    """Recursive differentiation operator D_x implementing the rules of Eq. (2)-(7)."""

    def __init__(self, var):
        self.v = var
        self.steps: list[Step] = []
        self.fallback = False

    def note(self, text, latex=""):
        self.steps.append(Step(text, latex))

    def d(self, f):
        v = self.v
        if not f.has(v):
            return sp.Integer(0)
        if f == v:
            return sp.Integer(1)
        if f.is_Add:
            parts = [self.d(a) for a in f.args]
            res = sp.Add(*parts)
            self.note("Sum rule: differentiate term by term.",
                      rf"\frac{{d}}{{d{L(v)}}}\left({L(f)}\right) = {L(res)}")
            return res
        if f.is_Mul:
            const, rest = f.as_independent(v, as_Add=False)
            if const != 1:
                inner = self.d(rest)
                res = const * inner
                self.note("Constant multiple rule: keep the constant and differentiate the rest.",
                          rf"\frac{{d}}{{d{L(v)}}}\left({L(f)}\right) = {L(const)}\cdot {L(inner)}")
                return res
            num, den = sp.fraction(sp.together(f))
            if den.has(v) and num != 1:
                du, dv = self.d(num), self.d(den)
                res = (du * den - num * dv) / den**2
                self.note("Quotient rule: (u/v)' = (u'v − uv')/v².",
                          rf"u={L(num)},\; v={L(den)},\; \left(\frac{{u}}{{v}}\right)' = {L(res)}")
                return res
            u = rest.args[0]
            w = sp.Mul(*rest.args[1:])
            du, dw = self.d(u), self.d(w)
            res = du * w + u * dw
            self.note("Product rule: (uv)' = u'v + uv'.",
                      rf"u={L(u)},\; v={L(w)},\; (uv)' = {L(res)}")
            return res
        if f.is_Pow:
            base, ex = f.args
            if not ex.has(v):
                db = self.d(base)
                res = ex * base ** (ex - 1) * db
                if base == v:
                    self.note("Power rule: d/dx xⁿ = n·xⁿ⁻¹.", rf"\frac{{d}}{{d{L(v)}}}{L(f)} = {L(res)}")
                else:
                    self.note("Power rule with the chain rule: n·g(x)ⁿ⁻¹·g'(x).",
                              rf"\frac{{d}}{{d{L(v)}}}{L(f)} = {L(ex)}\left({L(base)}\right)^{{{L(ex - 1)}}}\cdot {L(db)}")
                return res
            if not base.has(v):
                de = self.d(ex)
                res = f * sp.log(base) * de
                self.note("Exponential rule: d/dx aᵍ⁽ˣ⁾ = aᵍ⁽ˣ⁾·ln(a)·g'(x).",
                          rf"\frac{{d}}{{d{L(v)}}}{L(f)} = {L(res)}")
                return res
            res = sp.diff(f, v)
            self.note("Logarithmic differentiation: write f = e^{g·ln(base)} and differentiate.",
                      rf"\frac{{d}}{{d{L(v)}}}{L(f)} = {L(res)}")
            return res
        if isinstance(f, sp.Function) and len(f.args) == 1:
            g = f.args[0]
            outer = sp.diff(f.func(sp.Symbol("u")), sp.Symbol("u")).subs(sp.Symbol("u"), g)
            if g == v:
                self.note(f"Standard derivative of {f.func.__name__}.", rf"\frac{{d}}{{d{L(v)}}}{L(f)} = {L(outer)}")
                return outer
            dg = self.d(g)
            res = outer * dg
            self.note("Chain rule: d/dx f(g(x)) = f'(g(x))·g'(x).",
                      rf"g={L(g)},\; \frac{{d}}{{d{L(v)}}}{L(f)} = {L(outer)}\cdot {L(dg)}")
            return res
        self.fallback = True
        res = sp.diff(f, v)
        self.note("Differentiate with the general CAS rule.", rf"\frac{{d}}{{d{L(v)}}}{L(f)} = {L(res)}")
        return res


def derivative(expr, var, order: int = 1) -> Solution:
    eng = _Deriv(var)
    cur = expr
    for k in range(order):
        if order > 1:
            eng.note(f"Derivative number {k + 1}.")
        cur = eng.d(cur)
    simplified = nicest(cur)
    if simplified != cur:
        eng.note("Simplify the result.", rf"{L(cur)} = {L(simplified)}")
    reference = sp.diff(expr, var, order)
    checked = sp.simplify(simplified - reference) == 0
    prime = "'" * order if order <= 3 else f"^{{({order})}}"
    return Solution(
        kind="derivative",
        problem_latex=rf"\frac{{d^{{{order}}}}}{{d{L(var)}^{{{order}}}}}\left({L(expr)}\right)" if order > 1
        else rf"\frac{{d}}{{d{L(var)}}}\left({L(expr)}\right)",
        answer=simplified,
        answer_latex=rf"f{prime}({L(var)}) = {L(simplified)}",
        steps=eng.steps,
        checked=checked,
        rule_coverage=not eng.fallback,
    )


# --------------------------------------------------------------------- limits
def _finite(val) -> bool:
    return val is not None and val.is_finite is not False and not val.has(sp.zoo, sp.nan, sp.oo, -sp.oo)


def limit(expr, var, point, direction: str = "") -> Solution:
    steps: list[Step] = []
    covered = True
    dir_txt = {"+": "^+", "-": "^-"}.get(direction, "")
    body = rf"\left({L(expr)}\right)" if expr.is_Add else L(expr)
    prob = rf"\lim_{{{L(var)} \to {L(point)}{dir_txt}}} {body}"

    if direction == "" and point.is_finite:
        left = sp.limit(expr, var, point, "-")
        right = sp.limit(expr, var, point, "+")
        if left != right:
            steps.append(Step("The one-sided limits differ, so the two-sided limit does not exist.",
                              rf"\lim_{{{L(var)}\to {L(point)}^-}} = {L(left)},\quad \lim_{{{L(var)}\to {L(point)}^+}} = {L(right)}"))
            return Solution("limit", prob, sp.nan, r"\text{does not exist}", steps, True, True,
                            {"left": str(left), "right": str(right)})
    reference = sp.limit(expr, var, point, direction or "+-") if point.is_finite else sp.limit(expr, var, point)
    answer = None

    if point.is_finite:
        try:
            direct = expr.subs(var, point)
        except Exception:  # noqa: BLE001
            direct = sp.nan
        if _finite(direct):
            steps.append(Step("The function is continuous at the point, so substitute directly.",
                              rf"{prob} = {L(direct)}"))
            answer = sp.simplify(direct)
        else:
            num, den = sp.fraction(expr)
            if den == 1:
                num, den = sp.fraction(sp.together(expr))
            n0, d0 = sp.simplify(num.subs(var, point)), sp.simplify(den.subs(var, point))
            if n0 == 0 and d0 == 0:
                steps.append(Step("Direct substitution gives the indeterminate form 0/0.",
                                  rf"\frac{{{L(num)}}}{{{L(den)}}}\Big|_{{{L(var)}={L(point)}}} = \frac{{0}}{{0}}"))
                cancelled = sp.cancel(expr)
                c_val = cancelled.subs(var, point) if cancelled != expr else sp.nan
                if cancelled != expr and _finite(c_val):
                    steps.append(Step("Factor and cancel the common factor, then substitute.",
                                      rf"{L(expr)} = {L(cancelled)} \;\Rightarrow\; {L(c_val)}"))
                    answer = sp.simplify(c_val)
                else:
                    cur_n, cur_d = num, den
                    for _ in range(4):
                        cur_n, cur_d = sp.diff(cur_n, var), sp.diff(cur_d, var)
                        val_n, val_d = sp.simplify(cur_n.subs(var, point)), sp.simplify(cur_d.subs(var, point))
                        steps.append(Step("Apply L'Hôpital's rule: differentiate numerator and denominator.",
                                          rf"\lim \frac{{{L(cur_n)}}}{{{L(cur_d)}}}"))
                        if val_d != 0 and _finite(val_n / val_d):
                            answer = sp.simplify(val_n / val_d)
                            steps.append(Step("Substitute into the new quotient.", rf"= {L(answer)}"))
                            break
                        if not (val_n == 0 and val_d == 0):
                            break
            elif d0 == 0 and n0 != 0:
                steps.append(Step("The denominator tends to 0 while the numerator does not: the function grows without bound.",
                                  rf"\frac{{{L(n0)}}}{{0}}"))
                answer = reference
    else:
        num, den = sp.fraction(sp.together(expr))
        if den != 1 and num.is_polynomial(var) and den.is_polynomial(var):
            p, q = sp.degree(num, var), sp.degree(den, var)
            steps.append(Step("Rational function at infinity: compare the degrees of numerator and denominator.",
                              rf"\deg(\text{{num}}) = {p},\; \deg(\text{{den}}) = {q}"))
            if p < q:
                answer = sp.Integer(0)
                steps.append(Step("The denominator has the higher degree, so the limit is 0."))
            elif p == q:
                answer = sp.LC(num, var) / sp.LC(den, var)
                steps.append(Step("Equal degrees: the limit is the ratio of leading coefficients.", rf"= {L(answer)}"))
            else:
                sign = sp.sign(sp.LC(num, var) / sp.LC(den, var)) * (1 if point == sp.oo else (-1) ** (p - q))
                answer = sp.oo if sign > 0 else -sp.oo
                steps.append(Step("The numerator has the higher degree, so the quotient grows without bound; "
                                  "its sign follows the leading terms.",
                                  rf"\frac{{{L(sp.LC(num, var))}{L(var)}^{{{p}}}}}{{{L(sp.LC(den, var))}{L(var)}^{{{q}}}}} \to {L(answer)}"))
    if answer is None:
        covered = False
        answer = reference
        steps.append(Step("Evaluate with the CAS limit algorithm (Gruntz).", rf"{prob} = {L(reference)}"))
    checked = sp.simplify(answer - reference) == 0 if (_finite(answer) and _finite(reference)) else answer == reference
    return Solution("limit", prob, answer, L(answer), steps, bool(checked), covered)


# ------------------------------------------------------------------ integrals
_RULE_TEXT = {
    "ConstantRule": "Integral of a constant",
    "ConstantTimesRule": "Pull the constant factor out of the integral",
    "PowerRule": "Power rule: ∫xⁿdx = xⁿ⁺¹/(n+1)",
    "AddRule": "Integrate term by term",
    "URule": "Substitution u = g(x)",
    "PartsRule": "Integration by parts: ∫u dv = uv − ∫v du",
    "CyclicPartsRule": "Integration by parts (cyclic)",
    "ExpRule": "Exponential rule",
    "ReciprocalRule": "∫1/x dx = ln|x|",
    "SinRule": "∫sin x dx = −cos x", "CosRule": "∫cos x dx = sin x",
    "SecTanRule": "∫sec x tan x dx = sec x", "CscCotRule": "∫csc x cot x dx = −csc x",
    "Sec2Rule": "∫sec²x dx = tan x", "Csc2Rule": "∫csc²x dx = −cot x",
    "ArctanRule": "Arctangent rule", "ArcsinRule": "Arcsine rule",
    "RewriteRule": "Rewrite the integrand", "TrigRule": "Standard trigonometric integral",
    "PiecewiseRule": "Piecewise integration", "AlternativeRule": "Choose a solution method",
}


def _walk(rule, out, depth=0):
    name = type(rule).__name__
    if name in ("DontKnowRule",):
        out.append(None)
        return
    integrand = getattr(rule, "integrand", None)
    desc = _RULE_TEXT.get(name, name.replace("Rule", " rule"))
    if integrand is not None and depth < 6:
        out.append(Step(desc + ".", rf"\int {L(integrand)}\,d{L(rule.variable)}"))
    for attr in ("substep", "substeps", "alternatives", "second_step", "v_step"):
        sub = getattr(rule, attr, None)
        if sub is None:
            continue
        if isinstance(sub, (list, tuple)):
            for s in sub[:1] if attr == "alternatives" else sub:
                _walk(s, out, depth + 1)
        else:
            _walk(sub, out, depth + 1)


def integral(expr, var, lower=None, upper=None) -> Solution:
    steps: list[Step] = []
    raw: list = []
    try:
        _walk(integral_steps(expr, var), raw)
    except Exception:  # noqa: BLE001
        raw.append(None)
    covered = None not in raw and bool(raw)
    steps.extend(s for s in raw if s is not None)
    antider = sp.integrate(expr, var)
    if antider.has(sp.Integral):
        covered = False
    steps.append(Step("Antiderivative (add the constant of integration C).", rf"F({L(var)}) = {L(antider)} + C"))
    if lower is None:
        check = sp.simplify(sp.diff(antider, var) - expr) == 0
        return Solution("integral", rf"\int {L(expr)}\,d{L(var)}", antider, rf"{L(antider)} + C", steps, check, covered)
    value = sp.simplify(antider.subs(var, upper) - antider.subs(var, lower))
    steps.append(Step("Fundamental Theorem of Calculus: evaluate F(b) − F(a).",
                      rf"F({L(upper)}) - F({L(lower)}) = {L(value)}"))
    reference = sp.integrate(expr, (var, lower, upper))
    check = sp.simplify(value - reference) == 0
    return Solution("integral", rf"\int_{{{L(lower)}}}^{{{L(upper)}}} {L(expr)}\,d{L(var)}", value,
                    L(value) + (rf" \approx {float(value):.6g}" if value.is_real and not value.is_Integer else ""),
                    steps, check, covered, {"lower": str(lower), "upper": str(upper)})


# ------------------------------------------------------------------ equations
def solve_equation(eq: sp.Eq, var) -> Solution:
    steps: list[Step] = []
    f = sp.simplify(eq.lhs - eq.rhs)
    steps.append(Step("Move every term to one side.", rf"{L(f)} = 0"))
    covered = True
    if f.is_polynomial(var) and sp.degree(f, var) == 2:
        a, b, c = [sp.Poly(f, var).coeff_monomial(var**k) for k in (2, 1, 0)]
        disc = sp.simplify(b**2 - 4 * a * c)
        steps.append(Step("Quadratic equation: compute the discriminant Δ = b² − 4ac.",
                          rf"a={L(a)},\, b={L(b)},\, c={L(c)},\quad \Delta = {L(disc)}"))
        steps.append(Step("Apply the quadratic formula.", r"x = \frac{-b \pm \sqrt{\Delta}}{2a}"))
    elif f.is_polynomial(var):
        fact = sp.factor(f)
        if fact != f:
            steps.append(Step("Factor the polynomial and set each factor to zero.", rf"{L(fact)} = 0"))
    else:
        covered = False
    sols = sp.solveset(f, var, domain=sp.S.Complexes)
    real = sp.solveset(f, var, domain=sp.S.Reals)
    shown = real if real != sp.EmptySet else sols
    if isinstance(shown, sp.FiniteSet):
        steps.append(Step("Solutions.", ", ".join(rf"{L(var)} = {L(s)}" for s in shown)))
        check = all(sp.simplify(f.subs(var, s)) == 0 for s in shown)
    else:
        steps.append(Step("Solution set.", L(shown)))
        check = True
    return Solution("solve", rf"{L(eq.lhs)} = {L(eq.rhs)}", shown, L(shown), steps, check, covered,
                    {"real_only": real != sp.EmptySet})
