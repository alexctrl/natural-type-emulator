# SPEC-003 — Job execution on the host

Status: accepted · Since: 0.1.0

## Context

A **job** replays a plan on the host machine's keyboard through a
**keyboard backend**. The real backend injects OS-level key events (pynput);
a recording backend captures them for tests and dry runs. Only one job can
type at a time, because two jobs would interleave keystrokes.

## State machine

```text
            start delay over           plan done
 pending ─────────────────────▶ running ──────────▶ completed
    │  ▲                         │   ▲
    │  │ resume          pause   │   │ resume
    ▼  │                         ▼   │
  paused ◀───────────────────── paused
    │
    └──── cancel (from pending, running or paused) ──▶ cancelled
          backend error ──────────────────────────────▶ failed
```

`completed`, `cancelled` and `failed` are **terminal**.

## Requirements

### REQ-JOB-001 — One active job at a time

**Verification:** automated

Submitting a job while another is `pending`, `running` or `paused` shall be
rejected with a conflict error. Once the job is terminal, a new job may be
submitted.

### REQ-JOB-002 — State transitions

**Verification:** automated

Jobs shall follow the state machine above. `pause` is accepted only in
`pending` or `running`; `resume` only in `paused`; `cancel` only in a
non-terminal state. Any other request is an invalid transition and shall be
rejected without changing the state. If the backend raises an error, the job
shall become `failed` and record the error message.

### REQ-JOB-003 — Start delay

**Verification:** automated

A job shall wait `start_delay` seconds in the `pending` state before the
first keystroke, giving the operator time to focus the target window.

### REQ-JOB-004 — Faithful replay

**Verification:** automated

The job shall send the plan's actions to the backend in order, as press and
release pairs. Replaying a plan with the recording backend shall reproduce
the rendered text of the plan.

### REQ-JOB-005 — Safe pause and stop

**Verification:** automated

Pause and cancel shall take effect between keystrokes. No key shall be left
pressed after the job pauses, is cancelled, or fails.

### REQ-JOB-006 — Progress reporting

**Verification:** automated

A job snapshot shall report its state, `actions_done`, `actions_total`,
`typed_chars` (the furthest position reached in the input, never decreasing),
`total_chars`, the plan's estimated duration and the number of planned
errors.

### REQ-JOB-007 — Emergency stop on the host

**Verification:** automated

When the kill switch is enabled, pressing **Esc** on the host keyboard shall
cancel the active job. The planner never types Esc, so injected keystrokes
cannot trigger it.

### REQ-JOB-008 — Timing accuracy

**Verification:** automated

Each key press shall be scheduled on an absolute timeline (previous press +
planned interval), so that timer overhead does not accumulate: a job's
typing time shall be within 5 % (+100 ms) of the plan's estimated duration.
Time spent paused is excluded.
