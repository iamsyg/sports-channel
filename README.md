# Krikbuzz Live

Krikbuzz Live is a mobile-first, real-time cricket match centre built with **FastAPI + PostgreSQL + Redis** on the backend and **React + Vite + Tailwind CSS + TanStack Query + native WebSockets** on the frontend. It features a continuous demo match simulator, gap-free WebSocket ball replay, over-based predictions & leaderboard, rate-limited & AI-moderated fan chat, asynchronous AI ball commentary, grounded "Ask the Match" Q&A, sports news home hub, and admin simulation controls.

> See [ARCHITECTURE.md](./ARCHITECTURE.md) for the system diagram, data model, and engineering trade-offs.

---

## Tech Stack & Tools

- **Frontend:** React, Vite, TypeScript, Tailwind CSS, React Router, TanStack Query, native WebSocket API
- **Backend:** Python 3.13, FastAPI, SQLAlchemy, Alembic, Pydantic (`pydantic-settings`), Uvicorn, HTTPX, PyJWT, `argon2-cffi`
- **Data & Infra:** PostgreSQL (`psycopg` v3), Redis (`redis-py`)
- **AI:** Groq API (`openai/gpt-oss-20b` via direct HTTPX — no LangChain)
- **Testing & Lint:** Pytest, Ruff, Node `--test`, ESLint, Prettier

## API & WebSocket Endpoints

| Method | Endpoint | Auth | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/health` | Public | Exact liveness response `{"status":"ok"}` |
| `GET` | `/api/health/metrics` | Public | Process-local runtime counters & timings |
| `POST` | `/api/auth/signup` | Public | Register fan account (`role = "fan"` server-side) |
| `POST` | `/api/auth/login` | Public | Authenticate and issue expiring JWT (`{token, user}`) |
| `GET` | `/api/auth/me` | Bearer | Current authenticated user profile |
| `GET` | `/api/auth/admin/check` | Admin | Verify admin RBAC enforcement |
| `GET` | `/api/matches` | Public | List matches |
| `GET` | `/api/matches/{match_id}` | Public | Match detail summary |
| `GET` | `/api/matches/{match_id}/scoreboard` | Public | Authoritative innings scoreboard |
| `GET` | `/api/matches/{match_id}/balls` | Public | Ball history (supports replay cursor) |
| `PATCH` | `/api/matches/{match_id}/pause` | Admin | Pause or resume the demo match |
| `POST` | `/api/matches/{match_id}/simulate` | Admin | Ensure demo ball simulation is running |
| `GET` | `/api/matches/{match_id}/predictions/window` | Public | Current open over prediction window |
| `POST` | `/api/matches/{match_id}/predictions` | Bearer | Submit over prediction |
| `GET` | `/api/matches/{match_id}/predictions/me` | Bearer | Current user's predictions for a match |
| `GET` | `/api/matches/{match_id}/leaderboard` | Public | Scored prediction leaderboard |
| `GET` | `/api/matches/{match_id}/chat` | Public | Recent fan chat history |
| `POST` | `/api/matches/{match_id}/chat` | Bearer | Submit rate-limited, Groq-moderated chat message |
| `POST` | `/api/matches/{match_id}/ask/data` | Public | Deterministic SQL facts for a match question |
| `POST` | `/api/matches/{match_id}/ask` | Public | Grounded Groq answer validated against match facts |
| `WS` | `/ws?matchId={match_id}&since={seq}` | Public | Gap-free replay & live delivery (balls, commentary, chat) |

---

## Local Setup

### Prerequisites
- **Python 3.12+**
- **Node.js 20+** and `npm`
- **PostgreSQL 16+**
- **Redis 7+** (required for server-side chat rate limiting)

### 1. Start PostgreSQL & Redis (Docker example)
```powershell
docker run --name krikbuzz-postgres `
  -e POSTGRES_USER=postgres `
  -e POSTGRES_PASSWORD=postgres `
  -e POSTGRES_DB=krikbuzz `
  -p 5432:5432 `
  -d postgres:16

docker run --name krikbuzz-redis `
  -p 6379:6379 `
  -d redis:7
```

### 2. Configure & Run Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

Copy-Item .env.example .env
# Edit .env with your PostgreSQL URL, Redis URL, strong JWT_SECRET_KEY, and optional GROQ_API_KEY

alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

> **Windows timezone note:** If PostgreSQL fails with `FATAL: invalid value for parameter "TimeZone": "Asia/Calcutta"`, set `$env:PGTZ = "UTC"` before running `alembic`/`uvicorn`, or append `?options=-c%20timezone%3DUTC` to `DATABASE_URL`.

### 3. Configure & Run Frontend
```powershell
cd frontend
npm ci
Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173`. API Swagger docs are available at `http://localhost:8000/docs`.

---

## Environment Variables (`.env.example`)

Templates live at [`backend/.env.example`](./backend/.env.example) and [`frontend/.env.example`](./frontend/.env.example). Never commit `.env` files or real secrets.

### Backend (`backend/.env.example`)

| Variable | Default / Example | Required | Purpose |
| --- | --- | --- | --- |
| `APP_NAME` | `Krikbuzz Live` | No | Service name used in logs and OpenAPI metadata |
| `APP_ENV` | `development` | No | Environment label |
| `LOG_LEVEL` | `INFO` | No | Structured JSON log level (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`) |
| `CORS_ORIGINS` | `http://localhost:5173` | No | Comma-separated or JSON array of allowed frontend origins |
| `DATABASE_URL` | `postgresql+psycopg://postgres:postgres@localhost:5432/krikbuzz` | **Yes** | SQLAlchemy PostgreSQL connection URL |
| `REDIS_URL` | `redis://localhost:6379/0` | Yes (chat) | Redis URL backing chat rate limiting |
| `GROQ_API_KEY` | `replace-with-your-groq-api-key` | Optional* | Groq API key for AI moderation, ball commentary, and Ask Match |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | No | Groq model name |
| `GROQ_TIMEOUT_SECONDS` | `5` | No | Bounded HTTP timeout for Groq calls |
| `GROQ_MAX_RETRIES` | `1` | No | Retry count for transient network/5xx errors |
| `JWT_SECRET_KEY` | `replace-with-a-strong-random-secret-key-at-least-32-chars` | **Yes** | Signing secret for JWT access tokens (min 16 chars; 32+ recommended) |
| `JWT_ALGORITHM` | `HS256` | No | JWT signing algorithm |
| `JWT_EXPIRE_MINUTES` | `60` | No | Access token lifetime in minutes |

\* The server starts without a valid Groq key; when an AI feature is called and Groq fails, the backend returns/records the real error message and upstream HTTP status code so the frontend surfaces it clearly.

### Frontend (`frontend/.env.example`)

| Variable | Default / Example | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Backend HTTP origin (also used to derive `ws://` / `wss://` `/ws` URL) |

---

## Test Logins

No default passwords or seeded credentials are committed in source control. Create local test accounts with the two flows below:

### Fan account (public signup)
- Open `http://localhost:5173/signup`, **or** call:
  ```powershell
  Invoke-RestMethod -Method Post `
    -Uri "http://localhost:8000/api/auth/signup" `
    -ContentType "application/json" `
    -Body '{"name":"Demo Fan","email":"fan@example.com","password":"StrongFanPassword123!"}'
  ```
- Public signup **always** assigns `role = "fan"` server-side (any client-supplied `role` is ignored).

### Admin account (bootstrap CLI — no public admin signup)
```powershell
cd backend
$env:ADMIN_EMAIL = "admin@example.com"
$env:ADMIN_NAME = "Site Admin"
$env:ADMIN_PASSWORD = "StrongAdminPassword123!"
.\.venv\Scripts\python.exe -m app.cli.create_admin
```
- Add `--promote` to explicitly elevate an existing `fan` account matching `ADMIN_EMAIL`.
- Sign in at `http://localhost:5173/login`; the **Admin** link in the navbar and the pause/resume/simulation controls on demo matches are only shown to admins and are enforced server-side via `Depends(require_admin)`.

---

## Feature Status

| Phase | ID | Feature | Status |
| --- | --- | --- | --- |
| 1 — Foundation | `00` | Project Foundation | Implemented & accepted |
| 1 — Foundation | `01` | Health API (`GET /api/health`) | Implemented & accepted |
| 1 — Foundation | `02` | Database Foundation & Alembic (`0001`) | Implemented & accepted |
| 2 — Auth & Match Base | `03` | User Signup (`POST /api/auth/signup`, Argon2id) | Implemented & accepted |
| 2 — Auth & Match Base | `04` | User Login & Bearer Auth (`POST /api/auth/login`, `GET /api/auth/me`) | Implemented & accepted |
| 2 — Auth & Match Base | `05` | Role Enforcement (`fan`/`admin` RBAC, `create_admin` CLI) | Implemented (review pending) |
| 2 — Auth & Match Base | `06` | Match List and Detail | Implemented (review pending) |
| 2 — Auth & Match Base | `07` | Cricket Scoring Domain | Implemented (review pending) |
| 3 — Live Match Engine | `08` | Ball Write and History | Implemented (review pending) |
| 3 — Live Match Engine | `09` | Scoreboard API | Implemented (review pending) |
| 3 — Live Match Engine | `10` | Ball Simulator (demo match cycles) | Implemented (review pending) |
| 3 — Live Match Engine | `11` | WebSocket Live Delivery (`/ws`) | Implemented (review pending) |
| 3 — Live Match Engine | `12` | WebSocket Reconnect and Replay (`since` cursor) | Implemented (review pending) |
| 3 — Live Match Engine | `13` | Live Scoreboard UI | Implemented (review pending) |
| 4 — Predictions | `14` | Prediction Model and API | Implemented (review pending) |
| 4 — Predictions | `15` | Prediction Locking (over-based) | Implemented (review pending) |
| 4 — Predictions | `16` | Prediction Scoring and Leaderboard | Implemented (review pending) |
| 5 — Fan Chat | `17` | Chat Persistence API | Implemented (review pending) |
| 5 — Fan Chat | `18` | Chat WebSocket | Implemented (review pending) |
| 5 — Fan Chat | `19` | Chat Rate Limiter (Redis) | Implemented (review pending) |
| 5 — Fan Chat | `20` | AI Chat Moderation (Groq) | Implemented (review pending) |
| 6 — AI Intelligence | `21` | AI Commentary (async worker, Groq) | Implemented (review pending) |
| 6 — AI Intelligence | `22` | Ask Match Data Queries (deterministic SQL) | Implemented (review pending) |
| 6 — AI Intelligence | `23` | Ask Match Groq Answer (grounded) | Implemented (review pending) |
| 7 — Admin & Hardening | `24` | Admin Simulation API (admin-only pause/resume/simulate) | Implemented (review pending) |
| 7 — Admin & Hardening | `25` | Hardening, Observability & 50-Client Load Script | Implemented (deployed 50-client run pending URL) |
| Post-roadmap polish | — | Explicit LLM error + HTTP status reporting across Ask Match, Chat Moderation & AI Commentary (`0011_commentary_error`) | Implemented |
| Post-roadmap polish | — | Organized 2-column Match Centre UI, status filters, and Home Sports News Hub | Implemented |

---

## Testing & Verification

### Backend
```powershell
cd backend
.\.venv\Scripts\ruff.exe check app tests scripts
.\.venv\Scripts\pytest.exe
```

### Frontend
```powershell
cd frontend
npm test
npm run lint
npm run build
```

### 50-Client Live WebSocket Evaluation
Run against a deployed origin while a live match is actively producing deliveries:
```powershell
cd backend
.\.venv\Scripts\python.exe scripts/evaluate_live_50.py `
  --base-url https://your-deployment.example `
  --match-id YOUR_MATCH_UUID
```

---

## AI Usage Log

### Runtime AI (in-app Groq integration)
All runtime LLM calls go through the direct HTTPX wrapper [`backend/app/services/groq_client.py`](./backend/app/services/groq_client.py) with structured JSON outputs, finite timeouts, bounded retries, latency metrics, and explicit error/status-code propagation (no LangChain).

| Feature | Module | How AI Is Used | Guardrails |
| --- | --- | --- | --- |
| **Chat Moderation** | `app/services/chat_moderation.py` | Classifies chat messages before persistence & broadcast | Strict JSON schema; prompt-injection hardened; fails closed (`503` with upstream status code) if Groq is unavailable |
| **AI Ball Commentary** | `app/services/ball_commentary_service.py` + `ball_commentary_worker.py` | Generates concise factual 1-sentence commentary asynchronously after a ball is persisted | Never blocks live ball delivery; persists `error_message` and `error_status_code` on failure (`0011_commentary_error`) |
| **Ask the Match** | `app/services/ask_match_answer_service.py` | Phrases a concise answer strictly from deterministic SQL-retrieved facts (`ask_match_data_service.py`) | Numeric-claim validator rejects any number not present in retrieved match facts; surfaces Groq error + status code on failure |

### Development AI (coding agents)
- The repository was built incrementally feature-by-feature (`00`–`25`) using coding agents (Antigravity / Codex) following `krikbuzz_build_roadmap/AGENT_INSTRUCTIONS.md` and per-feature `TASK.md` / `decision.md` records.
- Agents were used for scaffolding, implementation, migrations, automated test suites, code review, UI layout improvements, and documentation.
- Human review and acceptance were tracked in each feature's `decision.md` (`00`–`04` marked Accepted; `05`–`25` implemented and awaiting/under review).
- No fabricated metrics or test results were recorded; deployed 50-client evaluation remains explicitly pending a live deployment URL.

---

## Deployment Notes
- Run `alembic upgrade head` as a release step before starting `uvicorn app.main:app --host 0.0.0.0 --port 8000`.
- Build frontend with `npm ci && npm run build` with `VITE_API_BASE_URL` pointing to the public backend origin.
- Configure the reverse proxy to forward WebSocket upgrades on `/ws` and preserve `X-Request-ID`.
- See [ARCHITECTURE.md](./ARCHITECTURE.md) for single-process vs. multi-worker scaling notes.
