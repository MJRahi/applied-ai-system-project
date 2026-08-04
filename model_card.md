# 🎧 Model Card: VibeFinder 2.0 — Agentic Music Recommender

## 1. Model Name

**VibeFinder 2.0** — an agentic extension of VibeFinder 1.0 (the Modules 1–3
content-based recommender).

---

## 2. Intended Use

VibeFinder is a classroom simulation that generates a ranked list of song
recommendations from a small CSV catalog based on a stated taste profile (genre, mood,
energy, acoustic preference). Version 2.0 adds an **agentic workflow** that plans a
profile, ranks the catalog, critiques its own output, and refines it before presenting a
result — every recommendation still comes with a plain-language reason and a confidence
score.

- **What it generates:** a top-k ranked list of songs, each with a score and an
  explanation, plus a reasoning transcript and a confidence rating.
- **Assumptions about the user:** the user can state (or describe in free text) a favorite
  genre, mood, target energy (0–1), and acoustic preference, and that those preferences
  are honest and stable.
- **Real users or exploration?** Classroom exploration only. It teaches how a recommender
  turns data into predictions and how an agent can check its own work — not a production app.

---

## 3. How the Model Works

For each song, VibeFinder starts at zero points and adds points based on how well the song
matches the request:

- Exact **genre** match earns the most (2 points in the balanced recipe).
- Exact **mood** match earns 1 point.
- For **energy**, the closer the song's energy is to the target, the more points (up to 1)
  — so a very calm song scores badly for someone who wants high energy, *and vice versa*.
- A small bonus (up to half a point) rewards **acoustic** songs if the user likes acoustic,
  or non-acoustic songs if they don't.

After scoring, songs are sorted high-to-low and the top few are shown.

**Change from Modules 1–3 (v1.0 → v2.0):** v1.0 scored once and printed. v2.0 wraps that
scorer in a **plan → act → critique → refine** agent (`src/agent.py`). The agent detects
concrete problems — the #1 pick's mood is wrong, one genre monopolizes the list, an artist
repeats, or confidence is low — and takes a corrective action (switch scoring strategy, or
enable the diversity penalty) before re-ranking, up to 3 iterations. An optional Claude
layer (`src/llm.py`) can parse free-text requests and add a second-opinion critique when an
API key is present, but the system runs fully offline and deterministically by default.

---

## 4. Data

- **Size:** 20 songs (expanded from the 10 in the starter file).
- **Genres represented:** pop, lofi, rock, ambient, jazz, synthwave, indie pop, edm, folk,
  hip hop, r&b, metal, classical, country, disco, reggae.
- **Moods represented:** happy, chill, intense, relaxed, focused, moody, confident,
  romantic, aggressive, melancholy, nostalgic.
- **Features:** genre, mood, energy, tempo_bpm, valence, danceability, acousticness, plus 5
  advanced attributes (popularity 0–100, release_decade, mood_tags, instrumentalness,
  liveness).
- **What's missing:** no lyrics, language, or real listening history. Whole swaths of taste
  (era, culture, mood nuance) are unrepresented, and the catalog is skewed toward pop/lofi.

---

## 5. Strengths

- Sensible, intuitive results for clearly-defined profiles ("Chill Lofi" surfaces the
  actual lofi/chill tracks; "Deep Intense Rock" leads with *Storm Runner*).
- The energy rule works in both directions — it penalizes songs that are too *high* energy
  as well as too low.
- Every recommendation is **explainable**: the reasons list makes it obvious why a song
  ranked where it did.
- The agent is **self-correcting and legible**: its transcript shows exactly which problem
  it found and which fix it applied, so its "reasoning" is auditable, not a black box.

---

## 6. Limitations and Bias

The biggest weakness is that **genre dominates too much** in the balanced recipe. Because a
genre match is worth 2.0 points — double a mood match and twice the max energy score — a
song that shares your genre almost always beats a cross-genre song that perfectly matches
your mood and energy. In the "High-Energy Pop" test, *Gym Hero* (pop/**intense**) outranks
*Sunset Boulevard* and *Rooftop Lights*, which actually match the "happy" mood, purely
because it's tagged "pop." This creates a **filter bubble**: the system keeps recommending
the user's home genre. The bias is amplified by the dataset — pop and lofi have the most
songs, so they get the most chances at the top, while single-song genres like metal or
country are easy to miss.

**What the agent does about it (and doesn't):** the critique step *detects* genre monopoly
and artist repetition and can enable the diversity penalty, which mitigates the bubble.
But it cannot invent taste that isn't in a 20-song catalog, and for a genuinely
contradictory request (high-energy *melancholy ambient* — see §7) it lowers its confidence
but does not yet explicitly warn the user that the request is unsatisfiable.

---

## 7. Evaluation and Testing Results

**Automated tests: 9 of 9 pass** (`assets/test_run.txt`), split across the engine
(`tests/test_recommender.py`, 2 tests) and the agent + guardrails
(`tests/test_agent.py`, 7 tests). They assert on the agent's *process* — did it produce a
transcript, did it actually refine on artist repetition, did the critic flag a mood
mismatch — as well as guardrails (energy clamping, empty-catalog error) and confidence
behavior.

**Human evaluation (6 requests, full table in the README):** 5 of 6 passed cleanly. The
6th was a deliberately contradictory profile — `ambient / melancholy / energy 0.9`. The
agent returned *Glass Rivers* (ambient/melancholy, but energy **0.25** vs. the requested
0.9) at MEDIUM (0.64) confidence rather than HIGH. This is the honest failure mode: the
system correctly lowers its confidence when it can't satisfy a request, but it doesn't tell
the user *why*.

**Profile comparisons:** the pop profile floats loud, upbeat tracks to the top; the lofi
profile shifts to quiet, acoustic tracks (target energy flips from 0.9 to 0.35, so the
energy term rewards the opposite end of the catalog). Switching from the balanced to the
mood-first strategy visibly reshuffles the ranking, confirming the weights — not the code —
drive the personality.

---

## 8. Future Work

- **Warn on unsatisfiable requests:** add a critique that flags when the top pick misses a
  hard preference (e.g. energy off by > 0.5) and says so, instead of silently lowering
  confidence.
- **Use the remaining data:** valence, danceability, tempo, and liveness are in the CSV but
  not yet scored.
- **Learn weights from feedback** instead of hand-setting them, a step toward collaborative
  filtering.

---

## 9. Responsible-AI Reflection

### How I collaborated with AI

I used AI as a **pair-programmer and design sounding-board**, not an autopilot. I drove the
architecture decisions (offline-first, agent-wraps-scorer, deterministic critique) and used
AI to scaffold boilerplate (CSV loading, the ASCII table), to suggest formulas, and to
brainstorm the design pattern for swappable scoring modes. Every AI-generated piece went
through my own review: I ran the code, checked the math by hand, and fixed what was wrong
before keeping it. The division of labor was: **I owned the decisions and the verification;
AI accelerated the typing and offered options.**

### One helpful AI suggestion

When I wanted several ranking modes without a sprawling `if/elif` chain, AI suggested the
**Strategy pattern** — keep one `score_song()` function and represent each mode as an
interchangeable object that only supplies a different weights dict. This was genuinely
helpful: it kept the required scoring function intact, made modes swappable, and — crucially
— those same modes later became the *tools my agent uses to refine* (switching to
`mood-first` when a mood mismatch is detected). A clean suggestion that paid off twice.

### One flawed AI suggestion

An early AI suggestion for the energy score rewarded **raw energy** — roughly "more energy =
more points." That's subtly wrong: for a "calm study" request it would rank the most
*hyper* track first, the exact opposite of what the user wants. I caught it while testing
and replaced it with a **distance-from-target** rule, `max(0, 1 - |song.energy - target|)`,
so a song is rewarded for being *close* to the desired energy in either direction. The
lesson: a plausible-looking one-liner from AI can encode the wrong objective, and only
testing against a concrete case ("what should win for someone who wants calm music?")
exposed it.

### Could this AI be misused, and how would I prevent it?

Yes. The recommender is a **weighted sum**, so whoever sets the weights decides what people
hear — and that lever can be abused. Three realistic misuses:

1. **Pay-to-promote / hidden ads.** Cranking the `popularity` weight (or adding a "sponsored"
   term) would quietly float paid tracks to the top while still *looking* like a neutral,
   explainable recommendation.
2. **Filter-bubble amplification.** Leaving genre over-weighted on skewed data traps users in
   their home genre and buries independent or minority-genre artists — at scale, this shapes
   what whole groups of listeners ever discover.
3. **Manipulative "explanations."** Because every pick ships with reason strings, a bad actor
   could keep the reasons that flatter a paid pick and hide the ones that don't, using the
   transparency feature as cover.

**How I designed against it (and would go further):** every score is fully **explainable**
(the reasons list makes weight changes visible to anyone auditing the output); the
**diversity penalty** actively counters genre/artist monopoly; the **evaluation harness**
gives a repeatable audit of behavior on fixed inputs; and the model card states plainly this
is a **classroom simulation, not for real high-stakes ranking**. To harden it for real use I
would log and version the weight set, forbid undisclosed "sponsored" terms, add fairness
checks on genre/artist exposure, and require the reasons shown to be the *complete* set, not
a cherry-picked subset.

### What surprised me while testing reliability

The biggest surprise came from the **contradictory profile** (`ambient / melancholy /
energy 0.9`). I expected the agent to *catch* the conflict, but it happily accepted *Glass
Rivers* — energy **0.25** against a requested **0.9** — and only signaled trouble by dropping
its confidence to MEDIUM (0.64). I'd built critique checks for mood mismatch, genre monopoly,
artist repetition, and low confidence, but **not** for a hard-preference miss on energy, so
the agent had no rule to fire. It taught me that an agent is only as self-aware as the
specific checks you give it — "it seemed to handle it" (confidence dropped) hid the fact that
it never actually *noticed* the impossibility. That gap is now the top item in Future Work
(§8). A smaller surprise: the offline keyword planner parsed free-text requests
("chill acoustic lofi to study to") more reliably than I expected, which is why the system
stays useful even with no API key.

### The system's limitations

VibeFinder only knows 20 songs and four CSV-derived attributes — no audio, lyrics, or
listening history — so it can't capture real musical nuance. Its balanced recipe over-weights
genre, which risks a filter bubble (§6). Its confidence is *relative* to the catalog, not an
absolute quality guarantee. And while the agent can detect and fix repetition or a mood
mismatch, it cannot satisfy a genuinely contradictory request and doesn't yet explain when
it has failed to. It's a faithful, transparent *simulation* of recommender mechanics — and
a reminder that a simple weighted sum, running on skewed data, can quietly shape what a
whole group of listeners ever gets to hear.
