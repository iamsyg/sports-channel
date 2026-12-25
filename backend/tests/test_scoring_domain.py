import pytest

from app.domain.scoring import (
    Delivery,
    ExtraType,
    ScoreState,
    WicketType,
    apply_delivery,
    calculate_run_rate,
    format_overs,
    is_innings_complete,
    next_innings_number,
    to_innings_summary,
    to_scoreboard_response,
)


@pytest.mark.parametrize(
    ("delivery", "expected"),
    [
        (
            Delivery(batter_runs=4),
            ScoreState(total_runs=4, batter_runs=4, legal_balls=1, recorded_deliveries=1),
        ),
        (
            Delivery(extra_runs=2, extra_type=ExtraType.BYE),
            ScoreState(total_runs=2, extras=2, legal_balls=1, recorded_deliveries=1),
        ),
        (
            Delivery(extra_runs=3, extra_type=ExtraType.WIDE),
            ScoreState(total_runs=3, extras=3, legal_balls=0, recorded_deliveries=1),
        ),
        (
            Delivery(batter_runs=4, extra_runs=1, extra_type=ExtraType.NO_BALL),
            ScoreState(
                total_runs=5,
                batter_runs=4,
                extras=1,
                legal_balls=0,
                recorded_deliveries=1,
            ),
        ),
        (
            Delivery(
                extra_runs=1,
                extra_type=ExtraType.LEG_BYE,
                is_wicket=True,
                wicket_type=WicketType.RUN_OUT,
            ),
            ScoreState(total_runs=1, extras=1, wickets=1, legal_balls=1, recorded_deliveries=1),
        ),
    ],
)
def test_delivery_scoring(delivery: Delivery, expected: ScoreState) -> None:
    assert apply_delivery(ScoreState(), delivery, overs_per_innings=20) == expected


def test_six_legal_deliveries_make_an_over_despite_illegal_ball() -> None:
    state = apply_delivery(
        ScoreState(),
        Delivery(extra_runs=2, extra_type=ExtraType.WIDE),
        overs_per_innings=1,
    )
    for _ in range(6):
        state = apply_delivery(state, Delivery(batter_runs=1), overs_per_innings=1)

    assert state.legal_balls == 6
    assert state.recorded_deliveries == 7
    assert format_overs(state.legal_balls) == "1.0"
    assert calculate_run_rate(state.total_runs, state.legal_balls) == 8.0
    assert is_innings_complete(state, overs_per_innings=1)
    with pytest.raises(ValueError, match="after the innings is complete"):
        apply_delivery(state, Delivery(), overs_per_innings=1)


@pytest.mark.parametrize(
    "delivery",
    [
        Delivery(
            extra_runs=1,
            extra_type=ExtraType.NO_BALL,
            is_wicket=True,
            wicket_type=WicketType.RUN_OUT,
        ),
        Delivery(
            extra_runs=1, extra_type=ExtraType.WIDE, is_wicket=True, wicket_type=WicketType.STUMPED
        ),
    ],
)
def test_valid_dismissal_boundaries(delivery: Delivery) -> None:
    assert apply_delivery(ScoreState(), delivery, overs_per_innings=20).wickets == 1


@pytest.mark.parametrize(
    "kwargs",
    [
        {"extra_runs": 1},
        {"extra_type": ExtraType.WIDE},
        {"batter_runs": 1, "extra_runs": 1, "extra_type": ExtraType.BYE},
        {
            "extra_runs": 1,
            "extra_type": ExtraType.NO_BALL,
            "is_wicket": True,
            "wicket_type": WicketType.CAUGHT,
        },
        {"is_wicket": True},
    ],
)
def test_invalid_delivery_combinations_are_rejected(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        Delivery(**kwargs)


def test_tenth_wicket_completes_innings() -> None:
    state = ScoreState(wickets=9, recorded_deliveries=9)
    completed = apply_delivery(
        state,
        Delivery(is_wicket=True, wicket_type=WicketType.BOWLED),
        overs_per_innings=20,
    )

    assert completed.wickets == 10
    assert is_innings_complete(completed, overs_per_innings=20)
    assert next_innings_number(1, True) == 2
    assert next_innings_number(2, True) is None
    assert next_innings_number(1, False) is None


def test_score_summary_matches_frontend_response_shape() -> None:
    state = ScoreState(
        total_runs=126,
        batter_runs=113,
        extras=13,
        wickets=3,
        legal_balls=86,
        recorded_deliveries=90,
    )
    innings = to_innings_summary(
        state,
        innings_number=1,
        batting_team="Krikbuzz Warriors",
        overs_per_innings=20,
    )
    response = to_scoreboard_response("demo-id", [innings])

    assert innings["runs"] == innings["batter_runs"] + innings["extras"]
    assert innings["overs"] == "14.2"
    assert innings["run_rate"] == 8.79
    assert response["match_id"] == "demo-id"
    assert response["innings"][0]["recorded_deliveries"] == 90


def test_zero_balls_has_zero_run_rate_and_overs() -> None:
    assert calculate_run_rate(10, 0) == 0.0
    assert format_overs(0) == "0.0"
    assert format_overs(8) == "1.2"
