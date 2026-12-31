import os
from dataclasses import dataclass
from dotenv import load_dotenv

# Load variables from .env into environment variables
load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables."""

    gemini_api_key: str
    gemini_model: str
    gemini_eval_model: str
    database_path: str
    llm_timeout_seconds: int
    cookie_secure: bool


def get_settings() -> Settings:
    """Read settings from .env without ever logging or exposing secrets."""
    default_model = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite").strip() or "gemini-3.1-flash-lite"
    eval_model = os.getenv("GEMINI_EVAL_MODEL", "").strip() or default_model
    cookie_secure = os.getenv("COOKIE_SECURE", "false").strip().lower() == "true"
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=default_model,
        gemini_eval_model=eval_model,
        database_path=os.getenv("DATABASE_PATH", "interview_prep.db").strip() or "interview_prep.db",
        llm_timeout_seconds=int(os.getenv("LLM_TIMEOUT_SECONDS", "60")),
        cookie_secure=cookie_secure,
    )
