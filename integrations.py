import base64, hashlib, hmac, ipaddress, json, socket
from urllib.parse import urlparse
import httpx
from cryptography.fernet import Fernet
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi_limiter.depends import RateLimiter
from sqlalchemy import ForeignKey, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column
from app.core.config import settings
from app.core.database import Base, get_db
from app.security.dependencies import current_user

router = APIRouter(tags=["integrations"])
CHANNELS = {"website", "whatsapp", "messenger", "intake"}

class Integration(Base):
    __tablename__ = "integrations"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    provider: Mapped[str] = mapped_column(String(10), primary_key=True)
    secret: Mapped[str] = mapped_column(Text)  # encrypted URL and key
    channels: Mapped[str] = mapped_column(String(100), default="")

class Event(Base):
    __tablename__ = "integration_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    channel: Mapped[str] = mapped_column(String(20))
    direction: Mapped[str] = mapped_column(String(3))
    status: Mapped[str] = mapped_column(String(20))
    payload: Mapped[str] = mapped_column(Text)

def master() -> bytes:
    key = settings.INTEGRATION_KEY
    if len(key) < 32: raise HTTPException(503, "INTEGRATION_KEY is not configured")
    return key.encode()

def box(): return Fernet(base64.urlsafe_b64encode(hashlib.sha256(master()).digest()))
def token(uid: int): return hmac.new(master(), str(uid).encode(), hashlib.sha256).hexdigest()

def check_url(url: str):
    u = urlparse(url)
    try:
        ips = [i[4][0] for i in socket.getaddrinfo(u.hostname, 443)]
    except Exception:
        ips = []
    if u.scheme != "https" or not ips or not all(ipaddress.ip_address(i).is_global for i in ips):
        raise HTTPException(422, "Use a public https webhook URL")

async def send(db, row, channel, data):
    status = "failed"
    try:
        s = json.loads(box().decrypt(row.secret.encode()))
        check_url(s["url"])
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.post(s["url"], json={"channel": channel, "data": data},
                             headers={"X-API-Key": s["key"]} if s["key"] else {})
        status = "delivered" if r.is_success else "failed"
    except (httpx.HTTPError, HTTPException):
        pass
    db.add(Event(user_id=row.user_id, channel=channel, direction="out", status=status, payload=json.dumps(data)))
    await db.commit()
    return status == "delivered"

async def rows(db, uid):
    return (await db.scalars(select(Integration).where(Integration.user_id == uid))).all()

@router.get("/integrations")
async def listing(request: Request, user=Depends(current_user), db: AsyncSession = Depends(get_db)):
    out = {r.provider: {"has_url": True, "has_key": bool(json.loads(box().decrypt(r.secret.encode()))["key"]),
                        "channels": r.channels.split(",")} for r in await rows(db, user.id)}
    events = (await db.scalars(select(Event).where(Event.user_id == user.id).order_by(Event.id.desc()).limit(20))).all()
    return {"providers": out, "inbound_url": str(request.base_url) + f"api/hooks/{user.id}", "inbound_token": token(user.id),
            "events": [{"channel": e.channel, "direction": e.direction, "status": e.status} for e in events]}

@router.post("/integrations/{provider}")
async def save(provider: str, body: dict, user=Depends(current_user), db: AsyncSession = Depends(get_db)):
    if provider not in {"n8n", "make", "zapier"}: raise HTTPException(404, "Unknown provider")
    row = await db.get(Integration, (user.id, provider))
    old = json.loads(box().decrypt(row.secret.encode())) if row else {"url": "", "key": ""}
    s = {"url": str(body.get("webhook_url") or old["url"]), "key": str(body.get("api_key") or old["key"])}
    check_url(s["url"])
    if not row:
        row = Integration(user_id=user.id, provider=provider); db.add(row)
    row.secret = box().encrypt(json.dumps(s).encode()).decode()
    row.channels = ",".join(c for c in body.get("channels", []) if c in CHANNELS)
    await db.commit()
    return {"ok": True}

@router.post("/integrations/{provider}/test", dependencies=[Depends(RateLimiter(times=5, seconds=60))])
async def test(provider: str, user=Depends(current_user), db: AsyncSession = Depends(get_db)):
    row = await db.get(Integration, (user.id, provider))
    if not row: raise HTTPException(404, "Save this integration first")
    if not await send(db, row, "test", {"message": "Hello AI test"}): raise HTTPException(502, "Delivery failed")
    return {"ok": True}

@router.post("/intake", dependencies=[Depends(RateLimiter(times=5, seconds=60))])
async def intake(body: dict, user=Depends(current_user), db: AsyncSession = Depends(get_db)):
    db.add(Event(user_id=user.id, channel="intake", direction="in", status="saved", payload=json.dumps(body)))
    await db.commit()
    for row in await rows(db, user.id):
        if "intake" in row.channels.split(","): await send(db, row, "intake", body)
    return {"ok": True}

@router.post("/hooks/{uid}", dependencies=[Depends(RateLimiter(times=60, seconds=60))])
async def inbound(uid: int, body: dict, x_hello_token: str = Header(""), db: AsyncSession = Depends(get_db)):
    if not hmac.compare_digest(x_hello_token.encode(), token(uid).encode()): raise HTTPException(401, "Invalid token")
    channel = body.get("channel")
    if channel not in CHANNELS or len(json.dumps(body)) > 20000: raise HTTPException(422, "Invalid payload")
    db.add(Event(user_id=uid, channel=channel, direction="in", status="saved", payload=json.dumps(body)))
    await db.commit()
    return {"ok": True}
