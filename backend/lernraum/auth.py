"""Forward auth.

The app has no login. Authelia authenticates the request at the reverse proxy,
which then passes the user name in a header. That header is only trustworthy
as long as the container cannot be reached without the proxy.
"""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, status


@dataclass(frozen=True)
class User:
    name: str
    is_admin: bool


def current_user(request: Request) -> User:
    settings = request.app.state.settings
    name = (request.headers.get(settings.user_header) or settings.dev_user or "").strip()
    if not name:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Missing {settings.user_header} header. Is the app behind forward auth?",
        )
    return User(name=name, is_admin=name in settings.admin_user_set)


def require_admin(user: User = Depends(current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin only")
    return user
