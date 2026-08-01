"""
overlay/highlight_sync.py
Timer-driven loop that reads the TTS engine's elapsed playback time
and updates the overlay highlight accordingly.
"""

import logging
from typing import Optional

from PySide6.QtCore import QTimer

from utils.text_segment import TextSegment
from overlay.overlay_window import OverlayWindow
from tts.speech_engine import SpeechEngine

log = logging.getLogger(__name__)

_POLL_INTERVAL_MS = 30  # ~33 fps polling rate


class HighlightSync:
    """
    Synchronizes overlay highlights with TTS audio playback.

    Usage:
        sync = HighlightSync(overlay, engine)
        sync.start(segments)   # call after engine.speak()
        sync.stop()            # call when done or cancelling
    """

    def __init__(self, overlay: OverlayWindow, engine: SpeechEngine) -> None:
        self._overlay = overlay
        self._engine = engine
        self._segments: list[TextSegment] = []
        self._current_idx: int = -1

        self._timer = QTimer()
        self._timer.setInterval(_POLL_INTERVAL_MS)
        self._timer.timeout.connect(self._tick)

    # ── Public API ────────────────────────────────────────────────────────────

    def start(self, segments: list[TextSegment]) -> None:
        """Begin syncing highlight to *segments*."""
        self._segments = segments
        self._current_idx = -1
        self._timer.start()
        log.debug("HighlightSync started with %d segments", len(segments))

    def stop(self) -> None:
        """Stop the timer and clear the overlay."""
        self._timer.stop()
        self._overlay.clear_highlight(fade=True)
        log.debug("HighlightSync stopped")

    # ── Internal ──────────────────────────────────────────────────────────────

    def _tick(self) -> None:
        elapsed = self._engine.elapsed_ms

        if elapsed == 0 and self._current_idx >= 0:
            # Playback finished
            self.stop()
            return

        # Find the segment active at current elapsed time
        active_idx = self._find_active(elapsed)

        if active_idx != self._current_idx:
            self._current_idx = active_idx
            if active_idx >= 0:
                seg = self._segments[active_idx]
                # Translate image-relative bbox to screen coords
                # (bbox is already in screen coords from OCR + capture offset)
                self._overlay.set_highlight(seg.bbox)
                log.debug(
                    "Highlight → %r (%dms) bbox=%s",
                    seg.text,
                    elapsed,
                    seg.bbox,
                )
            else:
                self._overlay.clear_highlight(fade=False)

    def _find_active(self, elapsed_ms: int) -> int:
        """Binary-search for the segment active at *elapsed_ms*."""
        lo, hi = 0, len(self._segments) - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            seg = self._segments[mid]
            if elapsed_ms < seg.start_ms:
                hi = mid - 1
            elif elapsed_ms >= seg.end_ms:
                lo = mid + 1
            else:
                return mid
        return -1
