"""Common utilities, timezone constants, and derivation step helpers for checks."""

from datetime import timezone, timedelta
from shadowproof.core.models import Source, Step

# Fixed IST timezone offset (UTC+5:30) fallback
IST = timezone(timedelta(hours=5, minutes=30))


def tag_for_source(source: Source) -> str:
    """Return standard display tag for an observation or step source."""
    if source == "ai_live":
        return "[AI reading]"
    elif source == "ai_cached":
        return "[AI reading, cached]"
    elif source == "heuristic":
        return "[Heuristic reading]"
    elif source == "sidecar":
        return "[Sidecar]"
    elif source == "offline_unavailable":
        return "[AI offline]"
    elif source == "ocr_local":
        return "[Local OCR]"
    elif source == "human_override":
        return "[Human auditor reading]"
    return "[Computed]"


def step_input(text: str) -> Step:
    return Step(text=text, kind="input", tag="[Input]")


def step_calc(text: str) -> Step:
    return Step(text=text, kind="calc", tag="[Computed]")


def step_ai(text: str, source: Source = "ai_live") -> Step:
    return Step(text=text, kind="ai", tag=tag_for_source(source))


def step_assumption(text: str) -> Step:
    return Step(text=text, kind="assumption", tag="[Assumption]")


def step_rule(text: str) -> Step:
    return Step(text=text, kind="rule", tag="[Rule]")


def step_result(text: str) -> Step:
    return Step(text=text, kind="result", tag="[Result]")
