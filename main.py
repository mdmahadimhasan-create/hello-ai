from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi_limiter import FastAPILimiter
from redis.asyncio import Redis
from app.core.config import settings
from app.core.database import engine, Base
from app.routes import auth, users, plans, subscriptions, receipts, admin, integrations

@asynccontextmanager
async def lifespan(app: FastAPI):
    redis = Redis.from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True)
    await redis.ping()
    await FastAPILimiter.init(redis)
    # Use Alembic migrations in production; create_all is useful for local bootstrap only.
    if settings.AUTO_CREATE_TABLES:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    app.state.redis = redis
    yield
    await redis.aclose()
    await engine.dispose()

app = FastAPI(title=settings.APP_NAME, version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
for router in (auth.router, users.router, plans.router, subscriptions.router, receipts.router, admin.router, integrations.router):
    app.include_router(router, prefix="/api")

@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok"}
