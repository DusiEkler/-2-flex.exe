"""Runtime configuration, read from environment variables or a `.env` file."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Any OpenAI-compatible endpoint (e.g. the hackathon AI platform).
    llm_base_url: str = "http://localhost:8000/v1"
    llm_api_key: str = "change-me"
    llm_model: str = "change-me"

    # Directory with case files (one JSON file per case).
    cases_dir: Path = REPO_ROOT / "data" / "cases"

    # Serve hard-coded analyses instead of calling the LLM (frontend development).
    use_mock: bool = True

    # Allowed frontend origins for CORS.
    cors_origins: list[str] = ["http://localhost:5173"]


settings = Settings()