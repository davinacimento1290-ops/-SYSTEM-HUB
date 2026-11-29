from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_name: str = "SYSTEM HUB"
    environment: str = "development"
    database_url: str = "sqlite:///./system_hub.db"
    jwt_secret: str = "CHANGE-ME-IN-PRODUCTION-TO-A-LONG-RANDOM-SECRET"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    max_upload_bytes: int = 25 * 1024 * 1024
    account_storage_quota_bytes: int = 2 * 1024 * 1024 * 1024
    storage_backend: str = "local"
    storage_dir: str = "./data/objects"
    s3_endpoint_url: str | None = None
    s3_bucket: str | None = None
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None
    sandbox_enabled: bool = False
    sandbox_api_url: str | None = None
    sandbox_api_token: str | None = None

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url.startswith("postgres://"):
            return self.database_url.replace("postgres://", "postgresql+psycopg://", 1)
        if self.database_url.startswith("postgresql://"):
            return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)
        return self.database_url

@lru_cache
def get_settings() -> Settings:
    return Settings()

settings = get_settings()
