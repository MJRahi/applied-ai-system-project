# 🎵 Music Recommender Simulation

## Project Summary

**VibeFinder 1.0** is a small, CLI-first content-based music recommender. It reads a
catalog of songs from a CSV file, compares each song against a user's "taste profile,"
and prints a ranked list of the top matches — along with a plain-language reason for
every recommendation. It is a simulation built to *explain* how streaming apps turn
data into predictions, not a production system.

---

## How The System Works

**How real systems do it (at scale).** Big platforms like Spotify or TikTok blend two
approaches. *Collaborative filtering* looks at other users' behavior — "people who liked
what you liked also played this" — using signals like likes, skips, saves, and shared
playlists. *Content-based filtering* looks at the song itself — genre, tempo, mood,
energy, "danceability" — and finds tracks with similar attributes. Real recommenders
combine both, add context (time of day, device), and retrain constantly on billions of
interactions.

**What my version prioritizes.** VibeFinder is purely *content-based*. It has no user
history, so it compares song attributes directly to a stated preference profile. It
prioritizes an exact **genre** match most heavily, then **mood**, then how close a song's
**energy** is to the user's target, with a small nudge for the user's **acoustic**
preference.

**Data each object uses:**

- **`Song`**: `id`, `title`, `artist`, `genre`, `mood`, `energy`, `tempo_bpm`,
  `valence`, `danceability`, `acousticness`
- **`UserProfile`**: `favorite_genre`, `favorite_mood`, `target_energy`, `likes_acoustic`
  (the functional CLI uses a simple dict: `genre`, `mood`, `energy`, `acoustic`)

**Algorithm Recipe (finalized weights):**

| Rule | Points |
|------|--------|
| Genre match (exact) | **+2.0** |
| Mood match (exact) | **+1.0** |
| Energy closeness: `max(0, 1 − |song.energy − target|) × 1.0` | **0 to +1.0** |
| Acoustic preference: `0.5 × acousticness` (or `0.5 × (1 − acousticness)` if non-acoustic) | **0 to +0.5** |

The final score is the sum of these terms. `recommend_songs()` scores every song, then
sorts the whole catalog high-to-low and returns the top `k`.

**Expected biases (before testing):** Because genre is worth twice as much as mood, the
system likely over-prioritizes exact genre matches and may bury great cross-genre songs
that nail the mood and energy. Genres with more songs in the catalog also get more shots
at the top slots.

---

## Getting Started

### Setup

1. Create a virtual environment (optional but recommended):

   ```bash
   python -m venv .venv
   source .venv/bin/activate      # Mac or Linux
   .venv\Scripts\activate         # Windows
   ```

2. Install dependencies

   ```bash
   pip install -r requirements.txt
   ```

3. Run the app:

   ```bash
   python -m src.main
   ```

### Running Tests

Run the starter tests with:

```bash
pytest
```

You can add more tests in `tests/test_recommender.py`.

---

## Sample Recommendation Output

Output for the default **pop / happy / high-energy** profile (catalog of 20 songs),
rendered with the ASCII summary table:

```
Loaded songs: 20

=== High-Energy Pop ===
+---+------------------+---------------+-----------------+-------+-------------------------------------------------------------------------------------------------------------+
| # | Title            | Artist        | Genre/Mood      | Score | Reasons                                                                                                     |
+---+------------------+---------------+-----------------+-------+-------------------------------------------------------------------------------------------------------------+
| 1 | Sunrise City     | Neon Echo     | pop/happy       | 4.33  | genre match: pop (+2.0); mood match: happy (+1.0); energy close to 0.9 (+0.92); prefers non-acoustic (+0.41) |
| 2 | Gym Hero         | Max Pulse     | pop/intense     | 3.44  | genre match: pop (+2.0); energy close to 0.9 (+0.97); prefers non-acoustic (+0.47)                          |
| 3 | Sunset Boulevard | Disco Fever   | disco/happy     | 2.44  | mood match: happy (+1.0); energy close to 0.9 (+0.98); prefers non-acoustic (+0.46)                         |
| 4 | Rooftop Lights   | Indigo Parade | indie pop/happy | 2.19  | mood match: happy (+1.0); energy close to 0.9 (+0.86); prefers non-acoustic (+0.33)                         |
| 5 | Storm Runner     | Voltline      | rock/intense    | 1.44  | energy close to 0.9 (+0.99); prefers non-acoustic (+0.45)                                                   |
+---+------------------+---------------+-----------------+-------+-------------------------------------------------------------------------------------------------------------+
```

Running `python -m src.main` also prints the other three core profiles, the four
scoring modes, and the diversity-penalty comparison (see Optional Extensions below).

---

## Optional Extensions

All four optional challenges are implemented and demonstrated in `python -m src.main`:

- **Challenge 1 — Advanced song features:** Added 5 attributes to `songs.csv` —
  `popularity` (0–100), `release_decade`, `mood_tags` (pipe-separated detailed tags),
  `instrumentalness`, and `liveness`. Scoring rewards decade matches, overlapping mood
  tags, popularity (for users who like hits), and instrumental preference. See the
  "Retro Groove (80s hits)" profile.
- **Challenge 2 — Multiple scoring modes (Strategy pattern):** `balanced`, `genre-first`,
  `mood-first`, and `energy-focused` strategies live in the `STRATEGIES` registry in
  `recommender.py`. Each is an interchangeable bundle of weights; `main.py` runs one
  profile through all four to show how the rankings shift.
- **Challenge 3 — Diversity penalty:** `recommend_songs(..., diversity_penalty=0.75)`
  greedily picks songs and subtracts points when an artist or genre already appears in
  the chosen list, preventing one artist (e.g., LoRoom) from flooding the top results.
- **Challenge 4 — Visual summary table:** `format_table()` renders a dependency-free
  ASCII table that includes the score and the reasons for every recommendation.

---

## Experiments You Tried

- **Weight shift (genre 2.0 → 0.5, energy 1.0 → 2.0):** With genre de-emphasized, the
  top of the "High-Energy Pop" list stopped being dominated by pop songs and started
  filling with any high-energy track (edm, rock, disco). The results felt more "vibe"
  driven and less "label" driven.
- **Feature removal (comment out mood check):** Removing mood flattened the difference
  between the "happy" and "intense" pop songs — *Gym Hero* and *Sunrise City* scored
  almost identically, since genre + energy alone couldn't tell them apart.
- **Different user types:** The four profiles in `main.py` (High-Energy Pop, Chill Lofi,
  Deep Intense Rock, and a conflicting sad-but-high-energy profile) each produced clearly
  different top-5 lists, which confirmed the scoring reacts to the profile rather than
  returning the same songs every time.

---

## Limitations and Risks

- It only works on a tiny catalog (20 songs), so variety is limited.
- It does not understand lyrics, language, or actual audio — only the CSV attributes.
- Genre is weighted heavily, so it can over-favor whichever genre has the most songs.
- It has no memory of the user, so it can't learn or improve from feedback.

More detail is in the [Model Card](model_card.md).

---

## Reflection

Building this made the "magic" of recommendation feel a lot more mechanical: a
recommendation is just a score, and a score is just a weighted sum of how well a song's
attributes line up with what you asked for. The "prediction" is really a *ranking* of
that arithmetic. What struck me is how much the *weights* — not the code — decide the
personality of the system. Doubling the genre weight quietly turned VibeFinder into a
genre-loyalist that ignored great cross-genre matches.

That's also where bias hides. My catalog has more pop and lofi than metal or country, so
those genres get more chances to reach the top, and a user with niche taste sees a
narrower world — a small-scale "filter bubble." At real scale, the same math running on
skewed data or heavy genre weights can quietly decide what millions of people never hear.
The model isn't unfair on purpose; it just faithfully amplifies whatever the data and the
weights already lean toward.
