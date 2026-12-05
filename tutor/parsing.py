"""Safe parsing of user mathematics and recognition of the user's intent."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

MAX_INPUT_LEN = 200
TRANSFORMS = standard_transformations + (implicit_multiplication_application, convert_xor)

x, y, t = sp.symbols("x y t")
LOCALS = {
    "x": x, "y": y, "t": t,
    "e": sp.E, "E": sp.E, "pi": sp.pi, "inf": sp.oo, "oo": sp.oo, "infinity": sp.oo,
    "ln": sp.log, "log": sp.log, "exp": sp.exp, "sqrt": sp.sqrt,
    "sin": sp.sin, "cos": sp.cos, "tan": sp.tan, "sec": sp.sec, "csc": sp.csc, "cot": sp.cot,
    "asin": sp.asin, "acos": sp.acos, "atan": sp.atan, "arcsin": sp.asin, "arccos": sp.acos,
    "arctan": sp.atan, "sinh": sp.sinh, "cosh": sp.cosh, "tanh": sp.tanh, "abs": sp.Abs,
}
_ALLOWED = re.compile(r"^[0-9a-zA-Z\s\+\-\*/\^\(\)\.,=πθ]*$")
_WORDS = re.compile(r"[a-zA-Z]+")


class ParseError(ValueError):
    """Raised when a user expression cannot be parsed safely."""


def _normalise(text: str) -> str:
    s = text.strip()
    s = s.replace("×", "*").replace("÷", "/").replace("−", "-").replace("π", "pi").replace("√", "sqrt")
    s = s.replace("²", "^2").replace("³", "^3")
    return s


def parse_math(text: str) -> sp.Expr:
    """Parse an expression from a whitelisted character set and vocabulary."""
    s = _normalise(text)
    if not s:
        raise ParseError("empty expression")
    if len(s) > MAX_INPUT_LEN:
        raise ParseError("expression too long")
    if not _ALLOWED.match(s) or "__" in s:
        raise ParseError("unsupported characters")
    for word in _WORDS.findall(s):
        # every alphabetic token must be a known name or a run of single variables (e.g. 'xy')
        if word not in LOCALS and not all(ch in "xyt" for ch in word):
            raise ParseError(f"unknown name '{word}'")
    try:
        expr = parse_expr(s, local_dict=LOCALS, global_dict={"__builtins__": {}, **_SAFE_GLOBALS},
                          transformations=TRANSFORMS, evaluate=True)
    except Exception as exc:  # noqa: BLE001 - any parser failure is a user error
        raise ParseError("could not read the expression") from exc
    if not isinstance(expr, sp.Basic):
        raise ParseError("not a mathematical expression")
    return sp.sympify(expr)


_SAFE_GLOBALS = {
    "Integer": sp.Integer, "Float": sp.Float, "Rational": sp.Rational, "Symbol": sp.Symbol,
    "Function": sp.Function,
}


def main_variable(expr: sp.Expr) -> sp.Symbol:
    syms = sorted(expr.free_symbols, key=lambda s: s.name)
    if not syms:
        return x
    return x if x in syms else syms[0]


# --------------------------------------------------------------------- intents
INTENT_KEYWORDS = {
    "derivative": [r"\bderiv", r"\bdifferentiat", r"\bd/d[xyt]", r"\bslope of", r"مشتق", r"اشتق", r"تفاضل"],
    "limit": [r"\blim(it)?\b", r"\bapproach", r"->", r"→", r"غاية", r"نهاية", r"يقترب", r"تؤول"],
    "integral": [r"\bintegra", r"\bantideriv", r"\barea under", r"∫", r"تكامل", r"مساحة تحت"],
    "solve": [r"\bsolve\b", r"\broots?\b", r"\bzeros? of\b", r"حل\b", r"جذور", r"أوجد قيمة"],
    "plot": [r"\bplot\b", r"\bgraph\b", r"\bdraw\b", r"\bsketch\b", r"ارسم", r"رسم بياني"],
    "practice": [r"\bpractice\b", r"\bexercise\b", r"\bquiz\b", r"\btest me\b", r"\bgive me a (problem|question)",
                 r"تمرين", r"تمارين", r"اختبرني", r"سؤال"],
    "progress": [r"\bprogress\b", r"\bmastery\b", r"\bhow am i doing\b", r"\bmy level\b", r"تقدمي", r"مستواي"],
    "help": [r"\bhelp\b", r"\bwhat can you do\b", r"مساعدة", r"ماذا تستطيع"],
    "greeting": [r"^\s*(hi|hello|hey|good (morning|evening))\b", r"^\s*(مرحبا|السلام عليكم|اهلا|أهلا)"],
    "name": [r"\bmy name is\b", r"\bi am called\b", r"\bcall me\b", r"اسمي"],
}

# Phrases that introduce the mathematical payload; removed before parsing.
_STRIP = [
    r"what is", r"what's", r"find", r"compute", r"calculate", r"evaluate", r"please", r"can you", r"the",
    r"derivative of", r"derivative", r"differentiate", r"d/d[xyt]", r"with respect to [xyt]", r"wrt [xyt]",
    r"limit of", r"limit", r"lim", r"integral of", r"integrate", r"integral", r"antiderivative of",
    r"area under", r"solve for [xyt]", r"solve", r"roots of", r"zeros of", r"plot", r"graph of", r"graph",
    r"draw", r"sketch", r"of", r"for", r"me", r"dx", r"\?",
    r"أوجد", r"احسب", r"مشتقة", r"المشتقة", r"اشتق", r"تفاضل", r"غاية", r"نهاية", r"تكامل", r"حل المعادلة",
    r"حل", r"ارسم", r"الدالة", r"المعادلة", r"لـ", r"ل ",
]


@dataclass
class Intent:
    name: str
    scores: dict = field(default_factory=dict)


def classify_intent(message: str) -> Intent:
    """Score every intent by matching weighted keyword patterns (Section 3.2 of the paper)."""
    text = message.lower()
    scores = {}
    for intent, patterns in INTENT_KEYWORDS.items():
        scores[intent] = sum(1 for p in patterns if re.search(p, text))
    # a "to/->" construction or "as x" phrase is strong evidence for a limit
    if re.search(r"\bas\s+[xyt]\s*(->|→|to|approaches|goes to|tends? to)", text) or re.search(r"[xyt]\s*(->|→)", text):
        scores["limit"] += 2
    if re.search(r"\bfrom\s+\S+\s+to\s+\S+", text) or re.search(r"من\s+\S+\s+إلى", text):
        scores["integral"] += 1
        scores["limit"] = max(0, scores["limit"] - 1)
    best = max(scores, key=lambda k: scores[k])
    if scores[best] == 0:
        if "=" in text:
            return Intent("solve", scores)
        try:
            parse_math(text)
            return Intent("expression", scores)
        except ParseError:
            return Intent("unknown", scores)
    return Intent(best, scores)


_ARABIC_WORD = re.compile(r"[\u0600-\u06FF]+")


def _drop_unknown_words(s: str) -> str:
    """Remove natural-language words that are not mathematical names (math-span extraction)."""
    def keep(m):
        w = m.group(0)
        return w if (w in LOCALS or all(ch in "xyt" for ch in w)) else " "
    s = _ARABIC_WORD.sub(" ", s)
    s = s.replace("∫", " ").replace("?", " ").replace("؟", " ")
    s = re.sub(r"[A-Za-z]{2,}", keep, s)
    # stray single-letter English words ("I", "a") are not variables of this tutor
    return re.sub(r"(?<![A-Za-z0-9_])[a-df-su-wzA-DF-Z](?![A-Za-z0-9_(])", " ", s)


def strip_command_words(message: str) -> str:
    s = " " + message.strip() + " "
    for pat in _STRIP:
        s = re.sub(r"(?i)(?<![a-z])" + pat + r"(?![a-z])", " ", s)
    s = _drop_unknown_words(s)
    return re.sub(r"\s+", " ", s).strip(" :,.")


_LIMIT_RE = re.compile(
    r"(?i)(?:as\s+)?([xyt])\s*(?:->|→|approaches|goes to|tends? to|to|يؤول إلى|يقترب من)\s*([^\s,]+?)([+-])?(?:\s|$|,)"
)


_LIMIT_ARROW_RE = re.compile(r"(?i)(?:as\s+)?([xyt])\s*(?:->|→)\s*([^\s,]+?)([+-])?(?:\s|$|,)")


def extract_limit(message: str):
    """Return (expression, variable, point, direction) for a limit request."""
    m = _LIMIT_ARROW_RE.search(message) or _LIMIT_RE.search(message)
    if not m:
        raise ParseError("Tell me where the variable goes, e.g. 'limit of sin(x)/x as x -> 0'.")
    var = sp.Symbol(m.group(1))
    raw_point = m.group(2)
    direction = m.group(3) or ""
    if raw_point.endswith(("+", "-")) and raw_point not in ("+", "-"):
        direction, raw_point = raw_point[-1], raw_point[:-1]
    point = parse_math(raw_point)
    body = message[: m.start()] + " " + message[m.end():]
    body = re.sub(r"(?i)\bas\b", " ", body)
    expr = parse_math(strip_command_words(body))
    return expr, var, point, direction


_BOUNDS_RE = re.compile(r"(?i)\bfrom\s+([^\s]+)\s+to\s+([^\s]+)|من\s+([^\s]+)\s+إلى\s+([^\s]+)")


def extract_integral(message: str):
    """Return (integrand, variable, lower, upper) where bounds may be None."""
    m = _BOUNDS_RE.search(message)
    lower = upper = None
    body = message
    if m:
        lo = m.group(1) or m.group(3)
        hi = m.group(2) or m.group(4)
        lower, upper = parse_math(lo), parse_math(hi)
        body = message[: m.start()] + " " + message[m.end():]
    expr = parse_math(strip_command_words(body))
    return expr, main_variable(expr), lower, upper


def extract_equation(message: str):
    body = strip_command_words(message)
    if "=" in body:
        left, right = body.split("=", 1)
        lhs, rhs = parse_math(left), parse_math(right)
    else:
        lhs, rhs = parse_math(body), sp.Integer(0)
    eq = sp.Eq(lhs, rhs, evaluate=False)
    var = main_variable(lhs - rhs)
    return eq, var


def extract_expression(message: str):
    expr = parse_math(strip_command_words(message))
    return expr, main_variable(expr)


def extract_name(message: str) -> str | None:
    m = re.search(r"(?i)(?:my name is|i am called|call me|اسمي)\s+([^\s,.!]+)", message)
    return m.group(1).strip()[:30] if m else None
