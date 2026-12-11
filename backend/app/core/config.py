from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Apna Kirana"
    app_env: str = "development"
    app_secret_key: str = "INSECURE-LOCAL-ONLY-CHANGE-ME"
    app_base_url: str = "http://localhost:8000"
    frontend_url: str = "http://localhost:5173"
    database_url: str = "sqlite:///./apna_kirana.db"
    dev_login_enabled: bool = False
    business_timezone: str = "Asia/Kolkata"
    default_locale: str = "hi"
    session_expiry: int = 604800
    otp_expiry: int = 300
    otp_max_attempts: int = 5
    max_upload_size: int = 10_485_760
    local_upload_directory: str = "./uploads"
    payment_provider: str = "manual"

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"production", "prod"}

    def validate_production_settings(self) -> None:
        if not self.is_production:
            return
        if self.dev_login_enabled:
            raise RuntimeError("Development login must be disabled in production")
        if len(self.app_secret_key) < 32 or self.app_secret_key == "INSECURE-LOCAL-ONLY-CHANGE-ME":
            raise RuntimeError("APP_SECRET_KEY must be a unique secret of at least 32 characters")
        if not self.app_base_url.startswith("https://") or not self.frontend_url.startswith("https://"):
            raise RuntimeError("Production APP_BASE_URL and FRONTEND_URL must use HTTPS")


settings = Settings()
