const UI = {
  en: {
    title: "Intelligent Math Tutor", subtitle: "Step-by-step calculus with verified answers",
    reset: "New session", send: "Send", placeholder: "Ask a calculus question, or type 'practice'…",
    mastery: "Your mastery", masteryNote: "Estimated with Bayesian Knowledge Tracing. Solve exercises to update it.",
    tips: "Tips", tip1: "Use ^ for powers and sqrt(), ln(), e^x.", tip2: "During an exercise type hint or solution.",
    tip3: "Every answer is cross-checked by an independent CAS computation.",
    tip4: "Each solution includes an animated GIF you can download.",
    version: "Version 2026",
    credits: "Developed by Asst. Prof. Dr. Ahmed Shawki Jaber and Asst. Prof. Yasmin Makki Mohialden",
    uni: "Mustansiriyah University · College of Science",
    thinking: "Thinking…", offline: "Connection problem — please try again.",
    gifTitle: "Animated step-by-step explanation", download: "Download GIF",
    showSteps: "Show the steps as text", verified: "✓ verified by an independent CAS check",
    unverified: "steps differ from the CAS result",
    welcome: "Hello! I am your calculus tutor. Ask me for a derivative, a limit, an integral or an equation — or type **practice** for an adaptive exercise. Every solution is explained step by step with an animated GIF.",
    chips: ["derivative of x^2 sin(x)", "limit of (x^2-1)/(x-1) as x -> 1", "integral of x^2 from 0 to 3",
            "solve x^2 - 5x + 6 = 0", "practice", "progress"],
  },
  ar: {
    title: "المدرّس الذكي للرياضيات", subtitle: "التفاضل والتكامل خطوة بخطوة مع إجابات متحقَّق منها",
    reset: "جلسة جديدة", send: "إرسال", placeholder: "اكتب سؤالاً في التفاضل والتكامل، أو اكتب «تمرين»…",
    mastery: "مستوى إتقانك", masteryNote: "يُقدَّر بتتبّع المعرفة البايزي، ويتحدّث كلما حللت تمريناً.",
    tips: "إرشادات", tip1: "استخدم ^ للأس، و sqrt() و ln() و e^x.", tip2: "أثناء التمرين اكتب «تلميح» أو «الحل».",
    tip3: "كل إجابة يُتحقَّق منها بحساب جبري مستقل.", tip4: "كل حل يأتي مع صورة GIF متحركة يمكنك تنزيلها.",
    version: "الإصدار 2026",
    credits: "القائمون عليه: أ.م.د. أحمد شوقي جابر و أ.م. ياسمين مكي محي الدين",
    uni: "الجامعة المستنصرية · كلية العلوم",
    thinking: "جارٍ التفكير…", offline: "مشكلة في الاتصال — حاول مرة أخرى.",
    gifTitle: "شرح متحرك خطوة بخطوة", download: "تنزيل الصورة المتحركة",
    showSteps: "عرض الخطوات نصّاً", verified: "✓ تم التحقق منه بحساب جبري مستقل",
    unverified: "الخطوات تختلف عن نتيجة الحساب الجبري",
    welcome: "مرحباً! أنا مدرّسك في التفاضل والتكامل. اسألني عن مشتقة أو غاية أو تكامل أو معادلة — أو اكتب **تمرين** لتمرين يناسب مستواك. كل حل يُشرح خطوة بخطوة بصورة GIF متحركة.",
    chips: ["مشتقة x^2 sin(x)", "غاية (x^2-1)/(x-1) عندما x -> 1", "تكامل x^2 من 0 إلى 3",
            "حل x^2 - 5x + 6 = 0", "تمرين", "تقدمي"],
  },
};

const log = document.getElementById("log");
const form = document.getElementById("form");
const input = document.getElementById("msg");
let lang = initialLang();

function initialLang() {
  try { const saved = localStorage.getItem("mt-lang"); if (saved === "en" || saved === "ar") return saved; } catch (e) {}
  return (navigator.language || "en").toLowerCase().startsWith("ar") ? "ar" : "en";
}

function applyLang(l) {
  lang = l;
  try { localStorage.setItem("mt-lang", l); } catch (e) {}
  const T = UI[l];
  document.documentElement.lang = l;
  document.documentElement.dir = l === "ar" ? "rtl" : "ltr";
  document.title = `${T.title} 2026`;
  document.querySelectorAll("[data-i18n]").forEach(el => { el.textContent = T[el.dataset.i18n]; });
  document.querySelectorAll(".lang button").forEach(b => b.classList.toggle("on", b.dataset.lang === l));
  input.placeholder = T.placeholder;
  const chips = document.getElementById("chips");
  chips.innerHTML = "";
  T.chips.forEach(c => { const b = document.createElement("button"); b.type = "button"; b.textContent = c; b.dir = "auto"; chips.appendChild(b); });
}

function esc(s) { return s.replace(/[&<>]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c])); }

function md(text) {
  let h = esc(text);
  h = h.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/\*(.+?)\*/g, "<i>$1</i>").replace(/\n/g, "<br>");
  return h.replace(/\$\$(.+?)\$\$/g, (_, tex) => `<span class="tex" dir="ltr" data-tex="${tex.replace(/"/g, "&quot;")}"></span>`);
}

function tex(el, latex, display = false) {
  el.setAttribute("dir", "ltr");
  try { katex.render(latex, el, { throwOnError: false, displayMode: display }); }
  catch (e) { el.textContent = latex; }
}

function renderTex(root) {
  root.querySelectorAll(".tex").forEach(el => tex(el, el.dataset.tex.replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">")));
}

function add(role, html) {
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.innerHTML = html;
  log.appendChild(div);
  log.scrollTop = log.scrollHeight;
  return div;
}

function renderMastery(list) {
  const box = document.getElementById("mastery");
  box.innerHTML = "";
  list.forEach(m => {
    const pct = Math.round(m.p * 100);
    box.insertAdjacentHTML("beforeend",
      `<div class="bar"><span><b>${esc(m.skill)}</b><em>${pct}%</em></span>
       <div class="track"><div class="fill ${m.mastered ? "done" : ""}" style="width:${pct}%"></div></div></div>`);
  });
}

function stepsList(steps) {
  const ol = document.createElement("ol");
  ol.className = "steps";
  steps.forEach(st => {
    const li = document.createElement("li");
    li.innerHTML = `<span dir="auto">${esc(st.text)}</span>`;
    if (st.latex) { const t = document.createElement("div"); li.appendChild(t); tex(t, st.latex, true); }
    ol.appendChild(li);
  });
  return ol;
}

function renderReply(r) {
  const T = UI[lang];
  const div = add("bot", `<div dir="auto">${md(r.text || "")}</div>`);
  if (r.exercise) {
    const ex = document.createElement("div"); ex.className = "exercise"; div.appendChild(ex); tex(ex, r.exercise.latex, true);
  }
  if (r.solution) {
    const s = r.solution;
    if (s.gif) {
      const fig = document.createElement("figure"); fig.className = "gif";
      fig.innerHTML = `<figcaption>${T.gifTitle}</figcaption><img alt="${T.gifTitle}" src="${s.gif}">
        <a class="ghost small" download="step-by-step-solution.gif" href="${s.gif}">${T.download}</a>`;
      div.appendChild(fig);
      const det = document.createElement("details");
      det.innerHTML = `<summary>${T.showSteps}</summary>`;
      det.appendChild(stepsList(s.steps));
      div.appendChild(det);
    } else {
      if (s.problem) { const p = document.createElement("div"); p.className = "exercise"; div.appendChild(p); tex(p, s.problem, true); }
      div.appendChild(stepsList(s.steps));
    }
    if (s.answer) {
      const a = document.createElement("div"); a.className = "answer";
      const t = document.createElement("span"); a.appendChild(t); tex(t, s.answer, false);
      a.insertAdjacentHTML("beforeend", s.verified ? `<span class="badge">${T.verified}</span>`
                                                   : `<span class="badge warn">${T.unverified}</span>`);
      div.appendChild(a);
    }
  }
  if (r.plot) {
    const p = document.createElement("div"); p.className = "plot"; div.appendChild(p);
    Plotly.newPlot(p, r.plot.data, r.plot.layout, { responsive: true, displaylogo: false });
  }
  if (r.progress) renderMastery(r.progress);
  renderTex(div);
  log.scrollTop = log.scrollHeight;
}

async function post(message) {
  const res = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" },
                                         body: JSON.stringify({ message, lang }) });
  return res.json();
}

async function send(text) {
  if (!text.trim()) return;
  add("user", `<span dir="auto">${esc(text)}</span>`);
  input.value = "";
  const wait = add("bot", `<i>${UI[lang].thinking}</i>`);
  try { const data = await post(text); wait.remove(); renderReply(data); }
  catch (e) { wait.innerHTML = UI[lang].offline; }
}

form.addEventListener("submit", e => { e.preventDefault(); send(input.value); });
document.getElementById("chips").addEventListener("click", e => { if (e.target.tagName === "BUTTON") send(e.target.textContent); });
document.querySelectorAll(".lang button").forEach(b => b.addEventListener("click", async () => {
  applyLang(b.dataset.lang);
  const data = await post(lang === "ar" ? "تقدمي" : "progress");
  renderMastery(data.progress || []);
  renderReply({ text: UI[lang].welcome });
}));
document.getElementById("reset").addEventListener("click", async () => {
  await fetch("/api/reset", { method: "POST" }); log.innerHTML = ""; init();
});

async function init() {
  applyLang(lang);
  const data = await post(lang === "ar" ? "تقدمي" : "progress");
  renderMastery(data.progress || []);
  renderReply({ text: UI[lang].welcome });
}
window.addEventListener("load", init);
