"""Prompts and prompt versioning for SHADOWPROOF AI observer."""

PROMPT_VERSION = "v1"

SCENE_PROMPT = (
    "You are assisting an environmental auditor. Describe only what is visible in the photo. "
    "Classify the lighting as daylight, twilight, night or unclear. Report whether the sky is visible "
    "and whether hard-edged cast shadows are visible. Report whether artificial lighting is visible. "
    "Do not comment on authenticity, intent or guilt. If unsure choose unclear and lower the confidence."
)

SLIP_PROMPT = (
    "Read this weighbridge slip. Return weights in kilograms and the date as YYYY-MM-DD "
    "and time as HH:MM if printed. If a field is not legible return null. "
    "Never guess and never compute missing values."
)
