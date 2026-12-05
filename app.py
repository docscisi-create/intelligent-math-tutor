"""Intelligent Math Tutor — Flask entry point (deployable on Railway with gunicorn)."""
from __future__ import annotations

import os
import secrets
import time

from flask import Flask, jsonify, render_template, request, session

from tutor import engine

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("RAILWAY_ENVIRONMENT") is not None,
    MAX_CONTENT_LENGTH=16 * 1024,
)


def _state() -> dict:
    st = session.get("tutor")
    if not isinstance(st, dict) or "mastery" not in st:
        st = engine.new_session()
    return st


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/chat")
def chat():
    payload = request.get_json(silent=True) or {}
    message = str(payload.get("message", ""))[:300]
    state = _state()
    t0 = time.perf_counter()
    reply = engine.respond(message, state)
    reply["elapsed_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    session["tutor"] = state
    session.modified = True
    return jsonify(reply)


@app.post("/api/reset")
def reset():
    session.pop("tutor", None)
    return jsonify({"ok": True})


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
