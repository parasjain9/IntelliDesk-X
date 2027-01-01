import logging
from collections.abc import Generator
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.config import Settings, get_settings
from app.core.database import Base, create_db_engine, create_session_factory, get_db
from app.main import create_app
from app.models.ticket import Ticket
from app.models.user import User
from app.services import auth_service
from app.services.auth_service import AuthConfigError, hash_password, verify_password

TEST_JWT_SECRET = "test-only-secret-key-not-for-production-32b"


@pytest.fixture
def env(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    """Provide a TestClient and session factory with isolated SQLite DB and test JWT secret."""
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    monkeypatch.setenv("EMAIL_VERIFICATION_ENABLED", "false")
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

    with TestClient(test_app) as test_client:
        yield test_client, session_factory

    test_app.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()


def _seed_user(
    session_factory: sessionmaker[Session],
    *,
    full_name: str,
    email: str,
    password: str = "StrongPass123!",
    role: str = "customer",
    is_active: bool = True,
) -> User:
    with session_factory() as db:
        user = User(
            full_name=full_name,
            email=email.lower(),
            password_hash=hash_password(password),
            role=role,
            is_active=is_active,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def _login_headers(
    client: TestClient,
    email: str,
    password: str = "StrongPass123!",
) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_password_hashing_and_verification() -> None:
    plain = "SuperSecret!42"
    hashed = hash_password(plain)

    assert hashed != plain
    assert hashed.startswith("$argon2")
    assert verify_password(plain, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False
    assert verify_password(plain, "not-a-valid-hash") is False
    assert verify_password(plain, "") is False


def test_register_success_and_password_hashed(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env

    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "  Alice Customer  ",
            "email": "  ALICE@Example.com  ",
            "password": "StrongPassword123!",
            # Extra role field must be ignored so public registration cannot escalate.
            "role": "admin",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["full_name"] == "Alice Customer"
    assert data["email"] == "alice@example.com"
    assert data["role"] == "customer"
    assert data["is_active"] is True
    assert "password_hash" not in data
    assert "password" not in data

    with session_factory() as db:
        stored = db.get(User, data["id"])
        assert stored is not None
        assert stored.password_hash is not None
        assert stored.password_hash != "StrongPassword123!"
        assert stored.password_hash.startswith("$argon2")
        assert verify_password("StrongPassword123!", stored.password_hash) is True


def test_register_duplicate_email_rejected(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env
    payload = {
        "full_name": "Bob",
        "email": "bob@example.com",
        "password": "StrongPassword123!",
    }
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201

    dup_payload = {**payload, "email": "BOB@EXAMPLE.COM"}
    dup_response = client.post("/api/v1/auth/register", json=dup_payload)
    assert dup_response.status_code == 409


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {"full_name": "   ", "email": "a@example.com", "password": "StrongPassword123!"},
        {"full_name": "Alice", "email": "not-an-email", "password": "StrongPassword123!"},
        {"full_name": "Alice", "email": "a@example.com", "password": "short"},
        {"full_name": "Alice", "email": "a@example.com", "password": "        "},
    ],
)
def test_register_validation_errors(
    env: tuple[TestClient, sessionmaker[Session]],
    invalid_payload: dict,
) -> None:
    client, _ = env
    response = client.post("/api/v1/auth/register", json=invalid_payload)
    assert response.status_code == 422


def test_login_success_and_me_with_valid_jwt(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Cara",
            "email": "cara@example.com",
            "password": "StrongPassword123!",
        },
    )

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "cara@example.com", "password": "StrongPassword123!"},
    )
    assert login_res.status_code == 200
    body = login_res.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 1800
    assert "password_hash" not in body["user"]

    me_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me_res.status_code == 200
    me = me_res.json()
    assert me["email"] == "cara@example.com"
    assert me["role"] == "customer"
    assert "password_hash" not in me


def test_login_invalid_credentials(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    _seed_user(session_factory, full_name="Dana", email="dana@example.com")

    wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "dana@example.com", "password": "WrongPassword!"},
    )
    assert wrong_pw.status_code == 401

    unknown_email = client.post(
        "/api/v1/auth/login",
        json={"email": "missing@example.com", "password": "StrongPass123!"},
    )
    assert unknown_email.status_code == 401


def test_missing_and_invalid_jwt_rejected(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    user = _seed_user(session_factory, full_name="Eli", email="eli@example.com")

    assert client.get("/api/v1/auth/me").status_code == 401
    assert (
        client.get(
            "/api/v1/auth/me", headers={"Authorization": "Bearer not-a-jwt"}
        ).status_code
        == 401
    )

    wrong_secret_token = jwt.encode(
        {"sub": str(user.id), "exp": 9999999999},
        "completely-different-secret-key-value",
        algorithm="HS256",
    )
    assert (
        client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {wrong_secret_token}"},
        ).status_code
        == 401
    )

    non_numeric_sub_token = jwt.encode(
        {"sub": "not-an-id", "exp": 9999999999},
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    assert (
        client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {non_numeric_sub_token}"},
        ).status_code
        == 401
    )


def test_expired_jwt_rejected(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    user = _seed_user(session_factory, full_name="Fay", email="fay@example.com")

    expired_token, _ = auth_service.create_access_token(
        user,
        expires_delta=timedelta(seconds=-10),
    )
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401
    assert "expired" in response.json()["detail"].lower()


def test_missing_jwt_secret_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JWT_SECRET_KEY", "")
    get_settings.cache_clear()
    try:
        dummy_user = User(id=1, full_name="Test", email="t@example.com", role="customer")
        with pytest.raises(AuthConfigError):
            auth_service.create_access_token(dummy_user)
    finally:
        get_settings.cache_clear()


def test_settings_loads_repo_root_env_regardless_of_cwd() -> None:
    env_files = Settings.model_config.get("env_file")
    assert isinstance(env_files, tuple)
    resolved_paths = [Path(p).resolve() for p in env_files]
    repo_root = Path(__file__).resolve().parents[2]
    assert repo_root / ".env" in resolved_paths
    assert repo_root / "backend" / ".env" in resolved_paths


def test_register_database_error_returns_500_and_logs_safely(
    env: tuple[TestClient, sessionmaker[Session]],
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, _ = env
    db_exc = OperationalError(
        "INSERT INTO users ...",
        {"password_hash": "$argon2id$SECRET_HASH_MUST_NOT_LOG", "email": "x@example.com"},
        Exception("role 'postgres' does not exist"),
    )

    with (
        caplog.at_level(logging.ERROR, logger="app.api.routes.auth"),
        patch("app.services.auth_service.register_user", side_effect=db_exc),
    ):
        response = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Safe Log User",
                "email": "safelog@example.com",
                "password": "SuperSecretPassword123!",
            },
        )

    assert response.status_code == 500
    assert response.json() == {
        "detail": "A database error occurred while processing the request."
    }
    log_text = caplog.text
    assert "error_type=OperationalError" in log_text
    assert "SuperSecretPassword123!" not in log_text
    assert "SECRET_HASH_MUST_NOT_LOG" not in log_text
    assert "password_hash" not in log_text


def test_inactive_user_restrictions(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    inactive = _seed_user(
        session_factory,
        full_name="Inactive User",
        email="inactive@example.com",
        is_active=False,
    )

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@example.com", "password": "StrongPass123!"},
    )
    assert login_res.status_code == 403

    # Even with a valid previously-issued token, inactive users are blocked.
    token, _ = auth_service.create_access_token(inactive)
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 403
    assert client.get("/api/v1/tickets", headers=headers).status_code == 403


def test_rbac_customer_agent_admin_permissions(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    cust_a = _seed_user(
        session_factory,
        full_name="Customer A",
        email="cust-a@example.com",
        role="customer",
    )
    _seed_user(
        session_factory,
        full_name="Customer B",
        email="cust-b@example.com",
        role="customer",
    )
    agent_a = _seed_user(
        session_factory,
        full_name="Agent A",
        email="agent-a@example.com",
        role="agent",
    )
    _seed_user(
        session_factory,
        full_name="Agent B",
        email="agent-b@example.com",
        role="agent",
    )
    _seed_user(
        session_factory,
        full_name="Admin User",
        email="admin@example.com",
        role="admin",
    )

    cust_a_headers = _login_headers(client, "cust-a@example.com")
    cust_b_headers = _login_headers(client, "cust-b@example.com")
    agent_a_headers = _login_headers(client, "agent-a@example.com")
    agent_b_headers = _login_headers(client, "agent-b@example.com")
    admin_headers = _login_headers(client, "admin@example.com")

    # Unauthenticated access to protected endpoints is rejected.
    assert client.get("/api/v1/tickets").status_code == 401
    assert client.get("/api/v1/incidents").status_code == 401

    # Customer A and Customer B create their own tickets.
    ticket_a_res = client.post(
        "/api/v1/tickets",
        json={"subject": "A ticket", "description": "Owned by A"},
        headers=cust_a_headers,
    )
    assert ticket_a_res.status_code == 201
    ticket_a_id = ticket_a_res.json()["id"]
    assert ticket_a_res.json()["created_by_id"] == cust_a.id

    ticket_b_res = client.post(
        "/api/v1/tickets",
        json={"subject": "B ticket", "description": "Owned by B"},
        headers=cust_b_headers,
    )
    assert ticket_b_res.status_code == 201
    ticket_b_id = ticket_b_res.json()["id"]

    # Customer A sees only their own ticket and cannot access Customer B's ticket.
    list_a = client.get("/api/v1/tickets", headers=cust_a_headers)
    assert list_a.status_code == 200
    assert [t["id"] for t in list_a.json()] == [ticket_a_id]
    assert (
        client.get(f"/api/v1/tickets/{ticket_a_id}", headers=cust_a_headers).status_code
        == 200
    )
    assert (
        client.get(f"/api/v1/tickets/{ticket_b_id}", headers=cust_a_headers).status_code
        == 403
    )

    # Customers cannot update/delete tickets or access incidents.
    assert (
        client.patch(
            f"/api/v1/tickets/{ticket_a_id}",
            json={"status": "closed"},
            headers=cust_a_headers,
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/tickets/{ticket_a_id}", headers=cust_a_headers
        ).status_code
        == 403
    )
    assert client.get("/api/v1/incidents", headers=cust_a_headers).status_code == 403
    assert (
        client.post(
            "/api/v1/incidents",
            json={"title": "Blocked"},
            headers=cust_a_headers,
        ).status_code
        == 403
    )

    # Assign ticket_a to Agent A in DB (ticket assignment endpoint is future scope).
    with session_factory() as db:
        ticket = db.get(Ticket, ticket_a_id)
        assert ticket is not None
        ticket.assigned_to_id = agent_a.id
        db.commit()

    # Agents can view all tickets.
    agent_list = client.get("/api/v1/tickets", headers=agent_a_headers)
    assert agent_list.status_code == 200
    assert {t["id"] for t in agent_list.json()} == {ticket_a_id, ticket_b_id}

    # Agent A can update assigned ticket_a, but Agent B cannot.
    assert (
        client.patch(
            f"/api/v1/tickets/{ticket_a_id}",
            json={"status": "in_progress"},
            headers=agent_a_headers,
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/tickets/{ticket_a_id}",
            json={"status": "resolved"},
            headers=agent_b_headers,
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/tickets/{ticket_a_id}", headers=agent_a_headers
        ).status_code
        == 403
    )

    # Admin can create/manage incidents; agents can read incidents but cannot mutate.
    incident_res = client.post(
        "/api/v1/incidents",
        json={"title": "API Outage"},
        headers=admin_headers,
    )
    assert incident_res.status_code == 201
    incident_id = incident_res.json()["id"]

    assert (
        client.post(
            "/api/v1/incidents",
            json={"title": "Agent Blocked"},
            headers=agent_a_headers,
        ).status_code
        == 403
    )
    assert client.get("/api/v1/incidents", headers=agent_a_headers).status_code == 200
    assert (
        client.get(
            f"/api/v1/incidents/{incident_id}", headers=agent_a_headers
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/incidents/{incident_id}",
            json={"status": "investigating"},
            headers=agent_a_headers,
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/incidents/{incident_id}", headers=agent_a_headers
        ).status_code
        == 403
    )

    # Admin can update/delete any ticket and incident.
    assert (
        client.patch(
            f"/api/v1/tickets/{ticket_b_id}",
            json={"status": "resolved"},
            headers=admin_headers,
        ).status_code
        == 200
    )
    assert (
        client.delete(
            f"/api/v1/tickets/{ticket_b_id}", headers=admin_headers
        ).status_code
        == 204
    )
    assert (
        client.delete(
            f"/api/v1/incidents/{incident_id}", headers=admin_headers
        ).status_code
        == 204
    )


def test_auth_routes_present_in_openapi_and_docs(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env
    assert client.get("/docs").status_code == 200

    schema = client.get("/openapi.json").json()
    paths = schema["paths"]
    assert "post" in paths["/api/v1/auth/register"]
    assert "post" in paths["/api/v1/auth/login"]
    assert "get" in paths["/api/v1/auth/me"]
    assert "post" in paths["/api/v1/auth/logout"]
    assert "post" in paths["/api/v1/auth/change-password"]
    assert "HTTPBearer" in schema.get("components", {}).get("securitySchemes", {})


def test_logout_requires_authentication(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env
    response = client.post("/api/v1/auth/logout")
    assert response.status_code == 401


def test_logout_increments_token_version_and_revokes_previous_jwt(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    user = _seed_user(
        session_factory,
        full_name="Logout User",
        email="logout@example.com",
        password="OldPassword123!",
    )
    assert user.token_version == 0

    headers = _login_headers(client, "logout@example.com", "OldPassword123!")
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200

    logout_res = client.post("/api/v1/auth/logout", headers=headers)
    assert logout_res.status_code == 200
    assert "revoked" in logout_res.json()["message"].lower()

    with session_factory() as db:
        refreshed = db.get(User, user.id)
        assert refreshed is not None
        assert refreshed.token_version == 1

    # Previously issued JWT is now rejected via token_version check.
    me_after = client.get("/api/v1/auth/me", headers=headers)
    assert me_after.status_code == 401
    assert "revoked" in me_after.json()["detail"].lower()

    # Fresh login issues a valid token carrying the incremented token_version.
    new_headers = _login_headers(client, "logout@example.com", "OldPassword123!")
    assert client.get("/api/v1/auth/me", headers=new_headers).status_code == 200


def test_change_password_requires_authentication(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env
    response = client.post(
        "/api/v1/auth/change-password",
        json={
            "current_password": "OldPassword123!",
            "new_password": "NewPassword123!",
        },
    )
    assert response.status_code == 401


def test_change_password_rejects_incorrect_current_password(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    user = _seed_user(
        session_factory,
        full_name="Wrong Current User",
        email="wrong-current@example.com",
        password="CorrectPassword123!",
    )
    headers = _login_headers(client, "wrong-current@example.com", "CorrectPassword123!")

    response = client.post(
        "/api/v1/auth/change-password",
        json={
            "current_password": "WrongPassword123!",
            "new_password": "NewPassword456!",
        },
        headers=headers,
    )
    assert response.status_code == 400
    assert "current password" in response.json()["detail"].lower()
    assert "WrongPassword123!" not in response.text
    assert "NewPassword456!" not in response.text

    # Token remains valid and hash/version are unchanged.
    with session_factory() as db:
        refreshed = db.get(User, user.id)
        assert refreshed is not None
        assert refreshed.token_version == 0
        assert verify_password("CorrectPassword123!", refreshed.password_hash or "")
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200


@pytest.mark.parametrize(
    "bad_new_password",
    [
        "",
        "short",
        "        ",
        "a" * 129,
    ],
)
def test_change_password_rejects_invalid_new_passwords(
    env: tuple[TestClient, sessionmaker[Session]],
    bad_new_password: str,
) -> None:
    client, session_factory = env
    _seed_user(
        session_factory,
        full_name="Invalid New User",
        email="invalid-new@example.com",
        password="CorrectPassword123!",
    )
    headers = _login_headers(client, "invalid-new@example.com", "CorrectPassword123!")

    response = client.post(
        "/api/v1/auth/change-password",
        json={
            "current_password": "CorrectPassword123!",
            "new_password": bad_new_password,
        },
        headers=headers,
    )
    assert response.status_code == 422


def test_change_password_updates_hash_revokes_tokens_and_switches_credentials(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    user = _seed_user(
        session_factory,
        full_name="Change Pass User",
        email="change-pass@example.com",
        password="OldPassword123!",
    )
    old_hash = user.password_hash
    headers = _login_headers(client, "change-pass@example.com", "OldPassword123!")

    res = client.post(
        "/api/v1/auth/change-password",
        json={
            "current_password": "OldPassword123!",
            "new_password": "BrandNewPassword789!",
        },
        headers=headers,
    )
    assert res.status_code == 200
    assert "BrandNewPassword789!" not in res.text
    assert "OldPassword123!" not in res.text
    assert "password_hash" not in res.text

    with session_factory() as db:
        refreshed = db.get(User, user.id)
        assert refreshed is not None
        assert refreshed.password_hash != old_hash
        assert refreshed.token_version == 1
        assert verify_password("BrandNewPassword789!", refreshed.password_hash or "")
        assert not verify_password("OldPassword123!", refreshed.password_hash or "")

    # Existing JWT issued before password change is revoked.
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401

    # Old password fails; new password succeeds.
    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "change-pass@example.com", "password": "OldPassword123!"},
    )
    assert old_login.status_code == 401

    new_headers = _login_headers(
        client, "change-pass@example.com", "BrandNewPassword789!"
    )
    assert client.get("/api/v1/auth/me", headers=new_headers).status_code == 200


def test_logout_and_change_password_handle_db_errors_safely(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    _seed_user(
        session_factory,
        full_name="DB Fail User",
        email="dbfail-auth@example.com",
        password="OldPassword123!",
    )
    headers = _login_headers(client, "dbfail-auth@example.com", "OldPassword123!")

    with patch(
        "app.services.auth_service.revoke_user_tokens",
        side_effect=OperationalError("UPDATE", {}, Exception("secret_db_err")),
    ):
        logout_fail = client.post("/api/v1/auth/logout", headers=headers)
    assert logout_fail.status_code == 500
    assert "secret_db_err" not in logout_fail.text

    with patch(
        "app.services.auth_service.change_password",
        side_effect=OperationalError("UPDATE", {}, Exception("secret_db_err")),
    ):
        change_fail = client.post(
            "/api/v1/auth/change-password",
            json={
                "current_password": "OldPassword123!",
                "new_password": "NewPassword456!",
            },
            headers=headers,
        )
    assert change_fail.status_code == 500
    assert "secret_db_err" not in change_fail.text
