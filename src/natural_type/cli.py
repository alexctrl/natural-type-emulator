"""Command-line interface (SPEC-006)."""

from __future__ import annotations

import argparse
import os
import secrets
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from collections import Counter
from collections.abc import Callable, Sequence
from typing import Any, TextIO

from natural_type import __version__
from natural_type.planner import Plan, plan_text
from natural_type.profile import DEFAULT_PRESET, PRESETS, TypingProfile, resolve_profile

TOKEN_ENV = "NATURAL_TYPE_TOKEN"
DEFAULT_PORT = 8765
OPEN_TIMEOUT = 15.0


def _profile_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--preset", choices=sorted(PRESETS), default=DEFAULT_PRESET)
    p.add_argument("--wpm", type=float, help="typing speed in words per minute")
    p.add_argument("--error-rate", type=float, help="error probability per character, e.g. 0.03")
    p.add_argument("--seed", type=int, help="random seed for a reproducible plan")


def _text_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("text", nargs="?", help="text to type (default: read -f FILE or stdin)")
    p.add_argument("-f", "--file", help="read the text from this UTF-8 file")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="natural-type",
        description="Type text with human-like timing and mistakes.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="run the HTTP server and web UI on this host")
    serve.add_argument("--host", default="0.0.0.0", help="interface to bind (default: all)")
    serve.add_argument("--port", type=int, default=DEFAULT_PORT)
    serve.add_argument("--token", help=f"access token (default: ${TOKEN_ENV}, else random)")
    serve.add_argument("--no-auth", action="store_true", help="disable authentication (unsafe)")
    serve.add_argument("--no-kill-switch", action="store_true", help="do not stop jobs on Esc")
    serve.add_argument("--dry-run", action="store_true", help="record keystrokes instead of typing them")
    serve.add_argument(
        "--open", action="store_true", help="open the UI in this computer's browser once ready"
    )

    typ = sub.add_parser("type", help="type text on this machine after a countdown")
    _text_args(typ)
    _profile_args(typ)
    typ.add_argument("--delay", type=float, default=5.0, help="seconds before typing starts")

    sim = sub.add_parser("simulate", help="print the typing plan without typing anything")
    _text_args(sim)
    _profile_args(sim)
    sim.add_argument("--timeline", action="store_true", help="print every action")
    return parser


def _read_text(args: argparse.Namespace, stdin: TextIO) -> str:
    if args.text is not None:
        return args.text
    if args.file:
        with open(args.file, encoding="utf-8") as fh:
            return fh.read()
    return stdin.read()


def _profile(args: argparse.Namespace) -> TypingProfile:
    overrides: dict[str, Any] = {}
    if args.wpm is not None:
        overrides["wpm"] = args.wpm
    if args.error_rate is not None:
        overrides["error_rate"] = args.error_rate
    return resolve_profile(args.preset, overrides)


def describe(plan: Plan) -> str:
    kinds = Counter(e.kind for e in plan.errors)
    lines = [
        f"characters      {len(plan.text)}",
        f"keystrokes      {plan.keystrokes}",
        f"backspaces      {plan.backspaces}",
        f"errors          {len(plan.errors)}"
        + (f"  ({', '.join(f'{k} {n}' for k, n in sorted(kinds.items()))})" if kinds else ""),
        f"uncorrected     {sum(1 for e in plan.errors if not e.corrected)}",
        f"duration        {plan.duration:.1f} s",
        f"effective speed {len(plan.text) / 5 / (plan.duration / 60):.1f} WPM"
        if plan.duration > 0
        else "effective speed n/a",
    ]
    return "\n".join(lines)


def timeline(plan: Plan) -> str:
    out = []
    t = 0.0
    for a in plan.actions:
        t += a.delay
        shown = {"\n": "<Enter>", "\t": "<Tab>", "\b": "<Backspace>", " ": "<Space>"}.get(a.char, a.char)
        what = f"pause {a.delay:.3f}s ({a.note})" if a.kind == "pause" else f"{a.kind:9} {shown}"
        out.append(f"{t:9.3f}  {what}" + (f"  [{a.note}]" if a.note and a.kind != "pause" else ""))
    return "\n".join(out)


def lan_addresses() -> list[str]:
    """Best-effort list of this host's IPv4 addresses (no packets are sent)."""
    found: list[str] = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            found.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            addr = str(info[4][0])
            if addr not in found and not addr.startswith("127."):
                found.append(addr)
    except OSError:
        pass
    return found or ["localhost"]


def resolve_token(args: argparse.Namespace) -> str | None:
    if args.no_auth:
        return None
    return args.token or os.environ.get(TOKEN_ENV) or secrets.token_urlsafe(16)


def serve_banner(host: str, port: int, token: str | None) -> str:
    hosts = lan_addresses() if host in ("0.0.0.0", "") else [host]
    fragment = f"/#token={token}" if token else "/"
    lines = [f"Natural Type Emulator {__version__}", "Open the UI from another computer:"]
    lines += [f"  http://{h}:{port}{fragment}" for h in hosts]
    if token:
        lines.append(f"Access token: {token}")
    else:
        lines.append("WARNING: authentication is disabled; anyone on the network can type on this host.")
    lines.append("Press Esc on this computer to stop a running job. Ctrl+C stops the server.")
    return "\n".join(lines)


def local_ui_url(host: str, port: int, token: str | None) -> str:
    """URL of the UI as seen from the host itself (REQ-CLI-004)."""
    name = "localhost" if host in ("0.0.0.0", "", "::") else host
    return f"http://{name}:{port}/" + (f"#token={token}" if token else "")


def open_when_ready(
    url: str,
    health_url: str,
    timeout: float = OPEN_TIMEOUT,
    opener: Callable[[str], object] = webbrowser.open,
) -> threading.Thread:
    """Open ``url`` in a browser as soon as ``health_url`` answers 200.

    Runs in a background thread; gives up silently after ``timeout`` seconds.
    """

    def wait_and_open() -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(health_url, timeout=1) as res:
                    if res.status == 200:
                        opener(url)
                        return
            except OSError:
                pass
            time.sleep(0.2)

    thread = threading.Thread(target=wait_and_open, name="open-browser", daemon=True)
    thread.start()
    return thread


def _cmd_serve(args: argparse.Namespace, out: TextIO) -> int:
    import uvicorn

    from natural_type.backends import KillSwitch, PynputBackend, RecordingBackend
    from natural_type.engine import JobManager
    from natural_type.server import create_app

    token = resolve_token(args)
    factory = RecordingBackend if args.dry_run else PynputBackend
    manager = JobManager(factory)
    kill_switch = None
    if not args.no_kill_switch and not args.dry_run:
        kill_switch = KillSwitch(manager.cancel_active)
        kill_switch.start()
    print(serve_banner(args.host, args.port, token), file=out, flush=True)
    if args.open:
        url = local_ui_url(args.host, args.port, token)
        open_when_ready(url, local_ui_url(args.host, args.port, None) + "api/v1/health")
    try:
        uvicorn.run(create_app(manager, token), host=args.host, port=args.port, log_level="warning")
    finally:
        if kill_switch is not None:
            kill_switch.stop()
    return 0


def _cmd_type(args: argparse.Namespace, text: str, out: TextIO) -> int:
    from natural_type.backends import KillSwitch, PynputBackend
    from natural_type.engine import JobManager, JobState

    plan = plan_text(text, _profile(args), args.seed)
    print(describe(plan), file=out)
    manager = JobManager(PynputBackend)
    kill_switch = KillSwitch(manager.cancel_active)
    kill_switch.start()
    print(f"Typing starts in {args.delay:g} s: focus the target window. Esc stops.", file=out, flush=True)
    job = manager.submit(plan, args.delay)
    try:
        while not job.wait(0.2):
            pass
    except KeyboardInterrupt:
        manager.cancel_active()
        job.wait()
    finally:
        kill_switch.stop()
    snap = job.snapshot()
    print(f"Job {snap.state.value}.", file=out)
    return 0 if snap.state is JobState.COMPLETED else 1


def main(argv: Sequence[str] | None = None, stdin: TextIO | None = None, stdout: TextIO | None = None) -> int:
    out = stdout or sys.stdout
    if hasattr(out, "reconfigure"):
        # Legacy Windows consoles can't encode every character of the user's text.
        out.reconfigure(errors="backslashreplace")
    args = build_parser().parse_args(argv)
    if args.command == "serve":
        return _cmd_serve(args, out)
    text = _read_text(args, stdin or sys.stdin)
    if not text:
        print("error: no text given", file=sys.stderr)
        return 2
    if args.command == "simulate":
        plan = plan_text(text, _profile(args), args.seed)
        if args.timeline:
            print(timeline(plan), file=out)
            print(file=out)
        print(describe(plan), file=out)
        return 0
    return _cmd_type(args, text, out)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
