"""Settings read from environment variables (or a local .env file)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    database_url: str = "postgresql+psycopg://foldqueue:foldqueue@localhost:5432/foldqueue"
    redis_url: str = "redis://localhost:6379/0"


settings = Settings()
