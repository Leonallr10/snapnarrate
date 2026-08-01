"""
overlay/overlay_window.py
A transparent, click-through, always-on-top QWidget that highlights
a rectangular region on the screen.

The window covers the entire primary monitor but is fully invisible
except for the highlighted rectangle.  Mouse clicks pass through it.
"""

import logging
from typing import Optional, Tuple

from PySide6.QtCore import Qt, QRect, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QBrush
from PySide6.QtWidgets import QWidget, QApplication

log = logging.getLogger(__name__)

# Visual style constants
_FILL_COLOR = QColor(255, 255, 0, 60)       # semi-transparent yellow fill
_BORDER_COLOR = QColor(255, 200, 0, 200)    # amber border
_BORDER_WIDTH = 2
_CORNER_RADIUS = 4
_FADE_STEPS = 10
_FADE_INTERVAL_MS = 30


class OverlayWindow(QWidget):
    """
    Full-screen transparent overlay that draws a highlight rectangle.

    Usage:
        overlay = OverlayWindow()
        overlay.show()
        overlay.set_highlight((left, top, width, height))
        overlay.clear_highlight()
    """

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setWindowFlag(Qt.WindowTransparentForInput, True)
        self.setFocusPolicy(Qt.NoFocus)

        self._highlight: Optional[QRect] = None
        self._opacity: float = 1.0
        self._fade_timer = QTimer(self)
        self._fade_timer.timeout.connect(self._fade_step)

        self._resize_to_screen()

    # ── Public API ────────────────────────────────────────────────────────────

    def set_highlight(self, bbox: Tuple[int, int, int, int]) -> None:
        """
        Draw a highlight at *bbox* = (left, top, width, height) in screen coords.
        Cancels any ongoing fade-out.
        """
        left, top, width, height = bbox
        self._highlight = QRect(left, top, width, height)
        self._opacity = 1.0
        self._fade_timer.stop()
        self.update()

    def clear_highlight(self, fade: bool = True) -> None:
        """Remove the highlight, optionally with a brief fade-out animation."""
        if fade and self._highlight is not None:
            self._fade_timer.start(_FADE_INTERVAL_MS)
        else:
            self._highlight = None
            self._opacity = 1.0
            self.update()

    # ── Qt overrides ──────────────────────────────────────────────────────────

    def paintEvent(self, _event) -> None:  # noqa: N802
        if self._highlight is None:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        fill = QColor(_FILL_COLOR)
        fill.setAlpha(int(_FILL_COLOR.alpha() * self._opacity))
        border = QColor(_BORDER_COLOR)
        border.setAlpha(int(_BORDER_COLOR.alpha() * self._opacity))

        painter.setPen(QPen(border, _BORDER_WIDTH))
        painter.setBrush(QBrush(fill))
        painter.drawRoundedRect(self._highlight, _CORNER_RADIUS, _CORNER_RADIUS)
        painter.end()

    # ── Internal ──────────────────────────────────────────────────────────────

    def _fade_step(self) -> None:
        self._opacity -= 1.0 / _FADE_STEPS
        if self._opacity <= 0:
            self._opacity = 0.0
            self._highlight = None
            self._fade_timer.stop()
        self.update()

    def _resize_to_screen(self) -> None:
        screen = QApplication.primaryScreen()
        if screen:
            geom = screen.geometry()
            self.setGeometry(geom)
            log.debug("Overlay covers %s", geom)
