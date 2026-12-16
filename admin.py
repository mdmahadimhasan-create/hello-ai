from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.models.entities import User, Role, Receipt, ReceiptStatus, Subscription
from app.schemas.billing import RoleUpdate, BlockUpdate, ReceiptReview
from app.security.dependencies import require_roles

router = APIRouter(prefix="/admin", tags=["admin"])
admin_only = require_roles(Role.super_admin)
finance_or_admin = require_roles(Role.finance, Role.super_admin)

@router.get("/users")
async def list_users(_: User = Depends(admin_only), db: AsyncSession = Depends(get_db)):
    rows = (await db.scalars(select(User).order_by(User.id.desc()).limit(500))).all()
    return {"users":[{"id":u.id,"email":u.email,"name":u.name,"role":u.role.value,"is_blocked":u.is_blocked} for u in rows]}

@router.patch("/users/{user_id}/role")
async def change_role(user_id: int, data: RoleUpdate, actor: User = Depends(admin_only), db: AsyncSession = Depends(get_db)):
    target = await db.get(User, user_id)
    if not target: raise HTTPException(404, "User not found")
    if target.id == actor.id and data.role != "super_admin": raise HTTPException(400, "Cannot remove your own super-admin role")
    target.role = Role(data.role); await db.commit()
    return {"ok":True,"role":target.role.value}

@router.patch("/users/{user_id}/block")
async def block_user(user_id: int, data: BlockUpdate, actor: User = Depends(admin_only), db: AsyncSession = Depends(get_db)):
    target = await db.get(User, user_id)
    if not target: raise HTTPException(404, "User not found")
    if target.id == actor.id: raise HTTPException(400, "Cannot block your own account")
    target.is_blocked = data.blocked; await db.commit()
    return {"ok":True,"is_blocked":target.is_blocked}

@router.get("/receipts")
async def pending_receipts(_: User = Depends(finance_or_admin), db: AsyncSession = Depends(get_db)):
    rows = (await db.scalars(select(Receipt).order_by(Receipt.id.desc()).limit(500))).all()
    return {"receipts":[{"id":r.id,"user_id":r.user_id,"subscription_id":r.subscription_id,
        "status":r.status.value,"amount_cents":r.submitted_amount_cents,"ai_check":r.ai_check} for r in rows]}

@router.patch("/receipts/{receipt_id}")
async def review_receipt(receipt_id: int, data: ReceiptReview, _: User = Depends(finance_or_admin), db: AsyncSession = Depends(get_db)):
    receipt = await db.get(Receipt, receipt_id)
    if not receipt: raise HTTPException(404, "Receipt not found")
    sub = await db.get(Subscription, receipt.subscription_id)
    if data.decision == "approve":
        receipt.status = ReceiptStatus.approved
        sub.status = "active"
        sub.starts_at = datetime.now(timezone.utc)
        sub.ends_at = sub.starts_at + timedelta(days=30)
    else:
        receipt.status = ReceiptStatus.rejected
        sub.status = "rejected"
    receipt.admin_note = data.note
    await db.commit()
    return {"ok":True,"status":receipt.status.value}
