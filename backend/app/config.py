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

    # Database (M2): PostgreSQL 17 + pgvector, from docker-compose.yml
    database_url: str = "postgresql://projectpedia:projectpedia@localhost:5433/projectpedia"

    # Embeddings (M2): "local" = hashed features, no cloud; "bedrock" = AWS Titan (not built yet)
    embedding_provider: Literal["local", "bedrock"] = "local"

    # Chunking (M2), in characters
    chunk_size_chars: int = 800
    chunk_overlap_chars: int = 120

    # Search (M2): 0 = vectors only, 1 = keywords only. Final score = (1 - w) * vector + w * keyword.
    search_keyword_weight: float = 0.5

    # Answers (M3): how many chunks to cite, and the vector score below which the answer is "not found".
    # 0.15 sits between the lowest known-question score (0.168) and the highest off-topic score (0.131)
    # on the synthetic corpus. Re-check it with the M5 golden questions.
    answer_top_k: int = 3
    answer_min_score: float = 0.15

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
