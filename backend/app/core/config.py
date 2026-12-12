from pathlib import Path
from urllib.parse import urlsplit

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url


PLACEHOLDER_APP_SECRET_KEYS = {
    "insecure-local-only-change-me",
    "replace-with-a-random-secret-at-least-32-characters",
    "change-me",
    "changeme",
}


class Settings(BaseSettings):
    app_name: str = "Apna Kirana"
    app_env: str = "development"
    app_secret_key: str = "INSECURE-LOCAL-ONLY-CHANGE-ME"
    app_base_url: str = "http://localhost:8000"
    frontend_url: str = "http://localhost:5173"
    database_url: str | None = None
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_database: str = "apna_kirana"
    mysql_user: str = "apna"
    mysql_password: str = ""
    dev_login_enabled: bool = False
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/v1/auth/google/callback"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_use_tls: bool = True
    email_notifications_enabled: bool = False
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

    @property
    def dev_login_available(self) -> bool:
        return self.app_env.strip().lower() in {"development", "dev"} and self.dev_login_enabled

    @property
    def google_login_available(self) -> bool:
        callback = urlsplit(self.google_redirect_uri)
        frontend = urlsplit(self.frontend_url)
        return bool(
            self.google_client_id and self.google_client_secret
            and callback.scheme == frontend.scheme
            and callback.hostname and callback.hostname == frontend.hostname
            and callback.path == "/api/v1/auth/google/callback"
            and not (callback.username or callback.password or callback.query or callback.fragment)
            and (callback.scheme == "https" or (callback.scheme == "http" and callback.hostname in {"localhost", "127.0.0.1"}))
        )

    @property
    def secure_cookies(self) -> bool:
        return self.is_production or urlsplit(self.frontend_url).scheme == "https"

    @property
    def email_login_available(self) -> bool:
        return bool(self.smtp_host and self.smtp_from_email and self.smtp_use_tls and self.smtp_username and self.smtp_password)

    @property
    def sqlalchemy_url(self) -> URL:
        if self.database_url:
            return make_url(self.database_url)
        return URL.create(
            "mysql+pymysql",
            username=self.mysql_user,
            password=self.mysql_password,
            host=self.mysql_host,
            port=self.mysql_port,
            database=self.mysql_database,
            query={"charset": "utf8mb4"},
        )

    def validate_production_settings(self) -> None:
        if not self.is_production:
            return
        if self.dev_login_enabled:
            raise RuntimeError("Development login must be disabled in production")
        normalized_secret = self.app_secret_key.strip().lower()
        if len(normalized_secret) < 32 or normalized_secret in PLACEHOLDER_APP_SECRET_KEYS:
            raise RuntimeError("APP_SECRET_KEY must be a unique secret of at least 32 characters")
        if not self.app_base_url.startswith("https://") or not self.frontend_url.startswith("https://"):
            raise RuntimeError("Production APP_BASE_URL and FRONTEND_URL must use HTTPS")


settings = Settings()
