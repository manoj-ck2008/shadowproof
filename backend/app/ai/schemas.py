"""Pydantic schemas for AI observations."""

from typing import Literal, Optional
from pydantic import BaseModel
from app.core.models import SlipFields


class SceneAnalysis(BaseModel):
    """Structured scene analysis produced by Gemini or heuristic fallback."""
    time_of_day: Literal["daylight", "twilight", "night", "unclear"]
    sky_visible: bool
    hard_shadows_visible: Optional[bool] = None
    artificial_lighting: bool = False
    vehicles_visible: int = 0
    truck_state: Literal["loaded", "empty", "unclear", "no_truck"] = "unclear"
    visible_text: list[str] = []
    confidence: float
    notes: str = ""


class SceneRead(BaseModel):
    analysis: SceneAnalysis
    source: Literal["ai_live", "ai_cached", "heuristic"]
    model: Optional[str] = None


class SlipRead(BaseModel):
    fields: SlipFields
    source: Literal["ai_live", "ai_cached", "sidecar", "offline_unavailable"]
    model: Optional[str] = None
