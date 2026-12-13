"""SPEC-006 — command-line interface."""

from __future__ import annotations

import io
import sys

import pytest

from natural_type.cli import build_parser, main, resolve_token, serve_banner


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
