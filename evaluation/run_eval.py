"""Reproducible technical evaluation reported in Section 5 of the paper.

Usage:  python -m evaluation.run_eval   (from the repository root)
Writes results/results.json and figures to results/.
"""
from __future__ import annotations

import json
import random
import statistics as stats
import time
from pathlib import Path

import numpy as np
import sympy as sp

from tutor import learner, parsing, steps, verify

OUT = Path(__file__).resolve().parent.parent / "results"
OUT.mkdir(exist_ok=True)
x = sp.Symbol("x")
SEED = 2026


# ------------------------------------------------------------ random problems
def rand_expr(rng: random.Random, depth: int):
    if depth == 0 or rng.random() < 0.25:
        return x if rng.random() < 0.7 else sp.Integer(rng.choice([1, 2, 3, 4, 5, -1, -2, -3]))
    op = rng.choice(["add", "mul", "div", "pow", "sin", "cos", "exp", "log", "sqrt"])
    a = rand_expr(rng, depth - 1)
    if op == "add":
        return a + rand_expr(rng, depth - 1)
    if op == "mul":
        return a * rand_expr(rng, depth - 1)
    if op == "div":
        b = rand_expr(rng, depth - 1)
        return a / (b**2 + 1)
    if op == "pow":
        return a ** rng.choice([2, 3, 4, -1])
    if op == "log":
        return sp.log(a**2 + 1)
    if op == "sqrt":
        return sp.sqrt(a**2 + 1)
    return getattr(sp, op)(a)


from tutor.engine import Timeout, time_limit

ITEM_LIMIT_S = 10  # same per-request budget order as the web service


def timed(fn, *a):
    """Run fn under a time limit; returns (result or None on timeout, elapsed ms)."""
    t0 = time.perf_counter()
    try:
        with time_limit(ITEM_LIMIT_S):
            r = fn(*a)
    except Timeout:
        r = None
    return r, (time.perf_counter() - t0) * 1000


def guarded(fn, *a, **k):
    try:
        with time_limit(ITEM_LIMIT_S):
            return fn(*a, **k)
    except Timeout:
        return None


def summarise_lat(ms):
    return {"median_ms": round(stats.median(ms), 1), "p95_ms": round(float(np.percentile(ms, 95)), 1),
            "max_ms": round(max(ms), 1)}


def eval_derivatives(n=500):
    rng = random.Random(SEED)
    ok_cas = ok_num = undecided = covered = timeouts = 0
    lat = []
    done = 0
    while done < n:
        f = rand_expr(rng, rng.randint(2, 4))
        if not f.has(x) or f.is_number:
            continue
        sol, ms = timed(steps.derivative, f, x)
        done += 1
        lat.append(ms)
        if sol is None:
            timeouts += 1
            continue
        ok_cas += sol.checked
        covered += sol.rule_coverage
        r = guarded(verify.numeric_derivative_check, f, sol.answer, x, random.Random(done))
        if r is None:
            undecided += 1
        else:
            ok_num += r
    decided = n - undecided
    return {"n": n, "cas_agreement": ok_cas / n, "numeric_oracle_accuracy": ok_num / decided if decided else None,
            "numeric_undecided": undecided, "rule_coverage": covered / n, "timeouts": timeouts, **summarise_lat(lat)}


def limit_problems(rng):
    a = rng.randint(-3, 3)
    k, m = rng.randint(1, 5), rng.randint(1, 5)
    fam = rng.choice(["cont", "cancel", "diffquot", "trig", "inf"])
    if fam == "cont":
        f = rand_expr(rng, 2) + x
        return fam, f, sp.Integer(a)
    if fam == "cancel":
        r, b = rng.randint(-4, 4), rng.randint(-4, 4)
        return fam, sp.expand((x - r) * (x - b) * (x + k)) / (x - r), sp.Integer(r)
    if fam == "diffquot":
        g = rng.choice([sp.sin, sp.exp, lambda u: u**3, sp.cos, lambda u: sp.log(u**2 + 1)])
        return fam, (g(x) - g(sp.Integer(a))) / (x - a), sp.Integer(a)
    if fam == "trig":
        return fam, rng.choice([sp.sin(k * x) / (m * x), (1 - sp.cos(k * x)) / x**2, (sp.exp(k * x) - 1) / (m * x),
                                sp.tan(k * x) / x]), sp.Integer(0)
    p = sum(rng.randint(-5, 5) * x**i for i in range(rng.randint(1, 3) + 1)) + x ** rng.randint(1, 3)
    q = sum(rng.randint(-5, 5) * x**i for i in range(rng.randint(1, 3) + 1)) + 2 * x ** rng.randint(1, 3)
    return fam, p / q, sp.oo


def eval_limits(n=300):
    rng = random.Random(SEED + 1)
    res = {"n": 0, "cas_agreement": 0, "numeric_ok": 0, "undecided": 0, "covered": 0, "by_family": {}}
    lat = []
    while res["n"] < n:
        fam, f, pt = limit_problems(rng)
        ref = guarded(sp.limit, f, x, pt)
        if ref is None or ref.has(sp.AccumBounds) or ref is sp.nan:
            continue
        sol, ms = timed(steps.limit, f, x, pt)
        lat.append(ms)
        res["n"] += 1
        if sol is None:
            res["timeouts"] = res.get("timeouts", 0) + 1
            continue
        fb = res["by_family"].setdefault(fam, {"n": 0, "covered": 0, "correct": 0})
        fb["n"] += 1
        res["cas_agreement"] += sol.checked
        res["covered"] += sol.rule_coverage
        fb["covered"] += sol.rule_coverage
        if sol.answer is sp.nan:  # one-sided limits differ
            ok = guarded(verify.numeric_limit_check, f, x, pt, sp.limit(f, x, pt, "+"), "+")
        else:
            ok = guarded(verify.numeric_limit_check, f, x, pt, sol.answer)
        if ok is None:
            res["undecided"] += 1
        else:
            res["numeric_ok"] += ok
            fb["correct"] += ok
    decided = res["n"] - res["undecided"]
    return {"n": res["n"], "cas_agreement": res["cas_agreement"] / n,
            "numeric_oracle_accuracy": res["numeric_ok"] / decided, "numeric_undecided": res["undecided"],
            "rule_coverage": res["covered"] / n, "timeouts": res.get("timeouts", 0), "by_family": res["by_family"], **summarise_lat(lat)}


INTEGRANDS = [
    lambda r: r.randint(1, 6) * x ** r.randint(0, 5) + r.randint(-5, 5) * x,
    lambda r: r.choice([sp.sin, sp.cos, sp.exp])(r.randint(1, 4) * x),
    lambda r: x * r.choice([sp.sin, sp.cos, sp.exp])(x),
    lambda r: 2 * x * r.choice([sp.sin, sp.cos, sp.exp])(x**2),
    lambda r: (2 * x + 1) * (x**2 + x) ** r.randint(1, 4),
    lambda r: 1 / (x + r.randint(1, 5)),
    lambda r: 1 / (x**2 + 1),
    lambda r: sp.log(x),
    lambda r: x**2 * sp.exp(r.randint(1, 3) * x),
    lambda r: sp.sin(x) ** 2,
]


def eval_integrals(n=300):
    rng = random.Random(SEED + 2)
    ind_ok = def_ok = covered = undecided = cas_ok = 0
    lat = []
    for i in range(n):
        f = rng.choice(INTEGRANDS)(rng)
        if i % 2 == 0:
            sol, ms = timed(steps.integral, f, x)
            if sol is None:
                lat.append(ms)
                continue
            ok, method = verify.antiderivative_ok(sol.answer, f, x, seed=i)
            ind_ok += ok
            undecided += method == "undecided"
        else:
            lo = sp.Integer(rng.randint(1, 2))
            hi = lo + rng.randint(1, 3)
            sol, ms = timed(steps.integral, f, x, lo, hi)
            if sol is None:
                lat.append(ms)
                continue
            r = verify.numeric_integral_check(f, x, lo, hi, sol.answer)
            def_ok += bool(r)
        lat.append(ms)
        covered += sol.rule_coverage
        cas_ok += sol.checked
    return {"n": n, "indefinite_accuracy": ind_ok / (n // 2), "definite_accuracy": def_ok / (n - n // 2),
            "cas_agreement": cas_ok / n, "rule_coverage": covered / n, "undecided": undecided, **summarise_lat(lat)}


def eval_equations(n=200):
    rng = random.Random(SEED + 3)
    ok = 0
    lat = []
    for _ in range(n):
        roots = sorted({rng.randint(-6, 6) for _ in range(rng.randint(1, 3))})
        lead = rng.choice([1, 1, 2, -1, 3])
        poly = sp.expand(lead * sp.prod([x - r for r in roots]))
        sol, ms = timed(steps.solve_equation, sp.Eq(poly, 0), x)
        lat.append(ms)
        ok += set(sol.answer) == set(sp.Integer(r) for r in roots)
    return {"n": n, "accuracy": ok / n, **summarise_lat(lat)}


# --------------------------------------------------------- answer equivalence
def eval_equivalence(n=300):
    rng = random.Random(SEED + 4)
    tp = fn = tn = fp = 0
    methods = {"symbolic": 0, "numeric": 0, "undecided": 0}
    transforms = [sp.expand, sp.factor, sp.together, lambda e: sp.expand_trig(e),
                  lambda e: e.rewrite(sp.exp), lambda e: sp.expand_log(e, force=True), sp.cancel]
    pairs = 0
    while pairs < n:
        e = rand_expr(rng, 3)
        if not e.has(x):
            continue
        t = guarded(rng.choice(transforms), e)
        pert = rng.choice([e + 1, 2 * e, -e, e.subs(x, x + 1), e + x / 100])
        if t is None or guarded(lambda: sp.simplify(pert - e) == 0) in (True, None):
            continue
        pairs += 1
        same, m = guarded(verify.equivalent, t, e, x, seed=pairs) or (False, "undecided")
        methods[m] += 1
        tp += same
        fn += not same
        diff, m = guarded(verify.equivalent, pert, e, x, seed=pairs + 10_000) or (False, "undecided")
        methods[m] += 1
        fp += diff
        tn += not diff
    prec = tp / (tp + fp) if tp + fp else 0
    rec = tp / (tp + fn)
    return {"pairs_equivalent": n, "pairs_nonequivalent": n, "TP": tp, "FN": fn, "TN": tn, "FP": fp,
            "precision": prec, "recall": rec, "accuracy": (tp + tn) / (2 * n), "methods": methods}


# -------------------------------------------------------------- intent parser
INTENT_SET = [
    # (utterance, intent) — phrasings written independently of the keyword lists
    ("what is the derivative of x^3 - 2x", "derivative"), ("differentiate cos(2x)", "derivative"),
    ("find d/dx of e^x sin x", "derivative"), ("can you differentiate ln(x) for me", "derivative"),
    ("derivative of sqrt(x^2+1)?", "derivative"), ("second derivative of x^5", "derivative"),
    ("compute the slope of x^2 + 3x", "derivative"), ("please differentiate tan(x)^2", "derivative"),
    ("أوجد مشتقة x^2 + 1", "derivative"), ("اشتق sin(3x)", "derivative"), ("ما هي مشتقة e^(2x)", "derivative"),
    ("limit of sin(3x)/x as x -> 0", "limit"), ("lim x->2 (x^2-4)/(x-2)", "limit"),
    ("evaluate the limit (1-cos x)/x^2 as x approaches 0", "limit"), ("what does 1/x tend to as x -> oo", "limit"),
    ("find the limit of (2x+1)/(x-3) as x to infinity", "limit"), ("as x goes to 1 what is (x^3-1)/(x-1)", "limit"),
    ("limit (e^x - 1)/x as x->0", "limit"), ("أوجد غاية sin(x)/x عندما x -> 0", "limit"), ("نهاية (x^2-9)/(x-3) عندما x → 3", "limit"),
    ("integrate x^2 + 1", "integral"), ("integral of sin(x) from 0 to pi", "integral"), ("antiderivative of e^(2x)", "integral"),
    ("find the area under x^2 from 0 to 2", "integral"), ("∫ x cos(x)", "integral"), ("please integrate 1/(x^2+1)", "integral"),
    ("compute the integral of x e^x", "integral"), ("تكامل x^3", "integral"), ("احسب تكامل cos(x) من 0 إلى pi", "integral"),
    ("solve x^2 - 9 = 0", "solve"), ("find the roots of x^2 + 2x - 8", "solve"), ("2x + 3 = 11", "solve"),
    ("solve for x: x^3 = 8", "solve"), ("what are the zeros of x^2 - 1", "solve"), ("حل المعادلة x^2 - 4x + 3 = 0", "solve"),
    ("جذور x^2 - 16", "solve"), ("x^2 = 2x", "solve"),
    ("plot sin(x)", "plot"), ("graph x^3 - x", "plot"), ("draw e^-x", "plot"), ("sketch the graph of ln(x)", "plot"),
    ("ارسم cos(x)", "plot"),
    ("give me a practice problem", "practice"), ("quiz me", "practice"), ("i want an exercise", "practice"),
    ("practice", "practice"), ("test me please", "practice"), ("أعطني تمرين", "practice"), ("اختبرني", "practice"),
    ("how am i doing", "progress"), ("show my progress", "progress"), ("what is my mastery", "progress"), ("ما مستواي", "progress"),
    ("help", "help"), ("what can you do", "help"), ("مساعدة", "help"),
    ("hello", "greeting"), ("hi there", "greeting"), ("good morning", "greeting"), ("مرحبا", "greeting"), ("السلام عليكم", "greeting"),
    ("my name is Ali", "name"), ("call me Noor", "name"), ("اسمي زينب", "name"),
    ("x^2 sin(x)", "expression"), ("sqrt(x) + 1/x", "expression"),
]


# Held-out utterances, written after the parser was frozen and evaluated once (no tuning on them).
HELDOUT_SET = [
    ("d/dx (x^2+1)^5", "derivative"), ("differentiate x ln(x)", "derivative"), ("derivative of 5/x", "derivative"),
    ("what's the derivative of arctan(x)", "derivative"), ("i need the derivative of cos(x)^2", "derivative"),
    ("find the derivative of (x-1)/(x+1)", "derivative"), ("مشتقة الدالة x^4 - 3x", "derivative"),
    ("احسب المشتقة sqrt(x)", "derivative"), ("tangent slope of sin(x)", "derivative"), ("derivative e^(x^2)", "derivative"),
    ("lim x->3 (x^2-9)/(x-3)", "limit"), ("what is the limit of x sin(1/x) as x -> 0", "limit"),
    ("limit of (x^2+1)/(3x^2) as x -> oo", "limit"), ("find lim (sqrt(x)-2)/(x-4) as x->4", "limit"),
    ("limit as x -> 0 of tan(x)/x", "limit"), ("compute the limit of (1+1/x)^x as x -> oo", "limit"),
    ("ما غاية (x^3-8)/(x-2) عندما x -> 2", "limit"), ("نهاية 1/x^2 عندما x -> 0", "limit"),
    ("integrate cos(3x)", "integral"), ("integral of 1/x from 1 to e", "integral"), ("find the antiderivative of x^4", "integral"),
    ("evaluate the integral of e^(-x) from 0 to 1", "integral"), ("integrate x/(x^2+1)", "integral"),
    ("area under sin(x) from 0 to pi", "integral"), ("تكامل الدالة 3x^2 + 2", "integral"), ("أوجد تكامل e^x من 0 إلى 1", "integral"),
    ("solve 3x - 7 = 2", "solve"), ("solve x^2 + x - 6 = 0", "solve"), ("roots of x^3 - 6x^2 + 11x - 6", "solve"),
    ("x^2 + 4 = 0", "solve"), ("find x if 2x^2 = 18", "solve"), ("حل x^2 - 2x - 3 = 0", "solve"), ("أوجد جذور x^2 - 25", "solve"),
    ("plot x^2 - 4", "plot"), ("graph of 1/(1+x^2)", "plot"), ("draw sin(2x)", "plot"), ("ارسم الدالة x^3", "plot"),
    ("give me a question", "practice"), ("exercise please", "practice"), ("can i practice limits", "practice"),
    ("أريد تمرين", "practice"), ("أعطني سؤال", "practice"),
    ("show me my progress", "progress"), ("what's my level", "progress"), ("ما هو تقدمي", "progress"),
    ("help me", "help"), ("ماذا تستطيع أن تفعل", "help"),
    ("hey", "greeting"), ("good evening", "greeting"), ("أهلا", "greeting"),
    ("my name is Huda", "name"), ("اسمي أحمد", "name"),
    ("ln(x)/x", "expression"), ("x^3 - 3x + 1", "expression"),
]


def eval_intent_set(dataset):
    global INTENT_SET
    saved = INTENT_SET
    INTENT_SET = dataset
    try:
        return eval_intents()
    finally:
        INTENT_SET = saved


def eval_intents():
    labels = sorted({i for _, i in INTENT_SET})
    conf = {a: {b: 0 for b in labels + ['unknown']} for a in labels}
    correct = 0
    extraction_ok = extraction_n = 0
    for text, gold in INTENT_SET:
        pred = parsing.classify_intent(text).name
        conf[gold][pred if pred in conf[gold] else "unknown"] += 1
        correct += pred == gold
        if gold in ("derivative", "limit", "integral", "solve", "plot") and pred == gold:
            extraction_n += 1
            try:
                {"derivative": parsing.extract_expression, "plot": parsing.extract_expression,
                 "limit": parsing.extract_limit, "integral": parsing.extract_integral,
                 "solve": parsing.extract_equation}[gold](text)
                extraction_ok += 1
            except parsing.ParseError:
                pass
    per = {lab: conf[lab][lab] / sum(conf[lab].values()) for lab in labels}
    return {"n": len(INTENT_SET), "accuracy": correct / len(INTENT_SET), "per_intent_recall": per,
            "extraction_success": extraction_ok / extraction_n, "extraction_n": extraction_n, "confusion": conf}


# -------------------------------------------------------- learner simulation
def simulate(policy: str, n_learners=1000, cap=400, seed=SEED + 5):
    rng = random.Random(seed)
    items, premature, true_items = [], 0, []
    for _ in range(n_learners):
        true = {}
        for k in learner.SKILLS:
            true[k] = dict(p_init=rng.uniform(0.05, 0.35), p_learn=rng.uniform(0.05, 0.30),
                           p_guess=rng.uniform(0.10, 0.30), p_slip=rng.uniform(0.05, 0.15))
        known = {k: rng.random() < true[k]["p_init"] for k in learner.SKILLS}
        est = learner.new_state()
        n_items = 0
        t_all = None
        while n_items < cap:
            k = learner.select_skill(est, policy, rng)
            if k is None:
                break
            tp = true[k]
            correct = (rng.random() > tp["p_slip"]) if known[k] else (rng.random() < tp["p_guess"])
            est[k] = learner.bkt_update(est[k], correct)
            ready = all(known[p] for p in learner.SKILLS[k]["pre"])
            if not known[k] and rng.random() < tp["p_learn"] * (1.0 if ready else 0.25):
                known[k] = True
            n_items += 1
            if t_all is None and all(known.values()):
                t_all = n_items
        items.append(n_items)
        true_items.append(t_all if t_all is not None else cap)
        premature += not all(known.values())
    return {"policy": policy, "items_mean": stats.mean(items), "items_sd": stats.pstdev(items),
            "items_median": stats.median(items), "true_mastery_items_mean": stats.mean(true_items),
            "declared_but_not_known_rate": premature / n_learners, "raw_items": items}


def mann_whitney(a, b):
    from math import erf, sqrt
    allv = sorted([(v, 0) for v in a] + [(v, 1) for v in b])
    ranks = {}
    i = 0
    while i < len(allv):
        j = i
        while j < len(allv) and allv[j][0] == allv[i][0]:
            j += 1
        r = (i + j + 1) / 2
        for k in range(i, j):
            ranks.setdefault(k, r)
        i = j
    r1 = sum(ranks[i] for i, (_, g) in enumerate(allv) if g == 0)
    n1, n2 = len(a), len(b)
    u = r1 - n1 * (n1 + 1) / 2
    mu, sd = n1 * n2 / 2, sqrt(n1 * n2 * (n1 + n2 + 1) / 12)
    z = (u - mu) / sd
    p = 2 * (1 - 0.5 * (1 + erf(abs(z) / sqrt(2))))
    return {"U": u, "z": round(z, 3), "p": p, "effect_r": round(abs(z) / sqrt(n1 + n2), 3)}


def main():
    results = {}
    for name, fn in [("derivatives", eval_derivatives), ("limits", eval_limits), ("integrals", eval_integrals),
                     ("equations", eval_equations), ("equivalence", eval_equivalence), ("intents", eval_intents),
                     ("intents_heldout", lambda: eval_intent_set(HELDOUT_SET))]:
        t0 = time.time()
        results[name] = fn()
        print(name, "done in", round(time.time() - t0, 1), "s", flush=True)
    sims = {p: simulate(p) for p in ("adaptive", "fixed", "random")}
    results["simulation"] = {p: {k: v for k, v in s.items() if k != "raw_items"} for p, s in sims.items()}
    results["simulation"]["adaptive_vs_fixed"] = mann_whitney(sims["adaptive"]["raw_items"], sims["fixed"]["raw_items"])
    results["simulation"]["adaptive_vs_random"] = mann_whitney(sims["adaptive"]["raw_items"], sims["random"]["raw_items"])
    (OUT / "results.json").write_text(json.dumps(results, indent=2, default=float))
    np.save(OUT / "sim_items.npy", np.array([sims[p]["raw_items"] for p in ("adaptive", "fixed", "random")]))
    print(json.dumps({k: v for k, v in results.items() if not k.startswith("intents")}, indent=1, default=float)[:4000])
    for k in ("intents", "intents_heldout"):
        print(k, results[k]["n"], results[k]["accuracy"], results[k]["extraction_success"], results[k]["per_intent_recall"])


if __name__ == "__main__":
    main()
