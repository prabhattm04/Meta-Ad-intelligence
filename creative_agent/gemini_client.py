"""
Azure OpenAI GPT-4o client — advertisement-agnostic vision interface.

Contract:  GeminiClient().call(images, prompt) -> JSON string
Knows nothing about advertisements, brands, or scraping.

Drop-in replacement for the original Gemini client.
Uses Azure OpenAI GPT-4o which supports vision and JSON output.
"""

import base64
import io
import json
import logging
import os
import time
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from PIL import Image

logger = logging.getLogger("creative_agent.gemini_client")

MAX_RETRIES = 5
RETRY_DELAYS = [5, 10, 20, 30]  # seconds: attempt 1→2, 2→3, 3→4, 4→5

# These error strings indicate a permanent failure — no retry
_PERMANENT_ERRORS = ("401", "403", "PermissionDenied", "API_KEY_INVALID")


class GeminiClientError(Exception):
    """All retry attempts exhausted or a permanent API error occurred."""


def _pil_to_base64(image: Image.Image) -> str:
    """Convert a PIL image to a base64-encoded JPEG string."""
    buf = io.BytesIO()
    # Convert to RGB if needed (e.g. RGBA, P mode)
    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    image.save(buf, format="JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def _strip_fences(text: str) -> str:
    """Remove markdown code fences that may wrap the JSON response."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        lines = lines[1:]               # drop opening fence line
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]          # drop closing fence line
        text = "\n".join(lines).strip()
    return text


class GeminiClient:
    """
    Singleton Azure OpenAI GPT-4o wrapper.
    Exposes the same interface as the original Gemini client.

    Usage:
        client = GeminiClient()
        json_str = client.call(images=[pil_img_1, pil_img_2], prompt="...")
    """

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        # Load .env from project root (parent of creative_agent/)
        env_path = Path(__file__).parent.parent / ".env"
        load_dotenv(dotenv_path=env_path)

        self._endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
        self._api_key  = os.getenv("AZURE_OPENAI_KEY")
        self._deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o")
        self._api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-08-01-preview")

        if not self._endpoint or not self._api_key:
            raise EnvironmentError(
                "AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_KEY must be set in your .env file."
            )

        try:
            from openai import AzureOpenAI
            self._client = AzureOpenAI(
                azure_endpoint=self._endpoint,
                api_key=self._api_key,
                api_version=self._api_version,
            )
        except ImportError:
            raise EnvironmentError(
                "openai package not installed. Run: pip install openai"
            )

        self._initialized = True
        logger.info(
            f"[GeminiClient] Initialized | backend=AzureOpenAI | "
            f"deployment={self._deployment} | endpoint={self._endpoint}"
        )

    def call(self, images: List[Image.Image], prompt: str, validate_json: bool = True) -> str:
        """
        Send images and a prompt to Azure OpenAI GPT-4o.

        Args:
            images: One or more PIL.Image objects.
            prompt: Instruction string.
            validate_json: If True, validates response is valid JSON before returning.

        Returns:
            String response (JSON string or raw text).

        Raises:
            GeminiClientError: On permanent error or exhausted retries.
        """
        logger.info(
            f"[GeminiClient] REQUEST | images={len(images)} | prompt_chars={len(prompt)}"
        )

        # Build the message content: text prompt + base64 images
        content = [{"type": "text", "text": prompt}]
        for img in images:
            b64 = _pil_to_base64(img)
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{b64}",
                    "detail": "high"
                }
            })

        last_error = None

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = self._client.chat.completions.create(
                    model=self._deployment,
                    messages=[{"role": "user", "content": content}],
                    response_format={"type": "json_object"} if validate_json else None,
                    max_tokens=2048,
                    temperature=0.2,
                )

                raw = _strip_fences(response.choices[0].message.content or "")

                # Validate JSON if expected
                if validate_json:
                    json.loads(raw)

                usage = response.usage
                in_tok  = usage.prompt_tokens if usage else "?"
                out_tok = usage.completion_tokens if usage else "?"
                logger.info(
                    f"[GeminiClient] RESPONSE | status=ok | "
                    f"input_tokens={in_tok} | output_tokens={out_tok} | attempt={attempt}"
                )
                time.sleep(1.5)  # Throttling delay to protect rate limits
                return raw

            except Exception as e:
                error_type = type(e).__name__
                last_error = e
                error_str = str(e)

                if any(p in error_str for p in _PERMANENT_ERRORS):
                    logger.error(f"[GeminiClient] PERMANENT ERROR | {error_type}: {e}")
                    raise GeminiClientError(f"Permanent API error: {e}") from e

                if attempt < MAX_RETRIES:
                    delay = RETRY_DELAYS[attempt - 1] if attempt - 1 < len(RETRY_DELAYS) else 4
                    logger.warning(
                        f"[GeminiClient] ERROR | attempt={attempt} | "
                        f"error={error_type} | retrying in {delay}s"
                    )
                    time.sleep(delay)
                else:
                    logger.error(
                        f"[GeminiClient] FAILED | attempts={MAX_RETRIES} exhausted | "
                        f"{error_type}: {e}"
                    )

        raise GeminiClientError(
            f"All {MAX_RETRIES} attempts failed. Last error: {last_error}"
        ) from last_error
