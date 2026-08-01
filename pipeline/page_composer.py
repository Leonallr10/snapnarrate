"""
pipeline/page_composer.py
Compose a full-page narration from OCR text blocks and image region descriptions.

Reading order: top-to-bottom, left-to-right (sorted by bbox y-bucket then x).
Output: a single ordered list[TextSegment] ready for TTS + overlay.
"""

import logging
from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image

from pipeline.ocr import OcrWord, run_ocr, words_to_plain_text
from pipeline.face_blur import blur_faces
from pipeline.vision_describe import describe_image
from utils.text_segment import TextSegment, BBox

log = logging.getLogger(__name__)

# Buckets lines within this many pixels into the same "row"
_LINE_HEIGHT_BUCKET = 20
# Minimum non-text region area to consider describing (px²)
_MIN_IMAGE_REGION_AREA = 5000


class PageBlock:
    """Intermediate structure before TTS timing is assigned."""
    def __init__(
        self,
        kind: str,          # "text" | "image"
        text: str,
        bbox: BBox,
        words: Optional[list[OcrWord]] = None,
    ) -> None:
        self.kind = kind
        self.text = text
        self.bbox = bbox
        self.words = words or []


def _detect_image_regions(
    pil_image: Image.Image,
    ocr_mask: Optional[np.ndarray] = None,
) -> list[Tuple[int, int, int, int]]:
    """
    Find rectangular non-text image regions in the page via contour analysis.
    Returns list of (x, y, w, h) bounding boxes.
    """
    gray = cv2.cvtColor(np.array(pil_image.convert("RGB")), cv2.COLOR_RGB2GRAY)

    # Subtract OCR text regions from consideration if mask provided
    if ocr_mask is not None:
        gray = cv2.bitwise_and(gray, gray, mask=cv2.bitwise_not(ocr_mask))

    # Detect large uniform rectangular regions (charts, photos, diagrams)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blurred, 50, 150)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    regions = []
    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        area = w * h
        if area >= _MIN_IMAGE_REGION_AREA:
            regions.append((x, y, w, h))

    # Merge overlapping regions
    regions = _merge_overlapping(regions)
    log.info("Detected %d image region(s)", len(regions))
    return regions


def _merge_overlapping(
    rects: list[Tuple[int, int, int, int]]
) -> list[Tuple[int, int, int, int]]:
    """Simple greedy merge of overlapping (x,y,w,h) rectangles."""
    if not rects:
        return []
    rects = sorted(rects, key=lambda r: (r[1], r[0]))
    merged = [list(rects[0])]

    for x, y, w, h in rects[1:]:
        px, py, pw, ph = merged[-1]
        if x < px + pw and y < py + ph:
            merged[-1][2] = max(px + pw, x + w) - min(px, x)
            merged[-1][3] = max(py + ph, y + h) - min(py, y)
            merged[-1][0] = min(px, x)
            merged[-1][1] = min(py, y)
        else:
            merged.append([x, y, w, h])

    return [tuple(r) for r in merged]  # type: ignore


def _reading_order_key(block: PageBlock) -> Tuple[int, int]:
    """Sort key: bucket row by y-coordinate, then left-to-right."""
    _, top, _, _ = block.bbox
    return (top // _LINE_HEIGHT_BUCKET, block.bbox[0])


def compose_page(
    pil_image: Image.Image,
    screen_offset: Tuple[int, int] = (0, 0),
) -> list[PageBlock]:
    """
    Analyse *pil_image* and return an ordered list of PageBlocks.

    1. Run OCR to find text words.
    2. Detect non-text image regions.
    3. For each image region, blur faces and get AI description.
    4. Sort all blocks in reading order.

    *screen_offset* = (left, top) of the captured window on screen,
    used to translate image-space bbox → screen-space bbox.
    """
    ox, oy = screen_offset

    # ── OCR pass ──────────────────────────────────────────────────────────────
    ocr_words = run_ocr(pil_image)
    plain_text = words_to_plain_text(ocr_words)

    # Group words into line-level blocks for reading order
    lines: dict[int, list[OcrWord]] = {}
    for w in ocr_words:
        key = (w["block_num"], w["line_num"])
        lines.setdefault(key, []).append(w)

    text_blocks: list[PageBlock] = []
    for line_words in lines.values():
        if not line_words:
            continue
        xs = [w["left"] for w in line_words]
        ys = [w["top"] for w in line_words]
        x2s = [w["left"] + w["width"] for w in line_words]
        y2s = [w["top"] + w["height"] for w in line_words]
        bbox: BBox = (
            min(xs) + ox,
            min(ys) + oy,
            max(x2s) - min(xs),
            max(y2s) - min(ys),
        )
        line_text = " ".join(w["text"] for w in line_words)
        text_blocks.append(
            PageBlock(kind="text", text=line_text, bbox=bbox, words=line_words)
        )

    # ── Image region pass ─────────────────────────────────────────────────────
    image_blocks: list[PageBlock] = []
    image_regions = _detect_image_regions(pil_image)

    for x, y, w, h in image_regions:
        region_pil = pil_image.crop((x, y, x + w, y + h))
        blurred_region = blur_faces(region_pil)

        try:
            description = describe_image(blurred_region)
        except Exception as exc:
            log.warning("Vision API failed for region (%d,%d): %s", x, y, exc)
            description = "An image region."

        bbox: BBox = (x + ox, y + oy, w, h)
        image_blocks.append(
            PageBlock(kind="image", text=description, bbox=bbox)
        )

    # ── Merge + sort by reading order ─────────────────────────────────────────
    all_blocks = text_blocks + image_blocks
    all_blocks.sort(key=_reading_order_key)

    log.info(
        "Page composed: %d text blocks + %d image blocks",
        len(text_blocks),
        len(image_blocks),
    )
    return all_blocks


def page_blocks_to_segments(blocks: list[PageBlock]) -> list[TextSegment]:
    """
    Flatten PageBlocks into TextSegments without TTS timing.
    Timing will be filled in by the orchestrator after TTS synthesis.
    """
    segments: list[TextSegment] = []
    for block in blocks:
        if block.kind == "text":
            for word in block.words:
                segments.append(
                    TextSegment(
                        text=word["text"],
                        bbox=(
                            word["left"],
                            word["top"],
                            word["width"],
                            word["height"],
                        ),
                        confidence=word["conf"],
                        line_num=word["line_num"],
                        segment_type="word",
                    )
                )
        else:
            segments.append(
                TextSegment(
                    text=block.text,
                    bbox=block.bbox,
                    segment_type="image_description",
                )
            )
    return segments
