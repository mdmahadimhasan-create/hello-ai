from datetime import datetime, timezone
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException
from app.models.entities import CreditLedger, User
from app.core.config import settings

async def consume_credits(db: AsyncSession, user: User, units: int, reason: str, idempotency_key: str):
    if units < 1 or units > 10000:
        raise HTTPException(422, "Invalid credit amount")
    if await db.scalar(select(CreditLedger.id).where(CreditLedger.idempotency_key == idempotency_key)):
        return {"ok": True, "duplicate": True}
    today = datetime.now(timezone.utc).date()
    used = await db.scalar(select(func.coalesce(func.sum(-CreditLedger.amount), 0)).where(
        CreditLedger.user_id == user.id, CreditLedger.amount < 0,
        func.date(CreditLedger.created_at) == today)) or 0
    if user.trial_ends_at and datetime.now(timezone.utc) < user.trial_ends_at:
        if user.trial_credits_remaining < units:
            raise HTTPException(402, "Trial credits exhausted")
        user.trial_credits_remaining -= units
    elif used + units > settings.DAILY_FREE_CREDITS:
        raise HTTPException(429, "Daily credit limit reached")
    db.add(CreditLedger(user_id=user.id, amount=-units, reason=reason, idempotency_key=idempotency_key))
    await db.commit()
    return {"ok": True, "credits_used": units}
