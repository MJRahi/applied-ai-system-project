"""
Thin, optional Claude (Anthropic API) layer for VibeFinder's agent.

Design goal: the whole system must run **offline and deterministically** so that
grading is reproducible without any API key. Claude is used only to *enrich* two
steps of the agent loop when a key is available:

  * ``plan_profile``  — turn a free-text request ("upbeat songs for a workout")
                        into a structured taste profile.
  * ``critique_list`` — a second, natural-language opinion on the ranked list.

When ``ANTHROPIC_API_KEY`` is not set (or the ``anthropic`` package is missing,
or any API error occurs), each function returns ``None`` and the agent falls back
to its built-in deterministic logic. Nothing here is required for the system to
work — it is a capability boost, not a dependency.
"""

import os
import json
import logging
from typing import Dict, List, Optional

logger = logging.getLogger("vibefinder.llm")

# Default to the latest capable Claude model; overridable for students who have
# access to a different one. See the model list in the project README.
MODEL = os.environ.get("VIBEFINDER_MODEL", "claude-opus-5")


def is_available() -> bool:
    """True only if we can actually make a live Claude call."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return False
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False
    return True


def _client():
    import anthropic

    return anthropic.Anthropic()


def _extract_json(text: str) -> Optional[dict]:
    """Pull the first JSON object out of a model response; None if there isn't one."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1 or end < start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None


def plan_profile(request: str, known_genres: List[str], known_moods: List[str]) -> Optional[Dict]:
    """Ask Claude to parse a free-text request into a taste profile.

    Returns a dict like ``{"genre": "pop", "mood": "happy", "energy": 0.9,
    "acoustic": false}`` or ``None`` if Claude is unavailable / errors out.
    """
    if not is_available():
        return None
    system = (
        "You convert a listener's request into a music taste profile. "
        "Respond ONLY with a JSON object with keys: genre (string), mood (string), "
        "energy (number 0..1), acoustic (boolean). "
        f"Prefer genres from {known_genres} and moods from {known_moods} when they fit."
    )
    try:
        resp = _client().messages.create(
            model=MODEL,
            max_tokens=300,
            system=system,
            messages=[{"role": "user", "content": request}],
        )
        text = next((b.text for b in resp.content if b.type == "text"), "")
        parsed = _extract_json(text)
        logger.info("Claude planned profile: %s", parsed)
        return parsed
    except Exception as exc:  # network, auth, rate limit — degrade gracefully
        logger.warning("Claude plan_profile failed (%s); using offline planner", exc)
        return None


def critique_list(profile: Dict, top_songs: List[Dict]) -> Optional[str]:
    """Ask Claude for a one-line qualitative critique of the ranked list.

    Returns a short string, or ``None`` if Claude is unavailable / errors out.
    The deterministic critique in ``agent.py`` is what actually drives refinement;
    this just adds a human-readable second opinion to the transcript.
    """
    if not is_available():
        return None
    listing = "; ".join(f"{s['title']} ({s['genre']}/{s['mood']})" for s in top_songs)
    system = (
        "You are a music critic reviewing a recommender's output. In ONE sentence, "
        "say whether the ranked list matches the requested profile and name the single "
        "biggest weakness (e.g. wrong mood, one genre dominates, too repetitive)."
    )
    user = f"Requested profile: {profile}\nRanked list: {listing}"
    try:
        resp = _client().messages.create(
            model=MODEL,
            max_tokens=200,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        text = next((b.text for b in resp.content if b.type == "text"), "").strip()
        logger.info("Claude critique: %s", text)
        return text or None
    except Exception as exc:
        logger.warning("Claude critique_list failed (%s); skipping LLM critique", exc)
        return None
