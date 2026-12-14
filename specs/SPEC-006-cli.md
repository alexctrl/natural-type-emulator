# SPEC-006 — Command-line interface

Status: accepted · Since: 0.1.0

The package installs a `natural-type` command (also `python -m natural_type`).

| Command | Purpose |
| --- | --- |
| `natural-type serve` | Run the HTTP server and web UI on the host. |
| `natural-type type` | Type text locally, after a countdown. |
| `natural-type simulate` | Print the plan and its statistics; type nothing. |

On Windows, `start-server.bat` wraps `serve --open` for double-click use,
and `install.ps1` installs and starts it with one line, without a copy of
the repository.

## Requirements

### REQ-CLI-001 — Simulate without typing

**Verification:** automated

`natural-type simulate` shall read text from an argument, a file (`-f`) or
standard input, plan it with the selected preset and overrides, and print
the statistics (and, with `--timeline`, every action). It shall never load
the keyboard backend.

### REQ-CLI-002 — Server token

**Verification:** automated

`natural-type serve` shall require an access token only when one is given
by `--token` or, failing that, the `NATURAL_TYPE_TOKEN` environment
variable; otherwise the server is open to the network. It shall print the
URLs to open, with the token in the URL fragment when there is one, and say
when no token is required.

### REQ-CLI-003 — Profile options

**Verification:** automated

`type` and `simulate` shall accept `--preset`, `--wpm`, `--error-rate` and
`--seed`; options override the preset.

### REQ-CLI-004 — Open the UI on the host

**Verification:** automated

`natural-type serve --open` shall open the web UI in the host's default
browser, at `http://localhost:<port>/` (or the `--host` address when it is not
`0.0.0.0`) with the token, if any, in the URL fragment, once
`GET /api/v1/health` answers `200`. If the server does not answer within
15 seconds, no browser shall be opened.

### REQ-CLI-005 — Windows launcher

**Verification:** manual

`start-server.bat` in the repository root shall, when double-clicked:
create `.venv` and install the package on first run; then run
`natural-type serve --open`, passing through any extra arguments. On failure
it shall show the error and wait for a key press instead of closing the
window.

### REQ-CLI-006 — One-line installer

**Verification:** manual

`install.ps1` in the repository root, run with
`irm https://raw.githubusercontent.com/alexctrl/natural-type-emulator/main/install.ps1 | iex`
in Windows PowerShell 5.1 or later, shall: find Python 3.10 or newer, or
install it with winget when there is none; create a virtual environment in
`%LOCALAPPDATA%\NaturalTypeEmulator` (or `NATURAL_TYPE_HOME`); install the
wheel of the latest GitHub release unless that version is already
installed; then run `natural-type serve --open`, passing through any
arguments given to the script block. Errors shall be reported without
closing the caller's terminal.
