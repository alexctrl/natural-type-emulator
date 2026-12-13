from __future__ import annotations

import random
import string

import pytest

PANGRAMS = (
    "The quick brown fox jumps over the lazy dog. "
    "Pack my box with five dozen liquor jugs! "
    "How vexingly quick daft zebras jump; sphinx of black quartz, judge my vow. "
)


def english(chars: int) -> str:
    """Deterministic English-like text of at least ``chars`` characters."""
    text = PANGRAMS
    while len(text) < chars:
        text += PANGRAMS
    return text[:chars].rstrip() + "."


def random_text(rng: random.Random, n: int) -> str:
    alphabet = string.ascii_letters + string.digits + string.punctuation + "   \n\téçü€😀"
    return "".join(rng.choice(alphabet) for _ in range(n))


@pytest.fixture
def long_text() -> str:
    return english(3000)
