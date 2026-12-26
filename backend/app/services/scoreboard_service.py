from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.scoring import (
    Delivery,
    ExtraType,
    ScoreState,
    WicketType,
    apply_delivery,
    to_innings_summary,
    to_scoreboard_response,
)
from app.models import Ball, Innings, Match


def get_scoreboard(db: Session, match: Match) -> dict[str, object]:
    innings = list(
        db.scalars(
            select(Innings)
            .where(
                Innings.match_id == match.id,
                Innings.cycle_number == match.current_cycle_number,
            )
            .order_by(Innings.innings_number)
        )
    )
    inning_ids = [inning.id for inning in innings]
    balls = (
        list(
            db.scalars(
                select(Ball)
                .where(Ball.match_id == match.id, Ball.innings_id.in_(inning_ids))
                .order_by(Ball.seq.asc())
            )
        )
        if inning_ids
        else []
    )
    states = {inning.id: ScoreState() for inning in innings}
    innings_by_id = {inning.id: inning for inning in innings}

    for ball in balls:
        inning = innings_by_id.get(ball.innings_id)
        if inning is None:
            raise ValueError("Ball history references an unknown innings.")
        delivery = Delivery(
            batter_runs=ball.runs_off_bat,
            extra_runs=ball.extra_runs,
            extra_type=ExtraType(ball.extra_type) if ball.extra_type else None,
            is_wicket=ball.is_wicket,
            wicket_type=WicketType(ball.wicket_type) if ball.wicket_type else None,
        )
        states[inning.id] = apply_delivery(
            states[inning.id],
            delivery,
            overs_per_innings=match.overs_per_innings,
        )

    summary = [
        to_innings_summary(
            states[inning.id],
            innings_number=inning.innings_number,
            cycle_number=inning.cycle_number,
            batting_team=inning.batting_team,
            overs_per_innings=match.overs_per_innings,
        )
        for inning in innings
    ]
    response = to_scoreboard_response(str(match.id), summary)
    return {
        "match_id": UUID(response["match_id"]),
        "current_cycle_number": match.current_cycle_number,
        "current_innings_number": match.current_innings_number,
        "innings": response["innings"],
    }
