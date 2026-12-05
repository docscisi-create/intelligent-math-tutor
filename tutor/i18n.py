"""English/Arabic texts of the tutor (interface language chosen by the learner)."""
from __future__ import annotations

import re

LANGS = ("en", "ar")

# ------------------------------------------------------------ step explanations
STEP_AR = {
    # derivatives
    "Sum rule: differentiate term by term.": "قاعدة المجموع: نشتق كل حدّ على حدة.",
    "Constant multiple rule: keep the constant and differentiate the rest.": "قاعدة الثابت المضروب: نُبقي الثابت ونشتق الباقي.",
    "Quotient rule: (u/v)' = (u'v − uv')/v².": "قاعدة القسمة: (u/v)' = (u'v − uv')/v².",
    "Product rule: (uv)' = u'v + uv'.": "قاعدة الضرب: (uv)' = u'v + uv'.",
    "Power rule: d/dx xⁿ = n·xⁿ⁻¹.": "قاعدة القوة: مشتقة xⁿ تساوي n·xⁿ⁻¹.",
    "Power rule with the chain rule: n·g(x)ⁿ⁻¹·g'(x).": "قاعدة القوة مع قاعدة السلسلة: n·g(x)ⁿ⁻¹·g'(x).",
    "Exponential rule: d/dx aᵍ⁽ˣ⁾ = aᵍ⁽ˣ⁾·ln(a)·g'(x).": "قاعدة الدالة الأسية: مشتقة aᵍ⁽ˣ⁾ تساوي aᵍ⁽ˣ⁾·ln(a)·g'(x).",
    "Logarithmic differentiation: write f = e^{g·ln(base)} and differentiate.": "الاشتقاق اللوغاريتمي: نكتب الدالة بالصورة e^{g·ln(الأساس)} ثم نشتق.",
    "Chain rule: d/dx f(g(x)) = f'(g(x))·g'(x).": "قاعدة السلسلة: مشتقة f(g(x)) تساوي f'(g(x))·g'(x).",
    "Differentiate with the general CAS rule.": "نشتق باستخدام القاعدة العامة لنظام الجبر الحاسوبي.",
    "Simplify the result.": "نبسّط الناتج.",
    # limits
    "The one-sided limits differ, so the two-sided limit does not exist.": "الغايتان من اليمين ومن اليسار مختلفتان، لذا الغاية غير موجودة.",
    "The function is continuous at the point, so substitute directly.": "الدالة متصلة عند النقطة، لذا نعوّض مباشرة.",
    "Direct substitution gives the indeterminate form 0/0.": "التعويض المباشر يعطي صيغة غير معيّنة 0/0.",
    "Factor and cancel the common factor, then substitute.": "نحلّل ونختصر العامل المشترك ثم نعوّض.",
    "Apply L'Hôpital's rule: differentiate numerator and denominator.": "نطبّق قاعدة لوبيتال: نشتق البسط والمقام.",
    "Substitute into the new quotient.": "نعوّض في الكسر الجديد.",
    "The denominator tends to 0 while the numerator does not: the function grows without bound.": "المقام يؤول إلى الصفر والبسط لا يؤول إليه: الدالة تكبر بلا حدود.",
    "Rational function at infinity: compare the degrees of numerator and denominator.": "دالة نسبية عند اللانهاية: نقارن درجتي البسط والمقام.",
    "The denominator has the higher degree, so the limit is 0.": "درجة المقام أكبر، لذا الغاية تساوي صفراً.",
    "Equal degrees: the limit is the ratio of leading coefficients.": "الدرجتان متساويتان: الغاية هي نسبة المعاملين الرئيسيين.",
    "The numerator has the higher degree, so the quotient grows without bound; its sign follows the leading terms.":
        "درجة البسط أكبر، لذا يكبر الكسر بلا حدود، وإشارته تتبع الحدّين الرئيسيين.",
    "Evaluate with the CAS limit algorithm (Gruntz).": "نحسب الغاية بخوارزمية نظام الجبر الحاسوبي (Gruntz).",
    # integrals
    "Antiderivative (add the constant of integration C).": "الدالة الأصلية (نضيف ثابت التكامل C).",
    "Fundamental Theorem of Calculus: evaluate F(b) − F(a).": "المبرهنة الأساسية للتفاضل والتكامل: نحسب F(b) − F(a).",
    "Integral of a constant.": "تكامل ثابت.",
    "Pull the constant factor out of the integral.": "نُخرج العامل الثابت خارج التكامل.",
    "Power rule: ∫xⁿdx = xⁿ⁺¹/(n+1).": "قاعدة القوة: ∫xⁿdx = xⁿ⁺¹/(n+1).",
    "Integrate term by term.": "نكامل كل حدّ على حدة.",
    "Substitution u = g(x).": "التكامل بالتعويض u = g(x).",
    "Integration by parts: ∫u dv = uv − ∫v du.": "التكامل بالتجزئة: ∫u dv = uv − ∫v du.",
    "Integration by parts (cyclic).": "التكامل بالتجزئة (دوري).",
    "Exponential rule.": "قاعدة الدالة الأسية.",
    "Arctangent rule.": "قاعدة الظل العكسي.",
    "Arcsine rule.": "قاعدة الجيب العكسي.",
    "Rewrite the integrand.": "نعيد كتابة الدالة المكاملة.",
    "Standard trigonometric integral.": "تكامل مثلثي قياسي.",
    "Piecewise integration.": "تكامل دالة متعددة التعريف.",
    "Choose a solution method.": "نختار طريقة الحل.",
    # equations
    "Move every term to one side.": "ننقل جميع الحدود إلى طرف واحد.",
    "Quadratic equation: compute the discriminant Δ = b² − 4ac.": "معادلة تربيعية: نحسب المميّز Δ = b² − 4ac.",
    "Apply the quadratic formula.": "نطبّق القانون العام.",
    "Factor the polynomial and set each factor to zero.": "نحلّل كثيرة الحدود ونساوي كل عامل بالصفر.",
    "Solutions.": "الحلول.",
    "Solution set.": "مجموعة الحل.",
}

_FUNC_AR = {"sin": "الجيب", "cos": "جيب التمام", "tan": "الظل", "exp": "الدالة الأسية", "log": "اللوغاريتم الطبيعي",
            "asin": "الجيب العكسي", "acos": "جيب التمام العكسي", "atan": "الظل العكسي", "sec": "القاطع",
            "csc": "قاطع التمام", "cot": "ظل التمام", "sinh": "الجيب الزائدي", "cosh": "جيب التمام الزائدي"}


def step_text(text: str, lang: str) -> str:
    if lang != "ar":
        return text
    if text in STEP_AR:
        return STEP_AR[text]
    m = re.fullmatch(r"Standard derivative of (\w+)\.", text)
    if m:
        return f"مشتقة {_FUNC_AR.get(m.group(1), m.group(1))} القياسية."
    m = re.fullmatch(r"Derivative number (\d+)\.", text)
    if m:
        return f"المشتقة رقم {m.group(1)}."
    return text


# ------------------------------------------------------------- tutor messages
MSG = {
    "empty": {"en": "Please type a question.", "ar": "اكتب سؤالك من فضلك."},
    "hello": {"en": "Hello{name}! ", "ar": "مرحباً{name}! "},
    "nice": {"en": "Nice to meet you, {name}! What would you like to study today?",
             "ar": "تشرّفت بمعرفتك يا {name}! ماذا تحب أن تدرس اليوم؟"},
    "deriv": {"en": "Here is the derivative{name}, step by step:", "ar": "إليك المشتقة{name} خطوة بخطوة:"},
    "limit": {"en": "Let's evaluate the limit step by step:", "ar": "لنحسب الغاية خطوة بخطوة:"},
    "integral": {"en": "Integration, step by step:", "ar": "التكامل خطوة بخطوة:"},
    "solve": {"en": "Solving the equation step by step:", "ar": "حل المعادلة خطوة بخطوة:"},
    "graph": {"en": "Graph of $${tex}$$ — ask for its derivative, a limit or an integral next.",
              "ar": "رسم الدالة $${tex}$$ — اطلب مشتقتها أو غايتها أو تكاملها."},
    "parse": {"en": "I could not read that expression ({err}). Example: *derivative of x^2 + 2x*.",
              "ar": "لم أستطع قراءة التعبير ({err}). مثال: *مشتقة x^2 + 2x*."},
    "timeout": {"en": "That computation is taking too long. Try a simpler expression.",
                "ar": "استغرق الحساب وقتاً طويلاً. جرّب تعبيراً أبسط."},
    "fail": {"en": "Sorry, I could not solve that one. Please check the expression and try again.",
             "ar": "عذراً، لم أستطع حل هذا السؤال. تحقّق من التعبير وحاول مرة أخرى."},
    "unknown": {"en": "I did not understand. ", "ar": "لم أفهم طلبك. "},
    "all_mastered": {"en": "You have mastered every skill in this unit. Excellent work!",
                     "ar": "لقد أتقنت جميع مهارات هذه الوحدة. عمل ممتاز!"},
    "exercise": {"en": "Exercise — **{skill}** (level {level}). Type your answer, or **hint** / **solution**.",
                 "ar": "تمرين — **{skill}** (المستوى {level}). اكتب إجابتك، أو اكتب **تلميح** أو **الحل**."},
    "hint": {"en": "Hint:", "ar": "تلميح:"},
    "worked": {"en": "Here is the worked solution. Type **practice** for another exercise.",
               "ar": "إليك الحل كاملاً. اكتب **تمرين** لتمرين جديد."},
    "bad_answer": {"en": "I could not read your answer ({err}).", "ar": "لم أستطع قراءة إجابتك ({err})."},
    "correct": {"en": "Correct{name}! ✅ (checked {method}).{note} Mastery of *{skill}*: {m}. Type **practice** to continue.",
                "ar": "إجابة صحيحة{name}! ✅ (تحقّق {method}).{note} إتقانك لمهارة *{skill}*: {m}. اكتب **تمرين** للمتابعة."},
    "hint_note": {"en": " Because a hint was used, this counts as partial evidence of mastery.",
                  "ar": " لأنك استخدمت تلميحاً، تُحسب هذه الإجابة دليلاً جزئياً على الإتقان."},
    "wrong": {"en": "Not quite. {tip} Mastery: {m}.", "ar": "ليست صحيحة تماماً. {tip} الإتقان: {m}."},
    "try_hint": {"en": "Try again, or type **hint**.", "ar": "حاول مرة أخرى، أو اكتب **تلميح**."},
    "progress": {"en": "Your estimated mastery{name} (Bayesian Knowledge Tracing):",
                 "ar": "تقدير إتقانك{name} (تتبّع المعرفة البايزي):"},
    "method_symbolic": {"en": "symbolically", "ar": "جبرياً"},
    "method_numeric": {"en": "numerically", "ar": "عددياً"},
    "help": {
        "en": ("I can explain, step by step:\n"
               "• derivatives — *derivative of x^2 sin(x)*\n"
               "• limits — *limit of (x^2-1)/(x-1) as x -> 1*\n"
               "• integrals — *integrate x e^x* or *integral of x^2 from 0 to 3*\n"
               "• equations — *solve x^2 - 5x + 6 = 0*\n"
               "• graphs — *plot sin(x)/x*\n"
               "Each solution comes with an animated step-by-step GIF. Type **practice** for an adaptive exercise, "
               "**hint** or **solution** during an exercise, and **progress** to see your mastery."),
        "ar": ("أستطيع أن أشرح لك خطوة بخطوة:\n"
               "• المشتقات — *مشتقة x^2 sin(x)*\n"
               "• الغايات — *غاية (x^2-1)/(x-1) عندما x -> 1*\n"
               "• التكاملات — *تكامل x e^x* أو *تكامل x^2 من 0 إلى 3*\n"
               "• المعادلات — *حل x^2 - 5x + 6 = 0*\n"
               "• الرسوم — *ارسم sin(x)/x*\n"
               "كل حل يأتي مع صورة GIF متحركة تشرح الخطوات. اكتب **تمرين** لتمرين تكيّفي، و**تلميح** أو **الحل** "
               "أثناء التمرين، و**تقدمي** لمعرفة مستوى إتقانك."),
    },
    # diagnosis
    "diag_sign": {"en": "Your answer has the opposite sign. Check the sign of each term.",
                  "ar": "إشارة إجابتك معكوسة. تحقّق من إشارة كل حدّ."},
    "diag_factor": {"en": "Your answer is off by a constant factor ({r}). Check coefficients and the chain rule.",
                    "ar": "إجابتك تختلف بمعامل ثابت ({r}). تحقّق من المعاملات ومن قاعدة السلسلة."},
    "diag_const": {"en": "Your answer differs by a constant. Check constant terms.",
                   "ar": "إجابتك تختلف بمقدار ثابت. تحقّق من الحدود الثابتة."},
    "diag_limit": {"en": "Check whether direct substitution is allowed, then substitute carefully.",
                   "ar": "تحقّق أولاً من جواز التعويض المباشر، ثم عوّض بعناية."},
}

SKILL_AR = {
    "Limits by substitution": "الغايات بالتعويض المباشر",
    "Limits of indeterminate forms": "غايات الصيغ غير المعيّنة",
    "Power and sum rules": "قاعدتا القوة والمجموع",
    "Product and quotient rules": "قاعدتا الضرب والقسمة",
    "Chain rule": "قاعدة السلسلة",
    "Basic antiderivatives": "الدوال الأصلية الأساسية",
    "Integration by substitution": "التكامل بالتعويض",
}

PLOT = {
    "fd": {"en": "Function and its derivative", "ar": "الدالة ومشتقتها"},
    "lim": {"en": "Behaviour near the limit point", "ar": "سلوك الدالة قرب نقطة الغاية"},
    "area": {"en": "Area under the curve", "ar": "المساحة تحت المنحنى"},
    "graph": {"en": "Graph of f({v})", "ar": "رسم الدالة f({v})"},
    "roots": {"en": "Roots are where the graph crosses zero", "ar": "الجذور هي نقاط تقاطع المنحنى مع محور x"},
    "area_leg": {"en": "signed area", "ar": "المساحة"},
    "roots_leg": {"en": "roots", "ar": "الجذور"},
    "limit_leg": {"en": "limit", "ar": "الغاية"},
}

GIF = {
    "title": {"en": "Step-by-step solution", "ar": "الحل خطوة بخطوة"},
    "step": {"en": "Step {i} of {n}", "ar": "الخطوة {i} من {n}"},
    "answer": {"en": "Final answer", "ar": "الجواب النهائي"},
    "verified": {"en": "Verified by an independent CAS check", "ar": "تم التحقق منه بحساب جبري مستقل"},
    "unverified": {"en": "Steps differ from the CAS result", "ar": "الخطوات تختلف عن نتيجة الحساب الجبري"},
    "problem": {"en": "Problem", "ar": "المسألة"},
    "credit": {"en": "Intelligent Math Tutor 2026", "ar": "المدرّس الذكي للرياضيات 2026"},
}


def t(table: dict, key: str, lang: str, **kw) -> str:
    entry = table[key]
    return entry.get(lang, entry["en"]).format(**kw)


def m(key: str, lang: str, **kw) -> str:
    return t(MSG, key, lang, **kw)


def skill(label: str, lang: str) -> str:
    return SKILL_AR.get(label, label) if lang == "ar" else label


def norm_lang(value) -> str:
    return value if value in LANGS else "en"
