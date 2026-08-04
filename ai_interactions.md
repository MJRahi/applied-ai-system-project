# AI Interactions Log

This log documents (1) how I used an AI coding assistant to build VibeFinder, and
(2) the **agentic reasoning traces** the system itself produces at runtime — the
evidence for the *Agentic Workflow Enhancement* stretch feature.

---

## Stretch Feature — Agentic Workflow Enhancement (SF)

> Multi-step reasoning with planning steps and a decision-making chain, with the
> intermediate reasoning traces saved here.

VibeFinder 2.0 implements a **plan → act → critique → refine** decision chain in
[src/agent.py](src/agent.py). For each request the agent plans a taste profile, acts
(scores + ranks the catalog), critiques its own ranked list for concrete defects, and —
if it finds one — refines by choosing a corrective tool (switch scoring strategy or enable
the diversity penalty) and re-acting, up to 3 iterations. The decision at each step is
deterministic and logged, so the reasoning is fully auditable.

The complete, untruncated traces for every request are committed at
[assets/sample_run.txt](assets/sample_run.txt); a full evaluation-harness report is at
[assets/eval_report.txt](assets/eval_report.txt). Two representative traces are embedded
below.

### Trace A — accepted on the first iteration (no defect found)

```
=== REQUEST: 'I want upbeat happy pop for a workout' ===
[planner: offline]  ->  profile: {'genre': 'pop', 'mood': 'happy', 'energy': 0.9, 'acoustic': False}

--- agent transcript (plan -> act -> critique -> refine) ---
  PLAN      offline keyword planner -> {'genre': 'pop', 'mood': 'happy', 'energy': 0.9, 'acoustic': False}
  ACT       iter 1: strategy=balanced, diversity=0.0, top='Sunrise City', confidence=0.76 (HIGH)
  CRITIQUE  iter 1: no issues found — accepting result

Final: strategy=balanced, diversity_penalty=0.0, confidence=0.76 (HIGH), remaining issues=none
```

### Trace B — the decision chain fires (critique detects a defect, refine fixes it)

The agent notices the top-5 repeats one artist (LoRoom), decides to enable the diversity
penalty, and re-acts. Iteration 2 passes critique, so it accepts the improved list.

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
```

**Reproduce:** `python3 -m src.main` (traces print live) or read
[assets/sample_run.txt](assets/sample_run.txt).

---

## Stretch Feature — Test Harness / Evaluation Script (SF)

> A script that runs the system on predefined inputs and prints a pass/fail +
> confidence summary.

[src/evaluate.py](src/evaluate.py) runs the agent over 5 realistic requests plus a
guardrail case, checks each against an automatic criterion, and prints a report card.

**Run:** `python3 -m src.evaluate`  ·  **Committed output:** [assets/eval_report.txt](assets/eval_report.txt)

```
#  Case                         Confidence       Result  Note
1  Free-text upbeat workout pop 0.76 (HIGH)      PASS    top=Sunrise City (pop/happy)
2  Repetitive lofi profile      0.74 (MEDIUM)    PASS    agent diversified; no artist repeats
3  Free-text study lofi parsing 0.74 (MEDIUM)    PASS    parsed low energy + acoustic
4  Structured happy pop         0.76 (HIGH)      PASS    top pick mood matches
5  Unsatisfiable conflict       0.64 (MEDIUM)    PASS    low confidence as expected
6  Guardrail: missing catalog   n/a              PASS    raised FileNotFoundError, no crash

SUMMARY: 6/6 cases passed | avg confidence over agent runs = 0.73
```

---

## How I Collaborated With the AI Assistant (build-time)

> A summary of using an AI assistant to make multi-step changes. The graded
> responsible-AI reflection (one helpful + one flawed suggestion) lives in
> [model_card.md](model_card.md) §9.

**Tasks I gave the assistant:**

- Implement `load_songs` (CSV parsing with numeric casting) and `score_song` (the
  weighted-sum Algorithm Recipe returning a score **and** reason strings).
- Expand `songs.csv` to 20 songs / 15 columns covering more genres and moods.
- Add the Strategy pattern for swappable scoring modes and the diversity penalty.
- Build the agentic `plan → act → critique → refine` loop that reuses the scorer.

**What I verified or fixed manually:**

- Confirmed `pytest` passes (now 9/9) and `python3 -m src.main` loads 20 songs.
- Rewrote an AI-suggested energy score that rewarded *raw* energy into a
  *distance-from-target* rule, so a calm request isn't handed the most hyper track
  (see [model_card.md](model_card.md) §9).
- Verified the diversity penalty actually changes the list (drops the 2nd LoRoom track).
- Made the 5 new `Song` fields optional so the original test constructor still works.
- Fixed the `main.py` import (`recommender` → `src.recommender`) so `python3 -m src.main` runs.

---

## Design Pattern (SF)

**Which pattern:** the **Strategy pattern**, for interchangeable scoring modes
(balanced, genre-first, mood-first, energy-focused).

**How AI helped:** I asked how to add several ranking modes "without duplicating the
scoring code or a big if/elif chain." It suggested the Strategy pattern — one scoring
function, each mode an interchangeable object supplying different weights.

**Where it appears:** the `ScoringStrategy` class and `STRATEGIES` registry in
[src/recommender.py](src/recommender.py). These modes became the agent's *refine tools*
(e.g. switching to `mood-first` when a mood mismatch is detected).
