import re
from collections.abc import Callable

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import Ball, Innings, Match
from app.schemas.ask_match import AskMatchDataResponse, AskMatchFact, AskMatchIntent

SUPPORTED_QUESTION_HINT = (
    "Ask about the top scorer, a team total, wickets, run rate, or runs in the last completed over."
)


def _normalise(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", value.casefold()))


def _classify_question(
    question: str, match: Match
) -> tuple[AskMatchIntent | None, str | None]:
    text = _normalise(question)
    if re.search(r"\blast\s+over\b", text):
        return "last_over_runs", None
    if "run rate" in text or "runrate" in text:
        return "run_rate", None
    if re.search(r"\bwickets?\b", text):
        return "wickets", None
    if any(
        term in text
        for term in ("top scorer", "highest scorer", "most runs", "scored the most")
    ):
        return "top_scorer", None

    names = sorted((match.team_a, match.team_b), key=len, reverse=True)
    team = next((name for name in names if _normalise(name) in text), None)
    mentions_total = any(term in text for term in ("run", "score", "total"))
    asks_individual_score = re.search(
        r"\b(?:did|has|have)\s+.+?\s+(?:score|scored|make|made)\b", text
    )
    if asks_individual_score and team is None:
        return None, None
    if team and mentions_total:
        return "team_total", team
    if mentions_total:
        return "team_total", None
    return None, None


def _fact(key: str, label: str, value: int | float | str | None) -> AskMatchFact:
    return AskMatchFact(key=key, label=label, value=value)


def _current_innings(db: Session, match: Match) -> Innings | None:
    if match.current_innings_number is None:
        return None
    return db.scalar(
        select(Innings).where(
            Innings.match_id == match.id,
            Innings.cycle_number == match.current_cycle_number,
            Innings.innings_number == match.current_innings_number,
        )
    )


def _top_scorer_facts(db: Session, match: Match) -> tuple[list[AskMatchFact], str | None]:
    rows = db.execute(
        select(Ball.batter_name, func.sum(Ball.runs_off_bat).label("runs"))
        .join(Innings, Innings.id == Ball.innings_id)
        .where(Ball.match_id == match.id, Innings.cycle_number == match.current_cycle_number)
        .group_by(Ball.batter_name)
        .order_by(func.sum(Ball.runs_off_bat).desc(), Ball.batter_name.asc())
    ).all()
    if not rows:
        return [], "No batter runs are recorded in the current match cycle yet."
    highest = rows[0].runs
    tied = [(name, runs) for name, runs in rows if runs == highest]
    facts: list[AskMatchFact] = []
    for index, (name, runs) in enumerate(tied, start=1):
        suffix = f" (tie {index})" if len(tied) > 1 else ""
        facts.extend(
            [
                _fact(f"top_scorer_{index}_name", f"Top scorer{suffix}", name),
                _fact(f"top_scorer_{index}_runs", f"Runs{suffix}", int(runs)),
            ]
        )
    return facts, None


def _team_total_facts(
    db: Session, match: Match, requested_team: str | None
) -> tuple[list[AskMatchFact], str | None]:
    innings = list(
        db.scalars(
            select(Innings).where(
                Innings.match_id == match.id,
                Innings.cycle_number == match.current_cycle_number,
            )
        )
    )
    if requested_team is None:
        active = _current_innings(db, match)
        requested_team = active.batting_team if active is not None else None
    if requested_team is None:
        return [], "No innings has started in the current match cycle."

    matching = [
        inning
        for inning in innings
        if inning.batting_team.casefold() == requested_team.casefold()
    ]
    if not matching:
        return [], f"{requested_team} has no innings in the current match cycle."
    inning_ids = [inning.id for inning in matching]
    total = db.scalar(
        select(func.coalesce(func.sum(Ball.runs_off_bat + Ball.extra_runs), 0)).where(
            Ball.match_id == match.id, Ball.innings_id.in_(inning_ids)
        )
    )
    return [
        _fact("team", "Team", matching[0].batting_team),
        _fact("team_total", "Total runs", int(total or 0)),
        _fact("cycle", "Match cycle", match.current_cycle_number),
    ], None


def _wickets_facts(db: Session, match: Match) -> tuple[list[AskMatchFact], str | None]:
    innings = _current_innings(db, match)
    if innings is None:
        return [], "No active innings is available."
    wickets = db.scalar(
        select(func.count(Ball.id)).where(
            Ball.match_id == match.id,
            Ball.innings_id == innings.id,
            Ball.is_wicket.is_(True),
        )
    )
    return [
        _fact("batting_team", "Batting team", innings.batting_team),
        _fact("wickets", "Wickets", int(wickets or 0)),
        _fact("innings", "Innings", innings.innings_number),
    ], None


def _run_rate_facts(db: Session, match: Match) -> tuple[list[AskMatchFact], str | None]:
    innings = _current_innings(db, match)
    if innings is None:
        return [], "No active innings is available."
    total_runs, legal_balls = db.execute(
        select(
            func.coalesce(func.sum(Ball.runs_off_bat + Ball.extra_runs), 0),
            func.coalesce(func.sum(case((Ball.is_legal.is_(True), 1), else_=0)), 0),
        ).where(Ball.match_id == match.id, Ball.innings_id == innings.id)
    ).one()
    rate = round((int(total_runs or 0) * 6 / legal_balls), 2) if legal_balls else 0.0
    return [
        _fact("batting_team", "Batting team", innings.batting_team),
        _fact("run_rate", "Run rate", rate),
        _fact("total_runs", "Total runs", int(total_runs or 0)),
        _fact("legal_balls", "Legal balls", int(legal_balls or 0)),
    ], None


def _last_over_facts(db: Session, match: Match) -> tuple[list[AskMatchFact], str | None]:
    innings = _current_innings(db, match)
    if innings is None:
        return [], "No active innings is available."
    completed_over_index = innings.legal_balls // 6 - 1
    if completed_over_index < 0:
        return [], "The active innings has no completed over yet."
    runs = db.scalar(
        select(func.coalesce(func.sum(Ball.runs_off_bat + Ball.extra_runs), 0)).where(
            Ball.match_id == match.id,
            Ball.innings_id == innings.id,
            Ball.over_number == completed_over_index,
        )
    )
    return [
        _fact("over", "Most recently completed over", completed_over_index + 1),
        _fact("over_runs", "Runs in over", int(runs or 0)),
        _fact("batting_team", "Batting team", innings.batting_team),
    ], None


_INTENT_HANDLERS: dict[
    AskMatchIntent, Callable[[Session, Match], tuple[list[AskMatchFact], str | None]]
] = {
    "top_scorer": _top_scorer_facts,
    "wickets": _wickets_facts,
    "run_rate": _run_rate_facts,
    "last_over_runs": _last_over_facts,
}


def answer_match_data_question(
    db: Session, match: Match, question: str
) -> AskMatchDataResponse:
    intent, requested_team = _classify_question(question, match)
    if intent is None:
        return AskMatchDataResponse(
            supported=False,
            intent=None,
            facts=[],
            reason=SUPPORTED_QUESTION_HINT,
        )
    if intent == "team_total":
        facts, reason = _team_total_facts(db, match, requested_team)
    else:
        facts, reason = _INTENT_HANDLERS[intent](db, match)
    return AskMatchDataResponse(
        supported=True,
        intent=intent,
        facts=facts,
        reason=reason,
    )
