import random

import sympy as sp
import pytest

from app import app
from tutor import engine, learner, parsing, steps, verify

x = sp.Symbol("x")


@pytest.mark.parametrize("expr", ["x^2 sin(x)", "ln(x^2+1)", "e^(3x) cos(x)", "(x+1)/(x^2+1)", "sqrt(1+x^2)", "tan(x)^3"])
def test_derivative_matches_cas(expr):
    f = parsing.parse_math(expr)
    sol = steps.derivative(f, x)
    assert sol.checked
    assert sp.simplify(sol.answer - sp.diff(f, x)) == 0


@pytest.mark.parametrize("expr,point,value", [("(x^2-1)/(x-1)", 1, 2), ("sin(x)/x", 0, 1), ("(1-cos(x))/x^2", 0, sp.Rational(1, 2)), ("(e^x-1)/x", 0, 1)])
def test_limits(expr, point, value):
    sol = steps.limit(parsing.parse_math(expr), x, sp.Integer(point))
    assert sol.answer == value and sol.checked


def test_limit_does_not_exist():
    sol = steps.limit(1 / x, x, sp.Integer(0))
    assert sol.answer is sp.nan


def test_definite_integral():
    sol = steps.integral(x**2, x, sp.Integer(0), sp.Integer(3))
    assert sol.answer == 9 and sol.checked


def test_antiderivative_accepts_any_constant():
    ok, _ = verify.antiderivative_ok(sp.sin(x) ** 2 / 2 + 7, sp.sin(x) * sp.cos(x), x)
    assert ok  # -cos(2x)/4 and sin(x)^2/2 differ by a constant


def test_equivalence_and_diagnosis():
    assert verify.equivalent(2 * sp.sin(x) * sp.cos(x), sp.sin(2 * x), x)[0]
    assert not verify.equivalent(x**2 + 1, x**2, x)[0]
    assert "sign" in verify.diagnose(-sp.cos(x), sp.cos(x), x)


def test_bkt_monotone():
    p = 0.3
    assert learner.bkt_update(p, True) > p
    assert learner.bkt_update(p, False) < learner.bkt_update(p, True)


@pytest.mark.parametrize("bad", ["__import__('os')", "x.__class__", "open('f')", "a" * 300, "lambda: 1"])
def test_parser_rejects_unsafe_input(bad):
    with pytest.raises(parsing.ParseError):
        parsing.parse_math(bad)


def test_practice_flow_updates_mastery():
    st = engine.new_session()
    r = engine.respond("practice", st, random.Random(0))
    assert "exercise" in r and st["pending"]
    skill = st["pending"]["skill"]
    before = st["mastery"][skill]
    sol = engine._solution_for(st["pending"])
    ans = sp.latex(sol.answer)  # noqa: F841 - latex is for display; use the sympy string to answer
    r = engine.respond(str(sol.answer).replace("**", "^"), st)
    assert r["text"].startswith("Correct")
    assert st["mastery"][skill] > before


def test_http_endpoints():
    client = app.test_client()
    assert client.get("/health").json["status"] == "ok"
    r = client.post("/api/chat", json={"message": "derivative of x^3"})
    assert r.status_code == 200 and r.json["solution"]["verified"]
    assert client.get("/").status_code == 200


def test_arabic_interface_translates_steps_and_messages():
    st = engine.new_session("ar")
    r = engine.respond("غاية (x^2-1)/(x-1) عندما x -> 1", st, lang="ar")
    assert r["text"].startswith("لنحسب")
    assert any("نحلّل" in s["text"] for s in r["solution"]["steps"])
    assert r["solution"]["answer"] == "2"


def test_solution_comes_with_animated_gif():
    import base64
    import io

    from PIL import Image

    st = engine.new_session()
    r = engine.respond("derivative of x^2 sin(x)", st, lang="en")
    data = base64.b64decode(r["solution"]["gif"].split(",", 1)[1])
    im = Image.open(io.BytesIO(data))
    assert im.format == "GIF" and im.n_frames == len(r["solution"]["steps"]) + 1


def test_http_language_switch():
    client = app.test_client()
    r = client.post("/api/chat", json={"message": "مشتقة x^3", "lang": "ar"})
    assert r.json["text"].startswith("إليك المشتقة")
    r = client.post("/api/chat", json={"message": "derivative of x^3", "lang": "en"})
    assert r.json["text"].startswith("Here is the derivative")
