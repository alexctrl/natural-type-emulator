# SPEC-004 — HTTP API

Status: accepted · Since: 0.1.0

## Context

The host runs a small HTTP server so a client on the local network can submit
text and control the job. The machine-readable contract is
[`openapi.yaml`](openapi.yaml); this file holds the behavioural requirements.

Because the server turns HTTP requests into keystrokes on the host, it is
effectively a remote-control interface. It is meant for a trusted LAN, so
authentication is off unless the operator sets a token.

## Requirements

### REQ-API-001 — Contract conformance

**Verification:** automated

The server shall expose exactly the paths, methods and response status codes
declared in `specs/openapi.yaml` under `/api/v1`.

### REQ-API-002 — Optional bearer-token authentication

**Verification:** automated

When the server is started with a token, every `/api/v1` endpoint except
`/api/v1/health` shall require `Authorization: Bearer <token>`; a missing or
wrong token shall return `401`, and tokens shall be compared in constant time.
Without a token, no endpoint shall require authentication.

### REQ-API-003 — Input validation

**Verification:** automated

`POST /api/v1/jobs` and `POST /api/v1/preview` shall reject with `422`: empty
text, text over 100 000 characters, an unknown preset, unknown profile
fields, and out-of-range values.

### REQ-API-004 — Job control responses

**Verification:** automated

`POST /api/v1/jobs` shall return `201` with the job, or `409` if a job is
active. `GET /api/v1/jobs/current` and the `pause`, `resume` and `cancel`
endpoints shall return `404` when no job was ever submitted; the control
endpoints shall return `409` for an invalid transition.

### REQ-API-005 — Preview

**Verification:** automated

`POST /api/v1/preview` shall plan the text without typing anything and return
the estimated duration, the number of keystrokes, backspaces and errors, and
the effective profile.

### REQ-API-006 — Health

**Verification:** automated

`GET /api/v1/health` shall return `200` with `status: "ok"` and the server
version, without authentication.

### REQ-API-007 — Web UI

**Verification:** automated

`GET /` shall return the web UI as an HTML page, without authentication (the
UI itself asks for the token).
