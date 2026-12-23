import uuid
from collections.abc import Callable
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User

_bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Validate Authorization: Bearer <jwt> and return the active User from DB.

    Always loads role and active status from the database rather than trusting
    token claims or client-supplied parameters.
    """
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise _unauthorized("Authentication required.")

    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError as exc:
        raise _unauthorized("Authentication token has expired.") from exc
    except jwt.PyJWTError as exc:
        raise _unauthorized("Invalid authentication token.") from exc

    subject = payload.get("sub")
    if not isinstance(subject, str):
        raise _unauthorized("Invalid authentication token.")

    try:
        user_id = uuid.UUID(subject)
    except ValueError as exc:
        raise _unauthorized("Invalid authentication token.") from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise _unauthorized("Authentication token is no longer valid.")

    return user


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """Dependency factory enforcing that the authenticated user holds an allowed role."""
    allowed = frozenset(allowed_roles)

    def _check_role(current_user: Annotated[User, Depends(get_current_user)]) -> User:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return current_user

    return _check_role


require_admin = require_roles("admin")
require_fan_or_admin = require_roles("fan", "admin")
