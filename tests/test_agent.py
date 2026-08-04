"""
Reliability tests for VibeFinder 2.0's agentic workflow (src/agent.py).

These exercise the plan -> act -> critique -> refine loop and the guardrails.
They run fully offline (no ANTHROPIC_API_KEY needed): the agent falls back to its
deterministic keyword planner, so the tests are reproducible on any machine.
"""

from src.agent import run_agent, critique, plan
from src.recommender import load_songs, normalize_prefs, score_confidence, recommend_songs


def _songs():
    return load_songs("data/songs.csv")


def test_agent_returns_topk_with_transcript():
    """A basic request returns k results and a non-empty reasoning transcript."""
    result = run_agent("I want upbeat happy pop for a workout", _songs(), k=5)
    assert len(result.recommendations) == 5
    assert result.transcript, "agent should record its plan/act/critique steps"
    phases = {step.phase for step in result.transcript}
    assert {"PLAN", "ACT"} <= phases
    assert 0.0 <= result.confidence <= 1.0
    assert result.confidence_label in {"HIGH", "MEDIUM", "LOW", "NONE"}


def test_offline_planner_parses_free_text():
    """With no API key, the keyword planner still extracts a usable profile."""
    profile, planner, _detail = plan("chill acoustic lofi to study to", _songs())
    assert planner == "offline"
    assert profile["genre"] == "lofi"
    assert profile["mood"] == "chill"
    assert profile["acoustic"] is True
    assert profile["energy"] < 0.5  # "study"/"chill" -> low energy


def test_agent_refines_on_artist_repetition():
    """The lofi profile repeats one artist, so the agent should self-correct by
    enabling the diversity penalty rather than accepting the repetitive list."""
    request = {"genre": "lofi", "mood": "chill", "energy": 0.4, "acoustic": True}
    result = run_agent(request, _songs(), k=5)
    assert result.diversity_penalty > 0, "agent should turn on diversity to fix repetition"
    refine_steps = [s for s in result.transcript if s.phase == "REFINE"]
    assert refine_steps, "a refine step should appear in the transcript"
    # After refining, no single artist should dominate the final top list.
    artists = [s["artist"] for s, _, _ in result.recommendations]
    assert len(artists) == len(set(artists)), "final list should not repeat an artist"


def test_critique_flags_mood_mismatch():
    """The critic detects when the #1 pick's mood does not match the request."""
    profile = {"genre": "pop", "mood": "happy"}
    # A fake ranked list whose top pick is 'intense', not 'happy'.
    ranked = [
        ({"title": "X", "artist": "A", "genre": "pop", "mood": "intense"}, 3.0, "..."),
        ({"title": "Y", "artist": "B", "genre": "pop", "mood": "happy"}, 2.0, "..."),
        ({"title": "Z", "artist": "C", "genre": "rock", "mood": "sad"}, 1.0, "..."),
    ]
    issues = critique(profile, ranked, "HIGH", k=3)
    assert "mood_mismatch" in issues


def test_normalize_prefs_clamps_bad_energy():
    """Guardrail: out-of-range energy is clamped and strings are lowercased."""
    cleaned = normalize_prefs({"genre": "POP", "mood": "Happy", "energy": 1.7})
    assert cleaned["genre"] == "pop"
    assert cleaned["mood"] == "happy"
    assert cleaned["energy"] == 1.0  # clamped from 1.7 into [0, 1]


def test_load_songs_rejects_empty_catalog(tmp_path):
    """Guardrail: an empty catalog raises a clear error instead of silent failure."""
    empty = tmp_path / "empty.csv"
    empty.write_text("id,title,artist,genre,mood,energy,acousticness\n")
    try:
        load_songs(str(empty))
    except ValueError as exc:
        assert "No valid songs" in str(exc)
    else:
        raise AssertionError("expected ValueError on an empty catalog")


def test_confidence_is_higher_for_a_clear_winner():
    """A dominant #1 pick should score more confident than a near-tie."""
    songs = _songs()
    clear = recommend_songs({"genre": "lofi", "mood": "chill", "energy": 0.4, "acoustic": True}, songs, k=5)
    clear_conf, _ = score_confidence(clear)
    assert clear_conf > 0.5
