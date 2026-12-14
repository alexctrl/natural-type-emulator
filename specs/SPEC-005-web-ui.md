# SPEC-005 — Web UI

Status: accepted · Since: 0.1.0

## Context

A single static page served by the host at `/`. It has no build step and no
external dependencies, so it works on an offline LAN.

## Requirements

### REQ-UI-001 — Token handling

**Verification:** manual

When the server requires a token, the UI shall accept it from the URL fragment (`/#token=…`), store it in
the browser's local storage, and remove it from the address bar. A token
field shall let the user enter or change it. A `401` response shall prompt
for the token.

### REQ-UI-002 — Text and settings

**Verification:** manual

The UI shall provide a text area, a preset selector, sliders for WPM and
error rate, and a start-delay field. The character count shall be shown.

### REQ-UI-003 — Estimate before typing

**Verification:** manual

The UI shall show the estimated duration and planned error count (from the
preview endpoint) for the current text and settings.

### REQ-UI-004 — Job control and progress

**Verification:** manual

The UI shall offer Start, Pause, Resume and Cancel, enabled according to the
job state, and show the state, a progress bar and the countdown while
pending. It shall poll the job status while a job is active.

### REQ-UI-005 — Usable on phones

**Verification:** manual

The layout shall remain usable at a viewport width of 360 px.
