# Intelligent Math Tutor

A web-based conversational tutor for introductory calculus. It explains derivatives, limits,
integrals and equations step by step, cross-checks every final answer against an independent
computer-algebra computation, draws interactive graphs, and adapts practice exercises to the
learner with Bayesian Knowledge Tracing (BKT).

Built with **Python · Flask · SymPy · Plotly**. Accepts English and Arabic requests.

| Feature | Module |
|---|---|
| Safe parsing of user mathematics, intent recognition (EN/AR) | `tutor/parsing.py` |
| Rule-based step generation (sum, product, quotient, chain, L'Hôpital, substitution, parts, quadratic formula) | `tutor/steps.py` |
| Answer-equivalence checking (symbolic + randomized numeric test) and error diagnosis | `tutor/verify.py` |
| Learner model (BKT over a prerequisite graph) and difficulty-targeting item selection | `tutor/learner.py` |
| Parametric exercise generator | `tutor/problems.py` |
| Interactive graphs | `tutor/plots.py` |
| Dialogue manager | `tutor/engine.py` |
| Web service | `app.py`, `templates/`, `static/` |

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py                                           # http://localhost:5000
```

Tests and the evaluation reported in the paper:

```bash
pip install pytest matplotlib
python -m pytest -q
python -m evaluation.run_eval              # writes results/results.json (~2 minutes)
python -m evaluation.latency_and_figures   # HTTP latency + figures
```

## Publish on GitHub

```bash
git init
git add .
git commit -m "Intelligent Math Tutor"
git branch -M main
git remote add origin https://github.com/<your-account>/intelligent-math-tutor.git
git push -u origin main
```

(Create the empty repository on github.com first, without a README.)

## Deploy on Railway

1. Sign in at railway.com → **New Project** → **Deploy from GitHub repo** → choose the repository.
2. Railway builds the project automatically with Railpack (it detects `requirements.txt`);
   the start command comes from `railpack.json`:
   `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --timeout 60 --preload`.
3. In the service **Variables** tab add `SECRET_KEY` with a long random value
   (e.g. the output of `python -c "import secrets; print(secrets.token_hex(32))"`).
4. In **Settings → Networking** click **Generate Domain** to get a public URL.
5. Optional: in **Settings → Deploy** set the healthcheck path to `/health`.

Every `git push` to `main` triggers a new deployment.

## Security notes

* User input is limited to 200 characters from a whitelisted alphabet and vocabulary before it
  reaches the SymPy parser; Python builtins are disabled during parsing.
* Every symbolic computation runs under an 8-second time limit.
* Session state (name, mastery, current exercise) is stored in a signed cookie; set `SECRET_KEY`
  in production so sessions survive restarts.

## Licence

MIT.
