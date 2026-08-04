"""
Command line runner for VibeFinder 2.0 — the applied-AI music recommender.

Primary path: the agentic workflow (plan -> act -> critique -> refine) in
src/agent.py, which plans a taste profile, ranks the catalog, checks its own
output, and refines until the result is good or it runs out of attempts. Every
run prints the agent's reasoning transcript, a confidence score, and the final
ranked list.

The lower sections keep the Module 1-3 demos (scoring strategies, diversity
penalty) so the underlying mechanics stay visible.

Run from the project root with:  python -m src.main
Enable logs with:                VIBEFINDER_LOG=INFO python -m src.main
Use live Claude planning with:   ANTHROPIC_API_KEY=... python -m src.main
"""

import logging
import os

from src.recommender import load_songs, recommend_songs, STRATEGIES
from src.agent import run_agent, AgentResult
from src import llm


# Requests the agent is run on. A mix of free-text (parsed by the planner) and
# structured profiles, including an adversarial "conflicting" request that forces
# the critique/refine loop to kick in.
REQUESTS = [
    "I want upbeat happy pop for a workout",
    "chill acoustic lofi to study to",
    # Adversarial: asks for a happy mood but the balanced scorer leads with a
    # non-happy pop track on genre+energy alone -> agent should detect the mood
    # mismatch and switch strategies.
    {"genre": "pop", "mood": "happy", "energy": 0.9, "acoustic": False},
    # Structured profile that repeats one artist without diversification.
    {"genre": "lofi", "mood": "chill", "energy": 0.4, "acoustic": True},
]


def format_table(rows, headers) -> str:
    """Render a simple ASCII table (no external dependencies) from rows + headers."""
    cols = [headers] + [[str(c) for c in r] for r in rows]
    widths = [max(len(row[i]) for row in cols) for i in range(len(headers))]
    line = "+".join("-" * (w + 2) for w in widths)
    line = f"+{line}+"

    def fmt(row):
        cells = " | ".join(str(c).ljust(widths[i]) for i, c in enumerate(row))
        return f"| {cells} |"

    out = [line, fmt(headers), line]
    out += [fmt([str(c) for c in r]) for r in rows]
    out.append(line)
    return "\n".join(out)


def show_recommendations(recommendations) -> None:
    """Print a ranked list of (song, score, explanation) as a formatted table."""
    rows = []
    for rank, (song, score, explanation) in enumerate(recommendations, start=1):
        rows.append([
            rank, song["title"], song["artist"],
            f"{song['genre']}/{song['mood']}", f"{score:.2f}", explanation,
        ])
    headers = ["#", "Title", "Artist", "Genre/Mood", "Score", "Reasons"]
    print(format_table(rows, headers))


def show_agent_result(request, result: AgentResult) -> None:
    """Print the agent's transcript, confidence, and final ranked list."""
    print(f"\n=== REQUEST: {request!r} ===")
    print(f"[planner: {result.planner}]  ->  profile: {result.profile}")
    print("\n--- agent transcript (plan -> act -> critique -> refine) ---")
    for step in result.transcript:
        print(f"  {step.phase:<9} {step.detail}")
    print(
        f"\nFinal: strategy={result.strategy}, diversity_penalty={result.diversity_penalty}, "
        f"confidence={result.confidence} ({result.confidence_label}), "
        f"remaining issues={result.issues or 'none'}"
    )
    if result.llm_critique:
        print(f"Claude critique: {result.llm_critique}")
    print()
    show_recommendations(result.recommendations)


def main() -> None:
    level = os.environ.get("VIBEFINDER_LOG")
    if level:
        logging.basicConfig(level=getattr(logging, level.upper(), logging.INFO))

    songs = load_songs("data/songs.csv")
    print(f"Loaded songs: {len(songs)}")
    print(f"Claude planning: {'ENABLED' if llm.is_available() else 'offline (no API key)'}")

    # 1. Agentic workflow — the core applied-AI feature.
    print("\n########## AGENTIC RECOMMENDER (plan -> act -> critique -> refine) ##########")
    for request in REQUESTS:
        result = run_agent(request, songs, k=5)
        show_agent_result(request, result)

    # 2. Scoring modes demo (Strategy pattern) on one profile.
    print("\n########## SCORING MODES (Strategy pattern) ##########")
    demo_prefs = {"genre": "pop", "mood": "happy", "energy": 0.5, "acoustic": False}
    print("Profile: genre=pop, mood=happy, energy=0.5")
    for mode_name, strategy in STRATEGIES.items():
        print(f"\n=== mode = {mode_name} ===")
        show_recommendations(recommend_songs(demo_prefs, songs, k=3, weights=strategy.weights))

    # 3. Diversity penalty demo.
    print("\n########## DIVERSITY PENALTY ##########")
    div_prefs = {"genre": "lofi", "mood": "chill", "energy": 0.4, "acoustic": True}
    print("Profile: genre=lofi, mood=chill, energy=0.4 (lofi artists repeat a lot)")
    print("\n=== without diversity penalty ===")
    show_recommendations(recommend_songs(div_prefs, songs, k=5))
    print("\n=== with diversity penalty (0.75) ===")
    show_recommendations(recommend_songs(div_prefs, songs, k=5, diversity_penalty=0.75))


if __name__ == "__main__":
    main()
