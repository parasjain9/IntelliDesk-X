from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import (
    DEFAULT_DEV_DATABASE_URL,
    Settings,
    get_settings,
)
from app.main import (
    ALLOWED_CORS_HEADERS,
    ALLOWED_CORS_METHODS,
    HSTS_HEADER_VALUE,
    create_app,
)

VALID_PROD_JWT_SECRET = "a9f8c7d6e5b4a39281706f5e4d3c2b1a0987654321fedcba"


def _valid_prod_kwargs(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "environment": "production",
        "debug": False,
        "database_url": "postgresql+psycopg://app_user:strong_pw@db.intellidesk.example:5432/intellidesk_x",
        "jwt_secret_key": VALID_PROD_JWT_SECRET,
        "jwt_algorithm": "HS256",
        "frontend_base_url": "https://app.intellidesk.example",
        "cors_allowed_origins": "https://app.intellidesk.example,https://admin.intellidesk.example",
        "email_verification_enabled": False,
        "rate_limit_enabled": True,
        "redis_url": "redis://redis.intellidesk.example:6379/0",
    }
    base.update(overrides)
    return base


def _make_settings(**kwargs: Any) -> Settings:
    # Disable .env loading so tests never depend on local machine secrets.
    return Settings(_env_file=None, **kwargs)


def test_valid_production_configuration_succeeds() -> None:
    settings = _make_settings(**_valid_prod_kwargs())
    assert settings.is_production is True
    assert settings.cors_origins == [
        "https://app.intellidesk.example",
        "https://admin.intellidesk.example",
    ]

    with_email = _make_settings(
        **_valid_prod_kwargs(
            email_verification_enabled=True,
            resend_api_key="re_live_example_key_1234567890",
            resend_from_email="IntelliDesk X <noreply@intellidesk.example>",
            resend_api_base_url="https://api.resend.com",
        )
    )
    assert with_email.email_verification_enabled is True


@pytest.mark.parametrize(
    "bad_db_url",
    [
        None,
        "",
        DEFAULT_DEV_DATABASE_URL,
        "sqlite:///./prod.db",
        "postgresql+psycopg://user:pass@localhost:5432/intellidesk_x",
        "postgresql+psycopg://user:pass@127.0.0.1:5432/intellidesk_x",
    ],
)
def test_production_rejects_missing_or_insecure_database_url(
    bad_db_url: str | None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    kwargs = _valid_prod_kwargs()
    if bad_db_url is None:
        kwargs.pop("database_url")
    else:
        kwargs["database_url"] = bad_db_url

    with pytest.raises(ValueError, match="DATABASE_URL"):
        _make_settings(**kwargs)


@pytest.mark.parametrize(
    "bad_secret",
    [
        None,
        "",
        "   ",
        "too-short-secret",
        "replace-with-a-strong-random-secret-key-at-least-32-bytes",
    ],
)
def test_production_rejects_weak_jwt_secret_without_leaking_value(
    bad_secret: str | None,
) -> None:
    with pytest.raises(ValueError, match="JWT_SECRET_KEY") as exc_info:
        _make_settings(**_valid_prod_kwargs(jwt_secret_key=bad_secret))

    if bad_secret and bad_secret.strip():
        assert bad_secret.strip() not in str(exc_info.value)


@pytest.mark.parametrize("bad_alg", ["none", "HS512", "RS256", "HS384"])
def test_unsupported_jwt_algorithm_rejected(bad_alg: str) -> None:
    with pytest.raises(ValueError, match="JWT_ALGORITHM"):
        _make_settings(**_valid_prod_kwargs(jwt_algorithm=bad_alg))


@pytest.mark.parametrize(
    "bad_frontend",
    [
        None,
        "",
        "http://app.intellidesk.example",
        "https://localhost:5173",
        "https://127.0.0.1:5173",
        "ftp://app.intellidesk.example",
    ],
)
def test_production_rejects_invalid_frontend_base_url(
    bad_frontend: str | None,
) -> None:
    kwargs = _valid_prod_kwargs()
    if bad_frontend is None:
        kwargs.pop("frontend_base_url")
    else:
        kwargs["frontend_base_url"] = bad_frontend

    with pytest.raises(ValueError, match="FRONTEND_BASE_URL"):
        _make_settings(**kwargs)


@pytest.mark.parametrize(
    "bad_origins",
    [
        None,
        "",
        "*",
        "https://app.intellidesk.example,*",
        "http://app.intellidesk.example",
        "https://localhost:5173",
        "https://127.0.0.1:3000",
    ],
)
def test_production_rejects_invalid_cors_origins(
    bad_origins: str | None,
) -> None:
    kwargs = _valid_prod_kwargs()
    if bad_origins is None:
        kwargs.pop("cors_allowed_origins")
    else:
        kwargs["cors_allowed_origins"] = bad_origins

    with pytest.raises(ValueError, match="CORS_ALLOWED_ORIGINS"):
        _make_settings(**kwargs)


def test_production_rejects_debug_mode() -> None:
    with pytest.raises(ValueError, match="DEBUG"):
        _make_settings(**_valid_prod_kwargs(debug=True))


def test_production_validation_error_hides_secret_input_values() -> None:
    secret_db_pw = "ULTRA_SECRET_DB_PASSWORD_999"
    secret_jwt = "short_secret_jwt_888"
    secret_resend = "re_ultra_secret_777"
    secret_redis_pw = "ULTRA_SECRET_REDIS_PW_666"

    with pytest.raises(ValueError) as exc_info:
        _make_settings(
            environment="production",
            database_url=f"postgresql+psycopg://user:{secret_db_pw}@localhost:5432/prod_db",
            jwt_secret_key=secret_jwt,
            frontend_base_url="http://app.intellidesk.example",
            cors_allowed_origins="http://app.intellidesk.example",
            email_verification_enabled=True,
            resend_api_key=secret_resend,
            resend_from_email="IntelliDesk X <noreply@intellidesk.example>",
            redis_url=f"http://:{secret_redis_pw}@redis.intellidesk.example:6379/0",
        )

    rendered = str(exc_info.value)
    assert "Invalid production configuration:" in rendered
    assert "input_value=" not in rendered
    assert secret_db_pw not in rendered
    assert secret_jwt not in rendered
    assert secret_resend not in rendered
    assert secret_redis_pw not in rendered


@pytest.mark.parametrize(
    ("overrides", "expected_field"),
    [
        ({"redis_url": None}, "REDIS_URL"),
        ({"redis_url": ""}, "REDIS_URL"),
        ({"redis_url": "http://redis.intellidesk.example:6379/0"}, "REDIS_URL"),
        ({"rate_limit_enabled": False}, "RATE_LIMIT_ENABLED"),
    ],
)
def test_production_requires_redis_rate_limiting(
    overrides: dict[str, Any],
    expected_field: str,
) -> None:
    with pytest.raises(ValueError, match=expected_field):
        _make_settings(**_valid_prod_kwargs(**overrides))


@pytest.mark.parametrize(
    ("override", "expected_field"),
    [
        ({"resend_api_key": None}, "RESEND_API_KEY"),
        ({"resend_api_key": "re_your_resend_api_key"}, "RESEND_API_KEY"),
        ({"resend_from_email": None}, "RESEND_FROM_EMAIL"),
        (
            {"resend_from_email": "IntelliDesk X <noreply@yourdomain.com>"},
            "RESEND_FROM_EMAIL",
        ),
        (
            {
                "resend_api_key": "re_live_example_key_1234567890",
                "resend_from_email": "IntelliDesk X <noreply@intellidesk.example>",
                "resend_api_base_url": "http://api.resend.com",
            },
            "RESEND_API_BASE_URL",
        ),
    ],
)
def test_production_validates_email_config_when_verification_enabled(
    override: dict[str, Any],
    expected_field: str,
) -> None:
    kwargs = _valid_prod_kwargs(email_verification_enabled=True, **override)
    with pytest.raises(ValueError, match=expected_field):
        _make_settings(**kwargs)


def test_docs_available_in_development_and_security_headers_without_hsts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "development")
    get_settings.cache_clear()
    try:
        test_app = create_app()
        with TestClient(test_app) as client:
            assert client.get("/docs").status_code == 200
            assert client.get("/redoc").status_code == 200
            assert client.get("/openapi.json").status_code == 200

            health = client.get("/health")
            assert health.status_code == 200
            assert health.headers["x-content-type-options"] == "nosniff"
            assert health.headers["x-frame-options"] == "DENY"
            assert (
                health.headers["referrer-policy"]
                == "strict-origin-when-cross-origin"
            )
            assert "strict-transport-security" not in health.headers
    finally:
        get_settings.cache_clear()


def test_docs_disabled_and_hsts_enabled_and_cors_restricted_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://app_user:strong_pw@db.intellidesk.example:5432/intellidesk_x",
    )
    monkeypatch.setenv("JWT_SECRET_KEY", VALID_PROD_JWT_SECRET)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("FRONTEND_BASE_URL", "https://app.intellidesk.example")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://app.intellidesk.example")
    monkeypatch.setenv("EMAIL_VERIFICATION_ENABLED", "false")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("REDIS_URL", "redis://redis.intellidesk.example:6379/0")
    get_settings.cache_clear()

    try:
        test_app = create_app()
        with TestClient(test_app) as client:
            assert client.get("/docs").status_code == 404
            assert client.get("/redoc").status_code == 404
            assert client.get("/openapi.json").status_code == 404

            health = client.get(
                "/health",
                headers={"Origin": "https://app.intellidesk.example"},
            )
            assert health.status_code == 200
            assert health.headers["x-content-type-options"] == "nosniff"
            assert health.headers["x-frame-options"] == "DENY"
            assert (
                health.headers["referrer-policy"]
                == "strict-origin-when-cross-origin"
            )
            assert health.headers["strict-transport-security"] == HSTS_HEADER_VALUE
            assert (
                health.headers["access-control-allow-origin"]
                == "https://app.intellidesk.example"
            )
            assert health.headers["access-control-allow-credentials"] == "true"

            # Disallowed origin must not receive allow-origin header.
            denied = client.get(
                "/health",
                headers={"Origin": "https://evil.example"},
            )
            assert denied.status_code == 200
            assert "access-control-allow-origin" not in denied.headers

            # Preflight returns explicit allowed methods/headers (no wildcard).
            preflight = client.options(
                "/api/v1/auth/login",
                headers={
                    "Origin": "https://app.intellidesk.example",
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "Authorization, Content-Type",
                },
            )
            assert preflight.status_code == 200
            allow_methods = preflight.headers["access-control-allow-methods"]
            assert "*" not in allow_methods
            for method in ALLOWED_CORS_METHODS:
                assert method in allow_methods

            allow_headers = preflight.headers["access-control-allow-headers"].lower()
            assert "*" not in allow_headers
            for header in ALLOWED_CORS_HEADERS:
                assert header.lower() in allow_headers

            # Disallowed method rejected on preflight.
            bad_method = client.options(
                "/api/v1/auth/login",
                headers={
                    "Origin": "https://app.intellidesk.example",
                    "Access-Control-Request-Method": "TRACE",
                },
            )
            assert bad_method.status_code == 400
    finally:
        get_settings.cache_clear()
