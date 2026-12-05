"""Learner model: Bayesian Knowledge Tracing over a prerequisite graph of calculus skills,
and a difficulty-targeting item-selection policy (Section 3.6 of the paper)."""
from __future__ import annotations

from dataclasses import dataclass

# Knowledge components (skills) and their prerequisites: a directed acyclic graph G = (K, E).
SKILLS = {
    "limit_direct": {"label": "Limits by substitution", "pre": []},
    "limit_indeterminate": {"label": "Limits of indeterminate forms", "pre": ["limit_direct"]},
    "deriv_power": {"label": "Power and sum rules", "pre": ["limit_direct"]},
    "deriv_product_quotient": {"label": "Product and quotient rules", "pre": ["deriv_power"]},
    "deriv_chain": {"label": "Chain rule", "pre": ["deriv_power"]},
    "integral_basic": {"label": "Basic antiderivatives", "pre": ["deriv_power"]},
    "integral_substitution": {"label": "Integration by substitution", "pre": ["integral_basic", "deriv_chain"]},
}


@dataclass(frozen=True)
class BKTParams:
    p_init: float = 0.20    # P(L0)
    p_learn: float = 0.15   # P(T)
    p_guess: float = 0.20   # P(G)
    p_slip: float = 0.10    # P(S)


PARAMS = BKTParams()
MASTERY = 0.95          # theta: mastery threshold
PREREQ_READY = 0.60     # theta_pre: prerequisite readiness threshold
TARGET_SUCCESS = 0.85   # rho: target success probability (Wilson et al., 2019)


def p_correct(p_known: float, prm: BKTParams = PARAMS) -> float:
    """Predicted probability of a correct response, Eq. (16)."""
    return p_known * (1 - prm.p_slip) + (1 - p_known) * prm.p_guess


def bkt_update(p_known: float, correct: bool, prm: BKTParams = PARAMS) -> float:
    """Posterior given the observation (Eq. 14) followed by the learning transition (Eq. 15)."""
    if correct:
        num = p_known * (1 - prm.p_slip)
        den = num + (1 - p_known) * prm.p_guess
    else:
        num = p_known * prm.p_slip
        den = num + (1 - p_known) * (1 - prm.p_guess)
    post = num / den if den > 0 else p_known
    return post + (1 - post) * prm.p_learn


def new_state() -> dict:
    return {k: PARAMS.p_init for k in SKILLS}


def eligible(state: dict) -> list[str]:
    return [k for k, s in SKILLS.items()
            if state.get(k, PARAMS.p_init) < MASTERY and all(state.get(p, 0) >= PREREQ_READY for p in s["pre"])]


def difficulty_for(p_known: float) -> int:
    """Map mastery to an item difficulty level d in {1,2,3}."""
    return 1 if p_known < 0.5 else (2 if p_known < 0.8 else 3)


def select_skill(state: dict, policy: str = "adaptive", rng=None) -> str | None:
    """Choose the next skill.

    adaptive: among eligible skills, the one whose predicted success is closest to rho (Eq. 17);
    fixed:    first non-mastered skill in curriculum order;
    random:   uniform over non-mastered skills.
    """
    pending = [k for k in SKILLS if state.get(k, PARAMS.p_init) < MASTERY]
    if not pending:
        return None
    if policy == "fixed":
        return pending[0]
    if policy == "random":
        import random as _r
        return (rng or _r).choice(pending)
    cand = eligible(state) or pending
    return min(cand, key=lambda k: (abs(p_correct(state[k]) - TARGET_SUCCESS), list(SKILLS).index(k)))
