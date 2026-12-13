"""Typing error model (SPEC-002).

Error kinds follow the Gentner/Grudin taxonomy of transcription typing
errors: substitution, omission, insertion, transposition and doubling, plus
Shift-timing ("case") errors.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from natural_type.layout import key_info, neighbours, on_layout
from natural_type.profile import ERROR_KINDS, TypingProfile

# Harder-to-reach keys fail more often.
_SHIFTED_RISK = 1.3
_NUMBER_ROW_RISK = 1.3


@dataclass(frozen=True)
class ErrorEvent:
    """An error about to be made at a position of the intended text.

    ``consumed`` intended characters are replaced on screen by ``typed``.
    """

    kind: str
    consumed: int
    typed: str


def eligible(char: str) -> bool:
    """Whether a character can be the subject of an error (REQ-ERR-010)."""
    return on_layout(char)


def error_probability(char: str, profile: TypingProfile) -> float:
    info = key_info(char)
    if info is None:
        return 0.0
    p = profile.error_rate
    if info.shifted:
        p *= _SHIFTED_RISK
    if info.y == 0:
        p *= _NUMBER_ROW_RISK
    return min(p, 1.0)


def _candidates(text: str, pos: int, rng: random.Random) -> dict[str, ErrorEvent]:
    """Every error kind that applies at ``pos``, with a concrete realisation."""
    c = text[pos]
    nxt = text[pos + 1] if pos + 1 < len(text) else ""
    near = neighbours(c)
    out: dict[str, ErrorEvent] = {}

    if near:
        out["substitution"] = ErrorEvent("substitution", 1, rng.choice(near))
        extra = rng.choice(near)
        typed = c + extra if rng.random() < 0.5 else extra + c
        out["insertion"] = ErrorEvent("insertion", 1, typed)
    out["omission"] = ErrorEvent("omission", 1, "")
    if nxt and on_layout(nxt) and nxt != c:
        out["transposition"] = ErrorEvent("transposition", 2, nxt + c)
    if c.isalnum():
        out["doubling"] = ErrorEvent("doubling", 1, c + c)
    if c.isalpha() and c.isupper():
        if on_layout(nxt) and nxt.isalpha() and nxt.islower() and rng.random() < 0.6:
            # Shift released too late: "THe".
            out["case"] = ErrorEvent("case", 2, c + nxt.upper())
        else:
            # Shift pressed too late: "the" instead of "The".
            out["case"] = ErrorEvent("case", 1, c.lower())
    return out


def maybe_error(text: str, pos: int, profile: TypingProfile, rng: random.Random) -> ErrorEvent | None:
    """Decide whether the typist makes an error at ``text[pos]``.

    Returns ``None`` (type correctly) or the error to make.
    """
    char = text[pos]
    if not eligible(char) or rng.random() >= error_probability(char, profile):
        return None
    options = _candidates(text, pos, rng)
    weights = profile.error_weights.model_dump()
    kinds = [k for k in ERROR_KINDS if k in options and weights[k] > 0]
    if not kinds:
        return None
    kind = rng.choices(kinds, weights=[weights[k] for k in kinds])[0]
    return options[kind]
