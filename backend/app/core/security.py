from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe

import jwt
from fastapi import Depends, HTTPException, Request, Response
from pwdlib import PasswordHash
from sqlalchemy import select

from app.core.config import settings
from app.core.database import Session
from app.users.models import User

passwords = PasswordHash.recommended()


def set_session(response: Response, user: User) -> None:
    csrf = token_urlsafe(32)
    token = jwt.encode(
        {
            "sub": str(user.id),
            "ver": user.token_version,
            "exp": datetime.now(UTC) + timedelta(hours=8),
            "iat": datetime.now(UTC),
        },
        settings.jwt_secret,
        algorithm="HS256",
    )
    response.set_cookie(
        "session",
        token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=28800,
        path="/",
    )
    response.set_cookie(
        "csrf",
        csrf,
        httponly=False,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=28800,
        path="/",
    )


async def current_user(request: Request) -> User:
    try:
        claims = jwt.decode(
            request.cookies.get("session", ""),
            settings.jwt_secret,
            algorithms=["HS256"],
            options={"require": ["sub", "exp", "iat", "ver"]},
        )
        async with Session() as session:
            user = await session.scalar(select(User).where(User.id == int(claims["sub"])))
        if user is None or user.token_version != claims["ver"]:
            raise ValueError("Revoked session")
        return user
    except (jwt.PyJWTError, ValueError, KeyError) as error:
        raise HTTPException(401, "Authentication required") from error


async def admin(user: User = Depends(current_user)) -> User:
    if user.role != "ADMIN":
        raise HTTPException(403, "Administrator access required")
    return user
