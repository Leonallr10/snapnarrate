"""
core/capture.py
Captures the active (foreground) window as a PIL Image held entirely in memory.

Strategy:
  1. Use win32gui to get the foreground window handle + bounding rect.
  2. Use mss to capture exactly that region of the screen.
  3. Return a PIL Image — nothing is written to disk.
"""

import logging
from typing import Tuple, Optional

import mss
import mss.tools
from PIL import Image

log = logging.getLogger(__name__)


def _get_foreground_window_rect() -> Optional[Tuple[int, int, int, int]]:
    """
    Return (left, top, right, bottom) of the foreground window on Windows.
    Falls back to None (full primary monitor) if win32gui is unavailable.
    """
    try:
        import win32gui  # type: ignore[import]

        hwnd = win32gui.GetForegroundWindow()
        rect = win32gui.GetWindowRect(hwnd)  # (left, top, right, bottom)
        left, top, right, bottom = rect

        # Sanity check — reject nonsense rects
        if right <= left or bottom <= top:
            log.warning("Foreground window rect is invalid: %s", rect)
            return None

        # Clamp to non-negative coordinates
        left = max(0, left)
        top = max(0, top)
        return left, top, right, bottom
    except ImportError:
        log.warning("win32gui not available — falling back to full primary monitor")
        return None
    except Exception as exc:
        log.warning("Could not get foreground window rect: %s", exc)
        return None


def capture_active_window() -> Image.Image:
    """
    Capture the foreground window (or full primary monitor as fallback)
    and return a PIL Image.  No file I/O is performed.
    """
    rect = _get_foreground_window_rect()

    with mss.mss() as sct:
        if rect is not None:
            left, top, right, bottom = rect
            monitor = {
                "left": left,
                "top": top,
                "width": right - left,
                "height": bottom - top,
            }
            log.debug("Capturing window region: %s", monitor)
        else:
            # Full primary monitor
            monitor = sct.monitors[1]
            log.debug("Capturing full primary monitor: %s", monitor)

        raw = sct.grab(monitor)

    # mss returns BGRA — convert to RGB for Pillow / pytesseract
    img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
    log.info(
        "Captured image %dx%d px",
        img.width,
        img.height,
    )
    return img
