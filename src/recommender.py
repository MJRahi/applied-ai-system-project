import csv
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, asdict

# --- Algorithm Recipe (weights) -------------------------------------------
# Weights are grouped into named "modes" so the whole personality of the
# recommender can be swapped out at runtime (see the Strategy pattern below).
# The "balanced" mode is the default/required recipe from Phase 2.
BALANCED_WEIGHTS = {
    "genre": 2.0,          # exact genre match is worth the most
    "mood": 1.0,           # exact mood match is worth half a genre match
    "energy": 1.0,         # how close a song's energy is to the target (0..1)
    "acoustic": 0.5,       # nudge based on the user's acoustic preference
    "decade": 0.5,         # exact release-decade match (advanced feature)
    "mood_tags": 0.3,      # per overlapping detailed mood tag (advanced feature)
    "popularity": 0.5,     # scaled by song popularity if the user likes hits (advanced)
    "instrumental": 0.5,   # nudge based on instrumentalness preference (advanced)
}
DEFAULT_WEIGHTS = BALANCED_WEIGHTS


@dataclass
class Song:
    """
    Represents a song and its attributes.
    Required by tests/test_recommender.py
    """
    id: int
    title: str
    artist: str
    genre: str
    mood: str
    energy: float
    tempo_bpm: float
    valence: float
    danceability: float
    acousticness: float
    # Advanced features (optional so existing tests/constructors keep working):
    popularity: int = 0
    release_decade: int = 0
    mood_tags: str = ""
    instrumentalness: float = 0.0
    liveness: float = 0.0

@dataclass
class UserProfile:
    """
    Represents a user's taste preferences.
    Required by tests/test_recommender.py
    """
    favorite_genre: str
    favorite_mood: str
    target_energy: float
    likes_acoustic: bool

class Recommender:
    """
    OOP implementation of the recommendation logic.
    Required by tests/test_recommender.py
    """
    def __init__(self, songs: List[Song], strategy: Optional["ScoringStrategy"] = None):
        self.songs = songs
        self.strategy = strategy or STRATEGIES["balanced"]

    def _prefs(self, user: UserProfile) -> Dict:
        """Convert a UserProfile into the prefs dict used by score_song()."""
        return {
            "genre": user.favorite_genre,
            "mood": user.favorite_mood,
            "energy": user.target_energy,
            "acoustic": user.likes_acoustic,
        }

    def recommend(self, user: UserProfile, k: int = 5) -> List[Song]:
        """Return the top-k Songs ranked highest-to-lowest by score."""
        prefs = self._prefs(user)
        ranked = sorted(
            self.songs,
            key=lambda song: self.strategy.score(prefs, asdict(song))[0],
            reverse=True,
        )
        return ranked[:k]

    def explain_recommendation(self, user: UserProfile, song: Song) -> str:
        """Return a plain-language string explaining a song's score."""
        score, reasons = self.strategy.score(self._prefs(user), asdict(song))
        return f"Score {score:.2f} — " + "; ".join(reasons)


class ScoringStrategy:
    """
    Strategy pattern: an interchangeable scoring behavior.

    Each strategy is just a named bundle of weights that it feeds to the shared
    score_song() function. Swapping strategies (balanced, genre-first, ...)
    changes the recommender's personality without touching its ranking code.
    """
    def __init__(self, name: str, weights: Dict[str, float]):
        self.name = name
        self.weights = weights

    def score(self, user_prefs: Dict, song: Dict) -> Tuple[float, List[str]]:
        return score_song(user_prefs, song, self.weights)


# Registry of available scoring modes. main.py lets the user pick one.
STRATEGIES: Dict[str, ScoringStrategy] = {
    "balanced": ScoringStrategy("balanced", BALANCED_WEIGHTS),
    "genre-first": ScoringStrategy("genre-first", {**BALANCED_WEIGHTS, "genre": 3.0, "mood": 0.5, "energy": 0.5}),
    "mood-first": ScoringStrategy("mood-first", {**BALANCED_WEIGHTS, "genre": 0.5, "mood": 3.0, "energy": 0.5}),
    "energy-focused": ScoringStrategy("energy-focused", {**BALANCED_WEIGHTS, "genre": 0.5, "mood": 0.5, "energy": 3.0}),
}

def load_songs(csv_path: str) -> List[Dict]:
    """Load songs from a CSV file into a list of dicts with numeric fields cast."""
    numeric_int = {"id", "tempo_bpm", "popularity", "release_decade"}
    numeric_float = {"energy", "valence", "danceability", "acousticness", "instrumentalness", "liveness"}
    songs: List[Dict] = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            for key in numeric_int:
                if key in row and row[key] != "":
                    row[key] = int(float(row[key]))
            for key in numeric_float:
                if key in row and row[key] != "":
                    row[key] = float(row[key])
            songs.append(row)
    return songs

def score_song(user_prefs: Dict, song: Dict, weights: Optional[Dict[str, float]] = None) -> Tuple[float, List[str]]:
    """Score one song against user prefs; return (score, list of reason strings)."""
    w = weights or DEFAULT_WEIGHTS
    score = 0.0
    reasons: List[str] = []

    # --- Core recipe: genre, mood, energy, acoustic ---
    if user_prefs.get("genre") is not None and user_prefs["genre"] == song.get("genre"):
        pts = w.get("genre", 0.0)
        score += pts
        reasons.append(f"genre match: {song['genre']} (+{pts})")

    if user_prefs.get("mood") is not None and user_prefs["mood"] == song.get("mood"):
        pts = w.get("mood", 0.0)
        score += pts
        reasons.append(f"mood match: {song['mood']} (+{pts})")

    if user_prefs.get("energy") is not None and song.get("energy") is not None:
        closeness = max(0.0, 1.0 - abs(song["energy"] - user_prefs["energy"]))
        pts = round(closeness * w.get("energy", 0.0), 2)
        score += pts
        reasons.append(f"energy close to {user_prefs['energy']} (+{pts})")

    if user_prefs.get("acoustic") is not None and song.get("acousticness") is not None:
        base = w.get("acoustic", 0.0)
        if user_prefs["acoustic"]:
            pts = round(base * song["acousticness"], 2)
            label = "likes acoustic"
        else:
            pts = round(base * (1.0 - song["acousticness"]), 2)
            label = "prefers non-acoustic"
        score += pts
        reasons.append(f"{label} (+{pts})")

    # --- Advanced features (only activate when the pref key is present) ---
    if user_prefs.get("decade") is not None and song.get("release_decade"):
        if int(user_prefs["decade"]) == int(song["release_decade"]):
            pts = w.get("decade", 0.0)
            score += pts
            reasons.append(f"decade match: {song['release_decade']}s (+{pts})")

    if user_prefs.get("mood_tags") and song.get("mood_tags"):
        song_tags = set(str(song["mood_tags"]).split("|"))
        overlap = song_tags & set(user_prefs["mood_tags"])
        if overlap:
            pts = round(w.get("mood_tags", 0.0) * len(overlap), 2)
            score += pts
            reasons.append(f"mood tags {sorted(overlap)} (+{pts})")

    if user_prefs.get("prefers_popular") and song.get("popularity") is not None:
        pts = round(w.get("popularity", 0.0) * (song["popularity"] / 100.0), 2)
        score += pts
        reasons.append(f"popularity {song['popularity']} (+{pts})")

    if user_prefs.get("prefers_instrumental") is not None and song.get("instrumentalness") is not None:
        base = w.get("instrumental", 0.0)
        if user_prefs["prefers_instrumental"]:
            pts = round(base * song["instrumentalness"], 2)
            label = "instrumental"
        else:
            pts = round(base * (1.0 - song["instrumentalness"]), 2)
            label = "has vocals"
        score += pts
        reasons.append(f"{label} (+{pts})")

    if not reasons:
        reasons.append("no strong matches")

    return round(score, 2), reasons

def recommend_songs(
    user_prefs: Dict,
    songs: List[Dict],
    k: int = 5,
    weights: Optional[Dict[str, float]] = None,
    diversity_penalty: float = 0.0,
) -> List[Tuple[Dict, float, str]]:
    """Score every song, rank high-to-low, and return the top-k as (song, score, explanation).

    If diversity_penalty > 0, songs are picked greedily and penalized when their
    artist or genre already appears in the chosen list, to avoid repetitive results.
    """
    weights = weights or DEFAULT_WEIGHTS
    scored = []
    for song in songs:
        score, reasons = score_song(user_prefs, song, weights)
        scored.append((song, score, reasons))
    scored.sort(key=lambda item: item[1], reverse=True)

    if diversity_penalty <= 0:
        return [(song, score, "; ".join(reasons)) for song, score, reasons in scored[:k]]

    # Greedy selection with a diversity penalty on repeated artists/genres.
    pool = [list(item) for item in scored]
    selected: List[Tuple[Dict, float, str]] = []
    seen_artist: Dict[str, int] = {}
    seen_genre: Dict[str, int] = {}
    while pool and len(selected) < k:
        best_i, best_adj = 0, None
        for i, (song, score, _reasons) in enumerate(pool):
            penalty = diversity_penalty * (
                seen_artist.get(song["artist"], 0) + seen_genre.get(song["genre"], 0)
            )
            adjusted = score - penalty
            if best_adj is None or adjusted > best_adj:
                best_adj, best_i = adjusted, i
        song, score, reasons = pool.pop(best_i)
        penalty = diversity_penalty * (
            seen_artist.get(song["artist"], 0) + seen_genre.get(song["genre"], 0)
        )
        reasons = list(reasons)
        if penalty > 0:
            reasons.append(f"diversity penalty (-{round(penalty, 2)})")
        selected.append((song, round(score - penalty, 2), "; ".join(reasons)))
        seen_artist[song["artist"]] = seen_artist.get(song["artist"], 0) + 1
        seen_genre[song["genre"]] = seen_genre.get(song["genre"], 0) + 1
    return selected
