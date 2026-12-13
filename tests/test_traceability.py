"""Every automated requirement has a test, and every tagged test names a real requirement."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).parents[1]
HEADING = re.compile(r"^### (REQ-[A-Z]+-\d{3}) — .+?\n\n\*\*Verification:\*\* (automated|manual)", re.M)
TAG = re.compile(r"""req\(\s*["'](REQ-[A-Z]+-\d{3})["']\s*\)""")


def requirements() -> dict[str, str]:
    reqs: dict[str, str] = {}
    for spec in sorted((ROOT / "specs").glob("SPEC-*.md")):
        for req_id, verification in HEADING.findall(spec.read_text("utf-8")):
            assert req_id not in reqs, f"duplicate requirement {req_id}"
            reqs[req_id] = verification
    return reqs


def tagged() -> set[str]:
    found: set[str] = set()
    for test in (ROOT / "tests").glob("test_*.py"):
        found |= set(TAG.findall(test.read_text("utf-8")))
    return found


def test_requirements_are_parsed():
    reqs = requirements()
    assert len(reqs) >= 30
    assert all(v in ("automated", "manual") for v in reqs.values())


def test_every_automated_requirement_has_a_test():
    reqs = requirements()
    missing = sorted(r for r, v in reqs.items() if v == "automated" and r not in tagged())
    assert not missing, f"requirements without tests: {missing}"


def test_every_tag_names_a_requirement():
    unknown = sorted(tagged() - set(requirements()))
    assert not unknown, f"tests reference unknown requirements: {unknown}"
