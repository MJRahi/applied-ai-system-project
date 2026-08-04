# 🎵 VibeFinder 2.0 — An Agentic Music Recommender

## Base Project (Modules 1–3)

This project extends **VibeFinder 1.0 — "Music Recommender Simulation,"** my
content-based recommender from Modules 1–3. The original goal was to demystify how
streaming apps turn data into predictions: it read a catalog of songs from a CSV,
scored each song against a stated taste profile (genre, mood, energy, acoustic
preference) using a hand-tuned weighted-sum "Algorithm Recipe," and printed a ranked
top-k list with a plain-language reason for every pick. It was purely deterministic —
no planning, no self-correction, no notion of how confident it was.

## Title and Summary

**VibeFinder 2.0** keeps that transparent scoring engine but wraps it in an **agentic
workflow** that can *plan, act, check its own work, and refine* — the applied-AI feature
required for this project. Instead of scoring once and printing, the agent turns a
request into a profile, ranks the catalog, **critiques its own output** for quality
problems (wrong mood on the top pick, one genre monopolizing the list, a repeated
artist, or low confidence), and **takes corrective action** — switching scoring strategy
or enabling a diversity penalty — until the result is good or it runs out of attempts.
Every run prints a full reasoning transcript and a confidence score.

This matters because a raw ranked list can *look* right while quietly being biased or
repetitive. The agent makes the system inspect and defend its own recommendations rather
than trusting the first sort — a small, legible model of the "plan → act → verify" loop
behind real agentic AI.

---

## Architecture Overview

The system architecture is defined as a Mermaid source file at
[diagrams/architecture.mmd](diagrams/architecture.mmd) (rendered preview:
[assets/architecture.png](assets/architecture.png)).

![System architecture diagram](assets/architecture.png)

Data flows through four layers:

1. **Input** — a user request (free text like *"chill acoustic lofi to study to"* or a
   structured profile dict) plus the 20-song catalog in [data/songs.csv](data/songs.csv).
2. **Agentic Workflow** ([src/agent.py](src/agent.py)) — the core loop:
   - **PLAN** turns the request into a taste profile (Claude if an API key is present,
     otherwise a deterministic keyword parser — the loop is identical either way).
   - **ACT** scores and ranks the catalog with the current strategy.
   - **CRITIQUE** inspects the ranked list for concrete problems.
   - **REFINE** maps the top problem to a fix and loops back to ACT (max 3 iterations).
3. **Recommender Engine** ([src/recommender.py](src/recommender.py)) — the deterministic
   Modules 1–3 core: `normalize_prefs()` (a guardrail that clamps energy to 0–1 and
   lowercases strings), `score_song()` (the weighted-sum recipe), `recommend_songs()`
   (sort + optional diversity penalty), and `score_confidence()` (rates the #1 pick).
4. **Verification** — `pytest` unit tests over both the engine and the agent loop, plus a
   human-evaluation table (below). Where a human checks the AI's output is drawn
   explicitly in the diagram.

An **optional Claude layer** ([src/llm.py](src/llm.py)) enriches the PLAN step and adds a
natural-language second-opinion critique when `ANTHROPIC_API_KEY` is set. The system is
fully functional and reproducible **offline** — Claude is a capability boost, never a
dependency.

---

## Setup Instructions

1. **(Optional) create a virtual environment:**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate      # Mac or Linux
   .venv\Scripts\activate         # Windows
   ```

2. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

3. **Run the system (offline, no API key required):**

   ```bash
   python3 -m src.main
   ```

4. **Optional flags:**

   ```bash
   VIBEFINDER_LOG=INFO python3 -m src.main      # verbose logging / guardrail messages
   ANTHROPIC_API_KEY=sk-... python3 -m src.main # enable live Claude planning + critique
   ```

5. **Run the tests:**

   ```bash
   pytest
   ```

6. **Run the evaluation harness (report card over predefined inputs):**

   ```bash
   python3 -m src.evaluate
   ```

The full captured output of a run lives in [assets/sample_run.txt](assets/sample_run.txt),
the test run in [assets/test_run.txt](assets/test_run.txt), and the evaluation report in
[assets/eval_report.txt](assets/eval_report.txt) — so all behavior below can be verified
without executing anything.

---

## Sample Interactions

Three real runs, copied verbatim from `python3 -m src.main`. They show the agent
**accepting** a good result, **self-correcting** a repetitive one, and detecting a
conflict it can't fully satisfy.

### 1. Free-text request → accepted on first try

The offline planner parses the sentence into a profile, ranks the catalog, and the
critic finds no problems, so the result is accepted immediately with HIGH confidence.

```
=== REQUEST: 'I want upbeat happy pop for a workout' ===
[planner: offline]  ->  profile: {'genre': 'pop', 'mood': 'happy', 'energy': 0.9, 'acoustic': False}

--- agent transcript (plan -> act -> critique -> refine) ---
  PLAN      offline keyword planner -> {'genre': 'pop', 'mood': 'happy', 'energy': 0.9, 'acoustic': False}
  ACT       iter 1: strategy=balanced, diversity=0.0, top='Sunrise City', confidence=0.76 (HIGH)
  CRITIQUE  iter 1: no issues found — accepting result

Final: strategy=balanced, diversity_penalty=0.0, confidence=0.76 (HIGH), remaining issues=none

| # | Title            | Artist        | Genre/Mood      | Score | Reasons                                                              |
| 1 | Sunrise City     | Neon Echo     | pop/happy       | 4.33  | genre match: pop (+2.0); mood match: happy (+1.0); energy +0.92; ... |
| 2 | Gym Hero         | Max Pulse     | pop/intense     | 3.44  | genre match: pop (+2.0); energy close to 0.9 (+0.97); ...            |
| 3 | Sunset Boulevard | Disco Fever   | disco/happy     | 2.44  | mood match: happy (+1.0); energy close to 0.9 (+0.98); ...           |
```

### 2. Request that triggers self-correction (plan → act → **critique → refine** → act)

The lofi profile surfaces two songs by the same artist (LoRoom). The critic flags
`artist_repetition`, and the agent **refines** by turning on the diversity penalty, then
re-acts and accepts the improved, less-repetitive list.

```
=== REQUEST: {'genre': 'lofi', 'mood': 'chill', 'energy': 0.4, 'acoustic': True} ===

--- agent transcript (plan -> act -> critique -> refine) ---
  PLAN      structured profile provided: {'genre': 'lofi', 'mood': 'chill', 'energy': 0.4, 'acoustic': True}
  ACT       iter 1: strategy=balanced, diversity=0.0, top='Library Rain', confidence=0.59 (MEDIUM)
  CRITIQUE  iter 1: issues = ['artist_repetition']
  REFINE    iter 1: results were repetitive -> turn on the diversity penalty (0.75)
  ACT       iter 2: strategy=balanced, diversity=0.75, top='Library Rain', confidence=0.74 (MEDIUM)
  CRITIQUE  iter 2: no issues found — accepting result

Final: strategy=balanced, diversity_penalty=0.75, confidence=0.74 (MEDIUM), remaining issues=none

| # | Title              | Artist         | Genre/Mood    | Score | Reasons                                            |
| 1 | Library Rain       | Paper Lanterns | lofi/chill    | 4.38  | genre match: lofi (+2.0); mood match: chill (+1.0) |
| 2 | Midnight Coding    | LoRoom         | lofi/chill    | 3.58  | ...; diversity penalty (-0.75)                     |
| 3 | Spacewalk Thoughts | Orbit Bloom    | ambient/chill | 2.34  | mood match: chill (+1.0); energy close to 0.4      |
```

### 3. Strategy comparison (same profile, different scoring "personality")

Below the agent runs, `main.py` demos the Strategy pattern by scoring one profile
(`pop / happy / energy 0.5`) under each mode. Switching from `balanced` to `mood-first`
reshuffles the ranking, showing the weights — not the code — drive behavior.

```
Profile: genre=pop, mood=happy, energy=0.5

=== mode = mood-first ===
| 1 | Sunrise City     | Neon Echo     | pop/happy       | 4.25 | mood match: happy (+3.0); genre match: pop (+0.5); ... |
| 2 | Sunset Boulevard | Disco Fever   | disco/happy     | 3.77 | mood match: happy (+3.0); ...                         |
| 3 | Rooftop Lights   | Indigo Parade | indie pop/happy | 3.70 | mood match: happy (+3.0); ...                         |
```

*(Tables are trimmed here for width; the full untruncated output is in
[assets/sample_run.txt](assets/sample_run.txt).)*

---

## Design Decisions

- **Extend, don't replace.** The Modules 1–3 scorer (`score_song`) is untouched and still
  fully tested. The agent *wraps* it, so the new applied-AI behavior is layered on top of
  a known-good core instead of rewriting it. The old Strategy-pattern and diversity-penalty
  extensions became the agent's *corrective tools*, which is why they earned their keep.
- **Offline-first, Claude-optional.** I deliberately made the system deterministic and
  runnable with **no API key** so grading is reproducible on any machine, then let Claude
  *enrich* two steps (planning free text, a second-opinion critique). Trade-off: the
  offline keyword planner is dumber than Claude, but the whole loop stays legible and free
  to run. The agent's *decisions* are always driven by deterministic critique logic, never
  by an opaque model call.
- **Confidence drives behavior, not just display.** `score_confidence()` blends how strong
  the top score is with how far it beats #2. It's surfaced to the user *and* consumed by
  the critic (`low_confidence` is a fixable issue), so it changes what the system does.
- **Guardrails over crashes.** `load_songs` skips malformed rows and raises a clear error
  on an empty catalog; `normalize_prefs` clamps out-of-range energy and lowercases input
  so a bad profile can't silently poison scoring. Logging is opt-in via `VIBEFINDER_LOG`.

---

## Testing Summary

Reliability is measured three ways: a **pytest suite**, a **standalone evaluation
harness**, and a **human-evaluation table** — plus **confidence scoring** and **guardrails**
that are exercised throughout.

### Evaluation harness (`python3 -m src.evaluate`)

Runs the agent over 5 realistic requests + 1 guardrail case and prints a report card
([assets/eval_report.txt](assets/eval_report.txt)). Verbatim output:

```
#  Case                         Confidence       Result  Note
1  Free-text upbeat workout pop 0.76 (HIGH)      PASS    top=Sunrise City (pop/happy), wanted pop/happy
2  Repetitive lofi profile      0.74 (MEDIUM)    PASS    agent diversified; no artist repeats
3  Free-text study lofi parsing 0.74 (MEDIUM)    PASS    parsed low energy + acoustic
4  Structured happy pop         0.76 (HIGH)      PASS    top pick mood matches
5  Unsatisfiable conflict       0.64 (MEDIUM)    PASS    low confidence as expected
6  Guardrail: missing catalog   n/a              PASS    raised FileNotFoundError, no crash

SUMMARY: 6/6 cases passed | avg confidence over agent runs = 0.73
```

### Guardrail / reliability behavior (reproducible)

Guardrails handle bad input instead of crashing. Example — a profile with out-of-range
energy is clamped and its strings lowercased before scoring (run with `VIBEFINDER_LOG=INFO`):

```
>>> from src.recommender import normalize_prefs
>>> normalize_prefs({"genre": "POP", "mood": "Happy", "energy": 1.7})
WARNING:vibefinder.recommender:Clamped target energy 1.7 -> 1.00 (valid range 0..1)
{'genre': 'pop', 'mood': 'happy', 'energy': 1.0}
```

An empty or missing catalog raises a clear error rather than returning silently:

```
>>> from src.recommender import load_songs
>>> load_songs("empty.csv")
ValueError: No valid songs loaded from 'empty.csv' — is the catalog empty?
```

### Automated tests (`pytest`)

**9 of 9 automated tests pass** ([assets/test_run.txt](assets/test_run.txt)). Coverage
spans the deterministic engine (2 tests) and the agent loop + guardrails (7 tests):

- The agent returns a full top-k list **and** a plan/act/critique transcript.
- The offline planner correctly parses free text into a profile.
- The agent **actually refines** on artist repetition (diversity penalty turns on and the
  final list no longer repeats an artist).
- The critic flags a mood mismatch on the #1 pick.
- Guardrails hold: bad energy is clamped to `[0, 1]`; an empty catalog raises cleanly.
- Confidence is higher for a clear winner than a near-tie.

**What worked:** the critique→refine loop reliably fixes the repetitive-lofi case, and the
guardrails made bad input a non-event. **What was harder:** confidence is only *relative*
to the catalog — a "MEDIUM" doesn't mean the pick is objectively mediocre, just that #2 is
close. **What I learned:** testing an agent means asserting on its *process* (did it refine?
what's in the transcript?), not only its final output.

### Human Evaluation

I reviewed the agent's output on a set of requests and scored each against a criterion:

| Test Input | Evaluation Criteria | Result |
|---|---|---|
| `"I want upbeat happy pop for a workout"` | Top pick is pop **and** happy | ✅ Pass — *Sunrise City* (pop/happy) |
| `{"genre":"lofi","mood":"chill","energy":0.4,"acoustic":true}` | No artist repeats in final top-5 | ✅ Pass — agent enabled diversity penalty |
| `"chill acoustic lofi to study to"` | Parses to low-energy + acoustic profile | ✅ Pass — energy 0.4, acoustic true |
| `{"genre":"pop","mood":"happy","energy":0.9,"acoustic":false}` | #1 pick matches requested mood | ✅ Pass — no mood-mismatch flagged |
| Empty catalog (`empty.csv`) | Fails gracefully, no crash | ✅ Pass — raises clear `ValueError` |
| `{"genre":"ambient","mood":"melancholy","energy":0.9}` | Honestly surfaces an unsatisfiable request | ⚠️ Partial — returns a low-energy top pick; confidence correctly drops but no explicit "conflict" flag |

**Summary:** 5 of 6 pass cleanly; the 6th (a genuinely contradictory profile — high-energy
*melancholy ambient* doesn't exist in the catalog) exposes a real limitation: the agent
lowers its confidence but doesn't yet *tell the user* the request can't be satisfied.

---

## Stretch Features Implemented

Two optional stretch features are complete (see the Grading Rubric for point values):

- **Agentic Workflow Enhancement** — the system uses a multi-step planning + decision
  chain (`plan → act → critique → refine`), and the intermediate **reasoning traces are
  saved** to [ai_interactions.md](ai_interactions.md) and
  [assets/sample_run.txt](assets/sample_run.txt).
- **Test Harness / Evaluation Script** — [src/evaluate.py](src/evaluate.py) runs the
  system on predefined inputs and prints a pass/fail + confidence summary
  (`python3 -m src.evaluate`; committed output in
  [assets/eval_report.txt](assets/eval_report.txt)).

---

## Limitations and Risks

- Tiny 20-song catalog, so variety is limited and the diversity penalty has little to work
  with in sparse genres.
- No lyrics, audio, or language understanding — only the CSV attributes.
- Genre is weighted heavily in the `balanced` recipe, so it can over-favor whichever genre
  has the most songs (a small "filter bubble"). The agent's critique mitigates this but
  doesn't eliminate it.
- No user memory — it can't learn from feedback across runs.
- The offline planner is keyword-based, so unusual phrasings may parse imperfectly when no
  Claude key is present.

More detail — including the graded responsible-AI reflection — is in the
[Model Card](model_card.md).

---

## Reflection

My full reflection on collaborating with AI (one helpful suggestion, one flawed one) and
the system's limitations is in **[model_card.md](model_card.md)**, as required. In short:
building the agent made the "intelligence" of a recommender feel mechanical and honest —
a recommendation is a weighted sum, and an *agent* is just that sum plus a checklist of
ways it can be wrong and a plan for each. The interesting engineering wasn't making it
rank; it was making it **doubt its own ranking** and act on the doubt.
