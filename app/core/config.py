"""Application settings, loaded from environment variables / .env file."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # App
    APP_NAME: str = "AI Financial Document Q&A API"
    ENVIRONMENT: str = "development"

    # Demo mode: run with no OpenAI key, using simple local stand-ins (see app/rag/demo.py)
    DEMO_MODE: bool = False

    # Database
    DATABASE_URL: str = "sqlite:///./app.db"

    # OpenAI / LLM
    OPENAI_API_KEY: str = ""
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TEMPERATURE: float = 0.0

    # Chroma vector store
    CHROMA_PERSIST_DIR: str = "./chroma_data"

    # File storage
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE_MB: int = 25

    # RAG tuning
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 150
    RETRIEVAL_K: int = 4


settings = Settings()
