"""Typed application settings."""

from dataclasses import dataclass

from guardian.classification.models import CLOUD_MODELS


@dataclass(frozen=True)
class AppSettings:
    """Preferences persisted locally by Phase 1."""

    cloud_ai_enabled: bool = False
    webcam_enabled: bool = False
    cloud_provider: str = "Groq"
    cloud_model: str = CLOUD_MODELS["Groq"]
