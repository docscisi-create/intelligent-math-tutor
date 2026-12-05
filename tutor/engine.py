"""Dialogue manager: maps a user message and the session state to a tutor reply."""
from __future__ import annotations

import random
import signal
import threading
from contextlib import contextmanager

import sympy as sp

from . import learner, parsing, plots, problems, steps, verify

TIME_LIMIT_S = 8


class Timeout(Exception):
    pass


@contextmanager
def time_limit(seconds: int):
    """Abort long symbolic computations (only possible in the main thread on Unix)."""
    if threading.current_thread() is not threading.main_thread() or not hasattr(signal, "SIGALRM"):
        yield
        return

    def _raise(*_):
        raise Timeout()

    old = signal.signal(signal.SIGALRM, _raise)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


def new_session() -> dict:
    return {"name": None, "mastery": learner.new_state(), "pending": None, "attempts": 0, "solved": 0}


def _greet(state):
    return f", {state['name']}" if state.get("name") else ""


def _sol_payload(sol: steps.Solution) -> dict:
    return {
        "problem": sol.problem_latex,
        "answer": sol.answer_latex,
        "steps": [{"text": s.text, "latex": s.latex} for s in sol.steps],
        "verified": sol.checked,
    }


HELP = ("I can explain, step by step:\n"
        "• derivatives — *derivative of x^2 sin(x)*\n"
        "• limits — *limit of (x^2-1)/(x-1) as x -> 1*\n"
        "• integrals — *integrate x e^x* or *integral of x^2 from 0 to 3*\n"
        "• equations — *solve x^2 - 5x + 6 = 0*\n"
        "• graphs — *plot sin(x)/x*\n"
        "Type **practice** for an adaptive exercise, **hint** or **solution** during an exercise, "
        "and **progress** to see your mastery. Arabic requests (مشتقة، غاية، تكامل، حل، تمرين) also work.")


def respond(message: str, state: dict, rng: random.Random | None = None) -> dict:
    rng = rng or random.Random()
    msg = (message or "").strip()
    if not msg:
        return {"text": "Please type a question." }
    low = msg.lower()

    # ---- exercise control words take priority while a problem is pending
    if state.get("pending"):
        if low in ("hint", "تلميح"):
            return _hint(state)
        if low in ("solution", "show solution", "skip", "الحل", "تخطي"):
            return _reveal(state)
        if low.startswith(("answer", "ans", "الجواب")) or _looks_like_answer(msg):
            body = msg.split(":", 1)[1] if ":" in msg else msg.split(None, 1)[-1] if low.startswith(("answer", "ans", "الجواب")) else msg
            return _check(body, state)

    intent = parsing.classify_intent(msg)
    try:
        with time_limit(TIME_LIMIT_S):
            if intent.name == "greeting":
                return {"text": f"Hello{_greet(state)}! " + HELP}
            if intent.name == "name":
                name = parsing.extract_name(msg)
                if name:
                    state["name"] = name
                    return {"text": f"Nice to meet you, {name}! What would you like to study today?"}
            if intent.name == "help":
                return {"text": HELP}
            if intent.name == "progress":
                return _progress(state)
            if intent.name == "practice":
                return _new_problem(state, rng)
            if intent.name == "derivative":
                order = 2 if any(w in low for w in ("second derivative", "المشتقة الثانية")) else 1
                expr, var = parsing.extract_expression(msg.replace("second", "").replace("الثانية", ""))
                sol = steps.derivative(expr, var, order)
                return {"text": f"Here is the derivative{_greet(state)}:", "solution": _sol_payload(sol),
                        "plot": plots.function_and_derivative(expr, sol.answer, var)}
            if intent.name == "limit":
                expr, var, point, direction = parsing.extract_limit(msg)
                sol = steps.limit(expr, var, point, direction)
                return {"text": "Let's evaluate the limit:", "solution": _sol_payload(sol),
                        "plot": plots.limit_plot(expr, var, point, sol.answer if sol.answer != sp.nan else None)}
            if intent.name == "integral":
                expr, var, lo, hi = parsing.extract_integral(msg)
                sol = steps.integral(expr, var, lo, hi)
                return {"text": "Integration, step by step:", "solution": _sol_payload(sol),
                        "plot": plots.integral_plot(expr, var, lo, hi)}
            if intent.name == "solve":
                eq, var = parsing.extract_equation(msg)
                sol = steps.solve_equation(eq, var)
                roots = list(sol.answer) if isinstance(sol.answer, sp.FiniteSet) else []
                return {"text": "Solving the equation:", "solution": _sol_payload(sol),
                        "plot": plots.roots_plot(eq.lhs - eq.rhs, var, roots)}
            if intent.name in ("plot", "expression"):
                expr, var = parsing.extract_expression(msg)
                return {"text": f"Graph of $${sp.latex(expr)}$$ — ask for its derivative, a limit or an integral next.",
                        "plot": plots.plain_plot(expr, var)}
    except parsing.ParseError as exc:
        return {"text": f"I could not read that expression ({exc}). Example: *derivative of x^3 + 2x*."}
    except Timeout:
        return {"text": "That computation is taking too long. Try a simpler expression."}
    except Exception:  # noqa: BLE001 - keep the chat alive on unexpected CAS errors
        return {"text": "Sorry, I could not solve that one. Please check the expression and try again."}
    return {"text": "I did not understand. " + HELP}


# ------------------------------------------------------------------ practice
def _looks_like_answer(msg: str) -> bool:
    try:
        parsing.parse_math(msg)
        return True
    except parsing.ParseError:
        return False


def _new_problem(state, rng):
    skill = learner.select_skill(state["mastery"])
    if skill is None:
        return {"text": "You have mastered every skill in this unit. Excellent work!"}
    level = learner.difficulty_for(state["mastery"][skill])
    prob = problems.generate(skill, level, rng)
    state["pending"] = {"skill": skill, "level": level, "kind": prob["kind"], "expr": sp.srepr(prob["expr"]),
                        "point": sp.srepr(prob.get("point", sp.Integer(0))), "latex": prob["latex"], "hints": 0}
    label = learner.SKILLS[skill]["label"]
    return {"text": f"Exercise — **{label}** (level {level}). Type your answer, or **hint** / **solution**.",
            "exercise": {"latex": prob["latex"], "skill": label, "level": level}}


def _restore(p):
    # srepr strings come only from our own signed session cookie; builtins are disabled
    env = {"__builtins__": {}, **sp.__dict__}
    return sp.sympify(eval(p["expr"], env)), sp.sympify(eval(p["point"], env))  # noqa: S307


def _solution_for(p):
    expr, point = _restore(p)
    x = sp.Symbol("x")
    if p["kind"] == "derivative":
        return steps.derivative(expr, x)
    if p["kind"] == "limit":
        return steps.limit(expr, x, point)
    return steps.integral(expr, x)


def _hint(state):
    p = state["pending"]
    sol = _solution_for(p)
    p["hints"] += 1
    shown = sol.steps[: p["hints"]]
    # the formula of the last step is withheld when it would reveal the final answer
    last = len(sol.steps) - 1
    return {"text": "Hint:", "solution": {"problem": p["latex"], "answer": "",
                                          "steps": [{"text": s.text, "latex": "" if i == last else s.latex}
                                                    for i, s in enumerate(shown)],
                                          "verified": True}}


def _reveal(state):
    p = state.pop("pending")
    state["pending"] = None
    state["mastery"][p["skill"]] = learner.bkt_update(state["mastery"][p["skill"]], False)
    sol = _solution_for(p)
    return {"text": "Here is the worked solution. Type **practice** for another exercise.",
            "solution": _sol_payload(sol)}


def _check(body: str, state):
    p = state["pending"]
    x = sp.Symbol("x")
    try:
        ans = parsing.parse_math(body.strip())
    except parsing.ParseError as exc:
        return {"text": f"I could not read your answer ({exc})."}
    expr, point = _restore(p)
    ref = problems.reference_answer({"kind": p["kind"], "expr": expr, "point": point})
    if p["kind"] == "integral":
        ok, method = verify.antiderivative_ok(ans, expr, x)
    else:
        ok, method = verify.equivalent(ans, ref, x)
    # an answer obtained with hints counts as incorrect evidence for mastery
    evidence = ok and p["hints"] == 0
    state["attempts"] += 1
    state["mastery"][p["skill"]] = learner.bkt_update(state["mastery"][p["skill"]], evidence)
    m = state["mastery"][p["skill"]]
    if ok:
        state["solved"] += 1
        state["pending"] = None
        note = " Because a hint was used, this counts as partial evidence of mastery." if p["hints"] else ""
        return {"text": f"Correct{_greet(state)}! ✅ (checked {method}ally).{note} "
                        f"Mastery of *{learner.SKILLS[p['skill']]['label']}*: {m:.0%}. Type **practice** to continue.",
                "progress": _mastery_list(state)}
    tip = verify.diagnose(ans, ref, x, p["kind"]) if p["kind"] != "integral" else None
    return {"text": "Not quite. " + (tip or "Try again, or type **hint**.") + f" Mastery: {m:.0%}.",
            "progress": _mastery_list(state)}


def _mastery_list(state):
    return [{"skill": v["label"], "p": round(state["mastery"][k], 3), "mastered": state["mastery"][k] >= learner.MASTERY}
            for k, v in learner.SKILLS.items()]


def _progress(state):
    return {"text": f"Your estimated mastery{_greet(state)} (Bayesian Knowledge Tracing):",
            "progress": _mastery_list(state)}
