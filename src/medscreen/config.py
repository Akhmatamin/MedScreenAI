"""Settings. Every value can be overridden with an environment variable or the .env file."""
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MEDSCREEN_", env_file=ROOT / ".env", extra="ignore",
                                      populate_by_name=True)

    models_dir: Path = ROOT / "models"
    documents_dir: Path = ROOT / "data" / "documents"
    index_dir: Path = ROOT / "data" / "rag_index"
    eval_dir: Path = ROOT / "data" / "eval"

    lmstudio_url: str = Field("http://localhost:1234/v1", validation_alias="LMSTUDIO_URL")
    llm: str | None = None  # MEDSCREEN_LLM; detected automatically when not set
    embed: str | None = None  # MEDSCREEN_EMBED

    max_image_mb: int = 15
