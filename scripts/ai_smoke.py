#!/usr/bin/env python3
"""AI smoke test script for SHADOWPROOF.

Verifies google-genai SDK call shape with gemini-3.8-flash, structured schema output,
and thinking configuration. If no GEMINI_API_KEY is found, exits cleanly with code 0.
"""

import asyncio
import io
import os
from pathlib import Path
import sys
import time

from dotenv import load_dotenv
from PIL import Image
from pydantic import BaseModel
from typing import Literal, Optional

# Load environment
ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


class SceneAnalysisSmoke(BaseModel):
    time_of_day: Literal["daylight", "twilight", "night", "unclear"]
    sky_visible: bool
    hard_shadows_visible: Optional[bool] = None
    artificial_lighting: bool = False
    vehicles_visible: int = 0
    truck_state: Literal["loaded", "empty", "unclear", "no_truck"] = "unclear"
    visible_text: list[str] = []
    confidence: float
    notes: str = ""


SCENE_PROMPT = (
    "You are assisting an environmental auditor. Describe only what is visible in the photo. "
    "Classify the lighting as daylight, twilight, night or unclear. Report whether the sky is visible "
    "and whether hard-edged cast shadows are visible. Report whether artificial lighting is visible. "
    "Do not comment on authenticity, intent or guilt. If unsure choose unclear and lower the confidence."
)


def create_dummy_jpeg() -> bytes:
    img = Image.new("RGB", (640, 480), color=(135, 206, 235))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


async def run_smoke(image_path: str | None = None) -> int:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("no API key: running offline")
        return 0

    from google import genai
    from google.genai import types

    model = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
    thinking_level = os.environ.get("GEMINI_THINKING_LEVEL", "low")

    if image_path and Path(image_path).exists():
        with open(image_path, "rb") as f:
            jpeg_bytes = f.read()
    else:
        jpeg_bytes = create_dummy_jpeg()

    print(f"Testing live Gemini call with model: {model}, thinking_level: {thinking_level}...")
    start_t = time.perf_counter()

    try:
        client = genai.Client(api_key=api_key)
        resp = await asyncio.wait_for(
            client.aio.models.generate_content(
                model=model,
                contents=[
                    types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg"),
                    SCENE_PROMPT,
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=SceneAnalysisSmoke,
                    thinking_config=types.ThinkingConfig(thinking_level=thinking_level),
                ),
            ),
            timeout=25,
        )
        latency_ms = int((time.perf_counter() - start_t) * 1000)
        parsed = SceneAnalysisSmoke.model_validate_json(resp.text)
        print(f"Success in {latency_ms} ms! Model: {model}")
        print(parsed.model_dump_json(indent=2))
        return 0
    except Exception as e:
        print(f"Live Gemini smoke test failed: {e}")
        return 1


def main() -> None:
    img_arg = sys.argv[1] if len(sys.argv) > 1 else None
    code = asyncio.run(run_smoke(img_arg))
    sys.exit(code)


if __name__ == "__main__":
    main()
