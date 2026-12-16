import secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.models.entities import User, Subscription
from app.schemas.billing import SubscriptionCreate
from app.security.dependencies import current_user
from app.routes.plans import PLANS

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])
@router.post("")
async def create_subscription(data: SubscriptionCreate, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    plan = next((p for p in PLANS if p["code"] == data.plan_code), None)
    if not plan: raise HTTPException(404, "Unknown plan")
    existing = await db.scalar(select(Subscription).where(Subscription.user_id == user.id,
        Subscription.plan_code == plan["code"], Subscription.status.in_(["pending","awaiting_review"])))
    if existing: raise HTTPException(409, "You already have an open order for this plan")
    ref = f"HAI-{user.id}-{plan['code'].upper()}-{secrets.token_hex(3).upper()}"
    sub = Subscription(user_id=user.id, plan_code=plan["code"], amount_cents=plan["price_cents"], reference=ref, status="pending")
    db.add(sub); await db.commit(); await db.refresh(sub)
    return {"id":sub.id,"plan_code":sub.plan_code,"amount_cents":sub.amount_cents,"reference":sub.reference,"status":sub.status,"ends_at":None}

@router.get("/me")
async def my_subscriptions(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.scalars(select(Subscription).where(Subscription.user_id == user.id).order_by(Subscription.id.desc()))).all()
    return {"subscriptions":[{"id":s.id,"plan_code":s.plan_code,"amount_cents":s.amount_cents,"reference":s.reference,"status":s.status,"ends_at":s.ends_at} for s in rows]}
