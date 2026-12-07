"""App settings, loaded from the .env file in the project root."""

from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/config/settings.py -> project root is three levels up.
ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    open_ai_provider_api_key: str = ""
    model: str = "gpt-6.2-astra"
    # Cap on tokens per LLM reply (includes the model's hidden reasoning), which bounds
    # the cost and latency of each call.
    max_tokens: int = 4096
    timezone: str = "America/Los_Angeles"

    google_credentials_file: str = "credentials.json"
    google_token_file: str = "token.json"

    api_url: str = "http://localhost:8000"

    @field_validator("model")
    @classmethod
    def validate_model(cls, value: str) -> str:
        value = value.strip()
        if not value or "#" in value or any(char.isspace() for char in value):
            raise ValueError(
                "MODEL must be a single model ID. Put comments on a separate line "
                "or add a space before # in .env."
            )
        return value

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    @property
    def credentials_path(self) -> Path:
        return ROOT / self.google_credentials_file

    @property
    def token_path(self) -> Path:
        return ROOT / self.google_token_file


settings = Settings()
