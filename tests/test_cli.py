"""SPEC-006 — command-line interface."""

from __future__ import annotations

import io
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from natural_type.cli import (
    build_parser,
    local_ui_url,
    main,
    open_when_ready,
    resolve_token,
    serve_banner,
)


def run(argv, stdin=""):
    out = io.StringIO()
    code = main(argv, stdin=io.StringIO(stdin), stdout=out)
    return code, out.getvalue()


@pytest.mark.req("REQ-CLI-001")
def test_simulate_from_argument_file_and_stdin(tmp_path):
    sys.modules.pop("pynput", None)
    code, out = run(["simulate", "Hello there.", "--seed", "1"])
    assert code == 0 and "characters      12" in out and "duration" in out

    f = tmp_path / "t.txt"
    f.write_text("From a file.", encoding="utf-8")
    _, out = run(["simulate", "-f", str(f), "--seed", "1"])
    assert "characters      12" in out

    _, out = run(["simulate", "--seed", "1"], stdin="From stdin")
    assert "characters      10" in out
    assert "pynput" not in sys.modules  # never loads the keyboard backend


@pytest.mark.req("REQ-CLI-001")
def test_simulate_timeline():
    _, out = run(["simulate", "ab cd", "--timeline", "--seed", "1", "--error-rate", "0"])
    lines = [line for line in out.splitlines() if line.strip().startswith(tuple("0123456789"))]
    assert len([line for line in lines if "type" in line]) == 5


@pytest.mark.req("REQ-CLI-002")
def test_token_resolution(monkeypatch):
    parser = build_parser()
    monkeypatch.delenv("NATURAL_TYPE_TOKEN", raising=False)
    assert resolve_token(parser.parse_args(["serve", "--token", "abc"])) == "abc"
    monkeypatch.setenv("NATURAL_TYPE_TOKEN", "from-env")
    assert resolve_token(parser.parse_args(["serve"])) == "from-env"
    monkeypatch.delenv("NATURAL_TYPE_TOKEN")
    generated = resolve_token(parser.parse_args(["serve"]))
    assert generated and len(generated) >= 16
    assert resolve_token(parser.parse_args(["serve", "--no-auth"])) is None


@pytest.mark.req("REQ-CLI-002")
def test_banner():
    banner = serve_banner("192.168.1.20", 8765, "tok")
    assert "http://192.168.1.20:8765/#token=tok" in banner
    assert "WARNING" in serve_banner("192.168.1.20", 8765, None)


@pytest.mark.req("REQ-CLI-003")
def test_profile_options_override_preset():
    base = ["simulate", "x" * 400, "--preset", "slow", "--seed", "2", "--error-rate", "0"]
    _, slow = run(base)
    _, fast = run([*base, "--wpm", "120"])

    def seconds(out):
        return float(next(line for line in out.splitlines() if line.startswith("duration")).split()[1])

    assert seconds(fast) < seconds(slow) / 2
    assert "errors          0" in fast


@pytest.mark.req("REQ-CLI-004")
def test_local_ui_url():
    assert local_ui_url("0.0.0.0", 8765, "tok") == "http://localhost:8765/#token=tok"
    assert local_ui_url("192.168.1.20", 9000, None) == "http://192.168.1.20:9000/"
    assert build_parser().parse_args(["serve", "--open"]).open is True
    assert build_parser().parse_args(["serve"]).open is False


@pytest.mark.req("REQ-CLI-004")
def test_open_when_ready_waits_for_health():
    class Health(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200 if self.path == "/api/v1/health" else 404)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Health)
    port = server.server_address[1]
    opened: list[str] = []
    url = f"http://localhost:{port}/#token=t"
    thread = open_when_ready(url, f"http://127.0.0.1:{port}/api/v1/health", 10, opened.append)
    time.sleep(0.5)
    assert opened == []  # bound but not answering yet
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        thread.join(10)
        assert opened == [url]
    finally:
        server.shutdown()


@pytest.mark.req("REQ-CLI-004")
def test_open_when_ready_gives_up():
    with socket.socket() as s:  # a port nobody listens on
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    opened: list[str] = []
    thread = open_when_ready("http://x/", f"http://127.0.0.1:{port}/api/v1/health", 0.6, opened.append)
    thread.join(5)
    assert not thread.is_alive() and opened == []
