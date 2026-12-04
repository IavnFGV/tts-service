from __future__ import annotations
import json
import os
from pathlib import Path

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic_settings.sources import DotEnvSettingsSource, EnvSettingsSource


class CommaSeparatedEnvSource(EnvSettingsSource):
    def prepare_field_value(self, field_name, field, value, value_is_complex):
        if field_name == "enabled_voice_ids" and isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                return json.loads(stripped)
            return [item.strip() for item in stripped.split(",") if item.strip()]
        return super().prepare_field_value(field_name, field, value, value_is_complex)


class CommaSeparatedDotEnvSource(DotEnvSettingsSource):
    def prepare_field_value(self, field_name, field, value, value_is_complex):
        if field_name == "enabled_voice_ids" and isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                return json.loads(stripped)
            return [item.strip() for item in stripped.split(",") if item.strip()]
        return super().prepare_field_value(field_name, field, value, value_is_complex)

class Settings(BaseSettings):
    host: str = "0.0.0.0"
    port: int = 8000
    default_voice_id: str = "af_heart"
    enabled_voice_ids: list[str] = [
        "af_heart",
        "af_bella",
        "af_nicole",
        "am_michael",
        "am_fenrir",
        "am_puck",
        "bf_emma",
        "bm_george",
    ]
    voice_dir: Path = Path("./data/voices")
    max_text_length: int = 500
    synthesis_timeout_sec: int = 30
    max_concurrent_synthesis: int = 1
    # Download and load the Kokoro model in the background on startup.
    prefetch_voices_on_start: bool = True

    model_config = SettingsConfigDict(
        env_prefix="TTS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="forbid",
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls,
        init_settings,
        env_settings,
        dotenv_settings,
        file_secret_settings,
    ):
        return (
            init_settings,
            CommaSeparatedEnvSource(settings_cls),
            CommaSeparatedDotEnvSource(settings_cls),
            file_secret_settings,
        )

    @field_validator("enabled_voice_ids", mode="before")
    def split_enabled_voice_ids(cls, value):
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("voice_dir", mode="before")
    def normalize_voice_dir(cls, value):
        return Path(value).expanduser().resolve()

    @model_validator(mode="after")
    def validate_voice_settings(self):
        if not self.enabled_voice_ids:
            raise ValueError("TTS_ENABLED_VOICE_IDS must contain at least one voice id")
        if self.default_voice_id not in self.enabled_voice_ids:
            raise ValueError("TTS_DEFAULT_VOICE_ID must be one of enabled voices")

        if not self.voice_dir.exists():
            self.voice_dir.mkdir(parents=True, exist_ok=True)

        return self

settings = Settings()
