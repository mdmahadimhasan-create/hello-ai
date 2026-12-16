from datetime import date
from pydantic import BaseModel, Field
class SubscriptionCreate(BaseModel):
    plan_code: str = Field(min_length=2, max_length=80, pattern=r"^[a-z0-9_]+$")
class ReceiptReview(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    note: str | None = Field(default=None, max_length=1000)
class RoleUpdate(BaseModel):
    role: str = Field(pattern="^(user|viewer|support|finance|super_admin)$")
class BlockUpdate(BaseModel):
    blocked: bool
