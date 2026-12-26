from typing import Literal

from pydantic import BaseModel, Field, field_validator

type AskMatchIntent = Literal[
    "top_scorer", "team_total", "wickets", "run_rate", "last_over_runs"
]


class AskMatchDataRequest(BaseModel):
    question: str = Field(min_length=1, max_length=300)

    @field_validator("question")
    @classmethod
    def trim_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question cannot be blank.")
        return cleaned


class AskMatchFact(BaseModel):
    key: str
    label: str
    value: int | float | str | None


class AskMatchDataResponse(BaseModel):
    supported: bool
    intent: AskMatchIntent | None
    facts: list[AskMatchFact]
    reason: str | None = None


class AskMatchAnswerResponse(BaseModel):
    answer: str
