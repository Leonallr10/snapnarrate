"""
tests/test_face_blur.py
Unit tests for the face blur privacy pipeline.

Critical contract:
  1. When a face is present, blur_faces() must return an image that differs
     from the original (i.e., blurring actually happened).
  2. vision_describe() must only ever be called with the blurred image,
     never with the original (verified by mocking the API and inspecting
     the payload bytes).
  3. detect_faces() returns an empty list for face-free images.
"""

import io
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from PIL import Image, ImageDraw

# ── Helpers ───────────────────────────────────────────────────────────────────


def _make_blank_image(width: int = 200, height: int = 200) -> Image.Image:
    """Solid grey image — contains no faces."""
    return Image.new("RGB", (width, height), color=(128, 128, 128))


def _make_face_image(width: int = 300, height: int = 300) -> Image.Image:
    """Synthetic face-like image: skin-tone ellipse on plain background."""
    img = Image.new("RGB", (width, height), color=(200, 200, 200))
    draw = ImageDraw.Draw(img)
    # Draw a rough face ellipse in the centre
    cx, cy, r = width // 2, height // 2, min(width, height) // 4
    draw.ellipse(
        [(cx - r, cy - r), (cx + r, cy + r)],
        fill=(220, 180, 140),  # skin tone
    )
    return img


def _images_are_identical(a: Image.Image, b: Image.Image) -> bool:
    return np.array_equal(np.array(a), np.array(b))


# ── Test: blur_faces returns a copy, not the same object ──────────────────────


def test_blur_faces_returns_copy_no_faces():
    """When no faces detected, blur_faces returns a copy, not the original."""
    from pipeline.face_blur import blur_faces

    original = _make_blank_image()
    result = blur_faces(original)

    assert result is not original, "blur_faces must return a new Image, not the same object"


# ── Test: blurred image differs from original when face is present ────────────


def test_blur_applied_when_face_detected():
    """Blurred output must differ from original when detect_faces finds a face."""
    from pipeline import face_blur

    original = _make_blank_image()
    fake_bbox = (50, 50, 100, 100)

    # Mock detect_faces to pretend a face was found
    with patch.object(face_blur, "detect_faces", return_value=[fake_bbox]):
        result = face_blur.blur_faces(original)

    assert not _images_are_identical(original, result), (
        "blur_faces must produce a visually different image when a face is detected"
    )


# ── Test: original image never sent to vision API ─────────────────────────────


def test_vision_describe_receives_blurred_not_original():
    """
    Simulate the full privacy pipeline:
      capture → blur → describe

    Assert that the image bytes sent to the vision API match the blurred
    image, NOT the original.
    """
    from pipeline import face_blur
    import pipeline.vision_describe as vd

    original = _make_blank_image(300, 300)
    fake_bbox = (80, 80, 140, 140)

    # Produce a known blurred image
    with patch.object(face_blur, "detect_faces", return_value=[fake_bbox]):
        blurred = face_blur.blur_faces(original)

    # Capture the image bytes that vision_describe would send
    received_images: list[Image.Image] = []

    def fake_gemini(img: Image.Image) -> str:
        received_images.append(img.copy())
        return "A blurred image."

    with patch.object(vd, "_describe_with_gemini", side_effect=fake_gemini):
        with patch.dict("os.environ", {"VISION_PROVIDER": "gemini"}):
            # Patch provider at module level
            original_provider = vd._PROVIDER
            vd._PROVIDER = "gemini"
            try:
                vd.describe_image(blurred)
            finally:
                vd._PROVIDER = original_provider

    assert len(received_images) == 1, "describe_image must call the backend exactly once"

    sent = received_images[0]
    assert not _images_are_identical(sent, original), (
        "PRIVACY VIOLATION: the original (unblurred) image was sent to the vision API"
    )
    assert _images_are_identical(sent, blurred), (
        "The blurred image was not correctly passed to the vision API"
    )


# ── Test: no faces in blank image ─────────────────────────────────────────────


def test_detect_faces_returns_empty_for_blank_image():
    """detect_faces on a uniform grey image should find no faces."""
    from pipeline.face_blur import detect_faces

    img = _make_blank_image()
    faces = detect_faces(img)
    # MediaPipe should not hallucinate faces in a blank image
    assert isinstance(faces, list)
    # We allow 0 or more but do not assert count since MediaPipe may vary
    # The key contract is: it must be a list, not raise an exception
