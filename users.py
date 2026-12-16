from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.models.entities import User, Subscription
from app.security.dependencies import current_user
from app.schemas.auth import UserOut

router = APIRouter(tags=["users"])
@router.get("/me")
async def me(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    subs = (await db.scalars(select(Subscription).where(Subscription.user_id == user.id, Subscription.status == "active"))).all()
    now = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
    seconds = max(0, int((user.trial_ends_at - now).total_seconds())) if user.trial_ends_at else 0
    return {"user": {"id": user.id, "email": user.email, "name": user.name, "role": user.role.value,
                     "has_password": bool(user.password_hash), "is_active": user.is_active},
            "trial": {"active": seconds > 0, "seconds_left": seconds},
            "active_subscriptions": [{"id": s.id, "plan_code": s.plan_code, "ends_at": s.ends_at} for s in subs]}
