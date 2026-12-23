from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from alembic.config import Config
from app.cli.create_admin import bootstrap_admin
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app

TEST_JWT_SECRET = "test-secret-key-at-least-32-bytes-long"


@pytest.fixture
def rbac_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "rbac_test.db"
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


def _signup_fan(client: TestClient, email: str = "fan@example.com") -> dict:
    resp = client.post(
        "/api/auth/signup",
        json={"name": "Fan User", "email": email, "password": "FanPassword123!"},
    )
    assert resp.status_code == 201
    return resp.json()


def test_fan_can_access_me_but_not_admin_endpoint(rbac_env) -> None:
    client, _ = rbac_env
    fan = _signup_fan(client)
    headers = {"Authorization": f"Bearer {fan['token']}"}

    me_resp = client.get("/api/auth/me", headers=headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["role"] == "fan"

    admin_resp = client.get("/api/auth/admin/check", headers=headers)
    assert admin_resp.status_code == 403


def test_unauthenticated_request_rejected_from_admin_endpoint(rbac_env) -> None:
    client, _ = rbac_env
    resp = client.get("/api/auth/admin/check")
    assert resp.status_code == 401


def test_admin_can_access_admin_endpoint(rbac_env) -> None:
    client, session_factory = rbac_env
    with session_factory() as db:
        admin_user, action = bootstrap_admin(
            db,
            email="admin@example.com",
            name="Site Admin",
            password="AdminPassword123!",
        )
        assert action == "created"
        assert admin_user.role == "admin"

    login_resp = client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "AdminPassword123!"},
    )
    assert login_resp.status_code == 200
    admin_token = login_resp.json()["token"]

    admin_resp = client.get(
        "/api/auth/admin/check",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_resp.status_code == 200
    assert admin_resp.json() == {"status": "ok", "role": "admin"}


def test_role_spoofing_in_query_header_and_token_fails(rbac_env) -> None:
    client, _ = rbac_env
    fan = _signup_fan(client)

    # Spoofing via query param and custom header
    resp_spoof_param = client.get(
        "/api/auth/admin/check?role=admin",
        headers={
            "Authorization": f"Bearer {fan['token']}",
            "X-Role": "admin",
        },
    )
    assert resp_spoof_param.status_code == 403

    # Spoofing via forged JWT claim (role='admin') for a DB fan user
    now = datetime.now(UTC)
    forged_claim_token = jwt.encode(
        {
            "sub": fan["user"]["id"],
            "role": "admin",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    resp_forged_claim = client.get(
        "/api/auth/admin/check",
        headers={"Authorization": f"Bearer {forged_claim_token}"},
    )
    assert resp_forged_claim.status_code == 403


def test_bootstrap_admin_is_idempotent_and_safe(rbac_env) -> None:
    client, session_factory = rbac_env
    _signup_fan(client, "existingfan@example.com")

    with session_factory() as db:
        _, action1 = bootstrap_admin(
            db,
            email="root@example.com",
            name="Root",
            password="RootPassword123!",
        )
        _, action2 = bootstrap_admin(
            db,
            email="ROOT@EXAMPLE.COM",
            name="Root",
            password="RootPassword123!",
        )
        assert action1 == "created"
        assert action2 == "exists"

        # Refuse silent promotion of existing fan
        with pytest.raises(ValueError, match="--promote"):
            bootstrap_admin(
                db,
                email="existingfan@example.com",
                name="Fan",
                password="NewPassword123!",
            )

        # Explicit promotion works
        promoted, action3 = bootstrap_admin(
            db,
            email="existingfan@example.com",
            name="Fan",
            password="NewPassword123!",
            promote_existing=True,
        )
        assert action3 == "promoted"
        assert promoted.role == "admin"

        # Reject short password
        with pytest.raises(ValueError, match="at least 8"):
            bootstrap_admin(
                db,
                email="short@example.com",
                name="Short",
                password="short",
            )
