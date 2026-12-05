"""Animated step-by-step explanation (GIF), one frame per solution step.

Frames are drawn with Matplotlib's mathtext (no LaTeX installation needed) and the bundled
DejaVu Sans font, which contains Arabic glyphs. Matplotlib 3.11+ shapes Arabic and lays it out
right-to-left natively; with older versions arabic-reshaper and python-bidi are used if installed.
"""
from __future__ import annotations

import base64
import io
import re
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image  # noqa: E402

from . import i18n  # noqa: E402

try:  # Arabic shaping (optional dependency, listed in requirements.txt)
    import arabic_reshaper
    from bidi.algorithm import get_display
except ImportError:  # pragma: no cover
    arabic_reshaper = None

W, H, DPI = 9.6, 5.4, 100          # 960 x 540 px
INK, MUTED, ACCENT, OK, BAD = "#0f172a", "#64748b", "#1d4ed8", "#15803d", "#b91c1c"
STEP_MS, LAST_MS = 2600, 5000
MAX_STEPS = 12

plt.rcParams.update({"font.family": "DejaVu Sans", "mathtext.fontset": "dejavusans"})

_UNSUPPORTED = [(r"\Big", ""), (r"\big", ""), (r"\Bigg", ""), (r"\bigg", ""), (r"\displaystyle", ""),
                (r"\limits", ""), (r"\dfrac", r"\frac"), (r"\tfrac", r"\frac"), (r"\operatorname", r"\mathrm")]


_NATIVE_SHAPING = tuple(int(v) for v in matplotlib.__version__.split(".")[:2]) >= (3, 11)


def _ar(text: str) -> str:
    """Matplotlib >= 3.11 shapes Arabic and lays it out right-to-left itself; older versions need help."""
    if _NATIVE_SHAPING or arabic_reshaper is None or not re.search(r"[؀-ۿ]", text):
        return text
    return get_display(arabic_reshaper.reshape(text))


def _mathtext(tex: str) -> str:
    for a, b in _UNSUPPORTED:
        tex = tex.replace(a, b)
    return f"${tex}$"


def _fits(tex: str, size: int) -> bool:
    """Render the formula once off-screen; False if mathtext cannot parse it."""
    fig = plt.figure(figsize=(1, 1), dpi=DPI)
    try:
        fig.text(0, 0, _mathtext(tex), fontsize=size)
        fig.canvas.draw()
        return True
    except Exception:  # noqa: BLE001
        return False
    finally:
        plt.close(fig)


def _formula(fig, tex: str, y: float, size: int = 26, color: str = INK):
    if not tex:
        return
    for s in (size, size - 6, size - 10, 13):
        if _fits(tex, s):
            txt = fig.text(0.5, y, _mathtext(tex), ha="center", va="center", fontsize=s, color=color)
            fig.canvas.draw()
            bb = txt.get_window_extent()
            if bb.width <= W * DPI * 0.92:
                return
            txt.remove()
    if _fits(tex, 11):
        fig.text(0.5, y, _mathtext(tex), ha="center", va="center", fontsize=11, color=color)
        return
    # fall back to plain text when mathtext cannot render the expression
    fig.text(0.5, y, textwrap.shorten(tex, 110), ha="center", va="center", fontsize=12, color=color,
             family="DejaVu Sans Mono")


def _text_block(fig, text: str, y: float, lang: str, size: int = 17, color: str = INK, width: int = 70):
    lines = textwrap.wrap(text, width=width) or [""]
    x, ha = (0.94, "right") if lang == "ar" else (0.06, "left")
    for k, line in enumerate(lines[:3]):
        fig.text(x, y - k * 0.065, _ar(line), ha=ha, va="center", fontsize=size, color=color)


def _frame(problem_tex, step_text, step_tex, idx, total, lang, final=None, verified=True):
    fig = plt.figure(figsize=(W, H), dpi=DPI, facecolor="white")
    rtl = lang == "ar"
    # header band
    fig.patches.append(plt.Rectangle((0, 0.88), 1, 0.12, transform=fig.transFigure, color="#eef2ff", zorder=0))
    title = i18n.t(i18n.GIF, "title", lang)
    fig.text(0.94 if rtl else 0.06, 0.94, _ar(title), ha="right" if rtl else "left", va="center",
             fontsize=17, color=ACCENT, weight="bold")
    fig.text(0.06 if rtl else 0.94, 0.94, _ar(i18n.t(i18n.GIF, "credit", lang)), ha="left" if rtl else "right",
             va="center", fontsize=11, color=MUTED)
    # problem
    fig.text(0.94 if rtl else 0.06, 0.80, _ar(i18n.t(i18n.GIF, "problem", lang)), ha="right" if rtl else "left",
             va="center", fontsize=12, color=MUTED)
    _formula(fig, problem_tex, 0.71, size=22, color=INK)
    fig.lines.append(plt.Line2D([0.06, 0.94], [0.60, 0.60], transform=fig.transFigure, color="#e2e8f0", lw=1))
    if final is None:
        label = i18n.t(i18n.GIF, "step", lang, i=idx, n=total)
        fig.text(0.94 if rtl else 0.06, 0.53, _ar(label), ha="right" if rtl else "left", va="center",
                 fontsize=13, color=ACCENT, weight="bold")
        _text_block(fig, step_text, 0.45, lang)
        _formula(fig, step_tex, 0.22, size=26)
    else:
        fig.text(0.5, 0.52, _ar(i18n.t(i18n.GIF, "answer", lang)), ha="center", va="center", fontsize=16,
                 color=OK if verified else BAD, weight="bold")
        _formula(fig, final, 0.35, size=30, color=OK if verified else BAD)
        msg = i18n.t(i18n.GIF, "verified" if verified else "unverified", lang)
        fig.text(0.5, 0.18, _ar(("✓ " if verified else "! ") + msg), ha="center", va="center", fontsize=13,
                 color=OK if verified else BAD)
    # progress dots
    n = total + 1
    for k in range(n):
        cx = 0.5 + (k - (n - 1) / 2) * 0.03
        cx = 1 - cx if rtl else cx
        filled = (k < idx) if final is None else True
        fig.patches.append(plt.Circle((cx, 0.06), 0.006, transform=fig.transFigure,
                                      color=ACCENT if filled else "#cbd5e1"))
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=DPI, facecolor="white")
    plt.close(fig)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def solution_gif(solution: dict, lang: str = "en") -> bytes:
    """Build an animated GIF from a solution payload {'problem','answer','steps','verified'}."""
    steps = solution.get("steps", [])[:MAX_STEPS]
    frames = [_frame(solution.get("problem", ""), s["text"], s.get("latex", ""), i + 1, len(steps), lang)
              for i, s in enumerate(steps)]
    if solution.get("answer"):
        frames.append(_frame(solution.get("problem", ""), "", "", len(steps), len(steps), lang,
                             final=solution["answer"], verified=solution.get("verified", True)))
    if not frames:
        return b""
    pal = [f.quantize(colors=64, method=Image.Quantize.MEDIANCUT) for f in frames]
    out = io.BytesIO()
    durations = [STEP_MS] * (len(pal) - 1) + [LAST_MS]
    pal[0].save(out, format="GIF", save_all=True, append_images=pal[1:], duration=durations, loop=0,
                optimize=True, disposal=1)
    return out.getvalue()


def as_data_uri(gif_bytes: bytes) -> str:
    return "data:image/gif;base64," + base64.b64encode(gif_bytes).decode("ascii")
