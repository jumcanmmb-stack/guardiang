"""Shared values for optional cloud classification."""

from typing import Literal

ActivityKind = Literal["app", "website"]
TaskContext = tuple[int, str]

CLOUD_MODELS = {
    "Groq": "openai/gpt-oss-20b",
    "Gemini": "gemini-3.5-flash-lite",
}
