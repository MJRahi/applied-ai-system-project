"""
Command line runner for the Music Recommender Simulation (VibeFinder 1.0).

Sections:
  1. Core recommendations for several taste profiles (with a formatted table).
  2. Scoring modes demo (Strategy pattern): same profile, different weight sets.
  3. Diversity penalty demo: with vs. without artist/genre de-duplication.

Run from the project root with:  python -m src.main
"""

from src.recommender import load_songs, recommend_songs, STRATEGIES


# Distinct profiles used to stress-test the scoring logic.
PROFILES = {
    "High-Energy Pop": {"genre": "pop", "mood": "happy", "energy": 0.9, "acoustic": False},
    "Chill Lofi": {"genre": "lofi", "mood": "chill", "energy": 0.35, "acoustic": True},
    "Deep Intense Rock": {"genre": "rock", "mood": "intense", "energy": 0.9, "acoustic": False},
    # Adversarial / conflicting profile: calm mood but very high target energy.
    "Conflicted (sad + 0.9 energy)": {"genre": "ambient", "mood": "melancholy", "energy": 0.9, "acoustic": True},
    # Uses advanced features: 80s music, groovy vibe, popular, instrumental-light.
    "Retro Groove (80s hits)": {
        "genre": "disco", "mood": "happy", "energy": 0.8, "acoustic": False,
        "decade": 1980, "mood_tags": ["groovy", "euphoric"],
        "prefers_popular": True, "prefers_instrumental": False,
    },
}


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


def show_profile_table(label: str, recommendations) -> None:
    """Print one profile's ranked recommendations as a formatted table with reasons."""
    print(f"\n=== {label} ===")
    rows = []
    for rank, (song, score, explanation) in enumerate(recommendations, start=1):
        rows.append([
            rank,
            song["title"],
            song["artist"],
            f"{song['genre']}/{song['mood']}",
            f"{score:.2f}",
            explanation,
        ])
    headers = ["#", "Title", "Artist", "Genre/Mood", "Score", "Reasons"]
    print(format_table(rows, headers))


def main() -> None:
    songs = load_songs("data/songs.csv")
    print(f"Loaded songs: {len(songs)}")

    # 1. Core recommendations per profile.
    print("\n########## CORE RECOMMENDATIONS ##########")
    for label, user_prefs in PROFILES.items():
        recs = recommend_songs(user_prefs, songs, k=5)
        show_profile_table(label, recs)

    # 2. Scoring modes demo (Strategy pattern) on one profile.
    print("\n########## SCORING MODES (Strategy pattern) ##########")
    demo_prefs = {"genre": "pop", "mood": "happy", "energy": 0.5, "acoustic": False}
    print("Profile: genre=pop, mood=happy, energy=0.5")
    for mode_name, strategy in STRATEGIES.items():
        recs = recommend_songs(demo_prefs, songs, k=3, weights=strategy.weights)
        show_profile_table(f"mode = {mode_name}", recs)

    # 3. Diversity penalty demo (Challenge 3).
    print("\n########## DIVERSITY PENALTY ##########")
    div_prefs = {"genre": "lofi", "mood": "chill", "energy": 0.4, "acoustic": True}
    print("Profile: genre=lofi, mood=chill, energy=0.4 (lofi artists repeat a lot)")
    show_profile_table("without diversity penalty", recommend_songs(div_prefs, songs, k=5))
    show_profile_table(
        "with diversity penalty (0.75)",
        recommend_songs(div_prefs, songs, k=5, diversity_penalty=0.75),
    )


if __name__ == "__main__":
    main()
