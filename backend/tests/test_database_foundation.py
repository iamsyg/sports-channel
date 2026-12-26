from pathlib import Path

import pytest
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from alembic.config import Config
from app.core.config import get_settings
from app.models import Ball, Innings, Match, User


def _make_alembic_config(backend_dir: Path) -> Config:
    config = Config(str(backend_dir / "alembic.ini"))
    config.set_main_option("script_location", str(backend_dir / "alembic"))
    return config


@pytest.fixture
def migrated_db_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    db_path = tmp_path / "test_krikbuzz.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")
    get_settings.cache_clear()

    backend_dir = Path(__file__).resolve().parent.parent
    alembic_cfg = _make_alembic_config(backend_dir)
    command.upgrade(alembic_cfg, "head")

    yield db_url

    get_settings.cache_clear()


@pytest.fixture
def db_session(migrated_db_url: str) -> Session:
    engine = create_engine(migrated_db_url, future=True)

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection: object, _connection_record: object) -> None:
        cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    with Session(engine) as session:
        yield session
    engine.dispose()


def test_migration_upgrade_downgrade_cycle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_path = tmp_path / "cycle.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")
    get_settings.cache_clear()

    backend_dir = Path(__file__).resolve().parent.parent
    alembic_cfg = _make_alembic_config(backend_dir)

    command.upgrade(alembic_cfg, "head")
    engine = create_engine(db_url, future=True)
    tables_after_up = set(inspect(engine).get_table_names())
    assert {
        "users", "matches", "innings", "balls", "predictions", "chat_messages", "alembic_version"
    }.issubset(tables_after_up)

    command.downgrade(alembic_cfg, "base")
    tables_after_down = set(inspect(engine).get_table_names())
    assert tables_after_down.isdisjoint(
        {"users", "matches", "innings", "balls", "predictions", "chat_messages"}
    )

    command.upgrade(alembic_cfg, "head")
    tables_after_reup = set(inspect(engine).get_table_names())
    assert {
        "users", "matches", "innings", "balls", "predictions", "chat_messages"
    }.issubset(tables_after_reup)

    engine.dispose()
    get_settings.cache_clear()


def test_relationships_and_cross_innings_monotonic_seq(db_session: Session) -> None:
    match = Match(
        title="Demo T20",
        team_a="Alpha",
        team_b="Beta",
        status="live",
        overs_per_innings=20,
        current_innings_number=1,
    )
    inn1 = Innings(innings_number=1, batting_team="Alpha", bowling_team="Beta")
    inn2 = Innings(innings_number=2, batting_team="Beta", bowling_team="Alpha")
    match.innings.extend([inn1, inn2])
    db_session.add(match)
    db_session.flush()

    b1 = Ball(
        match_id=match.id,
        innings_id=inn1.id,
        seq=1,
        over_number=0,
        ball_in_over=1,
        runs_off_bat=4,
        batter_name="Batter A",
        bowler_name="Bowler X",
    )
    b2 = Ball(
        match_id=match.id,
        innings_id=inn2.id,
        seq=2,
        over_number=0,
        ball_in_over=1,
        runs_off_bat=1,
        batter_name="Batter B",
        bowler_name="Bowler Y",
    )
    db_session.add_all([b1, b2])
    db_session.commit()
    db_session.refresh(match)

    assert [i.innings_number for i in match.innings] == [1, 2]
    assert [b.seq for b in match.balls] == [1, 2]
    assert [b.seq for b in inn1.balls] == [1]
    assert [b.seq for b in inn2.balls] == [2]
    assert b1.match.id == match.id
    assert b2.innings.id == inn2.id


def test_unique_constraints(db_session: Session) -> None:
    u1 = User(email="fan@example.com", display_name="Fan 1", password_hash="h1")
    u2 = User(email="fan@example.com", display_name="Fan 2", password_hash="h2")
    db_session.add_all([u1, u2])
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    match = Match(title="M1", team_a="A", team_b="B")
    db_session.add(match)
    db_session.flush()

    inn1 = Innings(match_id=match.id, innings_number=1, batting_team="A", bowling_team="B")
    inn1_dup = Innings(match_id=match.id, innings_number=1, batting_team="B", bowling_team="A")
    db_session.add_all([inn1, inn1_dup])
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    match2 = Match(title="M2", team_a="A", team_b="B")
    inn_ok = Innings(innings_number=1, batting_team="A", bowling_team="B")
    match2.innings.append(inn_ok)
    db_session.add(match2)
    db_session.flush()

    b1 = Ball(
        match_id=match2.id,
        innings_id=inn_ok.id,
        seq=1,
        over_number=0,
        ball_in_over=1,
        batter_name="Bat",
        bowler_name="Bowl",
    )
    b2 = Ball(
        match_id=match2.id,
        innings_id=inn_ok.id,
        seq=1,
        over_number=0,
        ball_in_over=2,
        batter_name="Bat",
        bowler_name="Bowl",
    )
    db_session.add_all([b1, b2])
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_check_constraints(db_session: Session) -> None:
    db_session.add(
        User(
            email="badrole@example.com",
            display_name="Bad",
            password_hash="h",
            role="superuser",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    db_session.add(Match(title="Bad", team_a="A", team_b="B", status="paused"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    match = Match(title="Valid", team_a="A", team_b="B")
    db_session.add(match)
    db_session.flush()

    db_session.add(
        Innings(
            match_id=match.id,
            innings_number=1,
            batting_team="A",
            bowling_team="B",
            wickets=11,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    match_ok = Match(title="Valid2", team_a="A", team_b="B")
    inn_ok = Innings(innings_number=1, batting_team="A", bowling_team="B")
    match_ok.innings.append(inn_ok)
    db_session.add(match_ok)
    db_session.flush()

    db_session.add(
        Ball(
            match_id=match_ok.id,
            innings_id=inn_ok.id,
            seq=0,
            over_number=0,
            ball_in_over=1,
            batter_name="Bat",
            bowler_name="Bowl",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    db_session.add(
        Ball(
            match_id=match_ok.id,
            innings_id=inn_ok.id,
            seq=1,
            over_number=0,
            ball_in_over=1,
            extra_type="penalty",
            batter_name="Bat",
            bowler_name="Bowl",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_cascade_delete_removes_innings_and_balls(db_session: Session) -> None:
    match = Match(title="Cascade Match", team_a="A", team_b="B")
    inn = Innings(innings_number=1, batting_team="A", bowling_team="B")
    match.innings.append(inn)
    db_session.add(match)
    db_session.flush()

    ball = Ball(
        match_id=match.id,
        innings_id=inn.id,
        seq=1,
        over_number=0,
        ball_in_over=1,
        batter_name="Bat",
        bowler_name="Bowl",
    )
    db_session.add(ball)
    db_session.commit()

    db_session.delete(match)
    db_session.commit()

    assert db_session.query(Innings).count() == 0
    assert db_session.query(Ball).count() == 0
