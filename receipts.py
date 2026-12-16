from datetime import datetime, timezone
from fastapi import APIRouter, Depends, File, Form, UploadFile, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.models.entities import User, Subscription, Receipt, ReceiptStatus
from app.security.dependencies import current_user
from app.services.receipts import save_receipt, ai_receipt_check

router = APIRouter(tags=["receipts"])
@router.post("/subscriptions/{subscription_id}/receipt")
async def upload_receipt(subscription_id: int, file: UploadFile = File(...),
                         amount: float = Form(..., gt=0, le=1000000),
                         reference: str = Form(..., min_length=3, max_length=100),
                         transfer_date: str = Form(..., min_length=10, max_length=10),
                         user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    sub = await db.scalar(select(Subscription).where(Subscription.id == subscription_id, Subscription.user_id == user.id))
    if not sub: raise HTTPException(404, "Subscription not found")
    if reference != sub.reference: raise HTTPException(422, "Reference code does not match order")
    try: datetime.strptime(transfer_date, "%Y-%m-%d")
    except ValueError: raise HTTPException(422, "Invalid transfer date")
    if datetime.strptime(transfer_date, "%Y-%m-%d").date() > datetime.now(timezone.utc).date():
        raise HTTPException(422, "Transfer date cannot be in the future")
    path, original, mime = await save_receipt(file)
    receipt = Receipt(subscription_id=sub.id, user_id=user.id, file_path=path, original_filename=original,
                      content_type=mime, submitted_amount_cents=round(amount*100), reference=reference,
                      transfer_date=transfer_date, status=ReceiptStatus.pending_verification, ai_check="queued")
    sub.status = "awaiting_review"
    db.add(receipt); await db.commit()
    receipt.ai_check = await ai_receipt_check(path)
    await db.commit()
    return {"ok":True,"status":"pending verification","ai_check":receipt.ai_check}

@router.get("/receipts/me")
async def my_receipts(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.scalars(select(Receipt).where(Receipt.user_id == user.id).order_by(Receipt.id.desc()))).all()
    return {"receipts":[{"id":r.id,"subscription_id":r.subscription_id,"status":r.status.value,
        "submitted_amount_cents":r.submitted_amount_cents,"created_at":r.created_at} for r in rows]}
