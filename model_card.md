# 🎧 Model Card: Music Recommender Simulation

## 1. Model Name

**VibeFinder 1.0**

---

## 2. Intended Use

VibeFinder is a classroom simulation that generates a ranked list of song
recommendations from a small CSV catalog based on a stated taste profile
(genre, mood, energy, acoustic preference). Every recommendation comes with a
plain-language reason.

- **What it generates:** a top-k ranked list of songs, each with a score and an
  explanation.
- **Assumptions about the user:** the user can state their favorite genre, mood, a
  target energy level (0–1), and whether they like acoustic music. It assumes those
  stated preferences are honest and stable.
- **Real users or exploration?** Classroom exploration only. It is meant to teach how
  recommenders turn data into predictions — not to power a real app.

---

## 3. How the Model Works

Think of it like a judge scoring contestants. For each song, VibeFinder starts at zero
points and adds points based on how well the song matches what you asked for:

- If the **genre** matches exactly, it earns the most points (2 points).
- If the **mood** matches exactly, it earns 1 point.
- For **energy**, the closer the song's energy is to your target, the more points it
  gets (up to 1 point) — so a very calm song scores badly for someone who wants
  high energy.
- A small bonus (up to half a point) rewards **acoustic** songs if you like acoustic,
  or non-acoustic songs if you don't.

After every song has a score, the list is sorted from highest to lowest and the top few
are shown. **Change from the starter logic:** the starter returned the first few songs
unchanged; I implemented real scoring, added an energy-closeness rule and an acoustic
preference term, and made every recommendation return its reasons.

I also added optional upgrades: four **scoring modes** (balanced, genre-first,
mood-first, energy-focused) that just swap the point values, and a **diversity setting**
that lowers a song's score if the same artist or genre already appears in the list, so
one artist can't flood the top results.

---

## 4. Data

- **Size:** 20 songs (expanded from the 10 in the starter file).
- **Genres represented:** pop, lofi, rock, ambient, jazz, synthwave, indie pop, edm,
  folk, hip hop, r&b, metal, classical, country, disco, reggae.
- **Moods represented:** happy, chill, intense, relaxed, focused, moody, confident,
  romantic, aggressive, melancholy, nostalgic.
- **Features:** genre, mood, energy, tempo_bpm, valence, danceability, acousticness,
  plus 5 advanced attributes I added: popularity (0–100), release_decade, mood_tags
  (detailed pipe-separated tags like "euphoric|groovy"), instrumentalness, and liveness.
- **Changes:** I added 10 songs to cover genres and moods the starter lacked (metal,
  classical, country, disco, hip hop, r&b, folk, reggae) and 5 new columns.
- **What's missing:** no lyrics, language, release year, or popularity; no real
  listening history. Whole swaths of taste (era, culture, mood nuance) are unrepresented.

---

## 5. Strengths

- Gives sensible, intuitive results for clearly-defined profiles: "Chill Lofi" surfaces
  the actual lofi/chill tracks, and "Deep Intense Rock" puts *Storm Runner* (rock/intense)
  first.
- The energy-closeness rule works in both directions — it correctly penalizes songs that
  are too *high* energy as well as too low, not just "louder is better."
- Every recommendation is explainable: the reasons list makes it obvious *why* a song
  ranked where it did, which is great for debugging and trust.

---

## 6. Limitations and Bias

The biggest weakness I found is that **genre dominates too much**. Because a genre match
is worth 2.0 points — double a mood match and twice the maximum energy score — a song
that shares your genre almost always beats a song that perfectly matches your mood and
energy but sits in a different genre. During the "High-Energy Pop" test, *Gym Hero*
(pop/**intense**) outranked *Sunset Boulevard* and *Rooftop Lights*, which actually match
the "happy" mood, purely because it was tagged "pop." This creates a **filter bubble**:
the system keeps recommending the user's home genre and rarely introduces good matches
from neighboring styles. The bias is amplified by the dataset — pop and lofi have the
most songs, so they get the most chances to appear at the top, while single-song genres
like metal or country are easy to miss.

---

## 7. Evaluation

- **Profiles tested:** High-Energy Pop, Chill Lofi, Deep Intense Rock, and an adversarial
  "conflicting" profile (ambient/melancholy but energy 0.9).
- **What I looked for:** whether the top-5 changed meaningfully per profile, whether the
  reasons matched the scores, and whether any single song dominated every list.
- **Experiment run:** I doubled the energy weight and cut the genre weight to 0.5. The
  lists became less genre-locked and more energy-driven — different, and arguably more
  "vibe accurate," but no longer respecting the user's stated genre.

**Profile comparisons:**

- *High-Energy Pop vs. Chill Lofi:* The pop profile floats loud, upbeat pop/disco tracks
  to the top; the lofi profile shifts to quiet, acoustic, low-energy lofi. This makes
  sense — the target energy flipped from 0.9 to 0.35, so the energy term rewards the
  opposite end of the catalog.
- *Deep Intense Rock vs. High-Energy Pop:* Both want high energy, so they share some
  songs (*Storm Runner*, *Gym Hero*), but the genre/mood weights split them — rock/intense
  rises for one, pop/happy for the other.
- *Conflicted profile:* Asking for "melancholy" mood but 0.9 energy exposed the conflict.
  The top pick, *Glass Rivers*, is a low-energy ambient song that only won on genre + mood
  and actually scored *poorly* on energy (+0.35). This is a good example of a profile the
  system can't truly satisfy — there simply is no high-energy melancholy ambient track.

**Explaining to a non-programmer:** *Gym Hero* keeps showing up for "Happy Pop" people
because the system counts "same genre" as worth twice as much as "same mood." *Gym Hero*
is pop and loud, so it wins on genre and energy even though its mood is "intense," not
"happy" — the label matters more to the system than the actual feeling of the song.

---

## 8. Future Work

- **Use the remaining data:** valence, danceability, tempo, and liveness are in the CSV
  but not yet scored — adding them would capture "vibe" even more precisely.
- **Learn weights from feedback** instead of hand-setting them, so the recommender adapts
  to a user's likes and skips over time (a step toward collaborative filtering).
- **Smarter explanations** that rank the reasons by how much each one moved the score,
  so the top reason shown is always the most important one.

(Note: two ideas from my earlier plan — adjustable scoring modes and a diversity rule —
are already implemented as optional extensions.)

---

## 9. Personal Reflection

My biggest learning moment was seeing that a "recommendation" is just a sorted list of
weighted sums — the intelligence lives in the *weights*, not in anything magical. AI
tools helped me quickly scaffold the CSV loading and the sorting logic and suggested the
energy-closeness formula, but I had to double-check the math (making sure energy was
penalized in both directions) and verify the reasons actually matched the scores. What
surprised me most is how convincingly a simple weighted sum "feels" like it understands
music, and how easily a single weight choice can quietly bias what a whole group of users
ever gets to hear.
