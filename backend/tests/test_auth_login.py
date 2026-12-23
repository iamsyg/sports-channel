from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from alembic.config import Config
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.models import User

TEST_JWT_SECRET = "test-secret-key-at-least-32-bytes-long"


@pytest.fixture
def auth_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "login_test.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "60")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")
    get_settings.cache_clear()

    backend_dir = Path(__file__).resolve().parent.parent
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(
        db_url,
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection: object, _connection_record: object) -> None:
        cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client, session_factory

    app.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()


def _create_user(client: TestClient, email: str = "fan@example.com") -> dict:
    resp = client.post(
        "/api/auth/signup",
        json={
            "name": "Test Fan",
            "email": email,
            "password": "CorrectPassword123!",
        },
    )
    assert resp.status_code == 201
    return resp.json()


def test_login_valid_credentials_and_normalized_email(auth_env) -> None:
    client, _ = auth_env
    created = _create_user(client, "fan@example.com")

    response = client.post(
        "/api/auth/login",
        json={"email": "  FAN@EXAMPLE.COM  ", "password": "CorrectPassword123!"},
    )
    assert response.status_code == 200
    data = response.json()
    assert set(data.keys()) == {"token", "user"}
    assert "password_hash" not in data["user"]
    assert data["user"]["id"] == created["user"]["id"]
    assert data["user"]["email"] == "fan@example.com"
    assert data["user"]["role"] == "fan"

    decoded = jwt.decode(data["token"], TEST_JWT_SECRET, algorithms=["HS256"])
    assert decoded["sub"] == created["user"]["id"]
    assert decoded["role"] == "fan"


def test_login_wrong_password_and_unknown_email_return_generic_401(auth_env) -> None:
    client, _ = auth_env
    _create_user(client)

    wrong_pw = client.post(
        "/api/auth/login",
        json={"email": "fan@example.com", "password": "WrongPassword123!"},
    )
    assert wrong_pw.status_code == 401
    assert wrong_pw.headers.get("www-authenticate") == "Bearer"
    assert wrong_pw.json()["detail"] == "Invalid email or password."

    unknown_email = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "WrongPassword123!"},
    )
    assert unknown_email.status_code == 401
    assert unknown_email.json()["detail"] == "Invalid email or password."


def test_me_endpoint_accepts_valid_token(auth_env) -> None:
    client, _ = auth_env
    created = _create_user(client)

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {created['token']}"},
    )
    assert response.status_code == 200
    assert response.json() == created["user"]


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Basic dXNlcjpwYXNz"},
        {"Authorization": "Bearer not-a-jwt"},
    ],
)
def test_me_endpoint_rejects_missing_or_malformed_token(auth_env, headers: dict[str, str]) -> None:
    client, _ = auth_env
    response = client.get("/api/auth/me", headers=headers)
    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"


def test_me_endpoint_rejects_expired_and_wrong_secret_tokens(auth_env) -> None:
    client, _ = auth_env
    created = _create_user(client)
    now = datetime.now(UTC)

    expired_token = jwt.encode(
        {
            "sub": created["user"]["id"],
            "role": "fan",
            "iat": int((now - timedelta(hours=2)).timestamp()),
            "exp": int((now - timedelta(hours=1)).timestamp()),
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    expired_resp = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired_resp.status_code == 401
    assert "expired" in expired_resp.json()["detail"].lower()

    wrong_secret_token = jwt.encode(
        {
            "sub": created["user"]["id"],
            "role": "fan",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        "a-completely-different-secret-key-12345",
        algorithm="HS256",
    )
    wrong_resp = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {wrong_secret_token}"},
    )
    assert wrong_resp.status_code == 401


def test_inactive_user_cannot_login_or_use_existing_token(auth_env) -> None:
    client, session_factory = auth_env
    created = _create_user(client)

    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == "fan@example.com"))
        assert user is not None
        user.is_active = False
        db.commit()

    login_resp = client.post(
        "/api/auth/login",
        json={"email": "fan@example.com", "password": "CorrectPassword123!"},
    )
    assert login_resp.status_code == 401

    me_resp = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {created['token']}"},
    )
    assert me_resp.status_code == 401


def test_password_is_never_logged_on_login(auth_env, caplog: pytest.LogCaptureFixture) -> None:
    client, _ = auth_env
    secret_password = "SuperUniquePassword!987"
    client.post(
        "/api/auth/signup",
        json={"name": "Log Check", "email": "logcheck@example.com", "password": secret_password},
    )

    with caplog.at_level("DEBUG"):
        client.post(
            "/api/auth/login",
            json={"email": "logcheck@example.com", "password": secret_password},
        )
        client.post(
            "/api/auth/login",
            json={"email": "logcheck@example.com", "password": "WrongUniquePassword!654"},
        )

    assert secret_password not in caplog.text
    assert "WrongUniquePassword!654" not in caplog.text
