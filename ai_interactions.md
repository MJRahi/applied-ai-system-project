# AI Interactions Log

> **Stretch features only.** Only fill in the sections that apply to stretch features you attempted. If you did not attempt a stretch feature, leave its section blank or delete it. This file is not required for the core project.

---

## Agentic Workflow (SF8)

> Document your experience using an AI agent (e.g., Cursor Agent, Claude, Copilot) to make multi-step changes autonomously.

**What task did you give the agent?**

Implement the full CLI-first recommender end to end: load the CSV, score each song
with my Algorithm Recipe, rank the results, and expand the dataset with more genres
and moods for variety.

**Prompts used:**

- "Implement `load_songs` with Python's `csv` module and cast `energy`, `valence`,
  `danceability`, `acousticness` to floats and `id`/`tempo_bpm` to ints."
- "Implement `score_song` using genre +2.0, mood +1.0, energy closeness up to +1.0,
  and a small acoustic term — and return both a score and a list of reason strings."
- "Add 8–10 songs to songs.csv covering genres/moods not already present (metal,
  classical, country, disco, hip hop, r&b, folk, reggae)."
- "Add 5 advanced attributes (popularity, release_decade, mood_tags, instrumentalness,
  liveness) to the dataset and update score_song to reward them when the user asks."
- "Add a diversity penalty option that lowers a song's score when its artist or genre
  already appears in the chosen top list."

**What did the agent generate or change?**

- `src/recommender.py`: `load_songs`, `score_song`, `recommend_songs`, the `Recommender`
  class, advanced-feature scoring, the `ScoringStrategy` registry, and the diversity
  penalty in `recommend_songs`.
- `data/songs.csv`: expanded from 10 to 20 songs and from 10 to 15 columns.
- `src/main.py`: four stress-test profiles, a Strategy-mode demo, a diversity demo, and
  a dependency-free ASCII `format_table()` output.
- Added `src/__init__.py` so `python -m src.main` resolves the package import.

**What did you verify or fix manually?**

- Confirmed `pytest` passes (2/2) and `python -m src.main` prints "Loaded songs: 20".
- Checked the energy rule penalizes songs that are too *high* energy as well as too
  low (not just "higher is better").
- Fixed the `main.py` import from `recommender` to `src.recommender`, which was
  needed for the `python -m src.main` run command.
- Made the 5 new `Song` fields optional (defaults) so the existing test constructor,
  which only passes the original fields, keeps working.
- Verified the diversity penalty actually changes the list (it drops the second LoRoom
  track from the lofi profile's top 5).

---

## Design Pattern (SF10)

> Document how AI helped you choose or implement a design pattern.

**Which design pattern did you use?**

The **Strategy pattern**, to support multiple interchangeable scoring modes
(balanced, genre-first, mood-first, energy-focused).

**How did AI help you brainstorm or implement it?**

I asked the AI how to add several ranking modes "without duplicating the scoring code or
writing a big if/elif chain." It suggested the Strategy pattern: keep one scoring
function and represent each mode as an interchangeable object that only supplies a
different set of weights. That kept the required `score_song`/`recommend_songs` functions
intact while making the mode a swappable piece.

**How does the pattern appear in your final code?**

In `src/recommender.py`: the `ScoringStrategy` class wraps a name + a weights dict and
exposes a `score()` method that delegates to the shared `score_song()`. The `STRATEGIES`
dict registers the four modes, and `Recommender` accepts a strategy so its ranking logic
never changes when the mode does. `src/main.py` loops over `STRATEGIES` to demo each one.
