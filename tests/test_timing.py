"""SPEC-001 — keystroke timing model."""

from __future__ import annotations

import itertools
import random
import statistics

import pytest
from conftest import english

from natural_type import TypingProfile, plan_text
from natural_type.timing import MIN_INTERVAL, TimingModel

FLAWLESS = TypingProfile(error_rate=0.0)


def char_intervals(plan):
    return [a.delay for a in plan.actions if a.kind == "type"]


@pytest.mark.req("REQ-TIM-001")
@pytest.mark.parametrize("wpm", [20, 55, 90, 140])
def test_mean_interval_matches_wpm(wpm):
    profile = TypingProfile(wpm=wpm, error_rate=0.03)
    plan = plan_text(english(600), profile, seed=1)
    mean = statistics.fmean(char_intervals(plan))
    assert mean == pytest.approx(12 / wpm, rel=0.01)


@pytest.mark.req("REQ-TIM-001")
def test_short_text_is_not_calibrated_but_reasonable():
    plan = plan_text("hi", FLAWLESS, seed=1)
    assert all(a.delay < 6 * FLAWLESS.mean_interval for a in plan.actions if a.kind == "type")


@pytest.mark.req("REQ-TIM-002")
def test_intervals_are_variable_and_right_skewed():
    plan = plan_text(english(2500), FLAWLESS, seed=7)
    iv = char_intervals(plan)
    assert len(iv) >= 2000
    mean, sd = statistics.fmean(iv), statistics.stdev(iv)
    assert sd / mean >= 0.15
    assert mean > statistics.median(iv)


@pytest.mark.req("REQ-TIM-003")
def test_minimum_interval():
    profile = TypingProfile(wpm=250, timing_variability=3, error_rate=0.1)
    plan = plan_text(english(2000), profile, seed=3)
    keyed = [a.delay for a in plan.actions if a.kind in ("type", "backspace")]
    assert min(keyed) >= MIN_INTERVAL


@pytest.mark.req("REQ-TIM-004")
def test_same_finger_slower_than_alternating_hands():
    # "ed": left middle finger twice; "ej": left middle then right index.
    assert TimingModel.digraph_factor("e", "d") > TimingModel.digraph_factor("e", "j")

    rng = random.Random(0)
    model = TimingModel(TypingProfile(), rng)
    same = statistics.fmean(model.keystroke("e", "d") for _ in range(3000))
    alt = statistics.fmean(model.keystroke("e", "j") for _ in range(3000))
    assert same > alt


@pytest.mark.req("REQ-TIM-005")
def test_shifted_characters_are_slower():
    rng = random.Random(0)
    model = TimingModel(TypingProfile(), rng)
    lower = statistics.fmean(model.keystroke(" ", "a") for _ in range(3000))
    upper = statistics.fmean(model.keystroke(" ", "A") for _ in range(3000))
    assert upper > lower


@pytest.mark.req("REQ-TIM-006")
def test_boundary_pauses():
    profile = TypingProfile(error_rate=0, thinking_pause_probability=0)
    plan = plan_text("One, two. Three\nFour", profile, seed=2)
    notes = [a.note for a in plan.actions if a.kind == "pause"]
    assert notes == ["punctuation", "sentence", "paragraph"]

    # Inside a word, punctuation does not pause.
    plan = plan_text("pi is 3.14 and v1.2,x here", profile, seed=2)
    assert [a.note for a in plan.actions if a.kind == "pause"] == []


@pytest.mark.req("REQ-TIM-006")
def test_sentence_pause_longer_than_punctuation_pause():
    rng = random.Random(1)
    model = TimingModel(TypingProfile(), rng)
    sentence = [model.boundary_pause("a. b", 3)[1] for _ in range(500)]
    clause = [model.boundary_pause("a, b", 3)[1] for _ in range(500)]
    assert statistics.median(sentence) > statistics.median(clause)


@pytest.mark.req("REQ-TIM-007")
def test_thinking_pauses_follow_probability():
    text = " ".join(["word"] * 2000)
    never = plan_text(text, TypingProfile(error_rate=0, thinking_pause_probability=0), seed=1)
    assert not any(a.note == "thinking" for a in never.actions)

    p = 0.1
    some = plan_text(text, TypingProfile(error_rate=0, thinking_pause_probability=p), seed=1)
    count = sum(a.note == "thinking" for a in some.actions)
    assert count == pytest.approx(p * 1999, rel=0.25)


@pytest.mark.req("REQ-TIM-008")
def test_hold_times():
    plan = plan_text(english(1500), TypingProfile(error_rate=0.05), seed=4)
    holds = [a.hold for a in plan.actions if a.kind in ("type", "backspace")]
    assert holds and all(0.020 <= h <= 0.300 for h in holds)


@pytest.mark.req("REQ-TIM-008")
@pytest.mark.parametrize("wpm", [40, 150, 250])
def test_hold_released_before_next_press(wpm):
    plan = plan_text(english(800), TypingProfile(wpm=wpm, error_rate=0.05), seed=4)
    keys = [i for i, a in enumerate(plan.actions) if a.kind != "pause"]
    for i, j in itertools.pairwise(keys):
        gap = sum(a.delay for a in plan.actions[i + 1 : j + 1])
        assert plan.actions[i].hold <= max(0.8 * gap, 0.020) + 1e-9


@pytest.mark.req("REQ-TIM-009")
def test_determinism():
    text = english(800)
    a = plan_text(text, TypingProfile(), seed=42)
    b = plan_text(text, TypingProfile(), seed=42)
    c = plan_text(text, TypingProfile(), seed=43)
    assert a.actions == b.actions and a.errors == b.errors
    assert a.actions != c.actions
