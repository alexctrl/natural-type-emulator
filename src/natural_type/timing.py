"""Keystroke timing model (SPEC-001).

Inter-key intervals follow an ex-Gaussian distribution, the sum of a Gaussian
(motor execution) and an exponential (occasional hesitation), multiplied by
digraph-dependent factors and by a slow random "rhythm" drift. Pauses use
log-normal distributions. The planner rescales character intervals afterwards
so that their mean matches the requested WPM exactly (REQ-TIM-001).
"""

from __future__ import annotations

import math
import random

from natural_type.layout import THUMB, key_info
from natural_type.profile import TypingProfile

MIN_INTERVAL = 0.020  # REQ-TIM-003
MIN_HOLD, MAX_HOLD = 0.020, 0.300  # REQ-TIM-008

# Ex-Gaussian shape, as fractions of the mean interval (at variability 1).
_TAU_FRACTION = 0.30  # exponential tail
_SIGMA_FRACTION = 0.18  # Gaussian spread

# Digraph multipliers (Salthouse 1986; Dhakal et al. 2018).
SAME_KEY = 0.90
SAME_FINGER = 1.35
SAME_HAND = 1.05
ALTERNATE_HAND = 0.85
ROW_JUMP = 0.08  # per row travelled
SHIFTED = 1.30
NUMBER_ROW = 1.15
WORD_START = 1.15
OFF_LAYOUT = 1.60  # characters typed via Unicode input (é, emoji...)

# Rhythm drift: AR(1) process on the log of the speed factor.
_DRIFT_PHI = 0.97
_DRIFT_STEP = 0.04

# Log-normal spread of pauses.
_PAUSE_SIGMA = 0.40

CLAUSE_END = ",;:"
SENTENCE_END = ".!?"


class TimingModel:
    """Samples intervals, pauses and hold times for one plan."""

    def __init__(self, profile: TypingProfile, rng: random.Random) -> None:
        self.profile = profile
        self.rng = rng
        self._log_drift = 0.0

    # -- distributions ---------------------------------------------------

    def ex_gaussian(self, mean: float) -> float:
        """Ex-Gaussian sample with the given mean (shape set by variability)."""
        v = self.profile.timing_variability
        tau = mean * _TAU_FRACTION * v
        mu = mean - tau
        sigma = mean * _SIGMA_FRACTION * v
        tail = self.rng.expovariate(1.0 / tau) if tau > 0 else 0.0
        return self.rng.gauss(mu, sigma) + tail

    def lognormal(self, median: float, sigma: float = _PAUSE_SIGMA) -> float:
        if median <= 0:
            return 0.0
        return median * math.exp(self.rng.gauss(0.0, sigma * min(self.profile.timing_variability, 1.5)))

    def _drift(self) -> float:
        step = _DRIFT_STEP * self.profile.timing_variability
        self._log_drift = _DRIFT_PHI * self._log_drift + self.rng.gauss(0.0, step)
        return math.exp(self._log_drift)

    # -- keystrokes ------------------------------------------------------

    @staticmethod
    def digraph_factor(prev: str | None, char: str) -> float:
        """Deterministic multiplier for typing ``char`` right after ``prev``."""
        cur = key_info(char)
        if cur is None:
            return OFF_LAYOUT if char not in "\n\t" else 1.2
        factor = 1.0
        before = key_info(prev)
        if before is not None:
            if before.base == cur.base:
                factor *= SAME_KEY
            elif THUMB not in (before.finger, cur.finger):
                if before.finger == cur.finger:
                    factor *= SAME_FINGER
                elif before.hand != cur.hand:
                    factor *= ALTERNATE_HAND
                else:
                    factor *= SAME_HAND
                factor *= 1.0 + ROW_JUMP * abs(before.y - cur.y)
        if cur.shifted and not (before is not None and before.shifted):
            factor *= SHIFTED
        if cur.y == 0:
            factor *= NUMBER_ROW
        if prev == " ":
            factor *= WORD_START
        return factor

    def keystroke(self, prev: str | None, char: str) -> float:
        """Press-to-press interval before typing ``char`` (uncalibrated)."""
        mean = self.profile.mean_interval
        raw = self.ex_gaussian(mean) * self.digraph_factor(prev, char) * self._drift()
        # Cap the far tail: very long gaps are modelled as explicit pauses.
        return min(max(raw, MIN_INTERVAL), mean * 6)

    def backspace(self, first: bool) -> float:
        """Interval before a backspace. The first one follows the notice pause."""
        mean = self.profile.mean_interval * self.profile.backspace_speed
        if first:
            mean *= 1.2
        return max(self.ex_gaussian(mean) * 0.9, MIN_INTERVAL)

    def hold(self, backspace: bool = False) -> float:
        median = self.profile.key_hold * (0.8 if backspace else 1.0)
        return min(max(median * math.exp(self.rng.gauss(0.0, 0.25)), MIN_HOLD), MAX_HOLD)

    # -- pauses ----------------------------------------------------------

    def boundary_pause(self, text: str, pos: int) -> tuple[str, float] | None:
        """Pause owed before typing ``text[pos]``, as ``(reason, seconds)``.

        Pauses happen at the start of the next word, so ``3.14`` or ``e.g.``
        inside a word do not trigger a sentence pause.
        """
        if pos == 0 or pos >= len(text) or text[pos].isspace():
            return None
        p = self.profile
        prev = text[pos - 1]
        if not prev.isspace():
            return None
        if prev == "\n":
            return "paragraph", self.lognormal(p.paragraph_pause)
        i = pos - 1
        while i >= 0 and text[i] in " \t":
            i -= 1
        word_end = text[i] if i >= 0 else ""
        if word_end and word_end in SENTENCE_END:
            return "sentence", self.lognormal(p.sentence_pause)
        if word_end and word_end in CLAUSE_END:
            return "punctuation", self.lognormal(p.punctuation_pause)
        if self.rng.random() < p.thinking_pause_probability:
            return "thinking", self.lognormal(p.thinking_pause, 0.5)
        return None

    def notice(self) -> float:
        """Pause between the last wrong keystroke and the first backspace."""
        return self.lognormal(self.profile.notice_pause, 0.35)

    def resume(self) -> float:
        """Short re-orientation pause after the last backspace."""
        return self.lognormal(self.profile.mean_interval * 0.6, 0.3)
