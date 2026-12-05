"""End-to-end HTTP latency and the figures used in the paper."""
import json
import statistics as st
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from app import app

OUT = Path(__file__).resolve().parent.parent / "results"
QUERIES = ["derivative of x^2 sin(x)", "d/dx ln(x^2+1)", "differentiate e^(3x) cos(x)", "limit of (x^2-1)/(x-1) as x -> 1",
           "lim x->0 sin(x)/x", "limit of (3x^2+1)/(2x^2-5) as x -> oo", "integrate x e^x", "integral of x^2 from 0 to 3",
           "integrate 2x cos(x^2)", "solve x^2 - 5x + 6 = 0", "plot sin(x)/x", "مشتقة ln(x^2+1)"]

client = app.test_client()
lat = {}
for q in QUERIES:
    ms = []
    for _ in range(10):
        t0 = time.perf_counter()
        r = client.post("/api/chat", json={"message": q})
        ms.append((time.perf_counter() - t0) * 1000)
        assert r.status_code == 200
    lat[q] = ms
allms = [v for ms in lat.values() for v in ms]
res = json.loads((OUT / "results.json").read_text())
res["http_latency"] = {"requests": len(allms), "median_ms": round(st.median(allms), 1),
                       "p95_ms": round(float(np.percentile(allms, 95)), 1), "max_ms": round(max(allms), 1)}
(OUT / "results.json").write_text(json.dumps(res, indent=2))
print(res["http_latency"])

plt.rcParams.update({"font.family": "DejaVu Serif", "font.size": 10})
# Figure: learner simulation
items = np.load(OUT / "sim_items.npy")
fig, ax = plt.subplots(figsize=(6, 3.2))
bp = ax.boxplot(list(items), tick_labels=["Adaptive (ρ = 0.85)", "Fixed curriculum", "Random"], showfliers=False,
                patch_artist=True, medianprops=dict(color="black"))
for patch, c in zip(bp["boxes"], ["#2563eb", "#93c5fd", "#cbd5e1"]):
    patch.set_facecolor(c)
ax.set_ylabel("Practice items until all skills\ndeclared mastered")
ax.grid(axis="y", alpha=0.3)
fig.tight_layout()
fig.savefig(OUT / "fig_simulation.png", dpi=300)

# Figure: latency per task type
sim = res
names = ["Derivatives", "Limits", "Integrals", "Equations"]
keys = ["derivatives", "limits", "integrals", "equations"]
med = [sim[k]["median_ms"] for k in keys]
p95 = [sim[k]["p95_ms"] for k in keys]
fig, ax = plt.subplots(figsize=(6, 3))
xs = np.arange(len(names))
ax.bar(xs - 0.18, med, 0.36, label="Median", color="#2563eb")
ax.bar(xs + 0.18, p95, 0.36, label="95th percentile", color="#93c5fd")
ax.set_xticks(xs, names)
ax.set_ylabel("Solver time (ms)")
ax.legend(frameon=False)
ax.grid(axis="y", alpha=0.3)
fig.tight_layout()
fig.savefig(OUT / "fig_latency.png", dpi=300)
print("figures written")
