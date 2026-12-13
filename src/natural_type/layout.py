"""US QWERTY keyboard geometry: key positions, fingers and adjacency.

Coordinates are in key widths. Each row is offset by the width of the keys to
its left (Tab 1.5, Caps Lock 1.75, Shift 2.25), which reproduces the real
stagger, so plain Euclidean distance finds the physically adjacent keys.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cache

# (row offset, unshifted keys, shifted keys)
_ROWS: tuple[tuple[float, str, str], ...] = (
    (0.0, "`1234567890-=", "~!@#$%^&*()_+"),
    (1.5, "qwertyuiop[]\\", "QWERTYUIOP{}|"),
    (1.75, "asdfghjkl;'", 'ASDFGHJKL:"'),
    (2.25, "zxcvbnm,./", "ZXCVBNM<>?"),
)

# Touch-typing finger assignment: 0-3 left pinky..index, 4 thumbs, 6-9 right index..pinky.
_FINGERS: dict[int, str] = {
    0: "`1qaz",
    1: "2wsx",
    2: "3edc",
    3: "456rtfgvb",
    6: "7yuhjnm",
    7: "8ik,",
    8: "9ol.",
    9: "0-=p[]\\;'/",
}
THUMB = 4

# Keys whose centres are within this distance are neighbours.
_ADJACENT = 1.3

# Keys hit by mistake instead of the space bar.
_SPACE_NEIGHBOURS = "cvbnm"


@dataclass(frozen=True)
class KeyInfo:
    """Where a character lives on the keyboard."""

    char: str
    base: str  # the unshifted key that produces it
    shifted: bool
    x: float
    y: float
    finger: int

    @property
    def hand(self) -> str:
        """``"L"``, ``"R"`` or ``"T"`` (thumb, i.e. the space bar)."""
        if self.finger == THUMB:
            return "T"
        return "L" if self.finger < THUMB else "R"


def _build() -> dict[str, KeyInfo]:
    finger_of = {k: f for f, keys in _FINGERS.items() for k in keys}
    keys: dict[str, KeyInfo] = {}
    for row, (offset, lower, upper) in enumerate(_ROWS):
        for col, (lo, up) in enumerate(zip(lower, upper, strict=True)):
            x = offset + col + 0.5
            keys[lo] = KeyInfo(lo, lo, False, x, float(row), finger_of[lo])
            keys[up] = KeyInfo(up, lo, True, x, float(row), finger_of[lo])
    keys[" "] = KeyInfo(" ", " ", False, 6.5, 4.0, THUMB)
    return keys


KEYS: dict[str, KeyInfo] = _build()
_SHIFTED_OF = {info.base: c for c, info in KEYS.items() if info.shifted}


def key_info(char: str | None) -> KeyInfo | None:
    """Return the key for ``char``, or ``None`` if it is not on the layout."""
    if char is None:
        return None
    return KEYS.get(char)


def on_layout(char: str) -> bool:
    return char in KEYS


def shifted(base: str) -> str:
    """The character produced by ``base`` with Shift held."""
    return _SHIFTED_OF.get(base, base)


@cache
def neighbours(char: str) -> tuple[str, ...]:
    """Characters on keys physically adjacent to ``char``'s key.

    Shift state is preserved. For letters only letters are returned, which is
    what a typist's slips overwhelmingly produce.
    """
    info = KEYS.get(char)
    if info is None:
        return ()
    if char == " ":
        return tuple(_SPACE_NEIGHBOURS)
    near = [
        other.base
        for other in KEYS.values()
        if not other.shifted
        and other.base not in (info.base, " ")
        and math.dist((info.x, info.y), (other.x, other.y)) <= _ADJACENT
    ]
    if char.isalpha():
        near = [c for c in near if c.isalpha()]
    if info.shifted:
        near = [shifted(c) for c in near]
    return tuple(sorted(near))
