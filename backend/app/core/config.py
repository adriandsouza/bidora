from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "postgresql+psycopg://bidora:bidora-local-only@localhost:5432/bidora"
    environment: str = "development"
    jwt_secret: str
    ai_provider: str = "ollama"
    embedding_provider: str = "ollama"
    ollama_base_url: str = "http://ollama:11434"
    llm_model: str = "qwen2.5:3b"
    embedding_model: str = "nomic-embed-text"
    embedding_dimensions: int = 768
    ai_timeout_seconds: float = 10
    hosted_base_url: str = "https://api.openai.com/v1"
    hosted_api_key: str = ""
    hosted_llm_model: str = "gpt-4o-mini"
    hosted_embedding_model: str = "text-embedding-3-small"
    cookie_secure: bool = False
    allowed_origins: list[str] = ["http://localhost:8080", "http://localhost:5173"]


settings = Settings()
