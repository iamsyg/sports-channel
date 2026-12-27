# Krikbuzz Live — Architecture

Krikbuzz Live is a **modular monolith** designed for correctness, low-latency real-time delivery, and straightforward single-server deployment. PostgreSQL is the single source of truth for all persistent match, user, prediction, and chat state.

---

## 1. System Architecture Diagram

```mermaid
flowchart LR
    subgraph Client["Frontend (React + Vite + Tailwind + TanStack Query)"]
        UI["Pages: Home (News), Matches, Match Centre, Leaderboard, Admin"]
        API_CLIENT["Central API Client (fetch + Bearer JWT)"]
        WS_CLIENT["useMatchLive Hook (native WebSocket + reconnect)"]
    end

    subgraph Backend["Backend (FastAPI Modular Monolith)"]
        MW["Middleware: CORS + X-Request-ID + Structured JSON Logging"]
        AUTH["Auth & RBAC (Argon2id + JWT + DB role lookup)"]
        REST["REST Routers (/api/health, /api/auth, /api/matches, /api/leaderboard)"]
        WS_EP["WebSocket Endpoint (/ws?matchId=...&since=...)"]
        CM["LiveConnectionManager (match-scoped registry + bounded replay buffers)"]
        SIM["Demo Ball Simulator (in-process async loop)"]
        CW["BallCommentaryWorker (in-process async worker)"]
        GROQ_W["GroqClient (HTTPX, timeout, retries, status propagation)"]
    end

    subgraph Infra["External Services"]
        PG[("PostgreSQL (Source of Truth)")]
        REDIS[("Redis (Chat Rate Limiter)")]
        GROQ["Groq API (Chat Completions)"]
    end

    UI --> API_CLIENT
    UI --> WS_CLIENT
    API_CLIENT -- "HTTP/JSON + Bearer JWT" --> MW
    WS_CLIENT -- "WS + replay cursor" --> WS_EP
    MW --> AUTH
    MW --> REST
    REST --> PG
    REST --> REDIS
    REST --> GROQ_W
    REST --> CM
    WS_EP --> PG
    WS_EP --> CM
    SIM --> PG
    SIM --> CM
    SIM --> CW
    CW --> PG
    CW --> GROQ_W
    CW --> CM
    GROQ_W -- "HTTPS JSON" --> GROQ
```

### Key Runtime Flows
1. **Ball Delivery & Replay (gap-free):**
   - `DemoSimulator` (or ball write API) commits a `Ball` row to PostgreSQL with a monotonically increasing **match-scoped** `seq` before broadcasting.
   - `LiveConnectionManager` fans out the committed event to all connected match WebSockets (with a 5s send timeout and bounded per-client replay buffer).
   - On reconnect, the client sends `since=<lastProcessedSeq>`. The server loads `seq > since` from PostgreSQL, buffers live events arriving during replay, flushes them in order without duplicates or gaps, and transitions seamlessly to live delivery.
2. **Async AI Commentary:**
   - Ball persistence writes a `pending` row in `ball_commentaries`.
   - `BallCommentaryWorker` claims rows out-of-band so Groq latency or outages **never block** live scoreboard updates.
   - Failures store `error_message` and `error_status_code` (`0011_commentary_error`) and broadcast the failed status to connected clients.
3. **Chat Pipeline:**
   - Request authenticated via `get_current_user` → Redis rate limit checked (`429` with `Retry-After`) → Groq moderation checked (`422` if rejected, `503` with upstream LLM error/status if Groq fails) → persisted to PostgreSQL → broadcast via WebSocket.
4. **Ask the Match:**
   - `ask_match_data_service.py` computes deterministic SQL facts first.
   - `ask_match_answer_service.py` asks Groq to phrase an answer using only those facts and validates every numeric token in the output against retrieved facts.
5. **Authentication & Admin Authorization:**
   - Passwords are stored as Argon2id hashes.
   - Protected routes reload `User` from PostgreSQL on each request (`get_current_user`) so deactivated accounts or stale/forged JWT `role` claims cannot bypass server-side RBAC (`require_admin`).
   - Pause/resume (`PATCH /api/matches/{id}/pause`) and simulate (`POST /api/matches/{id}/simulate`) are strictly admin-only on both backend and frontend.

---

## 2. Data Model

All tables are defined in `backend/app/models/` and managed through **11 Alembic migrations** (`0001_foundation` through `0011_commentary_error`).

```mermaid
erDiagram
    USERS ||--o{ PREDICTIONS : submits
    USERS ||--o{ CHAT_MESSAGES : sends
    MATCHES ||--o{ INNINGS : contains
    MATCHES ||--o{ BALLS : records
    MATCHES ||--o{ PREDICTIONS : receives
    MATCHES ||--o{ CHAT_MESSAGES : hosts
    INNINGS ||--o{ BALLS : includes
    BALLS ||--o| BALL_COMMENTARIES : has

    USERS {
        uuid id PK
        string email UK
        string display_name
        string password_hash
        string role "CHECK IN ('fan','admin')"
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    MATCHES {
        uuid id PK
        string title
        string team_a
        string team_b
        string status "scheduled | live | completed"
        int overs_per_innings
        int current_innings_number "NULL | 1 | 2"
        boolean is_paused
        timestamptz created_at
        timestamptz updated_at
    }

    INNINGS {
        uuid id PK
        uuid match_id FK
        int cycle_number
        int innings_number "1 | 2"
        string batting_team
        string bowling_team
        int runs
        int wickets "0..10"
        int legal_balls
        boolean is_completed
    }

    BALLS {
        uuid id PK
        uuid match_id FK
        uuid innings_id FK
        int seq "UNIQUE(match_id, seq) monotonic across innings"
        int over_number
        int ball_in_over
        int runs_off_bat "0..6"
        int extra_runs
        string extra_type "wide | no_ball | bye | leg_bye"
        boolean is_legal
        boolean is_wicket
        string wicket_type
        string batter_name
        string bowler_name
        text commentary
        timestamptz created_at
    }

    BALL_COMMENTARIES {
        uuid id PK
        uuid match_id FK
        int ball_seq FK
        string status "pending | generating | complete | failed"
        text text
        text error_message
        int error_status_code
        timestamptz generated_at
        timestamptz created_at
    }

    PREDICTIONS {
        uuid id PK
        uuid user_id FK
        uuid match_id FK
        int cycle_number
        int innings "1 | 2"
        int over
        string bucket "0-5 | 6-10 | 11+"
        int actual_runs
        string actual_bucket
        int points "0 | 3 | 10"
        timestamptz scored_at
    }

    CHAT_MESSAGES {
        uuid id PK
        uuid match_id FK
        uuid user_id FK
        text text "trimmed length 1..1000"
        timestamptz created_at
    }
```

### Key Schema Invariants
- **`balls.seq` is match-scoped and strictly monotonic across innings** (`UNIQUE (match_id, seq)`). Innings are separated by `innings_id` (and `over_number`/`ball_in_over`), while WebSocket replay uses a single unbroken `seq > since` cursor even across innings transitions.
- **Append-only `balls` and `chat_messages`:** Only `created_at` is stored (no mutation timestamp).
- **Predictions uniqueness:** `UNIQUE (user_id, match_id, cycle_number, innings, over)` prevents duplicate picks for the same over under concurrent requests.
- **Consistent scored outcomes:** Check constraint ensures `scored_at`, `actual_runs`, `actual_bucket`, and `points` are either all `NULL` or all populated.
- **Commentary status integrity:** Check constraint guarantees `text IS NOT NULL` if and only if `status = 'complete'`.
- **Portable enums:** Implemented as `VARCHAR` + `CHECK` constraints rather than PostgreSQL native `ENUM` types so migrations and downgrades remain simple and safe.

### Migration Sequence
`0001_foundation` → `0002_user_role_fan` → `0003_demo_match_cycles` → `0004_predictions` → `0005_prediction_over_locking` → `0006_prediction_scoring` → `0007_chat_messages` → `0008_ball_commentary` → `0009_match_pause` → `0010_runtime_indexes` → `0011_commentary_error`.

---

## 3. Design Trade-offs & Scaling Path

| Decision | Benefit | Trade-off / Limitation | What Changes at Larger Scale |
| --- | --- | --- | --- |
| **Modular monolith (no microservices)** | Simple local dev, shared DB transactions, zero network hops between modules | Single deployable unit and shared process resources | Split out simulator/AI workers or read APIs only when load justifies it |
| **Native WebSockets (no Socket.IO)** | Lightweight protocol, direct browser API, full control over replay/close codes | No built-in multi-node fan-out | Add Redis Pub/Sub (or NATS) to broadcast events across multiple backend instances |
| **In-memory socket registry, simulator & metrics** | Zero extra broker needed for single-server demo | Running multiple Uvicorn workers causes split registries, duplicate simulators, and process-local `/api/health/metrics` | Coordinate simulator via leader lock/separate worker; aggregate metrics in Prometheus/OpenTelemetry |
| **PostgreSQL as source of truth (no Kafka/MongoDB)** | Strong ACID guarantees, unique constraints prevent duplicate `seq` and predictions, simple ops | DB read load scales with reconnect storms | Add read replicas, caching for scoreboard/history, and bounded replay windows |
| **Direct Groq HTTPX client (no LangChain)** | Small dependency footprint, explicit timeouts/retries, predictable JSON schemas, clear error/status propagation | Less abstraction if swapping across many LLM providers | Add a small provider interface if supporting multiple LLM vendors |
| **Reloading `User` from DB on every protected request** | Immediate effect for account deactivation and role changes; immune to stale/forged JWT `role` claims | One indexed PK lookup per protected HTTP call | Cache user status briefly in Redis with explicit invalidation on role/active updates |
| **`sessionStorage` for JWT on frontend** | Matches `{ token, user }` JSON contract and clears on tab close | Readable by same-origin JS if an XSS bug exists | Migrate to `HttpOnly; Secure; SameSite` cookies with CSRF protection for high-security deployments |
| **Curated local sports news on Home** | Zero external API keys or rate limits; instant offline/demo load | Static sample articles instead of live feed | Back `/api/news` with a cached sports RSS/API fetcher |
| **Upstream LLM errors mapped to HTTP `503` with upstream status in `detail`** | Prevents Groq's `401` from triggering the frontend's auth-logout `401` handler while still showing the exact issue + status code | Clients inspect `detail` for the upstream provider code | Optionally add a structured `{ detail, upstream_status_code }` error envelope |
| **Bounded WS buffers (512 ball, 256 chat/commentary) & 5s send timeout** | Protects memory and prevents one slow reader from blocking a match broadcast | Very slow clients are disconnected with code `1013` and must reconnect via replay | Tune thresholds using production traffic telemetry |
