"""
tts/speech_engine.py
Text-to-speech using edge-tts with WordBoundary event collection.

Flow:
  1. async synthesize(text) → collects audio bytes + timing events
  2. play(audio_bytes) → streams through sounddevice
  3. Returns list of {text, offset_ms, duration_ms} for overlay sync
"""

import asyncio
import io
import logging
import os
import threading
import time
from typing import Callable, Optional

import edge_tts
import soundfile as sf
import sounddevice as sd
import numpy as np

log = logging.getLogger(__name__)

_VOICE = os.getenv("EDGE_TTS_VOICE", "en-US-AriaNeural")


class TtsEvent:
    """A single WordBoundary event from edge-tts."""
    __slots__ = ("text", "offset_ms", "duration_ms")

    def __init__(self, text: str, offset_ms: int, duration_ms: int) -> None:
        self.text = text
        self.offset_ms = offset_ms
        self.duration_ms = duration_ms

    def __repr__(self) -> str:
        return f"TtsEvent({self.text!r}, {self.offset_ms}–{self.offset_ms + self.duration_ms}ms)"


class SpeechEngine:
    """
    Synthesizes text → audio + timing, then plays it back.
    Can be cancelled mid-playback.
    """

    def __init__(self, voice: str = _VOICE) -> None:
        self._voice = voice
        self._stop_event = threading.Event()
        self._playback_thread: Optional[threading.Thread] = None
        self._playback_start: float = 0.0
        self._stream: Optional[sd.OutputStream] = None

    # ── Public API ────────────────────────────────────────────────────────────

    def speak(
        self,
        text: str,
        on_complete: Optional[Callable[[], None]] = None,
    ) -> list[TtsEvent]:
        """
        Synthesize *text* synchronously (blocks until audio + events ready),
        then play in a background thread.

        Returns the list of TtsEvent timing objects immediately so the
        highlight sync can begin before playback finishes.
        """
        self.stop()  # cancel any in-progress speech

        audio_bytes, events = asyncio.run(self._synthesize(text))

        if not audio_bytes:
            log.warning("TTS produced no audio for: %r", text[:60])
            return events

        self._stop_event.clear()
        self._playback_thread = threading.Thread(
            target=self._play,
            args=(audio_bytes, on_complete),
            daemon=True,
        )
        self._playback_thread.start()
        return events

    def stop(self) -> None:
        """Interrupt playback immediately."""
        self._stop_event.set()
        if self._playback_thread and self._playback_thread.is_alive():
            self._playback_thread.join(timeout=1.0)
        self._playback_thread = None

    @property
    def is_speaking(self) -> bool:
        """True if audio is actively playing."""
        return self._playback_thread is not None and self._playback_thread.is_alive()

    @property
    def elapsed_ms(self) -> int:
        """Milliseconds since playback started (0 if not playing)."""
        if self._playback_start == 0.0:
            return 0
        return int((time.monotonic() - self._playback_start) * 1000)

    # ── Internal ──────────────────────────────────────────────────────────────

    async def _synthesize(self, text: str) -> tuple[bytes, list[TtsEvent]]:
        """Run edge-tts and collect audio + WordBoundary events."""
        communicate = edge_tts.Communicate(text, self._voice)
        audio_chunks: list[bytes] = []
        events: list[TtsEvent] = []

        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_chunks.append(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                # edge-tts reports offset in 100-nanosecond ticks
                offset_ms = chunk["offset"] // 10_000
                duration_ms = chunk["duration"] // 10_000
                events.append(
                    TtsEvent(
                        text=chunk["text"],
                        offset_ms=offset_ms,
                        duration_ms=duration_ms,
                    )
                )

        audio_bytes = b"".join(audio_chunks)
        log.info(
            "TTS synthesized %d bytes, %d word events for %d chars",
            len(audio_bytes),
            len(events),
            len(text),
        )
        return audio_bytes, events

    def _play(self, audio_bytes: bytes, on_complete: Optional[Callable[[], None]]) -> None:
        """Decode MP3 bytes and play through sounddevice."""
        try:
            buf = io.BytesIO(audio_bytes)
            data, samplerate = sf.read(buf, dtype="float32")

            # Ensure 2-D array (channels, samples) for sounddevice
            if data.ndim == 1:
                data = data[:, np.newaxis]

            self._playback_start = time.monotonic()

            with sd.OutputStream(
                samplerate=samplerate,
                channels=data.shape[1],
                dtype="float32",
            ) as stream:
                self._stream = stream
                chunk_size = int(samplerate * 0.05)  # 50 ms chunks
                offset = 0

                while offset < len(data) and not self._stop_event.is_set():
                    chunk = data[offset : offset + chunk_size]
                    stream.write(chunk)
                    offset += chunk_size

        except Exception as exc:
            log.error("Playback error: %s", exc)
        finally:
            self._playback_start = 0.0
            self._stream = None
            if on_complete and not self._stop_event.is_set():
                on_complete()
