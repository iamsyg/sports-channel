from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from alembic.config import Config
from app.core.config import get_settings
from app.core.security import verify_password
from app.db.session import get_db
from app.main import create_app
from app.models import User
from app.schemas.auth import SignupRequest
from app.services.auth_service import DuplicateEmailError, register_fan

TEST_JWT_SECRET = "test-secret-key-at-least-32-bytes-long"


@pytest.fixture
def signup_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "auth_test.db"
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


def test_signup_creates_fan_with_argon2_hash_and_jwt(signup_env) -> None:
    client, session_factory = signup_env

    response = client.post(
        "/api/auth/signup",
        json={
            "name": "  Virat Fan  ",
            "email": "  Fan.One@Example.COM ",
            "password": "StrongPassword123!",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert set(data.keys()) == {"token", "user"}
    assert "password_hash" not in data["user"]
    assert "password" not in data["user"]
    assert data["user"]["email"] == "fan.one@example.com"
    assert data["user"]["name"] == "Virat Fan"
    assert data["user"]["role"] == "fan"

    decoded = jwt.decode(data["token"], TEST_JWT_SECRET, algorithms=["HS256"])
    assert decoded["sub"] == data["user"]["id"]
    assert decoded["role"] == "fan"
    assert "exp" in decoded
    assert "iat" in decoded

    with session_factory() as db:
        stored = db.scalar(select(User).where(User.email == "fan.one@example.com"))
        assert stored is not None
        assert stored.role == "fan"
        assert stored.password_hash != "StrongPassword123!"
        assert stored.password_hash.startswith("$argon2")
        assert verify_password("StrongPassword123!", stored.password_hash) is True
        assert verify_password("WrongPassword123!", stored.password_hash) is False


def test_signup_ignores_client_supplied_role(signup_env) -> None:
    client, session_factory = signup_env

    response = client.post(
        "/api/auth/signup",
        json={
            "name": "Sneaky User",
            "email": "sneaky@example.com",
            "password": "StrongPassword123!",
            "role": "admin",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["user"]["role"] == "fan"

    with session_factory() as db:
        stored = db.scalar(select(User).where(User.email == "sneaky@example.com"))
        assert stored is not None
        assert stored.role == "fan"


def test_signup_duplicate_email_returns_409_case_insensitive(signup_env) -> None:
    client, _ = signup_env

    first = client.post(
        "/api/auth/signup",
        json={
            "name": "First Fan",
            "email": "dup@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert first.status_code == 201

    second = client.post(
        "/api/auth/signup",
        json={
            "name": "Second Fan",
            "email": "  DUP@EXAMPLE.COM  ",
            "password": "AnotherPassword123!",
        },
    )
    assert second.status_code == 409
    assert "already exists" in second.json()["detail"].lower()


def test_signup_handles_integrity_error_race_cleanly(signup_env) -> None:
    _, session_factory = signup_env
    payload = SignupRequest(
        name="Racer",
        email="race@example.com",
        password="StrongPassword123!",
    )

    with session_factory() as db:
        with patch.object(
            db,
            "commit",
            side_effect=IntegrityError("INSERT", {}, Exception("UNIQUE constraint failed")),
        ):
            with pytest.raises(DuplicateEmailError):
                register_fan(db, payload)


def test_signup_concurrent_requests_allow_only_one(signup_env) -> None:
    client, session_factory = signup_env

    def attempt(_: int) -> int:
        response = client.post(
            "/api/auth/signup",
            json={
                "name": "Concurrent Fan",
                "email": "concurrent@example.com",
                "password": "StrongPassword123!",
            },
        )
        return response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(attempt, range(2)))

    assert sorted(statuses) == [201, 409]
    with session_factory() as db:
        users = db.scalars(select(User).where(User.email == "concurrent@example.com")).all()
        assert len(users) == 1


@pytest.mark.parametrize(
    "body",
    [
        {"name": "   ", "email": "valid@example.com", "password": "StrongPassword123!"},
        {"name": "Fan", "email": "not-an-email", "password": "StrongPassword123!"},
        {"name": "Fan", "email": "valid@example.com", "password": "short"},
        {"email": "valid@example.com", "password": "StrongPassword123!"},
    ],
)
def test_signup_rejects_invalid_inputs(signup_env, body: dict[str, str]) -> None:
    client, _ = signup_env
    response = client.post("/api/auth/signup", json=body)
    assert response.status_code == 422
