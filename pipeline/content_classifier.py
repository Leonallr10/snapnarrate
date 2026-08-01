"""
pipeline/content_classifier.py
Decide whether captured content should be treated as text (OCR path)
or as an image (vision-AI description path).
"""

import os
import logging
from typing import Literal

from pipeline.ocr import OcrWord, average_confidence

log = logging.getLogger(__name__)

ContentMode = Literal["text", "image"]

_CONF_THRESHOLD = float(os.getenv("OCR_CONFIDENCE_THRESHOLD", "60"))
_WORD_COUNT_THRESHOLD = int(os.getenv("OCR_WORD_COUNT_THRESHOLD", "5"))


def classify(words: list[OcrWord]) -> ContentMode:
    """
    Decide whether the captured window is text-heavy or image-heavy.

    Rules:
      - If avg OCR confidence >= threshold AND word count >= threshold → "text"
      - Otherwise → "image"

    Returns:
        "text" or "image"
    """
    word_count = len(words)
    avg_conf = average_confidence(words)

    log.info(
        "Classifier — words=%d, avg_conf=%.1f (thresholds: words>=%d, conf>=%.0f)",
        word_count,
        avg_conf,
        _WORD_COUNT_THRESHOLD,
        _CONF_THRESHOLD,
    )

    if avg_conf >= _CONF_THRESHOLD and word_count >= _WORD_COUNT_THRESHOLD:
        mode: ContentMode = "text"
    else:
        mode = "image"

    log.info("Classified as: %s", mode.upper())
    return mode
