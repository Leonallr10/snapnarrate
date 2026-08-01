"""
core/orchestrator.py
Central coordinator — wires all pipeline stages together.

Pipeline:
  hotkey → capture → OCR → classify
    ├── text  → TTS → highlights
    └── image → face_blur → vision_describe → TTS → single-box highlight
"""

import logging
import os
import threading
from typing import Optional

from PySide6.QtCore import QObject, Signal, Qt

from core.hotkey_listener import HotkeyListener
from core.capture import capture_active_window
from pipeline.ocr import run_ocr, words_to_plain_text
from pipeline.content_classifier import classify
from pipeline.face_blur import blur_faces
from pipeline.vision_describe import describe_image
from tts.speech_engine import SpeechEngine, TtsEvent
from utils.text_segment import TextSegment, align_segments_to_tts
from overlay.overlay_window import OverlayWindow
from overlay.highlight_sync import HighlightSync
from tray.tray_icon import TrayIcon

log = logging.getLogger(__name__)

_DEBUG = os.getenv("DEBUG", "false").lower() == "true"


class _Signals(QObject):
    """Qt signals for cross-thread communication."""
    trigger_capture = Signal()


class Orchestrator:
    """
    Manages the full SnapNarrate pipeline lifecycle.
    Call start() after QApplication is created.
    """

    def __init__(self, mode: str = "Auto", voice: Optional[str] = None) -> None:
        self._signals = _Signals()
        self._signals.trigger_capture.connect(self._run_pipeline)

        self._engine = SpeechEngine(voice=voice) if voice else SpeechEngine()
        self._overlay = OverlayWindow()
        self._sync: Optional[HighlightSync] = None
        self._tray: Optional[TrayIcon] = None
        self._listener: Optional[HotkeyListener] = None
        self._busy = False
        self._mode_override = mode.capitalize()  # "Auto" | "Text" | "Image"

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def start(self) -> None:
        """Show the overlay + tray, start the hotkey listener."""
        self._overlay.show()

        self._tray = TrayIcon(
            on_quit=self._quit,
            on_mode_change=self._on_mode_change,
            on_stop=self.stop_narration,
        )
        self._tray.show()

        self._listener = HotkeyListener(callback=self._on_hotkey)
        self._listener.start()

        log.info("Orchestrator started.")

    def stop_narration(self) -> None:
        """Stop any active narration and clear screen highlights."""
        if self._sync:
            self._sync.stop()
        self._engine.stop()
        self._overlay.clear_highlight(fade=False)
        if self._tray:
            self._tray.set_status("Stopped")
        print("\n[STOPPED] Narration stopped by user.\n")

    def stop(self) -> None:
        """Shut everything down cleanly."""
        if self._listener:
            self._listener.stop()
        self.stop_narration()
        self._overlay.hide()
        if self._tray:
            self._tray.hide()
        log.info("Orchestrator stopped.")

    # ── Hotkey handler (called from background thread) ────────────────────────

    def _on_hotkey(self) -> None:
        """Received from HotkeyListener thread — bounce to Qt main thread."""
        if self._engine.is_speaking:
            log.info("Hotkey pressed while speaking — stopping narration")
            self.stop_narration()
            return

        if self._busy:
            log.info("Pipeline already running — ignoring hotkey")
            return
        # Qt signal emission is thread-safe
        self._signals.trigger_capture.emit()

    # ── Pipeline (runs on Qt main thread via signal) ──────────────────────────

    def _run_pipeline(self) -> None:
        """Execute the full capture → narrate pipeline."""
        if self._busy:
            return
        self._busy = True
        self._engine.stop()
        if self._sync:
            self._sync.stop()

        if self._tray:
            self._tray.set_status("Capturing…")

        # Run blocking work off the main thread
        threading.Thread(target=self._pipeline_worker, daemon=True).start()

    def _pipeline_worker(self) -> None:
        try:
            # 1. Capture
            image = capture_active_window()
            win_left = image.info.get("screen_left", 0)
            win_top = image.info.get("screen_top", 0)
            screen_offset = (win_left, win_top)

            # 2. OCR
            words = run_ocr(image)
            plain_text = words_to_plain_text(words)

            # 3. Classify
            mode = self._mode_override
            if mode == "Auto":
                mode = classify(words)

            log.info("Pipeline mode: %s", mode)

            if mode == "text":
                self._run_text_pipeline(words, plain_text, screen_offset, image)
            else:
                self._run_image_pipeline(image, screen_offset)

        except Exception as exc:
            log.error("Pipeline error: %s", exc, exc_info=True)
            if self._tray:
                # Invoke on main thread
                pass
        finally:
            self._busy = False

    def _run_text_pipeline(self, words, plain_text, screen_offset, image) -> None:
        """Text mode: OCR → TTS → word-by-word highlight."""
        if not plain_text.strip():
            log.info("No text found in capture")
            self._busy = False
            return

        if _DEBUG:
            log.debug("OCR TEXT:\n%s", plain_text)
            for w in words:
                log.debug(
                    "  [%3.0f%%] %-30s  bbox=(%d,%d,%d,%d)  line=%d",
                    w["conf"], w["text"],
                    w["left"], w["top"], w["width"], w["height"],
                    w["line_num"],
                )

        print(f"\n{'─'*60}")
        print(f"[TEXT MODE] Captured {len(words)} words:")
        print(plain_text)
        print(f"{'─'*60}\n")

        # Adjust word bboxes to screen space
        ox, oy = screen_offset
        adjusted_words = [
            {**w, "left": w["left"] + ox, "top": w["top"] + oy}
            for w in words
        ]

        # TTS synthesis (blocking)
        events = self._engine.speak(plain_text, on_complete=self._on_speech_done)

        # Align OCR words to TTS events
        tts_dicts = [
            {"text": e.text, "offset_ms": e.offset_ms, "duration_ms": e.duration_ms}
            for e in events
        ]
        segments = align_segments_to_tts(adjusted_words, tts_dicts)

        # Start highlight sync on main thread
        self._start_sync(segments)

    def _run_image_pipeline(self, image, screen_offset) -> None:
        """Image mode: face_blur → vision_describe → TTS → full-image highlight."""
        print(f"\n{'─'*60}")
        print("[IMAGE MODE] Sending to vision AI…")

        blurred = blur_faces(image)

        try:
            description = describe_image(blurred)
        except RuntimeError as exc:
            log.error("Vision API failed: %s", exc)
            description = "Could not describe this image."

        print(f"DESCRIPTION: {description}")
        print(f"{'─'*60}\n")

        # Single highlight covering the full captured area
        ox, oy = screen_offset
        full_bbox = (ox, oy, image.width, image.height)
        full_segment = TextSegment(
            text=description,
            bbox=full_bbox,
            segment_type="image_description",
        )

        events = self._engine.speak(description, on_complete=self._on_speech_done)

        if events:
            full_segment.start_ms = events[0].offset_ms
            full_segment.end_ms = events[-1].offset_ms + events[-1].duration_ms

        self._start_sync([full_segment])

    def _start_sync(self, segments: list[TextSegment]) -> None:
        """Start HighlightSync — must be called from main thread."""
        # Use invokeMethod to ensure we're on the Qt main thread
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, lambda: self._do_start_sync(segments))

    def _do_start_sync(self, segments: list[TextSegment]) -> None:
        self._sync = HighlightSync(self._overlay, self._engine)
        self._sync.start(segments)

    def _on_speech_done(self) -> None:
        log.info("Speech complete")

    def _on_mode_change(self, mode: str) -> None:
        self._mode_override = mode
        log.info("Mode override set to: %s", mode)

    def _quit(self) -> None:
        self.stop()
        from PySide6.QtWidgets import QApplication
        QApplication.quit()
