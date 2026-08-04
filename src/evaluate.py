"""
Evaluation harness for VibeFinder 2.0 (stretch feature: Test Harness / Eval Script).

Runs the agentic recommender on a fixed set of predefined requests, checks each
result against an automatic criterion, and prints a pass/fail + confidence summary
so the system's reliability can be graded without a human watching a demo.

Run with:   python3 -m src.evaluate
Exit code:  0 if every case passes, 1 otherwise (usable in CI).

This complements the pytest suite: pytest asserts on internal behavior, while this
harness reads like a report card over realistic end-to-end requests.
"""

import sys
from typing import Callable, Dict, List, Union

from src.recommender import load_songs
from src.agent import run_agent, AgentResult


# --- Criterion helpers -----------------------------------------------------
# Each returns (passed: bool, note: str) given the agent's result.

def top_is(genre: str = None, mood: str = None) -> Callable[[AgentResult], tuple]:
    def check(r: AgentResult) -> tuple:
        top = r.recommendations[0][0]
        ok = (genre is None or top["genre"] == genre) and (mood is None or top["mood"] == mood)
        want = "/".join(x for x in (genre, mood) if x)
        return ok, f"top={top['title']} ({top['genre']}/{top['mood']}), wanted {want}"
    return check


def no_artist_repeats(r: AgentResult) -> tuple:
    artists = [s["artist"] for s, _, _ in r.recommendations]
    ok = len(artists) == len(set(artists))
    return ok, f"artists={artists}, diversity_penalty={r.diversity_penalty}"


def profile_low_energy_acoustic(r: AgentResult) -> tuple:
    ok = r.profile.get("energy", 1.0) < 0.5 and r.profile.get("acoustic") is True
    return ok, f"parsed profile={r.profile}"


def confidence_not_high(r: AgentResult) -> tuple:
    ok = r.confidence_label != "HIGH"
    return ok, f"confidence={r.confidence} ({r.confidence_label}) — should be uncertain"


# --- Test cases ------------------------------------------------------------
# (label, request, criterion, expects_error)
CASES: List[Dict] = [
    {
        "label": "Free-text upbeat workout pop",
        "request": "I want upbeat happy pop for a workout",
        "criterion": top_is(genre="pop", mood="happy"),
        "why": "top pick should be pop AND happy",
    },
    {
        "label": "Repetitive lofi profile",
        "request": {"genre": "lofi", "mood": "chill", "energy": 0.4, "acoustic": True},
        "criterion": no_artist_repeats,
        "why": "agent should diversify so no artist repeats in top-5",
    },
    {
        "label": "Free-text study lofi parsing",
        "request": "chill acoustic lofi to study to",
        "criterion": profile_low_energy_acoustic,
        "why": "planner should infer low energy + acoustic",
    },
    {
        "label": "Structured happy pop",
        "request": {"genre": "pop", "mood": "happy", "energy": 0.9, "acoustic": False},
        "criterion": top_is(mood="happy"),
        "why": "top pick's mood should match the request",
    },
    {
        "label": "Unsatisfiable conflict",
        "request": {"genre": "ambient", "mood": "melancholy", "energy": 0.9},
        "criterion": confidence_not_high,
        "why": "high-energy melancholy ambient doesn't exist -> low confidence",
    },
]


def run() -> int:
    songs = load_songs("data/songs.csv")
    print(f"VibeFinder 2.0 — Evaluation Harness  ({len(songs)} songs loaded)\n")
    header = f"{'#':<2} {'Case':<28} {'Confidence':<16} {'Result':<7} Note"
    print(header)
    print("-" * len(header))

    passed = 0
    confidences: List[float] = []
    for i, case in enumerate(CASES, start=1):
        result = run_agent(case["request"], songs, k=5)
        ok, note = case["criterion"](result)
        confidences.append(result.confidence)
        passed += int(ok)
        verdict = "PASS" if ok else "FAIL"
        conf = f"{result.confidence:.2f} ({result.confidence_label})"
        print(f"{i:<2} {case['label']:<28} {conf:<16} {verdict:<7} {note}")

    # Guardrail case: an empty catalog must fail cleanly, not crash.
    guardrail_ok = False
    try:
        load_songs("data/does_not_exist_empty.csv")
    except FileNotFoundError:
        guardrail_ok = True
        guardrail_note = "missing file raised FileNotFoundError (handled, no crash)"
    except Exception as exc:  # noqa: BLE001
        guardrail_note = f"unexpected error type: {type(exc).__name__}"
    else:
        guardrail_note = "did not raise — guardrail missing"
    passed += int(guardrail_ok)
    print(f"{len(CASES)+1:<2} {'Guardrail: missing catalog':<28} {'n/a':<16} "
          f"{'PASS' if guardrail_ok else 'FAIL':<7} {guardrail_note}")

    total = len(CASES) + 1
    avg_conf = sum(confidences) / len(confidences) if confidences else 0.0
    print("\n" + "=" * len(header))
    print(f"SUMMARY: {passed}/{total} cases passed | "
          f"avg confidence over agent runs = {avg_conf:.2f}")
    print("=" * len(header))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(run())
