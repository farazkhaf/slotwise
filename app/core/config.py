"""Local demo settings. External payment and calendar calls are simulated."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_ENV: str = "development"
    DATABASE_URL: str = "sqlite+aiosqlite:///./slotwise.db"
    STRIPE_WEBHOOK_SECRET: str = "whsec_slotwise_local_demo"

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
