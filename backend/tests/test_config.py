import pytest

from app.core.config import Settings


@pytest.mark.parametrize(
    "secret",
    [
        "INSECURE-LOCAL-ONLY-CHANGE-ME",
        "replace-with-a-random-secret-at-least-32-characters",
    ],
)
def test_production_rejects_placeholder_application_secrets(secret: str) -> None:
    settings = Settings(
        app_env="production",
        app_secret_key=secret,
        app_base_url="https://shop.example",
        frontend_url="https://shop.example",
    )

    with pytest.raises(RuntimeError, match="APP_SECRET_KEY"):
        settings.validate_production_settings()


def test_production_accepts_a_non_placeholder_secret_with_https_urls() -> None:
    settings = Settings(
        app_env="production",
        app_secret_key="a-unique-production-secret-value-123456",
        app_base_url="https://shop.example",
        frontend_url="https://shop.example",
    )

    settings.validate_production_settings()
