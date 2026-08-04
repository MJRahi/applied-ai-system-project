"""
Agentic workflow for VibeFinder — the applied-AI feature that turns the static
content-based scorer from Modules 1-3 into a system that *plans, acts, checks its
own work, and refines*.

The loop (plan -> act -> critique -> refine) is the "Agentic Workflow" required
feature: instead of scoring once and printing, the agent inspects its own ranked
list for quality problems and takes corrective action until the output is good
enough or it runs out of attempts.

    PLAN     Turn a request (free text or a profile dict) into a taste profile.
             Uses Claude when ANTHROPIC_API_KEY is set (src/llm.py), otherwise a
             deterministic keyword parser. Either way the loop is identical.
    ACT      Score + rank the catalog with the current strategy/settings.
    CRITIQUE Detect concrete problems: mood mismatch, one genre dominating,
             a repeated artist, or low confidence in the #1 pick.
    REFINE   Map the top problem to a fix (switch scoring strategy, turn on the
             diversity penalty) and act again.

The loop is deterministic and fully offline-reproducible; Claude only enriches the
plan and adds a second-opinion critique to the transcript.
"""

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Union

from src import llm
from src.recommender import (
    STRATEGIES,
    recommend_songs,
    score_confidence,
    normalize_prefs,
)

logger = logging.getLogger("vibefinder.agent")

# Light keyword tables for the offline planner (used when Claude is unavailable).
_ENERGY_WORDS = {
    "workout": 0.9, "gym": 0.9, "hype": 0.9, "party": 0.85, "energetic": 0.85,
    "upbeat": 0.8, "dance": 0.8, "run": 0.85, "focus": 0.5, "study": 0.4,
    "chill": 0.35, "calm": 0.3, "relax": 0.3, "sleep": 0.2, "sad": 0.3,
}
_ACOUSTIC_WORDS = {"acoustic", "unplugged", "folk", "coffee", "quiet"}


@dataclass
class AgentStep:
    """One entry in the agent's reasoning transcript."""
    phase: str          # PLAN | ACT | CRITIQUE | REFINE
    detail: str


@dataclass
class AgentResult:
    profile: Dict
    recommendations: List[Tuple[Dict, float, str]]
    confidence: float
    confidence_label: str
    issues: List[str]                       # problems still present at the end
    strategy: str
    diversity_penalty: float
    planner: str                            # "claude" or "offline"
    transcript: List[AgentStep] = field(default_factory=list)
    llm_critique: Optional[str] = None


def _offline_plan(request: str, genres: List[str], moods: List[str]) -> Dict:
    """Deterministic fallback planner: keyword-match a free-text request."""
    text = request.lower()
    profile: Dict = {}
    for g in genres:
        if g in text:
            profile["genre"] = g
            break
    for m in moods:
        if m in text:
            profile["mood"] = m
            break
    for word, energy in _ENERGY_WORDS.items():
        if word in text:
            profile["energy"] = energy
            break
    profile.setdefault("energy", 0.5)
    profile["acoustic"] = any(w in text for w in _ACOUSTIC_WORDS)
    return profile


def plan(request: Union[str, Dict], songs: List[Dict]) -> Tuple[Dict, str, str]:
    """PLAN phase. Return (profile, planner_name, detail)."""
    if isinstance(request, dict):
        return normalize_prefs(request), "offline", f"structured profile provided: {request}"

    genres = sorted({s.get("genre", "") for s in songs} - {""})
    moods = sorted({s.get("mood", "") for s in songs} - {""})

    claude_profile = llm.plan_profile(request, genres, moods)
    if claude_profile:
        return normalize_prefs(claude_profile), "claude", f"Claude parsed request -> {claude_profile}"

    profile = _offline_plan(request, genres, moods)
    return normalize_prefs(profile), "offline", f"offline keyword planner -> {profile}"


def critique(profile: Dict, ranked: List[Tuple[Dict, float, str]], confidence_label: str, k: int) -> List[str]:
    """CRITIQUE phase. Return a list of detected problem codes (empty = looks good)."""
    issues: List[str] = []
    top = ranked[:k]
    if not top:
        return ["no_results"]

    # 1. Does the #1 pick actually match the requested mood?
    wanted_mood = profile.get("mood")
    if wanted_mood and top[0][0].get("mood") != wanted_mood:
        issues.append("mood_mismatch")

    # 2. Is one genre monopolizing the whole list? (filter-bubble check)
    genres = [s["genre"] for s, _, _ in top]
    if len(top) >= 3 and len(set(genres)) == 1:
        issues.append("genre_monopoly")

    # 3. Is a single artist repeated in the top results?
    artists = [s["artist"] for s, _, _ in top]
    if len(artists) != len(set(artists)):
        issues.append("artist_repetition")

    # 4. Is the system unsure about its own top pick?
    if confidence_label == "LOW":
        issues.append("low_confidence")

    return issues


def _refine_action(issue: str, applied: set) -> Optional[Tuple[str, Dict, str]]:
    """Map a problem to a corrective action not yet tried.

    Returns (action_id, settings_override, human_reason) or None if there's no
    fresh fix for this issue.
    """
    if issue == "mood_mismatch" and "mood_first" not in applied:
        return "mood_first", {"strategy": "mood-first"}, \
            "top pick's mood was wrong -> switch to the mood-first scoring strategy"
    if issue in ("genre_monopoly", "artist_repetition") and "diversify" not in applied:
        return "diversify", {"diversity_penalty": 0.75}, \
            "results were repetitive -> turn on the diversity penalty (0.75)"
    if issue == "low_confidence" and "diversify" not in applied:
        return "diversify", {"diversity_penalty": 0.75}, \
            "low confidence in #1 -> diversify to surface stronger alternatives"
    return None


def run_agent(
    request: Union[str, Dict],
    songs: List[Dict],
    k: int = 5,
    max_iterations: int = 3,
) -> AgentResult:
    """Run the full plan -> act -> critique -> refine loop and return the result."""
    transcript: List[AgentStep] = []

    # --- PLAN ---
    profile, planner, plan_detail = plan(request, songs)
    transcript.append(AgentStep("PLAN", plan_detail))

    strategy_name = "balanced"
    diversity_penalty = 0.0
    applied_actions: set = set()
    issues: List[str] = []
    ranked: List[Tuple[Dict, float, str]] = []
    confidence, label = 0.0, "NONE"

    for iteration in range(1, max_iterations + 1):
        # --- ACT ---
        weights = STRATEGIES[strategy_name].weights
        ranked = recommend_songs(
            profile, songs, k=k, weights=weights, diversity_penalty=diversity_penalty
        )
        confidence, label = score_confidence(ranked, weights)
        transcript.append(AgentStep(
            "ACT",
            f"iter {iteration}: strategy={strategy_name}, diversity={diversity_penalty}, "
            f"top='{ranked[0][0]['title']}', confidence={confidence} ({label})",
        ))

        # --- CRITIQUE ---
        issues = critique(profile, ranked, label, k)
        if not issues:
            transcript.append(AgentStep("CRITIQUE", f"iter {iteration}: no issues found — accepting result"))
            break
        transcript.append(AgentStep("CRITIQUE", f"iter {iteration}: issues = {issues}"))

        # --- REFINE ---
        action = None
        for issue in issues:
            action = _refine_action(issue, applied_actions)
            if action:
                break
        if not action:
            transcript.append(AgentStep("REFINE", f"iter {iteration}: no new fix available — stopping"))
            break

        action_id, override, reason = action
        applied_actions.add(action_id)
        strategy_name = override.get("strategy", strategy_name)
        diversity_penalty = override.get("diversity_penalty", diversity_penalty)
        transcript.append(AgentStep("REFINE", f"iter {iteration}: {reason}"))
    else:
        transcript.append(AgentStep("CRITIQUE", f"reached max_iterations={max_iterations}"))

    # Optional Claude second-opinion critique for the transcript (never blocks).
    llm_critique = llm.critique_list(profile, [s for s, _, _ in ranked[:k]])

    return AgentResult(
        profile=profile,
        recommendations=ranked,
        confidence=confidence,
        confidence_label=label,
        issues=issues,
        strategy=strategy_name,
        diversity_penalty=diversity_penalty,
        planner=planner,
        transcript=transcript,
        llm_critique=llm_critique,
    )
