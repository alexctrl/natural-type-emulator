"""SPEC-003 — job execution."""

from __future__ import annotations

import threading
import time
from types import SimpleNamespace

import pytest
from conftest import english

from natural_type import TypingProfile, plan_text
from natural_type.backends import KillSwitch, RecordingBackend
from natural_type.engine import (
    InvalidTransitionError,
    JobConflictError,
    JobManager,
    JobState,
    NoJobError,
)

TIMEOUT = 10


class GatedBackend(RecordingBackend):
    """Blocks before each press until the test lets it through."""

    def __init__(self) -> None:
        super().__init__()
        self.gate = threading.Semaphore(0)
        self.waiting = threading.Event()

    def press(self, key: str) -> None:
        self.waiting.set()
        self.gate.acquire()
        self.waiting.clear()
        super().press(key)

    def allow(self, n: int = 1) -> None:
        for _ in range(n):
            self.gate.release()


class FailingBackend(RecordingBackend):
    def __init__(self, fail_on: int) -> None:
        super().__init__()
        self.fail_on = fail_on
        self.count = 0

    def press(self, key: str) -> None:
        self.count += 1
        if self.count == self.fail_on:
            super().press(key)
            raise OSError("display went away")
        super().press(key)


def plan(text="hello world", **kw):
    return plan_text(text, TypingProfile(**kw), seed=1)


def wait_for(cond, timeout=TIMEOUT):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if cond():
            return True
        time.sleep(0.005)
    return False


@pytest.mark.req("REQ-JOB-001")
def test_one_active_job():
    backend = GatedBackend()
    mgr = JobManager(lambda: backend, time_scale=0)
    job = mgr.submit(plan(), start_delay=0)
    with pytest.raises(JobConflictError):
        mgr.submit(plan(), start_delay=0)
    job.cancel()
    backend.allow(1000)
    assert job.wait(TIMEOUT)
    second = mgr.submit(plan(), start_delay=0)
    backend.allow(1000)
    assert second.wait(TIMEOUT) and second.state is JobState.COMPLETED


@pytest.mark.req("REQ-JOB-001")
def test_no_job_yet():
    mgr = JobManager(RecordingBackend, time_scale=0)
    with pytest.raises(NoJobError):
        mgr.current()
    assert mgr.cancel_active() is False


@pytest.mark.req("REQ-JOB-002")
def test_state_machine():
    backend = GatedBackend()
    mgr = JobManager(lambda: backend, time_scale=0)
    job = mgr.submit(plan(), start_delay=0)
    with pytest.raises(InvalidTransitionError):
        job.resume()
    assert wait_for(backend.waiting.is_set)
    assert job.state is JobState.RUNNING
    job.pause()
    assert job.state is JobState.PAUSED
    with pytest.raises(InvalidTransitionError):
        job.pause()
    job.resume()
    assert job.state is JobState.RUNNING
    backend.allow(1000)
    assert job.wait(TIMEOUT)
    assert job.state is JobState.COMPLETED
    for op in (job.pause, job.resume, job.cancel):
        with pytest.raises(InvalidTransitionError):
            op()
    assert job.state is JobState.COMPLETED


@pytest.mark.req("REQ-JOB-002")
def test_cancel_from_each_state():
    # pending
    mgr = JobManager(RecordingBackend, time_scale=1)
    job = mgr.submit(plan(), start_delay=30)
    assert job.state is JobState.PENDING
    job.cancel()
    assert job.wait(TIMEOUT) and job.state is JobState.CANCELLED
    # paused
    job = mgr.submit(plan(), start_delay=30)
    job.pause()
    job.cancel()
    assert job.wait(TIMEOUT) and job.state is JobState.CANCELLED


@pytest.mark.req("REQ-JOB-002")
def test_backend_failure_fails_job():
    backend = FailingBackend(fail_on=3)
    mgr = JobManager(lambda: backend, time_scale=0)
    job = mgr.submit(plan(error_rate=0), start_delay=0)
    assert job.wait(TIMEOUT)
    snap = job.snapshot()
    assert snap.state is JobState.FAILED
    assert "display went away" in snap.error
    assert backend.pressed == set()  # REQ-JOB-005


@pytest.mark.req("REQ-JOB-003")
def test_start_delay():
    backend = RecordingBackend()
    mgr = JobManager(lambda: backend, time_scale=1)
    start = time.monotonic()
    job = mgr.submit(plan("ab", error_rate=0, wpm=250), start_delay=0.3)
    time.sleep(0.15)
    assert job.state is JobState.PENDING and backend.events == []
    assert job.wait(TIMEOUT)
    assert time.monotonic() - start >= 0.3
    assert job.state is JobState.COMPLETED


@pytest.mark.req("REQ-JOB-004")
@pytest.mark.parametrize("seed", range(5))
def test_faithful_replay(seed):
    text = english(400) + "\nSecond line\twith tab, é and 😀."
    p = plan_text(text, TypingProfile(error_rate=0.1), seed=seed)
    backend = RecordingBackend()
    mgr = JobManager(lambda: backend, time_scale=0)
    job = mgr.submit(p, start_delay=0)
    assert job.wait(TIMEOUT) and job.state is JobState.COMPLETED
    assert backend.text() == p.render() == text
    presses = [k for kind, k in backend.events if kind == "press"]
    expected = [a.char for a in p.actions if a.kind != "pause"]
    assert presses == expected
    # Strict press/release pairing.
    for (k1, a), (k2, b) in zip(backend.events[::2], backend.events[1::2], strict=True):
        assert (k1, k2) == ("press", "release") and a == b


@pytest.mark.req("REQ-JOB-005")
def test_no_key_left_pressed_on_pause_or_cancel():
    backend = GatedBackend()
    mgr = JobManager(lambda: backend, time_scale=0)
    job = mgr.submit(plan(english(200)), start_delay=0)
    backend.allow(10)
    assert wait_for(lambda: job.snapshot().actions_done >= 5)
    job.pause()
    backend.allow(1)  # let any in-flight keystroke finish
    assert wait_for(lambda: not backend.waiting.is_set() or backend.pressed == set())
    assert backend.pressed == set()
    job.cancel()
    backend.allow(1000)
    assert job.wait(TIMEOUT) and job.state is JobState.CANCELLED
    assert backend.pressed == set()


@pytest.mark.req("REQ-JOB-006")
def test_progress_reporting():
    text = english(300)
    p = plan_text(text, TypingProfile(error_rate=0.1), seed=2)
    backend = GatedBackend()
    mgr = JobManager(lambda: backend, time_scale=0)
    job = mgr.submit(p, start_delay=0)
    seen = []
    for _ in range(len(p.actions)):
        backend.allow(1)
        seen.append(job.snapshot().typed_chars)
    backend.allow(1000)
    assert job.wait(TIMEOUT)
    snap = job.snapshot()
    assert seen == sorted(seen)
    assert snap.typed_chars == snap.total_chars == len(text)
    assert snap.actions_done == snap.actions_total == len(p.actions)
    assert snap.errors_planned == len(p.errors)
    assert snap.estimated_duration_seconds == pytest.approx(p.duration, abs=0.01)


@pytest.mark.req("REQ-JOB-007")
def test_kill_switch_cancels_on_escape():
    backend = GatedBackend()
    mgr = JobManager(lambda: backend, time_scale=0)
    switch = KillSwitch(mgr.cancel_active)
    job = mgr.submit(plan(english(100)), start_delay=0)
    switch.on_press(SimpleNamespace(name="a"))
    switch.on_press("x")  # pynput passes KeyCode objects without .name for chars
    assert not job.state.terminal
    switch.on_press(SimpleNamespace(name="esc"))
    backend.allow(1000)
    assert job.wait(TIMEOUT) and job.state is JobState.CANCELLED


@pytest.mark.req("REQ-JOB-007")
def test_planner_never_types_escape(long_text):
    p = plan_text(long_text, TypingProfile(error_rate=0.3), seed=1)
    assert "\x1b" not in {a.char for a in p.actions}


@pytest.mark.req("REQ-JOB-008")
def test_timing_accuracy():
    quick = TypingProfile(
        wpm=200, error_rate=0.05, thinking_pause_probability=0, sentence_pause=0.1, notice_pause=0.1
    )
    p = plan_text(english(45), quick, seed=3)
    assert p.errors and 1 < p.duration < 5
    mgr = JobManager(RecordingBackend, time_scale=1)
    job = mgr.submit(p, start_delay=0)
    assert job.wait(TIMEOUT)
    snap = job.snapshot()
    elapsed = (snap.finished_at - snap.started_at).total_seconds()
    assert elapsed == pytest.approx(p.duration, rel=0.05, abs=0.1)
