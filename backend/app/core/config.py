from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings. Secrets must be supplied through the environment."""

    app_name: str = "Dial-In Health API"
    environment: str = "development"
    database_url: str = "postgresql+psycopg://dialin:dialin_local_only@localhost:5432/dialin_health"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
