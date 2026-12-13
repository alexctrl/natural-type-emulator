"""Job execution (SPEC-003): replay a plan on a keyboard backend in a thread,
with start delay, pause, resume and cancel.
"""

from __future__ import annotations

import contextlib
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

from natural_type.backends import KeyboardBackend
from natural_type.planner import Plan

_TICK = 0.05  # how often waits check for pause / cancel
_MIN_HOLD = 0.010  # shortest hold used when catching up with the schedule


class JobState(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"

    @property
    def terminal(self) -> bool:
        return self in (JobState.COMPLETED, JobState.CANCELLED, JobState.FAILED)


class JobConflictError(RuntimeError):
    """A job is already active."""


class InvalidTransitionError(RuntimeError):
    """The requested state change is not allowed from the current state."""


class NoJobError(LookupError):
    """No job has been submitted yet."""


@dataclass(frozen=True)
class JobSnapshot:
    id: str
    state: JobState
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    start_delay: float
    actions_done: int
    actions_total: int
    typed_chars: int
    total_chars: int
    estimated_duration_seconds: float
    errors_planned: int
    error: str | None


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Job:
    """One execution of a plan. Use :class:`JobManager` rather than this directly."""

    def __init__(
        self,
        plan: Plan,
        backend: KeyboardBackend,
        start_delay: float = 3.0,
        time_scale: float = 1.0,
    ) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.plan = plan
        self.backend = backend
        self.start_delay = start_delay
        self.time_scale = time_scale
        self._lock = threading.Lock()
        self._state = JobState.PENDING
        self._paused_from = JobState.PENDING
        self._cancel = threading.Event()
        self._unpaused = threading.Event()
        self._unpaused.set()
        self._done = threading.Event()
        self._shift = 0.0  # seconds the timeline was pushed back by pauses
        self.created_at = _now()
        self.started_at: datetime | None = None
        self.finished_at: datetime | None = None
        self._actions_done = 0
        self._typed_chars = 0
        self._error: str | None = None
        self._thread = threading.Thread(target=self._run, name=f"job-{self.id}", daemon=True)

    # -- control (any thread) --------------------------------------------

    def start(self) -> None:
        self._thread.start()

    @property
    def state(self) -> JobState:
        with self._lock:
            return self._state

    def pause(self) -> None:
        with self._lock:
            if self._state not in (JobState.PENDING, JobState.RUNNING):
                raise InvalidTransitionError(f"cannot pause a {self._state.value} job")
            self._paused_from = self._state
            self._state = JobState.PAUSED
            self._unpaused.clear()

    def resume(self) -> None:
        with self._lock:
            if self._state is not JobState.PAUSED:
                raise InvalidTransitionError(f"cannot resume a {self._state.value} job")
            self._state = self._paused_from
            self._unpaused.set()

    def cancel(self) -> None:
        with self._lock:
            if self._state.terminal:
                raise InvalidTransitionError(f"cannot cancel a {self._state.value} job")
            self._cancel.set()
            self._unpaused.set()

    def wait(self, timeout: float | None = None) -> bool:
        """Block until the job is terminal. Returns ``False`` on timeout."""
        return self._done.wait(timeout)

    def snapshot(self) -> JobSnapshot:
        with self._lock:
            return JobSnapshot(
                id=self.id,
                state=self._state,
                created_at=self.created_at,
                started_at=self.started_at,
                finished_at=self.finished_at,
                start_delay=self.start_delay,
                actions_done=self._actions_done,
                actions_total=len(self.plan.actions),
                typed_chars=self._typed_chars,
                total_chars=len(self.plan.text),
                estimated_duration_seconds=round(self.plan.duration + self.start_delay, 3),
                errors_planned=len(self.plan.errors),
                error=self._error,
            )

    # -- worker thread ---------------------------------------------------

    def _wait_until(self, deadline: float) -> bool:
        """Wait until ``self._clock`` reaches ``deadline``, honouring pause.

        Time spent paused shifts the whole remaining timeline, so pausing
        never shortens an interval. Returns ``False`` if cancelled.
        """
        while True:
            if self._cancel.is_set():
                return False
            if not self._unpaused.is_set():
                start = time.monotonic()
                self._unpaused.wait(_TICK)
                self._shift += time.monotonic() - start
                continue
            remaining = deadline + self._shift - time.monotonic()
            if remaining <= 0:
                return True
            time.sleep(min(remaining, _TICK))

    def _finish(self, state: JobState, error: str | None = None) -> None:
        with self._lock:
            self._state = state
            self._error = error
            self.finished_at = _now()
        self._done.set()

    def _run(self) -> None:
        held: str | None = None
        scale = self.time_scale
        try:
            # Every key press is scheduled on an absolute timeline (previous
            # press + interval), so timer overhead never accumulates.
            self._shift = 0.0
            timeline = time.monotonic() + self.start_delay * scale
            if not self._wait_until(timeline):
                self._finish(JobState.CANCELLED)
                return
            with self._lock:
                if self._state is JobState.PENDING:
                    self._state = JobState.RUNNING
                else:  # paused during the countdown, then resumed
                    self._paused_from = JobState.RUNNING
                self.started_at = _now()
            for action in self.plan.actions:
                timeline += action.delay * scale
                if not self._wait_until(timeline):
                    break
                if action.kind != "pause":
                    # If slow OS timers left us behind schedule, shorten the
                    # hold so the lateness drains instead of accumulating.
                    late = max(time.monotonic() - (timeline + self._shift), 0.0)
                    hold = action.hold * scale
                    hold = max(hold - late, min(hold, _MIN_HOLD))
                    held = action.char
                    self.backend.press(held)
                    try:
                        self._hold(hold)
                    finally:
                        self.backend.release(held)
                        held = None
                with self._lock:
                    self._actions_done += 1
                    self._typed_chars = max(self._typed_chars, action.progress)
            if self._cancel.is_set():
                self._finish(JobState.CANCELLED)
            else:
                with self._lock:
                    self._typed_chars = len(self.plan.text)
                self._finish(JobState.COMPLETED)
        except Exception as exc:  # any backend failure fails the job
            if held is not None:
                with contextlib.suppress(Exception):
                    self.backend.release(held)
            self._finish(JobState.FAILED, f"{type(exc).__name__}: {exc}")

    @staticmethod
    def _hold(seconds: float) -> None:
        """Key hold: short and never interrupted, so a key is never left down."""
        if seconds > 0:
            time.sleep(seconds)


class JobManager:
    """Owns the single active job (REQ-JOB-001)."""

    def __init__(
        self,
        backend_factory: Callable[[], KeyboardBackend],
        time_scale: float = 1.0,
    ) -> None:
        self._backend_factory = backend_factory
        self._backend: KeyboardBackend | None = None
        self.time_scale = time_scale
        self._lock = threading.Lock()
        self._job: Job | None = None

    @property
    def backend(self) -> KeyboardBackend:
        if self._backend is None:
            self._backend = self._backend_factory()
        return self._backend

    def submit(self, plan: Plan, start_delay: float = 3.0) -> Job:
        with self._lock:
            if self._job is not None and not self._job.state.terminal:
                raise JobConflictError("a job is already active")
            job = Job(plan, self.backend, start_delay, self.time_scale)
            self._job = job
        job.start()
        return job

    def current(self) -> Job:
        with self._lock:
            if self._job is None:
                raise NoJobError("no job has been submitted")
            return self._job

    def cancel_active(self) -> bool:
        """Cancel the active job if there is one. Used by the kill switch."""
        with self._lock:
            job = self._job
        if job is None or job.state.terminal:
            return False
        try:
            job.cancel()
        except InvalidTransitionError:
            return False
        return True
