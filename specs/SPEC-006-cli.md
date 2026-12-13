# SPEC-006 — Command-line interface

Status: accepted · Since: 0.1.0

The package installs a `natural-type` command (also `python -m natural_type`).

| Command | Purpose |
| --- | --- |
| `natural-type serve` | Run the HTTP server and web UI on the host. |
| `natural-type type` | Type text locally, after a countdown. |
| `natural-type simulate` | Print the plan and its statistics; type nothing. |

## Requirements

### REQ-CLI-001 — Simulate without typing

**Verification:** automated

`natural-type simulate` shall read text from an argument, a file (`-f`) or
standard input, plan it with the selected preset and overrides, and print
the statistics (and, with `--timeline`, every action). It shall never load
the keyboard backend.

### REQ-CLI-002 — Server token

**Verification:** automated

`natural-type serve` shall take the token from `--token`, else from the
`NATURAL_TYPE_TOKEN` environment variable, else generate a random one. It
shall print the URLs to open, including the token in the URL fragment.
`--no-auth` disables authentication and prints a warning.

### REQ-CLI-003 — Profile options

**Verification:** automated

`type` and `simulate` shall accept `--preset`, `--wpm`, `--error-rate` and
`--seed`; options override the preset.
