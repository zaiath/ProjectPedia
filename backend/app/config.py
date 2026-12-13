"""Runtime settings. Read from environment variables first, then from the project-root .env file."""

from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # other keys in .env (database, AI providers) are read in later milestones
    )

    source_path: Path | None = None
    scan_mode: Literal["manual", "scheduled"] = "manual"
    scan_interval_minutes: int = 60
    sensitive_name_patterns: str = (
        "*leave*,*salary*,*payslip*,*health*,*medical*,*bank*,*aadhaar*,*pan_card*"
    )
    max_file_size_mb: int = 50
    data_dir: Path = PROJECT_ROOT / "data"

    @field_validator("source_path", mode="before")
    @classmethod
    def _blank_source_is_unset(cls, value: object) -> object:
        # An empty SOURCE_PATH= must mean "not set", never the current folder.
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def sensitive_patterns(self) -> list[str]:
        return [p.strip().lower() for p in self.sensitive_name_patterns.split(",") if p.strip()]

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024


def get_settings() -> Settings:
    return Settings()
