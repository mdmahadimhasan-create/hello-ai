from fastapi import APIRouter
router = APIRouter(tags=["plans"])
# Amounts are integer cents. Keep plan codes stable for the existing HTML frontend.
PLANS = [{'code': 'pro_monthly', 'name': 'Pro', 'kind': 'plan', 'price_cents': 5000, 'period_days': 30, 'credits': 2000}, {'code': 'pro_yearly', 'name': 'Pro yearly', 'kind': 'plan', 'price_cents': 50000, 'period_days': 365, 'credits': 2000}, {'code': 'max_monthly', 'name': 'Max', 'kind': 'plan', 'price_cents': 10000, 'period_days': 30, 'credits': 5000}, {'code': 'max_yearly', 'name': 'Max yearly', 'kind': 'plan', 'price_cents': 100000, 'period_days': 365, 'credits': 5000}, {'code': 'topup_500', 'name': '500 credits', 'kind': 'topup', 'price_cents': 1000, 'period_days': 0, 'credits': 500}, {'code': 'topup_2000', 'name': '2,000 credits', 'kind': 'topup', 'price_cents': 3500, 'period_days': 0, 'credits': 2000}]
@router.get("/plans")
async def plans():
    return {"plans": PLANS}
@router.get("/bank-accounts")
async def bank_accounts():
    # Replace with database-managed accounts before production.
    return {"bank_accounts": []}
