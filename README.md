# HELLO AI FastAPI Backend

A modular async FastAPI starter designed to connect to `hello_ai_marketing_app.html`.

## Quick start

1. Python 3.12+, PostgreSQL 16 and Redis 7 required.
2. `cp .env.example .env` and replace every placeholder. Generate `SECRET_KEY` with `openssl rand -hex 32`.
3. Configure a Google OAuth Web Client ID and add the exact frontend origin to its authorized origins.
4. `python -m venv .venv && source .venv/bin/activate` (Windows: `.venv\\Scripts\\activate`).
5. `pip install -r requirements.txt`
6. Run migrations (after creating an Alembic migration environment): `alembic upgrade head`.
7. `uvicorn app.main:app --reload`.

Local-only shortcut: set `AUTO_CREATE_TABLES=true` to create tables on startup. Do not use this in production.

## API

- `POST /api/auth/register` `{email,password,name?}`
- `POST /api/auth/login` `{email,password}`
- `POST /api/auth/google` `{id_token,device_fingerprint?}`
- `POST /api/auth/refresh` `{refresh_token}` (rotates and revokes previous refresh session)
- `POST /api/auth/logout` `{refresh_token}`
- `POST /api/auth/password/set` `{password,current_password?}`
- `GET /api/me`, `GET /api/plans`, `GET /api/bank-accounts`
- `POST /api/subscriptions` `{plan_code}`
- `GET /api/subscriptions/me`, `GET /api/receipts/me`
- `POST /api/subscriptions/{id}/receipt` multipart `file,amount,reference,transfer_date`
- Admin: `GET /api/admin/users`, `PATCH /api/admin/users/{id}/role`,
  `PATCH /api/admin/users/{id}/block`, `GET /api/admin/receipts`,
  `PATCH /api/admin/receipts/{id}`.

Interactive API docs: `/docs`.

## Existing HTML integration

In the HTML, set `CONFIG.API_BASE` to `http://localhost:8000/api` (or your deployed API base).
The supplied frontend's password verification currently sends only `{password}` to
`/auth/password/verify`; the secure backend requires `{email,password}`. Update that
frontend request to include the signed-in user's email, or change the UI to use `/auth/login`.
The frontend also expects a single `access_token` and stores it in sessionStorage. This
starter returns a refresh token too; for production, keep refresh tokens in Secure,
HttpOnly, SameSite cookies (and add CSRF protection) rather than browser storage.
The Google callback returns tokens in JSON for initial integration; a cookie-based
BFF flow is preferable for a high-security browser deployment.

## Security notes before production

- This is a production-oriented starter, not a security certification. Perform threat
  modelling, dependency scanning, penetration testing, backups and monitoring.
- Run Alembic migrations; do not use `create_all` in production.
- Put the API behind TLS termination and a trusted reverse proxy. Configure proxy-aware
  client IP handling for rate limits.
- Configure exact CORS origins; never use `*` with credentials.
- Uploads are stored outside public webroot. Add malware scanning, private object storage,
  retention/deletion policy and authenticated download endpoints.
- `ai_receipt_check` is deliberately a queued placeholder. Connect OCR/AI via a background
  worker and keep human finance approval authoritative.
- Review plan prices/credit grants, tax/currency rules and billing entitlements before launch.
- Credit consumption must be called by each metered AI/business operation; wrap balance
  checks and ledger writes in a DB transaction with row locking/idempotency in production.
- Add email verification, password-reset flow, MFA, audit logs, lockout policy and tests.
- For refresh tokens in browser apps, use HttpOnly cookies and CSRF protection. Current
  JSON refresh endpoint is intended as an API starter pattern.
- Never commit `.env`, real credentials, payment account details or user receipt files.

## Plan mapping

The existing HTML has hub tiers at $10/$30/$100, plus marketing plans at $325/month
and $3,705/year. Those marketing prices were retained to avoid silently changing the UI.
Change `app/routes/plans.py` after confirming your actual product pricing and currency.
