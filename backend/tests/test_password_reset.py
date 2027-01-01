from collections.abc import Generator
from datetime import datetime, timedelta, timezone
import logging
from urllib.parse import parse_qs, urlparse
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.config import get_settings
from app.core.database import Base, create_db_engine, create_session_factory, get_db
from app.core.rate_limit import reset_rate_limiters
from app.main import create_app
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.services import auth_service, email_service
from app.services.auth_service import (
    forgot_password_rate_limiter,
    hash_password,
    hash_password_reset_token,
)

TEST_JWT_SECRET = "test-only-secret-key-not-for-production-32b"
TEST_RESEND_KEY = "re_test_reset_secret_must_never_log"
TEST_FROM_EMAIL = "IntelliDesk X <noreply@test.example.com>"
TEST_FRONTEND_URL = "https://app.intellidesk.test"


def _extract_reset_token(mock_send: MagicMock) -> tuple[str, str]:
    assert mock_send.call_count >= 1
    reset_url = mock_send.call_args.kwargs["reset_url"]
    parsed = urlparse(reset_url)
    assert f"{parsed.scheme}://{parsed.netloc}" == TEST_FRONTEND_URL
    assert parsed.path == "/reset-password"
    token_values = parse_qs(parsed.query).get("token", [])
    assert len(token_values) == 1
    assert len(token_values[0]) >= 32
    return reset_url, token_values[0]


@pytest.fixture
def env(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    monkeypatch.setenv("EMAIL_VERIFICATION_ENABLED", "false")
    monkeypatch.setenv("RESEND_API_KEY", TEST_RESEND_KEY)
    monkeypatch.setenv("RESEND_FROM_EMAIL", TEST_FROM_EMAIL)
    monkeypatch.setenv("FRONTEND_BASE_URL", TEST_FRONTEND_URL)
    monkeypatch.setenv("PASSWORD_RESET_EXPIRE_MINUTES", "30")
    monkeypatch.setenv("PASSWORD_RESET_COOLDOWN_SECONDS", "60")
    get_settings.cache_clear()
    forgot_password_rate_limiter.reset()
    reset_rate_limiters()

    engine = create_db_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    session_factory = create_session_factory(engine)

    def _override_get_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    test_app = create_app()
    test_app.dependency_overrides[get_db] = _override_get_db

    try:
        with TestClient(test_app) as client:
            yield client, session_factory
    finally:
        test_app.dependency_overrides.clear()
        engine.dispose()
        forgot_password_rate_limiter.reset()
        reset_rate_limiters()
        get_settings.cache_clear()


def _seed_user(
    session_factory: sessionmaker[Session],
    *,
    full_name: str = "Reset User",
    email: str = "reset@example.com",
    password: str = "OldPassword123!",
    is_active: bool = True,
) -> User:
    with session_factory() as db:
        user = User(
            full_name=full_name,
            email=email.lower(),
            password_hash=hash_password(password),
            role="customer",
            is_active=is_active,
            is_email_verified=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def test_forgot_password_existing_and_unknown_return_identical_response(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    user = _seed_user(session_factory, email="alice@example.com")

    with patch("app.services.email_service.send_password_reset_email") as mock_send:
        existing_res = client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "  ALICE@Example.com  "},
        )
    assert existing_res.status_code == 200
    reset_url, raw_token = _extract_reset_token(mock_send)
    assert reset_url.startswith(f"{TEST_FRONTEND_URL}/reset-password?token=")
    assert mock_send.call_args.kwargs["to_email"] == "alice@example.com"
    assert mock_send.call_args.kwargs["expire_minutes"] == 30

    # Only SHA-256 hash is persisted, never the raw token.
    with session_factory() as db:
        row = db.scalars(select(PasswordResetToken)).one()
        assert row.user_id == user.id
        assert row.token_hash != raw_token
        assert row.token_hash == hash_password_reset_token(raw_token)
        assert row.consumed_at is None

    with patch("app.services.email_service.send_password_reset_email") as mock_unknown:
        unknown_res = client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "nobody@example.com"},
        )
    assert unknown_res.status_code == 200
    assert unknown_res.json() == existing_res.json()
    mock_unknown.assert_not_called()


def test_successful_password_reset_and_single_use_enforcement(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    _seed_user(
        session_factory,
        email="bob@example.com",
        password="OldPassword123!",
    )

    with patch("app.services.email_service.send_password_reset_email") as mock_send:
        forgot = client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "bob@example.com"},
        )
    assert forgot.status_code == 200
    _, raw_token = _extract_reset_token(mock_send)

    # Reset password succeeds.
    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "NewStrongPassword456!"},
    )
    assert reset.status_code == 200

    # Old password no longer works; new password works.
    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "OldPassword123!"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "NewStrongPassword456!"},
    )
    assert new_login.status_code == 200
    assert new_login.json()["token_type"] == "bearer"

    # Reusing the consumed token fails.
    reuse = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "AnotherPassword789!"},
    )
    assert reuse.status_code == 400


def test_invalid_and_weak_password_reset_rejected(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env

    invalid_token = client.post(
        "/api/v1/auth/reset-password",
        json={"token": "nonexistent-valid-length-token-1234", "new_password": "NewPassword123!"},
    )
    assert invalid_token.status_code == 400

    short_token = client.post(
        "/api/v1/auth/reset-password",
        json={"token": "short", "new_password": "NewPassword123!"},
    )
    assert short_token.status_code == 422

    weak_pw = client.post(
        "/api/v1/auth/reset-password",
        json={"token": "nonexistent-valid-length-token-1234", "new_password": "short"},
    )
    assert weak_pw.status_code == 422

    blank_pw = client.post(
        "/api/v1/auth/reset-password",
        json={"token": "nonexistent-valid-length-token-1234", "new_password": "        "},
    )
    assert blank_pw.status_code == 422


def test_expired_reset_token_rejected(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    _seed_user(session_factory, email="expired@example.com")

    with patch("app.services.email_service.send_password_reset_email") as mock_send:
        client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "expired@example.com"},
        )
    _, raw_token = _extract_reset_token(mock_send)

    with session_factory() as db:
        record = db.scalars(select(PasswordResetToken)).one()
        record.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
        db.commit()

    res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "NewPassword123!"},
    )
    assert res.status_code == 400
    assert "expired" in res.json()["detail"].lower()

    with session_factory() as db:
        record = db.scalars(select(PasswordResetToken)).one()
        assert record.consumed_at is not None


def test_multiple_outstanding_tokens_are_invalidated(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    user = _seed_user(session_factory, email="multi@example.com")

    # Seed two outstanding reset tokens directly to simulate concurrent/legacy tokens.
    token_a = auth_service.generate_password_reset_token()
    token_b = auth_service.generate_password_reset_token()
    now = datetime.now(timezone.utc)
    with session_factory() as db:
        db.add_all(
            [
                PasswordResetToken(
                    user_id=user.id,
                    token_hash=hash_password_reset_token(token_a),
                    expires_at=now + timedelta(minutes=30),
                    created_at=now - timedelta(minutes=10),
                ),
                PasswordResetToken(
                    user_id=user.id,
                    token_hash=hash_password_reset_token(token_b),
                    expires_at=now + timedelta(minutes=30),
                    created_at=now - timedelta(minutes=5),
                ),
            ]
        )
        db.commit()

    # Completing reset with token_b must also invalidate token_a.
    res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token_b, "new_password": "BrandNewPassword123!"},
    )
    assert res.status_code == 200

    with session_factory() as db:
        rows = db.scalars(select(PasswordResetToken)).all()
        assert len(rows) == 2
        assert all(row.consumed_at is not None for row in rows)

    assert (
        client.post(
            "/api/v1/auth/reset-password",
            json={"token": token_a, "new_password": "ShouldNotWork123!"},
        ).status_code
        == 400
    )


def test_new_forgot_password_request_invalidates_previous_token(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    _seed_user(session_factory, email="replace@example.com")

    with patch("app.services.email_service.send_password_reset_email") as mock_first:
        client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "replace@example.com"},
        )
    _, first_token = _extract_reset_token(mock_first)

    # Backdate creation time past per-user cooldown so a replacement is issued.
    with session_factory() as db:
        record = db.scalars(select(PasswordResetToken)).one()
        record.created_at = datetime.now(timezone.utc) - timedelta(seconds=61)
        db.commit()

    with patch("app.services.email_service.send_password_reset_email") as mock_second:
        client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "replace@example.com"},
        )
    _, second_token = _extract_reset_token(mock_second)

    assert (
        client.post(
            "/api/v1/auth/reset-password",
            json={"token": first_token, "new_password": "NewPassword123!"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/auth/reset-password",
            json={"token": second_token, "new_password": "NewPassword123!"},
        ).status_code
        == 200
    )


def test_email_delivery_failure_rolls_back_and_logs_safely(
    env: tuple[TestClient, sessionmaker[Session]],
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, session_factory = env
    _seed_user(session_factory, email="failmail@example.com")

    mock_response = httpx.Response(
        status_code=500,
        json={"message": f"upstream failure with {TEST_RESEND_KEY}"},
    )
    with (
        caplog.at_level(logging.ERROR, logger="app.services.email_service"),
        patch("app.services.email_service._post_resend_email", return_value=mock_response),
    ):
        res = client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "failmail@example.com"},
        )

    assert res.status_code == 503
    assert TEST_RESEND_KEY not in res.text
    assert TEST_RESEND_KEY not in caplog.text
    assert "token=" not in caplog.text
    assert "status_code=500" in caplog.text

    with session_factory() as db:
        assert db.scalars(select(PasswordResetToken)).all() == []


def test_per_user_cooldown_and_per_ip_rate_limiting(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    _seed_user(session_factory, email="cooldown@example.com")

    # First request sends email; second within cooldown returns generic 200 without sending.
    with patch("app.services.email_service.send_password_reset_email") as mock_send:
        first = client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "cooldown@example.com"},
        )
        second = client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "cooldown@example.com"},
        )
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == second.json()
    assert mock_send.call_count == 1

    # Requests 3, 4, 5 succeed; 6th request from same client IP hits 429 rate limit.
    with patch("app.services.email_service.send_password_reset_email"):
        for i in range(3):
            ok = client.post(
                "/api/v1/auth/forgot-password",
                json={"email": f"other-{i}@example.com"},
            )
            assert ok.status_code == 200

        throttled = client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "throttled@example.com"},
        )
    assert throttled.status_code == 429
    assert int(throttled.headers["Retry-After"]) >= 1


def test_reset_email_template_escapes_html_and_includes_link() -> None:
    reset_url = "https://app.intellidesk.test/reset-password?token=abc&x=1"
    subject, html_body, text_body = email_service.build_password_reset_email(
        full_name='<img src=x onerror="alert(1)">',
        reset_url=reset_url,
        expire_minutes=30,
    )
    assert "Reset" in subject
    assert "<img" not in html_body
    assert "&lt;img" in html_body
    assert "&amp;x=1" in html_body
    assert reset_url in text_body


def test_password_reset_routes_present_in_openapi(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env
    paths = client.get("/openapi.json").json()["paths"]
    assert "post" in paths["/api/v1/auth/forgot-password"]
    assert "post" in paths["/api/v1/auth/reset-password"]


def test_reset_password_rate_limited_after_default_limit(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env

    # First 5 attempts reach token validation (400 invalid token, no account enumeration).
    for i in range(5):
        response = client.post(
            "/api/v1/auth/reset-password",
            json={
                "token": f"invalid-token-attempt-{i}-" + ("x" * 24),
                "new_password": "NewPassword123!",
            },
        )
        assert response.status_code == 400
        assert "invalid" in response.json()["detail"].lower()

    # 6th attempt from the same client IP is rate-limited with 429 and Retry-After.
    throttled = client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": "invalid-token-attempt-6-" + ("x" * 24),
            "new_password": "NewPassword123!",
        },
    )
    assert throttled.status_code == 429
    assert int(throttled.headers["Retry-After"]) >= 1
    assert "too many requests" in throttled.json()["detail"].lower()


def test_reset_password_normal_and_single_use_within_rate_limit(
    env: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, session_factory = env
    _seed_user(session_factory, email="limited-reset@example.com")

    monkeypatch.setenv("RATE_LIMIT_RESET_PASSWORD_MAX_REQUESTS", "2")
    monkeypatch.setenv("RATE_LIMIT_RESET_PASSWORD_WINDOW_SECONDS", "60")
    get_settings.cache_clear()
    reset_rate_limiters()

    with patch("app.services.email_service.send_password_reset_email") as mock_send:
        req = client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "limited-reset@example.com"},
        )
        assert req.status_code == 200
        _reset_url, raw_token = _extract_reset_token(mock_send)

    # Attempt 1: valid token succeeds within limit.
    first = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "BrandNewPassword123!"},
    )
    assert first.status_code == 200

    # Attempt 2: reusing the consumed token still fails with 400 (single-use intact).
    reuse = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "AnotherPassword123!"},
    )
    assert reuse.status_code == 400

    # Attempt 3: exceeds configured limit (2/60s) -> HTTP 429 with Retry-After.
    throttled = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "ThirdPassword123!"},
    )
    assert throttled.status_code == 429
    assert int(throttled.headers["Retry-After"]) >= 1
