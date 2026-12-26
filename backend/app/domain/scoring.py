from dataclasses import dataclass
from enum import StrEnum
from typing import TypedDict


class ExtraType(StrEnum):
    WIDE = "wide"
    NO_BALL = "no_ball"
    BYE = "bye"
    LEG_BYE = "leg_bye"


class WicketType(StrEnum):
    BOWLED = "bowled"
    CAUGHT = "caught"
    LBW = "lbw"
    STUMPED = "stumped"
    RUN_OUT = "run_out"
    HIT_WICKET = "hit_wicket"
    OBSTRUCTING_FIELD = "obstructing_field"
    HIT_BALL_TWICE = "hit_ball_twice"


@dataclass(frozen=True)
class Delivery:
    batter_runs: int = 0
    extra_runs: int = 0
    extra_type: ExtraType | None = None
    is_wicket: bool = False
    wicket_type: WicketType | None = None

    def __post_init__(self) -> None:
        if self.batter_runs < 0 or self.batter_runs > 6:
            raise ValueError("Batter runs must be between 0 and 6.")
        if self.extra_runs < 0:
            raise ValueError("Extra runs cannot be negative.")
        if self.extra_type is not None and not isinstance(self.extra_type, ExtraType):
            try:
                object.__setattr__(self, "extra_type", ExtraType(self.extra_type))
            except ValueError as error:
                raise ValueError("Unsupported extra type.") from error
        if self.wicket_type is not None and not isinstance(self.wicket_type, WicketType):
            try:
                object.__setattr__(self, "wicket_type", WicketType(self.wicket_type))
            except ValueError as error:
                raise ValueError("Unsupported wicket type.") from error

        if self.extra_type is None and self.extra_runs != 0:
            raise ValueError("Extra runs require an extra type.")
        if self.extra_type in (ExtraType.WIDE, ExtraType.NO_BALL) and self.extra_runs < 1:
            raise ValueError("Wides and no-balls include at least one penalty run.")
        if self.extra_type in (ExtraType.BYE, ExtraType.LEG_BYE) and self.extra_runs < 1:
            raise ValueError("Byes and leg-byes must record at least one run.")
        if (
            self.extra_type in (ExtraType.WIDE, ExtraType.BYE, ExtraType.LEG_BYE)
            and self.batter_runs
        ):
            raise ValueError("This extra type cannot add batter runs.")
        if self.is_wicket != (self.wicket_type is not None):
            raise ValueError("A wicket event requires exactly one wicket type.")

        if self.is_wicket:
            allowed = {
                ExtraType.NO_BALL: {
                    WicketType.RUN_OUT,
                    WicketType.OBSTRUCTING_FIELD,
                    WicketType.HIT_BALL_TWICE,
                },
                ExtraType.WIDE: {
                    WicketType.RUN_OUT,
                    WicketType.STUMPED,
                    WicketType.OBSTRUCTING_FIELD,
                },
                ExtraType.BYE: {
                    WicketType.RUN_OUT,
                    WicketType.STUMPED,
                    WicketType.OBSTRUCTING_FIELD,
                },
                ExtraType.LEG_BYE: {
                    WicketType.RUN_OUT,
                    WicketType.STUMPED,
                    WicketType.OBSTRUCTING_FIELD,
                },
            }
            restricted = allowed.get(self.extra_type)
            if restricted is not None and self.wicket_type not in restricted:
                raise ValueError(
                    f"{self.wicket_type.value} is not valid for a {self.extra_type.value}."
                )


@dataclass(frozen=True)
class ScoreState:
    total_runs: int = 0
    batter_runs: int = 0
    extras: int = 0
    wickets: int = 0
    legal_balls: int = 0
    recorded_deliveries: int = 0

    def __post_init__(self) -> None:
        if (
            min(
                self.total_runs,
                self.batter_runs,
                self.extras,
                self.wickets,
                self.legal_balls,
                self.recorded_deliveries,
            )
            < 0
        ):
            raise ValueError("Score totals cannot be negative.")
        if self.total_runs != self.batter_runs + self.extras:
            raise ValueError("Total runs must equal batter runs plus extras.")
        if self.wickets > self.recorded_deliveries:
            raise ValueError("Wickets cannot exceed recorded deliveries.")
        if self.wickets > 10:
            raise ValueError("An innings cannot have more than 10 wickets.")
        if self.legal_balls > self.recorded_deliveries:
            raise ValueError("Legal deliveries cannot exceed recorded deliveries.")


class InningsScoreSummary(TypedDict):
    cycle_number: int
    innings_number: int
    batting_team: str
    runs: int
    batter_runs: int
    extras: int
    wickets: int
    legal_balls: int
    recorded_deliveries: int
    overs: str
    run_rate: float
    is_completed: bool


def is_legal_delivery(delivery: Delivery) -> bool:
    return delivery.extra_type not in (ExtraType.WIDE, ExtraType.NO_BALL)


def apply_delivery(
    state: ScoreState,
    delivery: Delivery,
    *,
    overs_per_innings: int,
) -> ScoreState:
    """Return updated innings totals without mutating the supplied state."""
    if is_innings_complete(state, overs_per_innings):
        raise ValueError("Cannot score a delivery after the innings is complete.")

    wicket_count = state.wickets + int(delivery.is_wicket)
    return ScoreState(
        total_runs=state.total_runs + delivery.batter_runs + delivery.extra_runs,
        batter_runs=state.batter_runs + delivery.batter_runs,
        extras=state.extras + delivery.extra_runs,
        wickets=wicket_count,
        legal_balls=state.legal_balls + int(is_legal_delivery(delivery)),
        recorded_deliveries=state.recorded_deliveries + 1,
    )


def format_overs(legal_balls: int) -> str:
    if legal_balls < 0:
        raise ValueError("Legal balls cannot be negative.")
    return f"{legal_balls // 6}.{legal_balls % 6}"


def calculate_run_rate(total_runs: int, legal_balls: int) -> float:
    if total_runs < 0 or legal_balls < 0:
        raise ValueError("Runs and legal balls cannot be negative.")
    if legal_balls == 0:
        return 0.0
    return round(total_runs * 6 / legal_balls, 2)


def is_innings_complete(state: ScoreState, overs_per_innings: int | None = None) -> bool:
    if overs_per_innings is not None and overs_per_innings < 1:
        raise ValueError("Overs per innings must be positive.")
    return state.wickets >= 10 or (
        overs_per_innings is not None and state.legal_balls >= overs_per_innings * 6
    )


def next_innings_number(current_innings_number: int, current_is_complete: bool) -> int | None:
    if current_innings_number not in (1, 2):
        raise ValueError("Innings number must be 1 or 2.")
    if current_is_complete and current_innings_number == 1:
        return 2
    return None


def to_innings_summary(
    state: ScoreState,
    *,
    innings_number: int,
    batting_team: str,
    overs_per_innings: int,
    cycle_number: int = 1,
) -> InningsScoreSummary:
    if innings_number not in (1, 2):
        raise ValueError("Innings number must be 1 or 2.")
    if cycle_number < 1:
        raise ValueError("Cycle number must be positive.")
    if not batting_team.strip():
        raise ValueError("Batting team is required.")
    return {
        "cycle_number": cycle_number,
        "innings_number": innings_number,
        "batting_team": batting_team,
        "runs": state.total_runs,
        "batter_runs": state.batter_runs,
        "extras": state.extras,
        "wickets": state.wickets,
        "legal_balls": state.legal_balls,
        "recorded_deliveries": state.recorded_deliveries,
        "overs": format_overs(state.legal_balls),
        "run_rate": calculate_run_rate(state.total_runs, state.legal_balls),
        "is_completed": is_innings_complete(state, overs_per_innings),
    }


class ScoreboardSummaryResponse(TypedDict):
    match_id: str
    innings: list[InningsScoreSummary]


def to_scoreboard_response(
    match_id: str, innings: list[InningsScoreSummary]
) -> ScoreboardSummaryResponse:
    return {"match_id": match_id, "innings": innings}
