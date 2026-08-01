"""
tray/tray_icon.py
System tray icon with quit option and mode indicator.
"""

import logging
import os
from pathlib import Path
from typing import Optional, Callable

from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont
from PySide6.QtWidgets import QSystemTrayIcon, QMenu, QApplication
from PySide6.QtCore import Qt, QSize

log = logging.getLogger(__name__)

_ASSETS_DIR = Path(__file__).parent.parent / "assets"
_ICON_PATH = _ASSETS_DIR / "icon.png"


def _make_fallback_icon(label: str = "SN") -> QIcon:
    """Generate a simple coloured square icon as a fallback."""
    size = 64
    pixmap = QPixmap(QSize(size, size))
    pixmap.fill(Qt.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QColor(70, 130, 180))  # steel blue
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(0, 0, size, size, 12, 12)

    painter.setPen(QColor(255, 255, 255))
    font = QFont("Arial", 18, QFont.Bold)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignCenter, label)
    painter.end()
    return QIcon(pixmap)


class TrayIcon(QSystemTrayIcon):
    """
    System tray icon for SnapNarrate.

    Provides:
      - Visual mode indicator ("Text" / "Image" / "Auto")
      - Quit action
      - Optional toggle-pause callback
    """

    MODES = ("Auto", "Text", "Image")

    def __init__(
        self,
        on_quit: Optional[Callable[[], None]] = None,
        on_mode_change: Optional[Callable[[str], None]] = None,
        on_stop: Optional[Callable[[], None]] = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._on_quit = on_quit
        self._on_mode_change = on_mode_change
        self._on_stop = on_stop
        self._current_mode = "Auto"
        self._is_paused = False

        # Icon
        if _ICON_PATH.is_file():
            self.setIcon(QIcon(str(_ICON_PATH)))
        else:
            self.setIcon(_make_fallback_icon())

        self.setToolTip("SnapNarrate — Ctrl+Shift+Q to capture/stop")

        # Menu
        self._menu = QMenu()
        self._build_menu()
        self.setContextMenu(self._menu)
        self.activated.connect(self._on_activated)

    # ── Public API ────────────────────────────────────────────────────────────

    def set_mode(self, mode: str) -> None:
        """Update the displayed mode in the tray tooltip and menu."""
        if mode not in self.MODES:
            return
        self._current_mode = mode
        self.setToolTip(f"SnapNarrate [{mode} mode] — Ctrl+Shift+Q to capture/stop")
        self._rebuild_mode_actions()

    def set_status(self, status: str) -> None:
        """Update tray tooltip with a status string."""
        self.setToolTip(f"SnapNarrate [{self._current_mode}] — {status}")

    # ── Internal ──────────────────────────────────────────────────────────────

    def _build_menu(self) -> None:
        self._menu.clear()

        # Stop action
        stop_action = self._menu.addAction("⏹ Stop Narration")
        stop_action.triggered.connect(self._stop)

        self._menu.addSeparator()

        # Mode submenu
        mode_menu = self._menu.addMenu("Mode")
        self._mode_actions = {}
        for mode in self.MODES:
            action = mode_menu.addAction(mode)
            action.setCheckable(True)
            action.setChecked(mode == self._current_mode)
            action.triggered.connect(lambda checked, m=mode: self._select_mode(m))
            self._mode_actions[mode] = action

        self._menu.addSeparator()

        # Status indicator (non-interactive)
        self._status_action = self._menu.addAction(f"● {self._current_mode} mode")
        self._status_action.setEnabled(False)

        self._menu.addSeparator()

        quit_action = self._menu.addAction("Quit SnapNarrate")
        quit_action.triggered.connect(self._quit)

    def _stop(self) -> None:
        log.info("Stop requested from tray")
        if self._on_stop:
            self._on_stop()

    def _rebuild_mode_actions(self) -> None:
        for mode, action in self._mode_actions.items():
            action.setChecked(mode == self._current_mode)
        self._status_action.setText(f"● {self._current_mode} mode")

    def _select_mode(self, mode: str) -> None:
        self.set_mode(mode)
        if self._on_mode_change:
            self._on_mode_change(mode)
        log.info("Mode changed to: %s", mode)

    def _quit(self) -> None:
        log.info("Quit requested from tray")
        if self._on_quit:
            self._on_quit()
        else:
            QApplication.quit()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.DoubleClick:
            self.showMessage(
                "SnapNarrate",
                f"Mode: {self._current_mode}\nHotkey: Ctrl+Shift+Q",
                QSystemTrayIcon.Information,
                2000,
            )
