from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.dependencies import get_db
from app.models.user import Tenant, User
from app.schemas.admin import TenantCreate, TenantOut, UserCreate, UserOut
from app.services.auth_service import hash_password

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


def _verify_admin_key(x_admin_key: str = Header(...)):
    if x_admin_key != settings.ADMIN_KEY:
        raise HTTPException(status_code=403, detail="Invalid admin key")


# ---------------------------------------------------------------------------
# Tenants
# ---------------------------------------------------------------------------
@router.post("/tenants", response_model=TenantOut, status_code=201)
async def create_tenant(
    body: TenantCreate,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(_verify_admin_key),
):
    tenant = Tenant(name=body.name, created_at=datetime.now(timezone.utc))
    db.add(tenant)
    await db.commit()
    await db.refresh(tenant)
    return tenant


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------
@router.post("/users", response_model=UserOut, status_code=201)
async def create_user(
    body: UserCreate,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(_verify_admin_key),
):
    # Check tenant exists
    tenant = await db.get(Tenant, body.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    user = User(
        tenant_id=body.tenant_id,
        username=body.username,
        password_hash=hash_password(body.password),
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return UserOut(
        id=user.id,
        username=user.username,
        tenant_id=user.tenant_id,
        tenant_name=tenant.name,
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.get("/users", response_model=list[UserOut])
async def list_users(
    db: AsyncSession = Depends(get_db),
    _: None = Depends(_verify_admin_key),
):
    result = await db.execute(select(User).order_by(User.id))
    users = result.scalars().all()
    out = []
    for u in users:
        out.append(
            UserOut(
                id=u.id,
                username=u.username,
                tenant_id=u.tenant_id,
                tenant_name=u.tenant.name if u.tenant else None,
                is_active=u.is_active,
                created_at=u.created_at,
            )
        )
    return out


@router.delete("/users/{user_id}", status_code=204)
async def delete_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(_verify_admin_key),
):
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    await db.delete(user)
    await db.commit()
