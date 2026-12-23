import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class SignupRequest(BaseModel):
    """Public fan signup request schema.

    Role is intentionally omitted and ignored if supplied by clients;
    all public signups are assigned the 'fan' role server-side.
    """

    model_config = ConfigDict(extra="ignore")

    name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name must not be blank.")
        return cleaned


class LoginRequest(BaseModel):
    """Login request schema.

    Avoids exposing password complexity rules on login so invalid credentials
    return a generic 401 response.
    """

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class AuthUserResponse(BaseModel):
    """Public user representation (never includes password_hash)."""

    id: uuid.UUID
    email: str
    name: str
    role: Literal["fan", "admin"]


class AuthResponse(BaseModel):
    token: str
    user: AuthUserResponse
