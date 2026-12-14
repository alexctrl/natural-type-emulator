# Natural Type Emulator

Types text on a computer the way a person would: at an uneven, human rhythm,
with occasional typos that get noticed and fixed with backspace. You send the
text from a web page on any other device on your local network.

```text
  your laptop / phone                     host computer
 ┌───────────────────┐   HTTP (LAN)   ┌──────────────────────────────┐
 │  browser: web UI  │ ─────────────▶ │  natural-type serve          │
 │  paste text,      │                │   plan → timed keystrokes →  │
 │  press Start      │ ◀───────────── │   OS keyboard (pynput)       │
 └───────────────────┘   status       └──────────────────────────────┘
```

- **Human timing**: inter-key intervals drawn from an ex-Gaussian
  distribution, slower same-finger key pairs, faster hand alternation, Shift
  cost, slow drifts in rhythm, pauses after commas, sentences, paragraphs, and
  occasional "thinking" pauses.
- **Realistic typos**: substitutions with adjacent QWERTY keys, omissions,
  insertions, transpositions (`teh`), doubled letters and Shift slips (`THe`).
- **Natural corrections**: the typist keeps going for a few keys, notices
  (often at the end of a word), pauses, backspaces quickly to the mistake and
  retypes. The final text is exactly what you sent (unless you ask for some
  typos to be left in).
- **Remote control**: start, pause, resume, cancel and watch progress from the
  web UI. Press **Esc** on the host to stop at any time.
- **Spec-driven**: every behaviour is a numbered requirement in
  [`specs/`](specs/), each with tests that trace back to it.

The algorithm and its research sources are in
[docs/algorithm.md](docs/algorithm.md).

## Requirements

- Python 3.10 or newer on the host.
- Windows 10/11, macOS, or Linux with an X11 session. Wayland sessions do not
  allow keystroke injection.
- On macOS, give the terminal (or Python) **Accessibility** permission in
  *System Settings → Privacy & Security*.

## Quick start on Windows

### One line, nothing to download

In **PowerShell**:

```powershell
irm https://raw.githubusercontent.com/alexctrl/natural-type-emulator/main/install.ps1 | iex
```

or in **Command Prompt** (this one also works in PowerShell):

```bat
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/alexctrl/natural-type-emulator/main/install.ps1 | iex"
```

It installs the latest release in `%LOCALAPPDATA%\NaturalTypeEmulator`
(and Python, with winget, if there is none), starts the server and opens the
UI. Run the same line again to update and start it again; Ctrl+C stops it.
To pass options to the server:

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/alexctrl/natural-type-emulator/main/install.ps1))) --port 9000
```

### From a copy of the repository

Install [Python](https://www.python.org/downloads/) 3.10+, download or clone
this repository, and **double-click `start-server.bat`**. The first run sets
everything up (about a minute); then the server starts and the UI opens in
the browser. The window shows the links to open from other devices. Close the
window or press Ctrl+C to stop.

Extra arguments are passed to the server, e.g. `start-server.bat --port 9000`
from a terminal.

## Install

On the host computer:

```bash
git clone https://github.com/alexctrl/natural-type-emulator.git
cd natural-type-emulator
python -m venv .venv
# Windows:  .venv\Scripts\activate      macOS/Linux:  source .venv/bin/activate
pip install .
```

## Use it

### 1. Start the server on the host

```bash
natural-type serve
```

It prints something like:

```text
Natural Type Emulator 0.2.0
Open the UI from another computer:
  http://192.168.1.20:8765/
No access token: anyone on this network can use it (--token to require one).
Press Esc on this computer to stop a running job. Ctrl+C stops the server.
```

On Windows, allow Python through the firewall on **private** networks when
asked.

Add `--open` to also open the UI in the host's own browser once the server
is ready.

By default anyone on the network can use the server. To require an access
token, set one (the printed links then include it):

```bash
natural-type serve --token "a-long-random-secret"
# or: export NATURAL_TYPE_TOKEN=a-long-random-secret   (PowerShell: $env:NATURAL_TYPE_TOKEN="...")
```

### 2. Open the UI from another device

Open the printed link. Paste the text, choose a preset or adjust
speed and error rate; the page shows the estimated duration and typo count.

### 3. Type

Press **Start typing**, then on the host click into the window where the text
should go before the countdown ends (5 s by default). Use **Pause**,
**Resume** and **Cancel** from the UI, or press **Esc** on the host.

### Command line only

```bash
natural-type type "Hello there!" --delay 5            # type locally after 5 s
natural-type type -f letter.txt --preset slow --wpm 40
natural-type simulate -f letter.txt --timeline          # show the plan, type nothing
```

`python -m natural_type ...` works the same way.

## Presets and settings

| Preset | WPM | Errors / char | Notes |
| --- | --- | --- | --- |
| `slow` | 32 | 4.5 % | more substitutions, more hesitation |
| `average` | 55 | 2.5 % | default |
| `fast` | 85 | 1.5 % | more insertions/omissions, steadier rhythm |
| `flawless` | 55 | 0 % | human rhythm, no typos |

Every parameter of a preset can be overridden (from the UI's *Advanced*
panel or the API's `overrides` object). The full list, with meanings, is in
[docs/algorithm.md](docs/algorithm.md#parameters).

## HTTP API

All endpoints are under `/api/v1`. If the server was started with a token,
all except `health` need `Authorization: Bearer <token>`. Interactive docs are served at
`/api/v1/docs`; the contract is [`specs/openapi.yaml`](specs/openapi.yaml).

```bash
curl -X POST http://HOST:8765/api/v1/jobs \
  -H "Content-Type: application/json" \
  -d '{"text": "Hello from the API.", "preset": "fast", "overrides": {"wpm": 70}, "start_delay": 5}'

curl http://HOST:8765/api/v1/jobs/current
curl -X POST http://HOST:8765/api/v1/jobs/current/cancel
# with a token: add  -H "Authorization: Bearer $TOKEN"
```

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/health` | Liveness and version (no auth) |
| GET | `/api/v1/profiles` | Presets |
| POST | `/api/v1/preview` | Estimate duration and typos, type nothing |
| POST | `/api/v1/jobs` | Start typing |
| GET | `/api/v1/jobs/current` | Status and progress |
| POST | `/api/v1/jobs/current/{pause,resume,cancel}` | Control |

## Security

The server turns network requests into keystrokes on the host: anyone who can
use it can type anything, including commands into a terminal. So:

- on a network you don't fully trust, start it with `--token`;
- run it only on trusted networks, and stop it when you're done;
- don't expose the port to the internet.

See [SECURITY.md](SECURITY.md).

## Limitations

- Keystrokes go to whichever window has focus on the host.
- On Windows, keystrokes can't reach windows of programs running as
  administrator unless the server also runs as administrator.
- Typos assume a US QWERTY layout. Other characters (accents, emoji) are typed
  correctly via Unicode input but never mistyped.
- The host keyboard layout should match the characters you send; pynput falls
  back to Unicode input for characters the layout lacks.

## Development

```bash
pip install -e ".[dev]"
pytest              # tests, including spec traceability and API contract
ruff check .        # lint
```

Read [CONTRIBUTING.md](CONTRIBUTING.md) for the spec-first workflow,
[docs/architecture.md](docs/architecture.md) for the design, and
[CHANGELOG.md](CHANGELOG.md) for releases.

## License

[MIT](LICENSE)
