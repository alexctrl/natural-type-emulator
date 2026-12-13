"""Keyboard backends: where the keystrokes of a plan go.

Keys are plain strings: a printable character, ``"\\n"`` (Enter),
``"\\t"`` (Tab) or ``"\\b"`` (Backspace).
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any, Protocol


class KeyboardBackend(Protocol):
    def press(self, key: str) -> None: ...

    def release(self, key: str) -> None: ...


class RecordingBackend:
    """Records key events in memory. Used for tests and ``--dry-run``."""

    def __init__(self) -> None:
        self.events: list[tuple[str, str]] = []
        self._lock = threading.Lock()

    def press(self, key: str) -> None:
        with self._lock:
            self.events.append(("press", key))

    def release(self, key: str) -> None:
        with self._lock:
            self.events.append(("release", key))

    @property
    def pressed(self) -> set[str]:
        """Keys currently held down."""
        down: set[str] = set()
        with self._lock:
            for kind, key in self.events:
                (down.add if kind == "press" else down.discard)(key)
        return down

    def text(self) -> str:
        """What a text field would contain after these key presses."""
        buffer: list[str] = []
        with self._lock:
            for kind, key in self.events:
                if kind != "press":
                    continue
                if key == "\b":
                    if buffer:
                        buffer.pop()
                else:
                    buffer.append(key)
        return "".join(buffer)


class PynputBackend:
    """Injects real OS key events through pynput (Windows, macOS, X11)."""

    def __init__(self) -> None:
        from pynput.keyboard import Controller, Key  # imported lazily: needs a display

        self._kb = Controller()
        self._special: dict[str, Any] = {"\n": Key.enter, "\t": Key.tab, "\b": Key.backspace}

    def _key(self, key: str) -> Any:
        return self._special.get(key, key)

    def press(self, key: str) -> None:
        self._kb.press(self._key(key))

    def release(self, key: str) -> None:
        self._kb.release(self._key(key))


class KillSwitch:
    """Calls ``on_trigger`` when Esc is pressed on the host keyboard (REQ-JOB-007).

    The planner never types Esc, so the emulator's own keystrokes cannot
    trigger it.
    """

    def __init__(self, on_trigger: Callable[[], None]) -> None:
        self._on_trigger = on_trigger
        self._listener: Any = None

    def on_press(self, key: Any) -> None:
        if getattr(key, "name", None) == "esc":
            self._on_trigger()

    def start(self) -> None:
        from pynput.keyboard import Listener

        self._listener = Listener(on_press=self.on_press)
        self._listener.daemon = True
        self._listener.start()

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.stop()
            self._listener = None
