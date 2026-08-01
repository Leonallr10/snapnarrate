"""
pipeline/vision_describe.py
Send a (pre-blurred) PIL Image to a vision AI API and return a text description.

The description text is then routed through edge-tts (in the orchestrator) —
NO ElevenLabs or paid TTS is used here. edge-tts handles ALL speech output,
for both text-mode OCR narration and image/diagram descriptions.

Privacy constraints enforced via system prompt:
  - No identity inference, no name attribution
  - Describe content, actions, and context only
  - Faces are blurred BEFORE this function is called (caller responsibility)

Providers (set VISION_PROVIDER in .env):
  - "gemini"  → Google Gemini 1.5 Flash (DEFAULT — requires GEMINI_API_KEY)
  - "claude"  → Anthropic Claude claude-3-5-sonnet (optional, requires pip install anthropic)
"""

import base64
import io
import logging
import os
from typing import Literal

from PIL import Image

log = logging.getLogger(__name__)

VisionProvider = Literal["gemini", "claude"]

_PROVIDER: VisionProvider = os.getenv("VISION_PROVIDER", "gemini").lower()  # type: ignore

_SYSTEM_PROMPT = (
    "You are an accessibility assistant that describes visual content for "
    "screen-reader users.\n\n"
    "RULES:\n"
    "1. Describe what you see: objects, text, diagrams, charts, scenes, actions.\n"
    "2. Do NOT attempt to identify, name, or infer the identity of any person.\n"
    "3. Do NOT speculate about who someone might be based on appearance.\n"
    "4. Describe people only by visible attributes: clothing, pose, action.\n"
    "5. Be concise and informative. Aim for 2–5 sentences.\n"
    "6. Begin your response directly with the description, no preamble."
)


def _image_to_base64(image: Image.Image) -> str:
    """Encode PIL Image as a base64 PNG string."""
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def describe_image(image: Image.Image) -> str:
    """
    Send *image* to the configured vision AI and return a text description.

    Args:
        image: A PIL Image — MUST be the face-blurred version, never the original.

    Returns:
        A plain-text description string.

    Raises:
        RuntimeError: If the API call fails and no description can be obtained.
    """
    if _PROVIDER == "gemini":
        return _describe_with_gemini(image)
    elif _PROVIDER == "claude":
        return _describe_with_claude(image)
    else:
        raise ValueError(f"Unknown VISION_PROVIDER: {_PROVIDER!r}")


def _describe_with_gemini(image: Image.Image) -> str:
    """Use Google Gemini Flash to describe the image."""
    try:
        import google.generativeai as genai  # type: ignore[import]

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY not set in environment")

        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(
            model_name="gemini-1.5-flash",
            system_instruction=_SYSTEM_PROMPT,
        )

        # Gemini accepts PIL images directly
        response = model.generate_content([image])
        description = response.text.strip()
        log.info("Gemini description (%d chars)", len(description))
        return description

    except ImportError:
        raise RuntimeError(
            "google-generativeai not installed. Run: pip install google-generativeai"
        )
    except Exception as exc:
        log.error("Gemini API error: %s", exc)
        raise RuntimeError(f"Gemini vision API failed: {exc}") from exc


def _describe_with_claude(image: Image.Image) -> str:
    """Use Anthropic Claude claude-3-5-sonnet to describe the image."""
    try:
        import anthropic  # type: ignore[import]

        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY not set in environment")

        client = anthropic.Anthropic(api_key=api_key)
        image_b64 = _image_to_base64(image)

        message = client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=512,
            system=_SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": image_b64,
                            },
                        },
                        {
                            "type": "text",
                            "text": "Please describe this image.",
                        },
                    ],
                }
            ],
        )
        description = message.content[0].text.strip()
        log.info("Claude description (%d chars)", len(description))
        return description

    except ImportError:
        raise RuntimeError(
            "anthropic not installed. Run: pip install anthropic"
        )
    except Exception as exc:
        log.error("Claude API error: %s", exc)
        raise RuntimeError(f"Claude vision API failed: {exc}") from exc
