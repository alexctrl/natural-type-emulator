# Architecture

```text
                 ┌──────────────────────── natural_type ────────────────────────┐
 browser ──HTTP──▶ server.py ──▶ planner.py ──▶ Plan ──▶ engine.py ──▶ backends.py ──▶ OS
 (static/        │  FastAPI      │  timing.py             JobManager    PynputBackend
  index.html)    │  auth, schema │  errors.py             Job (thread)  RecordingBackend
                 │               │  layout.py                           KillSwitch (Esc)
 terminal ───────▶ cli.py ───────┘  profile.py
                 └──────────────────────────────────────────────────────────────┘
```

## Modules

| Module | Responsibility | Spec |
| --- | --- | --- |
| `profile.py` | `TypingProfile` (all parameters, validated by pydantic) and presets | SPEC-001/002 |
| `layout.py` | US QWERTY geometry: key positions, fingers, adjacency | SPEC-002 |
| `timing.py` | Interval, pause and hold distributions | SPEC-001 |
| `errors.py` | Whether and how a character is mistyped | SPEC-002 |
| `planner.py` | Text → `Plan` (actions + planned errors); calibration | SPEC-001/002 |
| `engine.py` | `Job` state machine, timed replay in a thread; `JobManager` | SPEC-003 |
| `backends.py` | `KeyboardBackend` protocol, pynput and recording backends, Esc kill switch | SPEC-003 |
| `server.py` | FastAPI app: REST API, auth, serves the UI | SPEC-004 |
| `static/index.html` | Web UI, no build step | SPEC-005 |
| `cli.py` | `serve`, `type`, `simulate` | SPEC-006 |

## Design decisions

**Plan first, execute second.** The planner is a pure function of
`(text, profile, seed)`. This makes the behaviour testable without a keyboard
(most tests just inspect plans), allows previews and duration estimates, and
keeps the executor trivial and hard to get wrong.

**Correctness by construction.** The planner tracks what is on screen. Every
correction backspaces exactly to the divergence point and resumes from the
matching index of the text, so the final text equals the input
(REQ-ERR-001). The "frontier" rule (no new error before passing the furthest
point reached) guarantees termination (REQ-ERR-008).

**Press-to-press intervals on an absolute timeline.** Intervals are defined
press-to-press, as in typing research. The executor schedules each press at
`previous press + interval`, so OS timer overhead does not accumulate, and
holds are fitted inside the gap so they never push later keys
(REQ-TIM-008, REQ-JOB-008).

**One job at a time.** Two jobs would interleave keystrokes into one window.
`JobManager` rejects a second submission with a conflict (REQ-JOB-001).

**Safe stop.** Pause and cancel act only between keystrokes; holds are short
and never interrupted; failures release any held key (REQ-JOB-005). Esc on
the host cancels via a pynput listener; the planner never types Esc.

**Lazy OS access.** `pynput` is imported only when a real backend or the kill
switch is created, so planning, simulation and the test suite run on headless
machines (CI).

**Contract as source of truth.** `specs/openapi.yaml` is written by hand.
`tests/test_contract.py` compares it with the OpenAPI document FastAPI
generates (paths, methods, status codes, operation IDs, schema fields), so
the two cannot drift silently.

## Threads

- uvicorn serves HTTP requests (FastAPI runs sync endpoints in a thread pool).
- Each job runs in its own daemon thread.
- The kill switch runs a pynput listener thread.

Shared job state is guarded by a lock in `Job`; control requests (`pause`,
`resume`, `cancel`) only flip events that the job thread polls every 50 ms
at most.
