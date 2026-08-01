"""
core/hotkey_listener.py
Global hotkey listener using pynput.
Registers Ctrl+Shift+Q and fires a callback with a 1-second debounce.
"""

import time
import logging
import threading
from typing import Callable
import os

from pynput import keyboard

log = logging.getLogger(__name__)

_DEFAULT_HOTKEY = os.getenv("HOTKEY", "<ctrl>+<shift>+q")
_DEBOUNCE_SECONDS = float(os.getenv("HOTKEY_DEBOUNCE_SECONDS", "1.0"))


class HotkeyListener:
    """
    Listens for a global hotkey combination (default Ctrl+Shift+Q).
    Calls *callback* at most once per *debounce_seconds*.
    """

    def __init__(
        self,
        callback: Callable[[], None],
        hotkey: str = _DEFAULT_HOTKEY,
        debounce_seconds: float = _DEBOUNCE_SECONDS,
    ) -> None:
        self._callback = callback
        self._hotkey = hotkey
        self._debounce = debounce_seconds
        self._last_trigger: float = 0.0
        self._listener: keyboard.GlobalHotKeys | None = None
        self._lock = threading.Lock()

    # ── Public API ────────────────────────────────────────────────────────────

    def start(self) -> None:
        """Start listening in a background daemon thread."""
        self._listener = keyboard.GlobalHotKeys(
            {self._hotkey: self._on_hotkey}
        )
        self._listener.daemon = True
        self._listener.start()
        log.info("Hotkey listener started — watching %s", self._hotkey)

    def stop(self) -> None:
        """Stop the listener."""
        if self._listener is not None:
            self._listener.stop()
            self._listener = None
            log.info("Hotkey listener stopped.")

    # ── Internal ──────────────────────────────────────────────────────────────

    def _on_hotkey(self) -> None:
        now = time.monotonic()
        with self._lock:
            if now - self._last_trigger < self._debounce:
                log.debug("Hotkey debounced (%.2fs since last)", now - self._last_trigger)
                return
            self._last_trigger = now

        log.info("Hotkey triggered — dispatching callback")
        # Run callback in a thread so we don't block the pynput listener
        threading.Thread(target=self._callback, daemon=True).start()
