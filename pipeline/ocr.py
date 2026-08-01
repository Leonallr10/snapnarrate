"""
pipeline/ocr.py
Run Tesseract OCR on a PIL Image and return structured word/line data.
"""

import os
import logging
from typing import TypedDict

import pytesseract
from pytesseract import Output
from PIL import Image

log = logging.getLogger(__name__)

# Configure Tesseract binary path from env (Windows requires explicit path)
_TESSERACT_CMD = os.getenv("TESSERACT_CMD", r"C:\Program Files\Tesseract-OCR\tesseract.exe")
if os.path.isfile(_TESSERACT_CMD):
    pytesseract.pytesseract.tesseract_cmd = _TESSERACT_CMD
else:
    log.warning(
        "Tesseract not found at %s — OCR will fail unless it is on PATH. "
        "Set TESSERACT_CMD in your .env file.",
        _TESSERACT_CMD,
    )


class OcrWord(TypedDict):
    text: str
    left: int
    top: int
    width: int
    height: int
    conf: float
    line_num: int
    block_num: int
    par_num: int
    word_num: int


def run_ocr(image: Image.Image) -> list[OcrWord]:
    """
    Run Tesseract on *image* and return a list of word-level results.

    Each result dict contains:
        text     — the recognized string
        left/top/width/height — bounding box in image pixels
        conf     — confidence [0–100] (-1 = invalid)
        line_num — 0-based line index within the block
        block_num, par_num, word_num — Tesseract hierarchy indices

    Only words with conf >= 0 and non-empty text are returned.
    """
    log.debug("Running OCR on %dx%d image", image.width, image.height)

    data = pytesseract.image_to_data(
        image,
        output_type=Output.DICT,
        config="--psm 3",  # fully automatic page segmentation
    )

    words: list[OcrWord] = []
    n = len(data["text"])

    for i in range(n):
        text = data["text"][i].strip()
        conf = float(data["conf"][i])

        if conf < 0 or not text:
            continue

        words.append(
            OcrWord(
                text=text,
                left=int(data["left"][i]),
                top=int(data["top"][i]),
                width=int(data["width"][i]),
                height=int(data["height"][i]),
                conf=conf,
                line_num=int(data["line_num"][i]),
                block_num=int(data["block_num"][i]),
                par_num=int(data["par_num"][i]),
                word_num=int(data["word_num"][i]),
            )
        )

    log.info("OCR returned %d words", len(words))
    return words


def words_to_plain_text(words: list[OcrWord]) -> str:
    """Join OCR words into a single whitespace-separated string."""
    return " ".join(w["text"] for w in words)


def average_confidence(words: list[OcrWord]) -> float:
    """Compute mean confidence across all OCR words."""
    if not words:
        return 0.0
    return sum(w["conf"] for w in words) / len(words)
