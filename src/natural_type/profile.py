"""Typing profiles: every tunable parameter of the timing and error models.

See docs/algorithm.md for what each parameter means and where the defaults
come from.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

ERROR_KINDS = ("substitution", "omission", "insertion", "transposition", "doubling", "case")


class ErrorWeights(BaseModel):
    """Relative weights of each error kind. They need not sum to 1."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    substitution: float = Field(0.40, ge=0)
    omission: float = Field(0.17, ge=0)
    insertion: float = Field(0.15, ge=0)
    transposition: float = Field(0.13, ge=0)
    doubling: float = Field(0.08, ge=0)
    case: float = Field(0.07, ge=0)


class TypingProfile(BaseModel):
    """All parameters of a simulated typist. Durations are in seconds."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    # --- speed and rhythm (SPEC-001) ---
    wpm: float = Field(55.0, ge=5, le=250, description="Words per minute (5 chars = 1 word).")
    timing_variability: float = Field(
        1.0, ge=0, le=3, description="Scales the spread of keystroke intervals; 0 = metronome."
    )

    # --- errors (SPEC-002) ---
    error_rate: float = Field(0.025, ge=0, le=0.3, description="Error probability per character.")
    uncorrected_error_rate: float = Field(
        0.0, ge=0, le=1, description="Fraction of errors the typist never notices."
    )
    detection_probability: float = Field(
        0.6, gt=0, le=1, description="Chance per keystroke of noticing a pending error."
    )
    max_detection_lag: int = Field(
        5, ge=0, le=20, description="Errors are always noticed after this many keystrokes."
    )
    word_boundary_detection: float = Field(
        0.7, ge=0, le=1, description="Chance of noticing a pending error at the end of a word."
    )
    error_weights: ErrorWeights = Field(default_factory=ErrorWeights)

    # --- pauses (medians of log-normal distributions) ---
    punctuation_pause: float = Field(0.25, ge=0, le=10)
    sentence_pause: float = Field(0.6, ge=0, le=10)
    paragraph_pause: float = Field(1.2, ge=0, le=20)
    thinking_pause_probability: float = Field(0.03, ge=0, le=1)
    thinking_pause: float = Field(1.2, ge=0, le=20)
    notice_pause: float = Field(0.35, ge=0, le=5, description="Pause before correcting an error.")

    # --- motor details ---
    backspace_speed: float = Field(
        0.65, ge=0.2, le=2, description="Backspace interval as a fraction of the mean interval."
    )
    key_hold: float = Field(0.085, ge=0.03, le=0.25, description="Median key hold time.")

    @property
    def mean_interval(self) -> float:
        """Mean press-to-press interval for character keys: 12 / WPM seconds."""
        return 12.0 / self.wpm


PRESETS: dict[str, TypingProfile] = {
    # Slower typists make relatively more substitutions (Dhakal et al. 2018).
    "slow": TypingProfile(
        wpm=32,
        timing_variability=1.3,
        error_rate=0.045,
        detection_probability=0.5,
        thinking_pause_probability=0.05,
        error_weights=ErrorWeights(
            substitution=0.50,
            omission=0.13,
            insertion=0.12,
            transposition=0.10,
            doubling=0.08,
            case=0.07,
        ),
    ),
    "average": TypingProfile(),
    # Skilled typists make relatively more insertions and omissions.
    "fast": TypingProfile(
        wpm=85,
        timing_variability=0.8,
        error_rate=0.015,
        detection_probability=0.7,
        thinking_pause_probability=0.015,
        sentence_pause=0.45,
        error_weights=ErrorWeights(
            substitution=0.28,
            omission=0.22,
            insertion=0.22,
            transposition=0.16,
            doubling=0.07,
            case=0.05,
        ),
    ),
    "flawless": TypingProfile(error_rate=0.0),
}

DEFAULT_PRESET = "average"


def resolve_profile(preset: str = DEFAULT_PRESET, overrides: dict[str, Any] | None = None) -> TypingProfile:
    """Return a preset with ``overrides`` applied, validated.

    ``error_weights`` overrides are merged into the preset's weights, so a
    partial dict such as ``{"error_weights": {"case": 0}}`` keeps the others.

    Raises ``KeyError`` for an unknown preset and ``pydantic.ValidationError``
    for invalid overrides.
    """
    if preset not in PRESETS:
        raise KeyError(f"unknown preset {preset!r}; choose one of {sorted(PRESETS)}")
    data = PRESETS[preset].model_dump()
    for key, value in (overrides or {}).items():
        if key == "error_weights" and isinstance(value, dict):
            data["error_weights"] = {**data["error_weights"], **value}
        else:
            data[key] = value
    return TypingProfile.model_validate(data)
