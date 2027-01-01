from collections.abc import Generator
from datetime import datetime, timedelta, timezone
import logging
import re
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.config import get_settings
from app.core.database import Base, create_db_engine, create_session_factory, get_db
from app.main import create_app
from app.models.email_verification_otp import EmailVerificationOTP
from app.models.user import User
from app.services import email_service

TEST_JWT_SECRET = "test-only-secret-key-not-for-production-32b"
TEST_RESEND_KEY = "re_test_secret_key_must_never_be_logged"
TEST_FROM_EMAIL = "IntelliDesk X <noreply@test.example.com>"


def _extract_otp_from_call(mock_send: MagicMock) -> str:
    assert mock_send.call_count >= 1
    kwargs = mock_send.call_args.kwargs
    otp_code = kwargs["otp_code"]
    assert re.fullmatch(r"\d{6}", otp_code)
    return otp_code


def _build_env(
    monkeypatch: pytest.MonkeyPatch,
    *,
    verification_enabled: bool,
    cooldown_seconds: int = 30,
    max_attempts: int = 5,
    expire_minutes: int = 10,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    monkeypatch.setenv(
        "EMAIL_VERIFICATION_ENABLED",
        "true" if verification_enabled else "false",
    )
    monkeypatch.setenv("RESEND_API_KEY", TEST_RESEND_KEY)
    monkeypatch.setenv("RESEND_FROM_EMAIL", TEST_FROM_EMAIL)
    monkeypatch.setenv("EMAIL_OTP_RESEND_COOLDOWN_SECONDS", str(cooldown_seconds))
    monkeypatch.setenv("EMAIL_OTP_MAX_ATTEMPTS", str(max_attempts))
    monkeypatch.setenv("EMAIL_OTP_EXPIRE_MINUTES", str(expire_minutes))
    get_settings.cache_clear()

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
        get_settings.cache_clear()


@pytest.fixture
def env_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    yield from _build_env(monkeypatch, verification_enabled=False)


@pytest.fixture
def env_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    yield from _build_env(monkeypatch, verification_enabled=True)


def test_registration_and_login_with_verification_disabled(
    env_disabled: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env_disabled

    with patch("app.services.email_service.send_verification_otp_email") as mock_send:
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Dev User",
                "email": "dev@example.com",
                "password": "StrongPassword123!",
            },
        )

    assert reg.status_code == 201
    data = reg.json()
    assert data["is_email_verified"] is True
    assert data["email_verified_at"] is not None
    assert data["requires_email_verification"] is False
    assert data["resend_cooldown_seconds"] is None
    mock_send.assert_not_called()

    with session_factory() as db:
        otps = db.scalars(select(EmailVerificationOTP)).all()
        assert otps == []

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "dev@example.com", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"


def test_registration_with_verification_enabled_stores_hashed_otp(
    env_enabled: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env_enabled

    with patch("app.services.email_service.send_verification_otp_email") as mock_send:
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Verify User",
                "email": "verify@example.com",
                "password": "StrongPassword123!",
            },
        )

    assert reg.status_code == 201
    body = reg.json()
    assert body["is_email_verified"] is False
    assert body["email_verified_at"] is None
    assert body["requires_email_verification"] is True
    assert body["resend_cooldown_seconds"] == 30
    assert "otp" not in body
    assert "otp_code" not in body

    sent_otp = _extract_otp_from_call(mock_send)
    assert mock_send.call_args.kwargs["to_email"] == "verify@example.com"

    with session_factory() as db:
        record = db.scalars(select(EmailVerificationOTP)).one()
        assert record.otp_hash != sent_otp
        assert record.otp_hash.startswith("$argon2")
        assert record.attempts == 0
        assert record.max_attempts == 5
        assert record.consumed_at is None
        assert record.invalidated_at is None


def test_login_blocked_before_verification_and_allowed_after(
    env_enabled: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env_enabled

    with patch("app.services.email_service.send_verification_otp_email") as mock_send:
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Gate User",
                "email": "gate@example.com",
                "password": "StrongPassword123!",
            },
        )
    assert reg.status_code == 201
    otp = _extract_otp_from_call(mock_send)

    # Login before verification must return distinct 403 error.
    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "gate@example.com", "password": "StrongPassword123!"},
    )
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "email_not_verified"
    assert blocked.headers.get("X-Auth-Error") == "email_not_verified"
    assert "not verified" in blocked.json()["detail"].lower()

    # Wrong password still returns 401 so verification status isn't leaked without credentials.
    wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "gate@example.com", "password": "WrongPassword!"},
    )
    assert wrong_pw.status_code == 401

    # Verify email with the 6-digit OTP.
    verify = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "GATE@example.com", "otp_code": otp},
    )
    assert verify.status_code == 200
    v_body = verify.json()
    assert v_body["email"] == "gate@example.com"
    assert v_body["is_email_verified"] is True
    assert v_body["email_verified_at"] is not None

    # Reusing the same OTP must be rejected (already verified).
    reuse = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "gate@example.com", "otp_code": otp},
    )
    assert reuse.status_code == 409

    # Login now succeeds.
    allowed = client.post(
        "/api/v1/auth/login",
        json={"email": "gate@example.com", "password": "StrongPassword123!"},
    )
    assert allowed.status_code == 200
    assert allowed.json()["user"]["is_email_verified"] is True


def test_invalid_otp_and_validation(
    env_enabled: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env_enabled

    with patch("app.services.email_service.send_verification_otp_email") as mock_send:
        client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Invalid OTP",
                "email": "invalid-otp@example.com",
                "password": "StrongPassword123!",
            },
        )
    real_otp = _extract_otp_from_call(mock_send)
    wrong_otp = "000000" if real_otp != "000000" else "999999"

    # Malformed OTP rejected by schema validation.
    assert (
        client.post(
            "/api/v1/auth/verify-email",
            json={"email": "invalid-otp@example.com", "otp_code": "12ab56"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/auth/verify-email",
            json={"email": "invalid-otp@example.com", "otp_code": "12345"},
        ).status_code
        == 422
    )

    bad = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "invalid-otp@example.com", "otp_code": wrong_otp},
    )
    assert bad.status_code == 400
    assert "4 attempt" in bad.json()["detail"]

    # Correct OTP still works while attempts remain.
    ok = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "invalid-otp@example.com", "otp_code": real_otp},
    )
    assert ok.status_code == 200

    # Unknown email returns generic 400.
    unknown = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "nobody@example.com", "otp_code": "123456"},
    )
    assert unknown.status_code == 400


def test_expired_otp_rejected(
    env_enabled: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env_enabled

    with patch("app.services.email_service.send_verification_otp_email") as mock_send:
        client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Expired User",
                "email": "expired@example.com",
                "password": "StrongPassword123!",
            },
        )
    otp = _extract_otp_from_call(mock_send)

    with session_factory() as db:
        record = db.scalars(select(EmailVerificationOTP)).one()
        record.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
        db.commit()

    res = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "expired@example.com", "otp_code": otp},
    )
    assert res.status_code == 400
    assert "expired" in res.json()["detail"].lower()

    with session_factory() as db:
        record = db.scalars(select(EmailVerificationOTP)).one()
        assert record.invalidated_at is not None


def test_max_attempts_locks_out_otp(
    env_enabled: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env_enabled

    with patch("app.services.email_service.send_verification_otp_email") as mock_send:
        client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Brute User",
                "email": "brute@example.com",
                "password": "StrongPassword123!",
            },
        )
    real_otp = _extract_otp_from_call(mock_send)
    wrong_otp = "111111" if real_otp != "111111" else "222222"

    for attempt in range(1, 5):
        res = client.post(
            "/api/v1/auth/verify-email",
            json={"email": "brute@example.com", "otp_code": wrong_otp},
        )
        assert res.status_code == 400, f"Attempt {attempt} should return 400"

    fifth = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "brute@example.com", "otp_code": wrong_otp},
    )
    assert fifth.status_code == 429
    assert "maximum" in fifth.json()["detail"].lower()

    # Even the real code is rejected after lockout.
    after_lock = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "brute@example.com", "otp_code": real_otp},
    )
    assert after_lock.status_code == 400

    with session_factory() as db:
        record = db.scalars(select(EmailVerificationOTP)).one()
        assert record.attempts == 5
        assert record.invalidated_at is not None


def test_resend_cooldown_and_previous_otp_invalidation(
    env_enabled: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env_enabled

    with patch("app.services.email_service.send_verification_otp_email") as mock_send:
        client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Resend User",
                "email": "resend@example.com",
                "password": "StrongPassword123!",
            },
        )
    first_otp = _extract_otp_from_call(mock_send)

    # Immediate resend must be blocked by 30-second cooldown.
    with patch("app.services.email_service.send_verification_otp_email") as mock_resend:
        too_soon = client.post(
            "/api/v1/auth/resend-verification-otp",
            json={"email": "resend@example.com"},
        )
    assert too_soon.status_code == 429
    retry_after = int(too_soon.headers["Retry-After"])
    assert 1 <= retry_after <= 30
    mock_resend.assert_not_called()

    # Simulate cooldown expiry.
    with session_factory() as db:
        first_record = db.scalars(select(EmailVerificationOTP)).one()
        first_record.last_sent_at = datetime.now(timezone.utc) - timedelta(seconds=31)
        db.commit()

    with patch("app.services.email_service.send_verification_otp_email") as mock_resend:
        resent = client.post(
            "/api/v1/auth/resend-verification-otp",
            json={"email": "resend@example.com"},
        )
    assert resent.status_code == 200
    assert resent.json()["resend_cooldown_seconds"] == 30
    second_otp = _extract_otp_from_call(mock_resend)

    with session_factory() as db:
        rows = db.scalars(
            select(EmailVerificationOTP).order_by(EmailVerificationOTP.id.asc())
        ).all()
        assert len(rows) == 2
        assert rows[0].invalidated_at is not None
        assert rows[1].invalidated_at is None

    # If the new OTP happened to match the old one in 1/1,000,000 runs, skip negative check.
    if first_otp != second_otp:
        old_attempt = client.post(
            "/api/v1/auth/verify-email",
            json={"email": "resend@example.com", "otp_code": first_otp},
        )
        assert old_attempt.status_code == 400

    # New OTP succeeds.
    verified = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "resend@example.com", "otp_code": second_otp},
    )
    assert verified.status_code == 200

    # Resending for an already-verified account returns 409.
    already = client.post(
        "/api/v1/auth/resend-verification-otp",
        json={"email": "resend@example.com"},
    )
    assert already.status_code == 409

    # Unknown email returns generic 200 without attempting delivery.
    with patch("app.services.email_service.send_verification_otp_email") as mock_unknown:
        unknown = client.post(
            "/api/v1/auth/resend-verification-otp",
            json={"email": "unknown@example.com"},
        )
    assert unknown.status_code == 200
    mock_unknown.assert_not_called()


def test_duplicate_registration_does_not_send_email(
    env_enabled: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env_enabled
    payload = {
        "full_name": "Dup User",
        "email": "dup@example.com",
        "password": "StrongPassword123!",
    }

    with patch("app.services.email_service.send_verification_otp_email") as mock_send:
        first = client.post("/api/v1/auth/register", json=payload)
        second = client.post(
            "/api/v1/auth/register",
            json={**payload, "email": "DUP@EXAMPLE.COM"},
        )

    assert first.status_code == 201
    assert second.status_code == 409
    assert mock_send.call_count == 1


def test_email_delivery_failure_rolls_back_and_logs_safely(
    env_enabled: tuple[TestClient, sessionmaker[Session]],
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, session_factory = env_enabled

    mock_response = httpx.Response(
        status_code=500,
        json={"message": f"internal error echoing {TEST_RESEND_KEY}"},
    )

    with (
        caplog.at_level(logging.ERROR, logger="app.services.email_service"),
        patch("app.services.email_service._post_resend_email", return_value=mock_response),
    ):
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Mail Fail",
                "email": "mailfail@example.com",
                "password": "SuperSecretPassword123!",
            },
        )

    assert reg.status_code == 503
    assert TEST_RESEND_KEY not in reg.text
    assert TEST_RESEND_KEY not in caplog.text
    assert "SuperSecretPassword123!" not in caplog.text
    assert "status_code=500" in caplog.text

    # User and OTP must be rolled back so retry does not hit duplicate email.
    with session_factory() as db:
        assert db.scalars(select(User)).all() == []
        assert db.scalars(select(EmailVerificationOTP)).all() == []


def test_resend_email_failure_preserves_previous_otp(
    env_enabled: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env_enabled

    with patch("app.services.email_service.send_verification_otp_email") as mock_send:
        client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Keep Old",
                "email": "keepold@example.com",
                "password": "StrongPassword123!",
            },
        )
    original_otp = _extract_otp_from_call(mock_send)

    with session_factory() as db:
        row = db.scalars(select(EmailVerificationOTP)).one()
        row.last_sent_at = datetime.now(timezone.utc) - timedelta(seconds=31)
        db.commit()

    with patch(
        "app.services.email_service.send_verification_otp_email",
        side_effect=email_service.EmailDeliveryError("provider down"),
    ):
        failed_resend = client.post(
            "/api/v1/auth/resend-verification-otp",
            json={"email": "keepold@example.com"},
        )
    assert failed_resend.status_code == 503

    # Original OTP remains valid and un-invalidated.
    verify = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "keepold@example.com", "otp_code": original_otp},
    )
    assert verify.status_code == 200


def test_email_timeout_and_missing_key_fail_safely(
    env_enabled: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, _ = env_enabled

    with (
        caplog.at_level(logging.ERROR, logger="app.services.email_service"),
        patch("app.services.email_service._post_resend_email", side_effect=httpx.ReadTimeout("timed out")),
    ):
        timeout_res = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Timeout User",
                "email": "timeout@example.com",
                "password": "StrongPassword123!",
            },
        )
    assert timeout_res.status_code == 503
    assert "timed out" in caplog.text.lower()
    assert TEST_RESEND_KEY not in caplog.text

    monkeypatch.setenv("RESEND_API_KEY", "")
    get_settings.cache_clear()
    missing_key_res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "No Key User",
            "email": "nokey@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert missing_key_res.status_code == 503


def test_email_template_escapes_html_and_contains_otp() -> None:
    subject, html_body, text_body = email_service.build_verification_otp_email(
        full_name='<script>alert("xss")</script>',
        otp_code="482910",
        expire_minutes=10,
    )
    assert "Verify" in subject
    assert "482910" in html_body
    assert "482910" in text_body
    assert "<script>" not in html_body
    assert "&lt;script&gt;" in html_body


def test_verification_routes_present_in_openapi(
    env_enabled: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env_enabled
    paths = client.get("/openapi.json").json()["paths"]
    assert "post" in paths["/api/v1/auth/verify-email"]
    assert "post" in paths["/api/v1/auth/resend-verification-otp"]
