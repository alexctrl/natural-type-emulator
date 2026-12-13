"""Turn a text into a plan: the exact sequence of keystrokes, backspaces and
pauses a human-like typist would produce (SPEC-001, SPEC-002).

Planning is pure and deterministic for a given seed. Executing a plan is the
job of :mod:`natural_type.engine`.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field, replace
from typing import Literal

from natural_type.errors import maybe_error
from natural_type.profile import TypingProfile
from natural_type.timing import MIN_HOLD, MIN_INTERVAL, TimingModel

ActionKind = Literal["type", "backspace", "pause"]
BACKSPACE = "\b"
# A key is released before this fraction of the gap to the next press has elapsed.
HOLD_GAP_FRACTION = 0.8

# Characters after which a typist tends to re-read the word just typed.
_WORD_BOUNDARY = frozenset(" \n\t.,;:!?")


@dataclass(frozen=True)
class Action:
    """One step of a plan.

    ``delay`` is the press-to-press interval before this key is pressed (for
    a pause: the pause length). ``hold`` is how long the key stays down.
    ``progress`` is the position in the intended text after this action.
    """

    kind: ActionKind
    delay: float
    char: str = ""
    hold: float = 0.0
    progress: int = 0
    note: str = ""


@dataclass
class PlannedError:
    kind: str
    position: int  # index in the intended text
    intended: str
    typed: str
    corrected: bool = True
    detected_after: int | None = None  # keystrokes typed after the error before noticing


@dataclass
class Plan:
    text: str
    profile: TypingProfile
    seed: int | None
    actions: list[Action] = field(default_factory=list)
    errors: list[PlannedError] = field(default_factory=list)

    @property
    def duration(self) -> float:
        """Estimated wall-clock time to execute the plan, in seconds."""
        total = sum(a.delay for a in self.actions)
        return total + (self.actions[-1].hold if self.actions else 0.0)

    @property
    def keystrokes(self) -> int:
        return sum(1 for a in self.actions if a.kind == "type")

    @property
    def backspaces(self) -> int:
        return sum(1 for a in self.actions if a.kind == "backspace")

    def render(self) -> str:
        """The text on screen after executing every action (REQ-ERR-001)."""
        return render(self.actions)


def render(actions: list[Action]) -> str:
    buffer: list[str] = []
    for action in actions:
        if action.kind == "type":
            buffer.append(action.char)
        elif action.kind == "backspace" and buffer:
            buffer.pop()
    return "".join(buffer)


@dataclass
class _Pending:
    """An error the typist has made but not noticed yet."""

    error: PlannedError
    buffer_len: int  # characters on screen before the error
    position: int  # index in the intended text where the error started
    lag: int  # keystrokes after which it will certainly be noticed
    since: int = 0  # keystrokes typed since the error


class _Planner:
    def __init__(self, text: str, profile: TypingProfile, seed: int | None) -> None:
        self.text = text
        self.profile = profile
        self.rng = random.Random(seed)
        self.timing = TimingModel(profile, self.rng)
        self.plan = Plan(text=text, profile=profile, seed=seed)
        self.screen: list[str] = []
        self.pos = 0  # next index of the intended text to type
        self.frontier = 0  # furthest index ever reached (REQ-ERR-008)
        self.pending: _Pending | None = None

    # -- emitting --------------------------------------------------------

    def _emit_pause(self, seconds: float, note: str) -> None:
        if seconds > 0:
            self.plan.actions.append(Action("pause", seconds, progress=self.pos, note=note))

    def _emit_char(self, char: str, note: str = "") -> None:
        prev = self.screen[-1] if self.screen else None
        delay = self.timing.keystroke(prev, char)
        self.plan.actions.append(
            Action("type", delay, char, self.timing.hold(), progress=self.pos, note=note)
        )
        self.screen.append(char)
        if self.pending is not None:
            self.pending.since += 1

    def _emit_backspace(self, first: bool) -> None:
        delay = self.timing.backspace(first)
        self.plan.actions.append(
            Action("backspace", delay, BACKSPACE, self.timing.hold(True), progress=self.pos)
        )
        self.screen.pop()

    # -- error handling --------------------------------------------------

    def _sample_lag(self) -> int:
        lag = 0
        p = self.profile
        while lag < p.max_detection_lag and self.rng.random() >= p.detection_probability:
            lag += 1
        return lag

    def _noticed(self) -> bool:
        pending = self.pending
        assert pending is not None
        if self.pos >= len(self.text) or pending.since >= pending.lag:
            return True
        last = self.screen[-1] if self.screen else ""
        return (
            pending.since > 0
            and last in _WORD_BOUNDARY
            and self.rng.random() < self.profile.word_boundary_detection
        )

    def _correct(self) -> None:
        pending = self.pending
        assert pending is not None
        pending.error.detected_after = pending.since
        self.pending = None
        wrong = len(self.screen) - pending.buffer_len
        self._emit_pause(self.timing.notice(), "notice error")
        for i in range(wrong):
            self._emit_backspace(first=i == 0)
        self.pos = pending.position
        self._emit_pause(self.timing.resume(), "resume")

    def _make_error(self) -> bool:
        if self.pending is not None or self.pos < self.frontier:
            return False  # REQ-ERR-008
        event = maybe_error(self.text, self.pos, self.profile, self.rng)
        if event is None:
            return False
        error = PlannedError(
            kind=event.kind,
            position=self.pos,
            intended=self.text[self.pos : self.pos + event.consumed],
            typed=event.typed,
        )
        self.plan.errors.append(error)
        corrected = self.rng.random() >= self.profile.uncorrected_error_rate
        error.corrected = corrected
        pending = _Pending(error, len(self.screen), self.pos, self._sample_lag())
        self.pos += event.consumed
        for char in event.typed:
            self._emit_char(char, note=f"error:{event.kind}")
        if corrected:
            # Typed characters of the error itself don't count towards the lag.
            pending.since = 0
            self.pending = pending
        return True

    # -- main loop -------------------------------------------------------

    def run(self) -> Plan:
        text = self.text
        while self.pos < len(text) or self.pending is not None:
            if self.pending is not None and self._noticed():
                self._correct()
                continue
            if self.pos >= self.frontier:
                reason = self.timing.boundary_pause(text, self.pos)
                if reason is not None:
                    self._emit_pause(reason[1], reason[0])
            first_visit = self.pos >= self.frontier
            if not self._make_error():
                self._emit_char(text[self.pos])
                self.pos += 1
            if first_visit:
                self.frontier = max(self.frontier, self.pos)
        self._calibrate()
        self._fit_holds()
        return self.plan

    def _calibrate(self) -> None:
        """Rescale character intervals so their mean is 12 / WPM (REQ-TIM-001)."""
        typed = [a for a in self.plan.actions if a.kind == "type"]
        if len(typed) < 10:
            return
        mean = sum(a.delay for a in typed) / len(typed)
        scale = self.profile.mean_interval / mean
        # Keep the minimum interval after scaling down (REQ-TIM-003).
        self.plan.actions = [
            replace(a, delay=max(a.delay * scale, MIN_INTERVAL)) if a.kind == "type" else a
            for a in self.plan.actions
        ]

    def _fit_holds(self) -> None:
        """Release each key before the next press is due (REQ-TIM-008).

        Keys never overlap, so a hold longer than the gap to the next press
        would delay every later keystroke. Fast typists' dwell times are
        shorter anyway.
        """
        actions = self.plan.actions
        gap: float | None = None  # time from the current position to the next key press
        for i in range(len(actions) - 1, -1, -1):
            a = actions[i]
            if a.kind == "pause":
                if gap is not None:
                    gap += a.delay
                continue
            if gap is not None:
                limit = max(HOLD_GAP_FRACTION * gap, MIN_HOLD)
                if a.hold > limit:
                    actions[i] = replace(a, hold=limit)
            gap = a.delay


def plan_text(text: str, profile: TypingProfile | None = None, seed: int | None = None) -> Plan:
    """Plan how a human-like typist would type ``text``.

    Line endings are normalised to ``\\n`` first: Enter produces one line break.
    """
    text = normalise_newlines(text)
    return _Planner(text, profile or TypingProfile(), seed).run()


def normalise_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")
