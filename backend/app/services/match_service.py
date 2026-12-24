from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Innings, Match

# A stable ID identifies the demo across restarts and concurrent startups.
DEMO_MATCH_ID = UUID("7239fc88-f13e-4c2e-9c42-994843ae5001")


def list_matches(db: Session) -> list[Match]:
    return list(db.scalars(select(Match).order_by(Match.created_at.desc(), Match.id)))


def get_match(db: Session, match_id: UUID) -> Match | None:
    return db.get(Match, match_id)


def seed_demo_match(db: Session) -> None:
    if db.get(Match, DEMO_MATCH_ID) is not None:
        return

    match = Match(
        id=DEMO_MATCH_ID,
        title="Demo T20",
        team_a="Krikbuzz Warriors",
        team_b="Krikbuzz Strikers",
        status="live",
        overs_per_innings=20,
        current_innings_number=1,
    )
    match.innings.append(
        Innings(innings_number=1, batting_team=match.team_a, bowling_team=match.team_b)
    )
    db.add(match)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # Another process may have inserted the same demo during startup.
        if db.get(Match, DEMO_MATCH_ID) is None:
            raise
