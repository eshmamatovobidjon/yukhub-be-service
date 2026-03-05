from fastapi import Depends, HTTPException, Request
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory
from app.schemas.auth import CurrentUser
from app.services.auth_service import decode_token


async def get_db() -> AsyncSession:  # type: ignore[misc]
    async with async_session_factory() as session:
        yield session


def get_current_user(request: Request) -> CurrentUser:
    token = request.cookies.get("yukhub_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = decode_token(token)
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return CurrentUser(
        id=payload["user_id"],
        username=payload["sub"],
        tenant_id=payload["tenant_id"],
        tenant_name=payload["tenant_name"],
    )
