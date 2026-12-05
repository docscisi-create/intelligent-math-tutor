const log = document.getElementById("log");
const form = document.getElementById("form");
const input = document.getElementById("msg");

function esc(s) { return s.replace(/[&<>]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c])); }

function md(text) {
  // minimal, safe markdown: escape first, then bold/italic/line breaks and $$latex$$
  let h = esc(text);
  h = h.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/\*(.+?)\*/g, "<i>$1</i>").replace(/\n/g, "<br>");
  return h.replace(/\$\$(.+?)\$\$/g, (_, tex) => `<span class="tex" data-tex="${tex.replace(/"/g, "&quot;")}"></span>`);
}

function tex(el, latex, display = false) {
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

function renderReply(r) {
  const div = add("bot", `<div>${md(r.text || "")}</div>`);
  if (r.exercise) {
    const ex = document.createElement("div");
    ex.className = "exercise";
    div.appendChild(ex); tex(ex, r.exercise.latex, true);
  }
  if (r.solution) {
    const s = r.solution;
    if (s.problem) { const p = document.createElement("div"); p.className = "exercise"; div.appendChild(p); tex(p, s.problem, true); }
    const ol = document.createElement("ol"); ol.className = "steps";
    s.steps.forEach(st => {
      const li = document.createElement("li");
      li.innerHTML = `<span>${esc(st.text)}</span>`;
      if (st.latex) { const t = document.createElement("div"); li.appendChild(t); tex(t, st.latex, true); }
      ol.appendChild(li);
    });
    div.appendChild(ol);
    if (s.answer) {
      const a = document.createElement("div"); a.className = "answer";
      const t = document.createElement("span"); a.appendChild(t); tex(t, s.answer, false);
      a.insertAdjacentHTML("beforeend", s.verified
        ? `<span class="badge">✓ verified by an independent CAS check</span>`
        : `<span class="badge warn">steps differ from the CAS result</span>`);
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

async function send(text) {
  if (!text.trim()) return;
  add("user", esc(text));
  input.value = "";
  const wait = add("bot", "<i>Thinking…</i>");
  try {
    const res = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: text }) });
    const data = await res.json();
    wait.remove();
    renderReply(data);
  } catch (e) {
    wait.innerHTML = "Connection problem — please try again.";
  }
}

form.addEventListener("submit", e => { e.preventDefault(); send(input.value); });
document.getElementById("chips").addEventListener("click", e => { if (e.target.tagName === "BUTTON") send(e.target.textContent); });
document.getElementById("reset").addEventListener("click", async () => {
  await fetch("/api/reset", { method: "POST" }); log.innerHTML = ""; init();
});

async function init() {
  const res = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: "progress" }) });
  const data = await res.json();
  renderMastery(data.progress || []);
  renderReply({ text: "Hello! I am your calculus tutor. Ask me for a derivative, a limit, an integral or an equation — or type **practice** for an adaptive exercise." });
}
window.addEventListener("load", init);
