"""SPEC-002 — typing errors and corrections."""

from __future__ import annotations

import random
from collections import Counter

import pytest
from conftest import english, random_text

from natural_type import ErrorWeights, TypingProfile, plan_text
from natural_type.errors import _candidates
from natural_type.layout import KEYS, neighbours
from natural_type.planner import _WORD_BOUNDARY
from natural_type.profile import ERROR_KINDS, PRESETS


@pytest.mark.req("REQ-ERR-001")
@pytest.mark.parametrize("seed", range(40))
def test_rendered_plan_equals_input_random_text(seed):
    rng = random.Random(seed)
    text = random_text(rng, rng.randint(1, 400))
    profile = TypingProfile(error_rate=0.2, max_detection_lag=rng.randint(0, 8))
    plan = plan_text(text, profile, seed=seed)
    assert plan.render() == text


@pytest.mark.req("REQ-ERR-001")
@pytest.mark.parametrize("preset", sorted(PRESETS))
def test_rendered_plan_equals_input_presets(preset, long_text):
    assert plan_text(long_text, PRESETS[preset], seed=5).render() == long_text


@pytest.mark.req("REQ-ERR-001")
def test_line_endings_are_normalised():
    assert plan_text("a\r\nb\rc", TypingProfile(), seed=1).render() == "a\nb\nc"


@pytest.mark.req("REQ-ERR-002")
def test_no_errors_at_zero_rate(long_text):
    plan = plan_text(long_text, TypingProfile(error_rate=0), seed=1)
    assert plan.errors == [] and plan.backspaces == 0
    assert "".join(a.char for a in plan.actions if a.kind == "type") == long_text


@pytest.mark.req("REQ-ERR-003")
def test_error_frequency():
    text = " ".join(["the quick brown fox jumps over the lazy dog"] * 120)[:5000]
    eligible = len(text)
    for rate in (0.01, 0.03, 0.08):
        total = 0
        for seed in range(4):
            total += len(plan_text(text, TypingProfile(error_rate=rate), seed=seed).errors)
        assert total / 4 == pytest.approx(rate * eligible, rel=0.30), rate


@pytest.mark.req("REQ-ERR-004")
def test_all_kinds_occur(long_text):
    text = long_text.title()
    plan = plan_text(text, TypingProfile(error_rate=0.25), seed=11)
    assert set(Counter(e.kind for e in plan.errors)) == set(ERROR_KINDS)


@pytest.mark.req("REQ-ERR-004")
@pytest.mark.parametrize("kind", ERROR_KINDS)
def test_zero_weight_never_produced(kind, long_text):
    weights = ErrorWeights(**{kind: 0})
    plan = plan_text(long_text.title(), TypingProfile(error_rate=0.25, error_weights=weights), 3)
    assert kind not in {e.kind for e in plan.errors}
    assert plan.errors


@pytest.mark.req("REQ-ERR-004")
def test_kind_realisations():
    rng = random.Random(0)
    for _ in range(200):
        c = _candidates("Thanks", 0, rng)
        assert c["omission"].typed == "" and c["omission"].consumed == 1
        assert c["transposition"].typed == "hT" and c["transposition"].consumed == 2
        assert c["doubling"].typed == "TT"
        assert c["case"].typed in ("TH", "t")
        assert c["substitution"].typed in neighbours("T")
        ins = c["insertion"].typed
        assert len(ins) == 2 and "T" in ins and (set(ins) - {"T"}) <= set(neighbours("T"))
    # No doubling/case for punctuation; no transposition before an off-layout char.
    c = _candidates(",é", 0, rng)
    assert "doubling" not in c and "case" not in c and "transposition" not in c


@pytest.mark.req("REQ-ERR-004")
def test_planned_errors_match_their_kind(long_text):
    plan = plan_text(long_text, TypingProfile(error_rate=0.2), seed=8)
    for e in plan.errors:
        assert e.typed != e.intended
        assert long_text[e.position : e.position + len(e.intended)] == e.intended


@pytest.mark.req("REQ-ERR-005")
def test_neighbours_are_adjacent_on_qwerty():
    assert set(neighbours("g")) == set("tyfhvb")
    assert set(neighbours("a")) == set("qwsz")
    assert set(neighbours("S")) == set("WEADZX")
    assert set(neighbours(" ")) == set("cvbnm")
    for char in KEYS:
        for n in neighbours(char):
            assert KEYS[n].shifted == KEYS[char].shifted or char == " "
            if char.isalpha():
                assert n.isalpha()


@pytest.mark.req("REQ-ERR-005")
def test_substitutions_use_neighbours(long_text):
    plan = plan_text(long_text, TypingProfile(error_rate=0.2), seed=9)
    subs = [e for e in plan.errors if e.kind == "substitution"]
    assert subs
    for e in subs:
        assert e.typed in neighbours(e.intended)


@pytest.mark.req("REQ-ERR-006")
@pytest.mark.parametrize("lag", [0, 1, 3, 7])
def test_detection_lag_bounded(lag, long_text):
    profile = TypingProfile(error_rate=0.1, max_detection_lag=lag, detection_probability=0.1)
    plan = plan_text(long_text, profile, seed=lag)
    assert plan.errors
    for e in plan.errors:
        assert e.detected_after is not None and e.detected_after <= lag


@pytest.mark.req("REQ-ERR-006")
def test_word_boundary_detection():
    text = english(3000)
    eager = TypingProfile(
        error_rate=0.1, detection_probability=0.05, max_detection_lag=20, word_boundary_detection=1.0
    )
    plan = plan_text(text, eager, seed=2)
    # With certain boundary detection and a weak per-key chance, errors are
    # noticed no later than right after the next word boundary.
    for e in plan.errors:
        end = e.position + len(e.intended)
        rest = text[end:]
        to_boundary = next((i + 1 for i, ch in enumerate(rest) if ch in _WORD_BOUNDARY), len(rest))
        assert e.detected_after <= max(to_boundary, 1)


@pytest.mark.req("REQ-ERR-007")
def test_correction_sequence():
    profile = TypingProfile(error_rate=0.15, uncorrected_error_rate=0)
    text = english(1500)
    plan = plan_text(text, profile, seed=12)
    actions = plan.actions
    screen: list[str] = []
    i = 0
    corrections = 0
    while i < len(actions):
        a = actions[i]
        if a.kind == "backspace":
            # The run must be preceded by the notice pause.
            assert actions[i - 1].kind == "pause" and actions[i - 1].note == "notice error"
            run = 0
            while i < len(actions) and actions[i].kind == "backspace":
                screen.pop()
                run += 1
                i += 1
            corrections += 1
            # After the run, the screen is a correct prefix of the text.
            assert text.startswith("".join(screen))
            continue
        if a.kind == "type":
            screen.append(a.char)
        i += 1
    assert corrections > 0
    bs = [a.delay for a in actions if a.kind == "backspace"]
    ch = [a.delay for a in actions if a.kind == "type"]
    assert sum(bs) / len(bs) < sum(ch) / len(ch)


@pytest.mark.req("REQ-ERR-007")
def test_backspaces_return_exactly_to_the_divergence_point():
    plan = plan_text("abcdefghij" * 50, TypingProfile(error_rate=0.2), seed=4)
    text = plan.text
    corrected = iter(e for e in plan.errors if e.corrected)
    screen: list[str] = []
    error = None
    for a in plan.actions:
        if a.kind == "pause" and a.note == "notice error":
            error = next(corrected)
            assert len(screen) >= error.position
        elif a.kind == "pause" and a.note == "resume":
            # Every wrong character, and nothing more, was removed.
            assert "".join(screen) == text[: error.position]
        elif a.kind == "backspace":
            screen.pop()
        elif a.kind == "type":
            screen.append(a.char)
    assert next(corrected, None) is None
    assert "".join(screen) == text


@pytest.mark.req("REQ-ERR-008")
def test_errors_do_not_overlap_and_planning_terminates():
    text = english(4000)
    profile = TypingProfile(error_rate=0.3, max_detection_lag=20, detection_probability=0.01)
    plan = plan_text(text, profile, seed=1)
    assert plan.render() == text
    positions = [e.position for e in plan.errors]
    assert positions == sorted(positions) and len(set(positions)) == len(positions)


@pytest.mark.req("REQ-ERR-009")
def test_uncorrected_errors_stay(long_text):
    plan = plan_text(long_text, TypingProfile(error_rate=0.05, uncorrected_error_rate=1), seed=6)
    assert plan.errors and all(not e.corrected for e in plan.errors)
    assert plan.backspaces == 0
    assert plan.render() != long_text


@pytest.mark.req("REQ-ERR-010")
def test_off_layout_and_control_characters_typed_verbatim():
    text = "é\n\tç€😀ü" * 200
    plan = plan_text(text, TypingProfile(error_rate=0.3), seed=1)
    assert plan.errors == [] and plan.backspaces == 0
    assert plan.render() == text
