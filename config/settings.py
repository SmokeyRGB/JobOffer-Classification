from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from .env file."""

    IMAP_SERVER: str
    IMAP_USER: str
    IMAP_APP_PASSWORD: str
    IMAP_PORT: int = 993
    IMAP_FOLDERS: str = "INBOX"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "gemma3:27b"
    LLM_TIMEOUT: int = 30
    DB_PATH: str = "data/jobs.db"
    LOG_LEVEL: str = "INFO"
    CLASSIFICATION_CONFIDENCE_THRESHOLD: float = 0.5
    LLM_PROVIDER: str = "local"
    CLOUD_MODEL: str = "gpt-4o-mini"
    MAX_EMAILS_PER_RUN: str = "50"

    class Config:
        env_file = ".env"


settings = Settings()
