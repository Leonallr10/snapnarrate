"""
pipeline/face_blur.py
Detect faces in a PIL Image using MediaPipe and apply Gaussian blur.
The blurred image is what gets passed to any external API — the original
is never transmitted.
"""

import logging
from typing import List, Tuple

import cv2
import numpy as np
from PIL import Image

log = logging.getLogger(__name__)

# Blur kernel size — larger = stronger blur
_BLUR_KERNEL = (99, 99)


def _pil_to_bgr(image: Image.Image) -> np.ndarray:
    """Convert PIL RGB image to OpenCV BGR ndarray."""
    return cv2.cvtColor(np.array(image.convert("RGB")), cv2.COLOR_RGB2BGR)


def _bgr_to_pil(arr: np.ndarray) -> Image.Image:
    """Convert OpenCV BGR ndarray back to PIL RGB image."""
    return Image.fromarray(cv2.cvtColor(arr, cv2.COLOR_BGR2RGB))


def detect_faces(image: Image.Image) -> List[Tuple[int, int, int, int]]:
    """
    Detect face bounding boxes in *image*.

    Returns a list of (x, y, width, height) tuples in image pixel coords.
    Returns an empty list if no faces found or MediaPipe unavailable.
    """
    try:
        import mediapipe as mp  # type: ignore[import]

        mp_face = mp.solutions.face_detection
        arr = np.array(image.convert("RGB"))
        h, w = arr.shape[:2]

        with mp_face.FaceDetection(
            model_selection=1,          # long-range model
            min_detection_confidence=0.5,
        ) as detector:
            results = detector.process(arr)

        if not results.detections:
            return []

        boxes = []
        for detection in results.detections:
            bb = detection.location_data.relative_bounding_box
            x = max(0, int(bb.xmin * w))
            y = max(0, int(bb.ymin * h))
            bw = min(int(bb.width * w), w - x)
            bh = min(int(bb.height * h), h - y)
            boxes.append((x, y, bw, bh))
            log.debug("Face detected at (%d,%d) %dx%d", x, y, bw, bh)

        log.info("Detected %d face(s)", len(boxes))
        return boxes

    except ImportError:
        log.warning("MediaPipe not installed — face detection skipped")
        return []
    except Exception as exc:
        log.error("Face detection error: %s", exc)
        return []


def blur_faces(image: Image.Image) -> Image.Image:
    """
    Return a copy of *image* with all detected faces blurred.
    If no faces are found, returns a copy of the original unchanged.

    IMPORTANT: This function ALWAYS returns a *copy* — the original
    PIL Image object is never mutated.
    """
    faces = detect_faces(image)

    if not faces:
        log.info("No faces detected — returning original image unchanged")
        return image.copy()

    arr = _pil_to_bgr(image)

    for x, y, w, h in faces:
        roi = arr[y : y + h, x : x + w]
        blurred_roi = cv2.GaussianBlur(roi, _BLUR_KERNEL, 0)
        arr[y : y + h, x : x + w] = blurred_roi

    blurred_image = _bgr_to_pil(arr)
    log.info("Applied face blur to %d region(s)", len(faces))
    return blurred_image
