# IntelliDesk X — Production Deployment Guide

> **Status:** Deployment configuration files are prepared in this repository. No cloud services, domains, certificates, or store releases have been provisioned or deployed yet.

---

## 1. Architecture Overview

```mermaid
flowchart LR
  Web["React SPA (Vercel)"] -->|"HTTPS + Bearer JWT"| API["FastAPI API (Render / Docker)"]
  Mobile["Flutter App (Android / iOS)"] -->|"HTTPS + Bearer JWT"| API
  API --> DB["Managed PostgreSQL + pgvector"]
  API --> Redis["Managed Redis (Rate Limiting)"]
  API --> Resend["Resend REST API (OTP / Reset Emails)"]
  API --> LLM["OpenAI-Compatible LLM API (RAG)"]
  API --> Artifacts["Persistent Disk / Object Storage (ML Artifacts)"]
```

---

## 2. Required Hosting Services

| Component | Target Platform | Notes |
| :--- | :--- | :--- |
| React Frontend | Vercel (Root Directory: `frontend`) | Uses `frontend/vercel.json` for SPA rewrites & security headers. |
| FastAPI Backend | Render (Docker via `render.yaml` & `backend/Dockerfile`) | Runs non-root Uvicorn; fails closed on insecure prod env vars. |
| Database | Managed PostgreSQL with `pgvector` extension | Must support `CREATE EXTENSION IF NOT EXISTS vector;` and HNSW index. |
| Cache / Rate Limit | Managed Redis (`rediss://` recommended) | Required in production (`REDIS_URL`). |
| Transactional Email | Resend (verified sending domain) | Required when `EMAIL_VERIFICATION_ENABLED=true` and for password resets. |
| ML Artifacts | Render Persistent Disk or S3/GCS/R2 sync on boot | `ml/artifacts/*` is gitignored and NOT included in Git builds. |
| LLM Provider | OpenAI-compatible HTTPS API | Required for `POST /api/v1/rag/ask` and RAG portion of `/intelligence/analyze`. |

---

## 3. Required Environment Variables

> Never commit real secrets. Root `.env.example` contains safe placeholders for local development.

### Backend (Render)

| Variable | Required in Prod | Example / Notes |
| :--- | :--- | :--- |
| `ENVIRONMENT` | Yes | `production` (enables fail-closed checks, HSTS, disables `/docs` & `/openapi.json`) |
| `DEBUG` | Yes | `false` |
| `DATABASE_URL` | Yes | `postgresql+psycopg://<user>:<password>@<host>:5432/<db>?sslmode=require` (must not be default/SQLite/localhost) |
| `JWT_SECRET_KEY` | Yes | Cryptographically random secret, ≥32 bytes (e.g., `openssl rand -hex 32`) |
| `JWT_ALGORITHM` | Yes | `HS256` (only supported algorithm) |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | Optional | `30` |
| `FRONTEND_BASE_URL` | Yes | `https://app.yourdomain.com` (HTTPS, non-loopback; used in password reset links) |
| `CORS_ALLOWED_ORIGINS` | Yes | `https://app.yourdomain.com` (comma-separated or JSON array; HTTPS only, no `*`) |
| `RATE_LIMIT_ENABLED` | Yes | `true` (cannot be disabled in production) |
| `REDIS_URL` | Yes | `rediss://:<password>@<host>:6379/0` (`redis://` or `rediss://`) |
| `TRUSTED_PROXY_IPS` | Recommended | Exact IP/CIDR range(s) of Render's ingress/proxy; leave empty if unknown |
| `EMAIL_VERIFICATION_ENABLED` | Recommended | `true` (requires Resend vars below when `true`) |
| `RESEND_API_KEY` | Yes (when email on) | Resend API key |
| `RESEND_FROM_EMAIL` | Yes (when email on) | `"IntelliDesk X <noreply@yourdomain.com>"` (verified domain) |
| `RESEND_API_BASE_URL` | Optional | `https://api.resend.com` (HTTPS required in production) |
| `EMAIL_OTP_EXPIRE_MINUTES` | Optional | `10` |
| `EMAIL_OTP_MAX_ATTEMPTS` | Optional | `5` |
| `EMAIL_OTP_RESEND_COOLDOWN_SECONDS` | Optional | `30` |
| `PASSWORD_RESET_EXPIRE_MINUTES` | Optional | `30` |
| `PASSWORD_RESET_COOLDOWN_SECONDS` | Optional | `60` |
| `QUEUE_MODEL_PATH` | Yes (for ML) | `/var/data/ml/artifacts/queue_tfidf_linear_svc_balanced.joblib` |
| `PRIORITY_MODEL_PATH` | Yes (for ML) | `/var/data/ml/artifacts/priority_tfidf_linear_svc.joblib` |
| `RETRIEVAL_RECORDS_PATH` | Yes (for ML) | `/var/data/ml/artifacts/retrieval/retrieval_records.json` |
| `RETRIEVAL_EMBEDDINGS_PATH` | Yes (for ML) | `/var/data/ml/artifacts/retrieval/ticket_embeddings.npy` |
| `LLM_API_KEY` | For RAG | Provider API key |
| `LLM_BASE_URL` | Optional | `https://api.openai.com/v1` |
| `LLM_MODEL` | Optional | `gpt-4o-mini` |

### Frontend (Vercel)

| Variable | Required in Prod | Example / Notes |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | **Yes** | `https://api.yourdomain.com` (build fails if missing, HTTP, or loopback) |

### Mobile (Flutter `--dart-define`)

| Define | Required in Release | Example / Notes |
| :--- | :--- | :--- |
| `APP_ENV` | **Yes** | `production` |
| `API_BASE_URL` | **Yes** | `https://api.yourdomain.com` (non-HTTPS & loopback rejected in release/prod) |

---

## 4. Database Provisioning & Migrations

1. Provision a managed PostgreSQL instance (PostgreSQL 15+ recommended) with the `pgvector` extension available (e.g., Render PostgreSQL with pgvector, Supabase, Neon, or RDS).
2. Confirm TLS is enabled (`?sslmode=require`).
3. Confirm the migration chain ends at revision `0005_add_user_token_version`:
   - `0001_initial_schema` (`users`, `incidents`, `tickets`)
   - `0002_add_knowledge_chunks` (`vector` extension + `knowledge_chunks` + HNSW index)
   - `0003_add_email_verification_otps` (`users.is_email_verified`, `users.email_verified_at`, `email_verification_otps`)
   - `0004_add_password_reset_tokens` (`password_reset_tokens`)
   - `0005_add_user_token_version` (`users.token_version`)
4. Run migrations before serving traffic (`render.yaml` configures `preDeployCommand: alembic upgrade head`):
   ```bash
   cd backend
   alembic upgrade head
   alembic current
   ```

---

## 5. Redis Provisioning

1. Provision a managed Redis instance (Render Key Value / Redis, Upstash, Redis Cloud).
2. Set `REDIS_URL` to the TLS URL (`rediss://...`).
3. Verify connectivity; in production, if `REDIS_URL` is missing or unreachable, rate-limited endpoints fail closed with HTTP `503`.
4. Ensure `redis` is installed in the backend container (included in `backend/requirements.txt`).

---

## 6. Email Provider Setup (Resend)

1. Create a Resend account and add your sending domain.
2. Publish the required DNS records (SPF, DKIM, optional DMARC) until the domain status is **Verified**.
3. Create an API key scoped to sending emails.
4. Set `RESEND_API_KEY`, `RESEND_FROM_EMAIL`, and `EMAIL_VERIFICATION_ENABLED=true` on Render.
5. Set `FRONTEND_BASE_URL=https://app.yourdomain.com` so password reset links point to your production Vercel frontend.

---

## 7. Backend Deployment (Render)

1. Connect the repository to Render using `render.yaml` (or configure manually: Docker runtime, Dockerfile `./backend/Dockerfile`, context `./backend`, health check `/health`, pre-deploy `alembic upgrade head`).
2. Attach a persistent disk (or download step on startup) and populate the required ML artifacts under `/var/data/ml/artifacts`:
   - `queue_tfidf_linear_svc_balanced.joblib` (~6.7 MB)
   - `priority_tfidf_linear_svc.joblib` (~3.2 MB)
   - `retrieval/retrieval_records.json` (~14 MB, 14,000 train-split records, SHA-256: `44d82bae5f151b6cae179b4f7845cf6edaa9b34d1c472ab5b28051bbc973f065`)
   - `retrieval/ticket_embeddings.npy` (~21 MB, `14000×384` `float32` L2-normalized, SHA-256: `19e33c182607a661e4372e894c5ae4bb2729b248fd801e32c8010e69fe1d9013`)
   - `retrieval/metadata.json` (378 B, SHA-256: `b5e1866fbd0d7962832c5c994fc93c44d4fafac98007eba2cf2c3e4d9307dabb`)

   Example provisioning via Render persistent disk (`scp`/SSH) or object storage sync during startup:
   ```bash
   # Verify checksums after upload to /var/data/ml/artifacts/retrieval/
   sha256sum /var/data/ml/artifacts/retrieval/retrieval_records.json \
             /var/data/ml/artifacts/retrieval/ticket_embeddings.npy \
             /var/data/ml/artifacts/retrieval/metadata.json
   ```
   > **Missing-artifact isolation:** All ML services load lazily on first request. If retrieval artifacts are absent, `POST /api/v1/predictions/similar-tickets` returns HTTP `503` without affecting `/predictions/queue`, `/predictions/priority`, `/predictions/sentiment`, or core auth/ticket/incident routes.

   > **Regenerating from scratch:** Run `.venv/bin/python ml/retrieval/build_retrieval_index.py --batch-size 64` (never commit generated artifacts; `ml/artifacts/*` and `*.npy` remain gitignored).
3. Verify SHA-256 checksums of `.joblib` artifacts before deploying to production (because `joblib.load()` is pickle-based).
4. Set all `sync: false` environment variables in Render.
5. Size instance memory appropriately for PyTorch + HuggingFace transformer models (`distilbert` sentiment + `MiniLM` embeddings).

> **Note:** On Render's default `python:3.12-slim` build, consider installing CPU-only `torch` wheels to reduce Docker image size and build time.

> **Production vs. dev dependencies:** `backend/requirements.txt` contains runtime dependencies only; install `backend/requirements-dev.txt` for local/CI pytest runs.

### CI Docker Build & Smoke Verification Commands
Run these commands in CI or on any host with Docker installed:
```bash
# 1. Build production image (context: ./backend)
docker build -f backend/Dockerfile -t intellidesk-x-api:verify backend

# 2. Verify non-root user and absence of .env / test files / ML artifacts
docker run --rm intellidesk-x-api:verify sh -c \
  'id && ! test -f /app/.env && ! test -d /app/tests && ! test -f /app/requirements-dev.txt && python -c "import importlib.util; assert importlib.util.find_spec(\"pytest\") is None"'

# 3. Verify fail-closed startup without required production env vars (must exit non-zero)
docker run --rm -e ENVIRONMENT=production intellidesk-x-api:verify python -c "import app.main" && exit 1 || echo "Fail-closed OK"

# 4. Run with synthetic production env vars and verify /health + disabled /docs
docker run -d --name intellidesk-verify -p 127.0.0.1:8000:8000 \
  -e ENVIRONMENT=production \
  -e DEBUG=false \
  -e DATABASE_URL="postgresql+psycopg://app_user:placeholder@db.example.com:5432/intellidesk_x" \
  -e JWT_SECRET_KEY="$(openssl rand -hex 32)" \
  -e JWT_ALGORITHM=HS256 \
  -e FRONTEND_BASE_URL="https://app.example.com" \
  -e CORS_ALLOWED_ORIGINS="https://app.example.com" \
  -e RATE_LIMIT_ENABLED=true \
  -e REDIS_URL="rediss://redis.example.com:6379/0" \
  -e EMAIL_VERIFICATION_ENABLED=false \
  intellidesk-x-api:verify
sleep 3
curl -sf http://127.0.0.1:8000/health
test "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/docs)" = "404"
docker rm -f intellidesk-verify
```

---

## 8. Frontend Deployment (Vercel)

1. Import the repository in Vercel with **Root Directory** set to `frontend`.
2. Framework preset: **Vite** (`npm run build`, output directory `dist`).
3. Set `VITE_API_BASE_URL=https://api.yourdomain.com` in Vercel Production Environment Variables.
4. `frontend/vercel.json` handles:
   - SPA route rewrites (`/(.*) -> /index.html`) so refreshing `/verify-email`, `/forgot-password`, or `/reset-password?token=...` works directly.
   - HTTP security headers: `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, and `Content-Security-Policy` with `frame-ancestors 'none'`.
5. **CSP intersection note:** `vercel.json` sets `connect-src 'self' https:` (to avoid hardcoding a placeholder domain), while the Vite build injects `<meta http-equiv="Content-Security-Policy">` with `connect-src 'self' <exact-VITE_API_BASE_URL-origin>`. Browsers enforce the strictest intersection of both policies. Optionally replace `https:` in `vercel.json` with your exact API origin after domain assignment.

---

## 9. Mobile Release Readiness (Android & iOS)

### Current App Identifiers (Action Required)
- Android (`applicationId`): `com.intellideskx.intellidesk_x`
- iOS (`PRODUCT_BUNDLE_IDENTIFIER`): `com.intellideskx.intellideskx`

Align these identifiers (and replace with your final reverse-domain ID) before publishing to Google Play / Apple App Store.

### Android Release Signing
- `mobile/android/app/build.gradle.kts` no longer falls back to debug signing for `release` builds; it **fails closed** with a `GradleException` if signing credentials are missing or the keystore file does not exist.
- Debug builds (`flutter build apk --debug`) continue working without release credentials.
- Supply credentials via either untracked `mobile/android/key.properties` (see `mobile/android/key.properties.example`) or CI environment variables (`ANDROID_KEYSTORE_PATH`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`).
- **Keystore generation & backup (run locally outside the repository, never commit):**
  ```bash
  keytool -genkey -v \
    -keystore ~/secure-keys/intellidesk-x-upload.jks \
    -keyalg RSA -keysize 2048 -validity 10000 -alias upload
  ```
  - Store the keystore and passwords in a password manager + encrypted offline backup (losing the upload key requires a Play App Signing reset).
  - Enroll in **Google Play App Signing** so Play manages the final distribution key.
- Build command (once signing is configured):
  ```bash
  cd mobile
  flutter build appbundle --release \
    --dart-define=APP_ENV=production \
    --dart-define=API_BASE_URL=https://api.yourdomain.com
  ```

### iOS Release Signing
- Requires an Apple Developer Program account, App ID matching the final `PRODUCT_BUNDLE_IDENTIFIER`, distribution certificate, and provisioning profile configured in Xcode (or CI via App Store Connect API keys).
- App Transport Security (ATS) remains enabled by default in `ios/Runner/Info.plist`.
- Build command (once signing is configured):
  ```bash
  cd mobile
  flutter build ipa --release \
    --dart-define=APP_ENV=production \
    --dart-define=API_BASE_URL=https://api.yourdomain.com
  ```

### Deep Links (Optional Follow-Up)
- Publish `/.well-known/assetlinks.json` (Android) and `/.well-known/apple-app-site-association` (iOS) on `https://app.yourdomain.com` to have email reset links open directly inside the mobile app.

---

## 10. DNS, HTTPS & Health-Check Verification

1. Point `app.yourdomain.com` to Vercel and `api.yourdomain.com` to Render with automatic TLS certificates enabled.
2. Verify backend health and security posture:
   ```bash
   curl -i https://api.yourdomain.com/health
   # Expect: HTTP 200 {"status":"healthy"} + X-Content-Type-Options, X-Frame-Options, Referrer-Policy, Strict-Transport-Security

   curl -i https://api.yourdomain.com/docs
   # Expect: HTTP 404 in production
   ```
3. Verify frontend headers and direct SPA route reload:
   ```bash
   curl -I https://app.yourdomain.com/verify-email
   # Expect: HTTP 200 + CSP (with frame-ancestors 'none'), HSTS, X-Frame-Options: DENY, X-Content-Type-Options: nosniff
   ```
4. Smoke-test end-to-end flows: register → receive OTP email → verify → login → forgot password → reset link → verify old JWT is rejected (`401`).

---

## 11. Rollback Considerations

- **Frontend (Vercel):** Instant rollback to a previous deployment from the Vercel dashboard.
- **Backend (Render):** Redeploy the prior commit/image; keep migrations backward-compatible where possible.
- **Database migrations:** Take a managed PostgreSQL snapshot before running `alembic upgrade head`. All current migrations implement `downgrade()`, though downgrading `0003`/`0004`/`0005` drops verification/reset/`token_version` columns and invalidates in-flight OTPs/reset tokens.
- **JWT secret rotation:** Changing `JWT_SECRET_KEY` immediately invalidates all active user sessions (plan a maintenance window or dual-key grace period if needed).

---

## 12. Readiness Checklist

### Completed in Repository
- [x] Fail-closed production configuration validation (`backend/app/core/config.py`)
- [x] RBAC protection on `/predictions/*`, `/rag/ask`, `/intelligence/analyze`
- [x] JWT revocation via `users.token_version` (migration `0005`)
- [x] Redis-backed rate limiter with trusted-proxy IP resolution
- [x] Production `backend/Dockerfile`, `backend/.dockerignore`, and `render.yaml`
- [x] `frontend/vercel.json` (SPA rewrites + HTTP security headers) & build-time strict CSP
- [x] Android release `INTERNET` permission, `usesCleartextTraffic="false"`, `allowBackup="false"`
- [x] Mobile HTTPS enforcement & release-mode exception log suppression

### Requires External Cloud Accounts / Credentials / Manual Action
- [ ] Provision managed PostgreSQL with `pgvector` and Redis (`rediss://`)
- [ ] Configure Resend account, verified domain, DNS records, and API key
- [ ] Upload all ML artifacts (including recovered `ticket_embeddings.npy`) to Render persistent storage / object storage and verify SHA-256 checksums
- [ ] Set real production env vars in Render & Vercel dashboards
- [ ] Configure DNS records for custom domains & HTTPS
- [ ] Align Android/iOS bundle identifiers & configure release signing keystores/certificates
- [ ] Build & test Docker image in CI or a host with Docker installed
- [ ] Set up automated cleanup for expired `email_verification_otps` / `password_reset_tokens` rows
- [ ] Add CI security scanning (`pip-audit`, `npm audit`, `dart pub outdated`)
