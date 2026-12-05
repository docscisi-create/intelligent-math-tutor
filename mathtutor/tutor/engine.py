"""Dialogue manager: maps a user message, the session state and the interface language
(English or Arabic) to a tutor reply with step-by-step text, an animated GIF and a graph."""
from __future__ import annotations

import random
import signal
import threading
from contextlib import contextmanager

import sympy as sp

from . import gif, i18n, learner, parsing, plots, problems, steps, verify
from .i18n import m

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


def new_session(lang: str = "en") -> dict:
    return {"name": None, "mastery": learner.new_state(), "pending": None, "attempts": 0, "solved": 0,
            "lang": i18n.norm_lang(lang)}


def _greet(state, lang):
    if not state.get("name"):
        return ""
    return f" يا {state['name']}" if lang == "ar" else f", {state['name']}"


def _sol_payload(sol: steps.Solution, lang: str, with_gif: bool = True) -> dict:
    payload = {
        "problem": sol.problem_latex,
        "answer": sol.answer_latex,
        "steps": [{"text": i18n.step_text(s.text, lang), "latex": s.latex} for s in sol.steps],
        "verified": sol.checked,
    }
    if with_gif:
        try:
            payload["gif"] = gif.as_data_uri(gif.solution_gif(payload, lang))
        except Exception:  # noqa: BLE001 - the text steps remain available if rendering fails
            payload["gif"] = None
    return payload


CONTROL_HINT = ("hint", "تلميح")
CONTROL_SOLUTION = ("solution", "show solution", "skip", "الحل", "تخطي", "أظهر الحل")
ANSWER_PREFIX = ("answer", "ans", "الجواب", "الإجابة")


def respond(message: str, state: dict, rng: random.Random | None = None, lang: str | None = None) -> dict:
    rng = rng or random.Random()
    lang = i18n.norm_lang(lang or state.get("lang", "en"))
    state["lang"] = lang
    msg = (message or "").strip()
    if not msg:
        return {"text": m("empty", lang)}
    low = msg.lower()

    # ---- exercise control words take priority while a problem is pending
    if state.get("pending"):
        if low in CONTROL_HINT:
            return _hint(state, lang)
        if low in CONTROL_SOLUTION:
            return _reveal(state, lang)
        if low.startswith(ANSWER_PREFIX) or _looks_like_answer(msg):
            if low.startswith(ANSWER_PREFIX):
                body = msg.split(":", 1)[1] if ":" in msg else msg.split(None, 1)[-1]
            else:
                body = msg
            return _check(body, state, lang)

    intent = parsing.classify_intent(msg)
    name = _greet(state, lang)
    try:
        with time_limit(TIME_LIMIT_S):
            if intent.name == "greeting":
                return {"text": m("hello", lang, name=name) + m("help", lang)}
            if intent.name == "name":
                who = parsing.extract_name(msg)
                if who:
                    state["name"] = who
                    return {"text": m("nice", lang, name=who)}
            if intent.name == "help":
                return {"text": m("help", lang)}
            if intent.name == "progress":
                return _progress(state, lang)
            if intent.name == "practice":
                return _new_problem(state, rng, lang)
            if intent.name == "derivative":
                order = 2 if any(w in low for w in ("second derivative", "المشتقة الثانية")) else 1
                expr, var = parsing.extract_expression(msg.replace("second", "").replace("الثانية", ""))
                sol = steps.derivative(expr, var, order)
                return {"text": m("deriv", lang, name=name), "solution": _sol_payload(sol, lang),
                        "plot": plots.function_and_derivative(expr, sol.answer, var, lang=lang)}
            if intent.name == "limit":
                expr, var, point, direction = parsing.extract_limit(msg)
                sol = steps.limit(expr, var, point, direction)
                value = sol.answer if sol.answer != sp.nan else None
                return {"text": m("limit", lang), "solution": _sol_payload(sol, lang),
                        "plot": plots.limit_plot(expr, var, point, value, lang=lang)}
            if intent.name == "integral":
                expr, var, lo, hi = parsing.extract_integral(msg)
                sol = steps.integral(expr, var, lo, hi)
                return {"text": m("integral", lang), "solution": _sol_payload(sol, lang),
                        "plot": plots.integral_plot(expr, var, lo, hi, lang=lang)}
            if intent.name == "solve":
                eq, var = parsing.extract_equation(msg)
                sol = steps.solve_equation(eq, var)
                roots = list(sol.answer) if isinstance(sol.answer, sp.FiniteSet) else []
                return {"text": m("solve", lang), "solution": _sol_payload(sol, lang),
                        "plot": plots.roots_plot(eq.lhs - eq.rhs, var, roots, lang=lang)}
            if intent.name in ("plot", "expression"):
                expr, var = parsing.extract_expression(msg)
                return {"text": m("graph", lang, tex=sp.latex(expr)), "plot": plots.plain_plot(expr, var, lang=lang)}
    except parsing.ParseError as exc:
        return {"text": m("parse", lang, err=exc)}
    except Timeout:
        return {"text": m("timeout", lang)}
    except Exception:  # noqa: BLE001 - keep the chat alive on unexpected CAS errors
        return {"text": m("fail", lang)}
    return {"text": m("unknown", lang) + m("help", lang)}


# ------------------------------------------------------------------ practice
def _looks_like_answer(msg: str) -> bool:
    try:
        parsing.parse_math(msg)
        return True
    except parsing.ParseError:
        return False


def _new_problem(state, rng, lang):
    skill = learner.select_skill(state["mastery"])
    if skill is None:
        return {"text": m("all_mastered", lang)}
    level = learner.difficulty_for(state["mastery"][skill])
    prob = problems.generate(skill, level, rng)
    state["pending"] = {"skill": skill, "level": level, "kind": prob["kind"], "expr": sp.srepr(prob["expr"]),
                        "point": sp.srepr(prob.get("point", sp.Integer(0))), "latex": prob["latex"], "hints": 0}
    label = i18n.skill(learner.SKILLS[skill]["label"], lang)
    return {"text": m("exercise", lang, skill=label, level=level),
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


def _hint(state, lang):
    p = state["pending"]
    sol = _solution_for(p)
    p["hints"] += 1
    shown = sol.steps[: p["hints"]]
    # the formula of the last step is withheld when it would reveal the final answer
    last = len(sol.steps) - 1
    return {"text": m("hint", lang), "solution": {
        "problem": p["latex"], "answer": "",
        "steps": [{"text": i18n.step_text(s.text, lang), "latex": "" if i == last else s.latex}
                  for i, s in enumerate(shown)],
        "verified": True}}


def _reveal(state, lang):
    p = state["pending"]
    state["pending"] = None
    state["mastery"][p["skill"]] = learner.bkt_update(state["mastery"][p["skill"]], False)
    sol = _solution_for(p)
    return {"text": m("worked", lang), "solution": _sol_payload(sol, lang), "progress": _mastery_list(state, lang)}


def _check(body: str, state, lang):
    p = state["pending"]
    x = sp.Symbol("x")
    try:
        ans = parsing.parse_math(body.strip())
    except parsing.ParseError as exc:
        return {"text": m("bad_answer", lang, err=exc)}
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
    mastery = f"{state['mastery'][p['skill']]:.0%}"
    label = i18n.skill(learner.SKILLS[p["skill"]]["label"], lang)
    if ok:
        state["solved"] += 1
        state["pending"] = None
        how = m("method_symbolic" if method == "symbolic" else "method_numeric", lang)
        note = m("hint_note", lang) if p["hints"] else ""
        return {"text": m("correct", lang, name=_greet(state, lang), method=how, note=note, skill=label, m=mastery),
                "progress": _mastery_list(state, lang)}
    tip = verify.diagnose(ans, ref, x, p["kind"], lang) if p["kind"] != "integral" else None
    return {"text": m("wrong", lang, tip=tip or m("try_hint", lang), m=mastery), "progress": _mastery_list(state, lang)}


def _mastery_list(state, lang="en"):
    return [{"skill": i18n.skill(v["label"], lang), "p": round(state["mastery"][k], 3),
             "mastered": state["mastery"][k] >= learner.MASTERY}
            for k, v in learner.SKILLS.items()]


def _progress(state, lang):
    return {"text": m("progress", lang, name=_greet(state, lang)), "progress": _mastery_list(state, lang)}
