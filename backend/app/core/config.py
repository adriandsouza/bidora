from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "postgresql+psycopg://bidora:bidora-local-only@localhost:5432/bidora"
    jwt_secret: str
    cookie_secure: bool = False
    allowed_origins: list[str] = ["http://localhost:8080", "http://localhost:5173"]

settings = Settings()
