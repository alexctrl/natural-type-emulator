# Changelog

All notable changes to this project are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
The HTTP API is versioned separately by its path (`/api/v1`).

## [Unreleased]

## [0.2.0] - 2026-12-14

### Added

- `install.ps1`: one-line install, update and start on Windows
  (`irm .../install.ps1 | iex`), installing Python with winget if needed.
- `start-server.bat`: double-click launcher for Windows that sets up the
  environment on first run, starts the server and opens the UI.
- `natural-type serve --open`: open the UI in the host's browser as soon as
  the server is ready.

### Changed

- **Authentication is now opt-in.** `natural-type serve` no longer generates
  a random token: without `--token` or `NATURAL_TYPE_TOKEN`, anyone on the
  network can use the server.

### Removed

- `serve --no-auth`, now the default behaviour.

## [0.1.0] - 2026-12-13

First release.

### Added

- Specifications SPEC-001 to SPEC-006 with numbered requirements, an OpenAPI
  contract, and tests that trace every automated requirement.
- Timing model: ex-Gaussian intervals calibrated to WPM, digraph effects
  (same finger, hand alternation, rows, Shift, number row, word start),
  rhythm drift, punctuation, sentence, paragraph and thinking pauses, key
  hold times.
- Error model: substitution, omission, insertion, transposition, doubling and
  case errors on US QWERTY adjacency; detection lag with word-boundary
  re-reading; backspace corrections; optional uncorrected errors.
- Presets `slow`, `average`, `fast`, `flawless`; every parameter overridable.
- Job engine: one job at a time, start delay, pause, resume, cancel, progress,
  absolute-timeline scheduling, Esc kill switch on the host.
- HTTP API under `/api/v1` with bearer-token authentication.
- Web UI with presets, sliders, duration and typo estimate, live progress.
- CLI: `natural-type serve`, `type`, `simulate`.
- CI on Windows, macOS and Linux for Python 3.10–3.13.

[Unreleased]: https://github.com/alexctrl/natural-type-emulator/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/alexctrl/natural-type-emulator/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/alexctrl/natural-type-emulator/releases/tag/v0.1.0
