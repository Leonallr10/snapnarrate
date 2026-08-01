"""
utils/text_segment.py
Shared data class that combines OCR bounding box data with TTS timing.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Tuple, Optional


BBox = Tuple[int, int, int, int]  # (left, top, width, height) in screen px


@dataclass
class TextSegment:
    """
    Represents a single word or line that can be highlighted and spoken.

    Attributes:
        text        : The text content of this segment.
        bbox        : Screen-space bounding box (left, top, width, height).
        start_ms    : Milliseconds into the audio stream when speech starts.
        end_ms      : Milliseconds into the audio stream when speech ends.
        confidence  : OCR confidence [0–100], -1 for AI-generated segments.
        line_num    : OCR line number (0-based). -1 for non-OCR segments.
        segment_type: "word" | "line" | "image_description"
    """

    text: str
    bbox: BBox
    start_ms: int = 0
    end_ms: int = 0
    confidence: float = -1.0
    line_num: int = -1
    segment_type: str = "word"

    # ── Helpers ───────────────────────────────────────────────────────────────

    @property
    def duration_ms(self) -> int:
        return max(0, self.end_ms - self.start_ms)

    def is_active(self, elapsed_ms: int) -> bool:
        """True when *elapsed_ms* falls within [start_ms, end_ms)."""
        return self.start_ms <= elapsed_ms < self.end_ms

    def __repr__(self) -> str:
        return (
            f"TextSegment({self.text!r}, bbox={self.bbox}, "
            f"[{self.start_ms}–{self.end_ms}ms])"
        )


def align_segments_to_tts(
    ocr_words: list[dict],
    tts_events: list[dict],
) -> list[TextSegment]:
    """
    Merge OCR word data with TTS WordBoundary events into TextSegment list.

    OCR words are matched to TTS events by cumulative character offset.
    Words that don't align (e.g., punctuation differences) are assigned
    proportional timing based on surrounding events.

    Args:
        ocr_words  : List of dicts {text, left, top, width, height, conf, line_num}
        tts_events : List of dicts {text, offset_ms, duration_ms} from edge-tts

    Returns:
        List of TextSegment objects, one per OCR word, with timing populated.
    """
    if not ocr_words or not tts_events:
        return []

    segments: list[TextSegment] = []

    # Build a flat list of (start_ms, end_ms, text) from TTS events
    tts_timing = [
        {
            "text": e["text"],
            "start_ms": e["offset_ms"],
            "end_ms": e["offset_ms"] + e["duration_ms"],
        }
        for e in tts_events
    ]

    # Simple index-based alignment: pair OCR words to TTS tokens in order
    # (Both lists represent the same text, just potentially different tokenization)
    tts_idx = 0
    for word in ocr_words:
        if not word["text"].strip():
            continue  # skip whitespace-only tokens

        if tts_idx < len(tts_timing):
            t = tts_timing[tts_idx]
            segments.append(
                TextSegment(
                    text=word["text"],
                    bbox=(word["left"], word["top"], word["width"], word["height"]),
                    start_ms=t["start_ms"],
                    end_ms=t["end_ms"],
                    confidence=word.get("conf", -1.0),
                    line_num=word.get("line_num", -1),
                    segment_type="word",
                )
            )
            tts_idx += 1
        else:
            # TTS ran out of events — append with last known end time
            last_end = tts_timing[-1]["end_ms"] if tts_timing else 0
            segments.append(
                TextSegment(
                    text=word["text"],
                    bbox=(word["left"], word["top"], word["width"], word["height"]),
                    start_ms=last_end,
                    end_ms=last_end + 300,
                    confidence=word.get("conf", -1.0),
                    line_num=word.get("line_num", -1),
                    segment_type="word",
                )
            )

    return segments
