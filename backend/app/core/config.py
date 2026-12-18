from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Dial-In Health API"
    environment: str = "development"
    database_url: str = "postgresql+psycopg://dialin:dialin_local_only@localhost:5432/dialin_health"

    # Independent OIDC trust configuration. Leave blank until providers are selected.
    patient_oidc_issuer: str = ""
    patient_oidc_audience: str = ""
    patient_oidc_jwks_url: str = ""
    workforce_oidc_issuer: str = ""
    workforce_oidc_audience: str = ""
    workforce_oidc_jwks_url: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
