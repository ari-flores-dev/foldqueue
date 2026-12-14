"""Settings read from environment variables (or a local .env file)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    database_url: str = "postgresql+psycopg://foldqueue:foldqueue@localhost:5432/foldqueue"
    redis_url: str = "redis://localhost:6379/0"

    # MinIO (S3-compatible) object storage for structure files
    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str = "foldqueue"
    s3_secret_key: str = "foldqueue-dev-secret"
    s3_bucket: str = "structures"


settings = Settings()
