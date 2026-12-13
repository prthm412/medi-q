<h1 align="center">Medi-Q</h1>

<p align="center"><b>Real-time clinic queue and multi-doctor schedule optimization</b></p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white">
  <img alt="C++" src="https://img.shields.io/badge/C%2B%2B-pybind11-00599C?logo=cplusplus&logoColor=white">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white">
  <img alt="Redis" src="https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white">
  <img alt="React" src="https://img.shields.io/badge/React-TypeScript-61DAFB?logo=react&logoColor=black">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white">
  <img alt="AWS" src="https://img.shields.io/badge/AWS-EC2-FF9900?logo=amazonaws&logoColor=white">
  <img alt="Tests" src="https://img.shields.io/badge/tests-111%20passing-brightgreen">
  <img alt="Coverage" src="https://img.shields.io/badge/coverage-91%25-brightgreen">
</p>

<p align="center">
  <a href="https://mediq.prathmeshmathur.com/demo"><b>Live guided demo</b></a> |
  <a href="https://mediq.prathmeshmathur.com">Open the app</a>
</p>

## Overview

Small clinics usually run queues first come, first served. Patients cannot see how long they will wait, and urgent cases sit behind routine ones.

Medi-Q addresses both problems:

- **A C++ scheduler** assigns patients to doctors by urgency and specialization.
- **A WebSocket queue** gives every patient a live position that updates the moment the doctor moves on, with no page refresh.

Patients, doctors and admins each get their own role-based portal. All data in the project is synthetic.

| 10.1% | 49 ms | 111 | 91% |
|:---:|:---:|:---:|:---:|
| lower urgency-weighted wait than first come, first served | p95 for a check-in to reach 200 open doctor sockets | automated tests | line coverage |

Benchmark methods and environments are in [Benchmarks](#benchmarks).

## Try the live demo

The [guided demo](https://mediq.prathmeshmathur.com/demo) shows the patient and doctor screens side by side, with a panel that prints the real WebSocket messages as they arrive. No sign-up is needed.

## Features

### Live queue

<p align="center"><img src="docs/media/queue-architecture.gif" alt="Animation of a check-in travelling from the patient through FastAPI, PostgreSQL, Redis and WebSockets to the doctor screen" width="760"></p>

- Check-in writes to PostgreSQL, ranks the patient in a Redis sorted set per doctor and publishes the change on Redis Pub/Sub.
- Every connected WebSocket receives the update. Doctors see the whole queue, and a patient receives only messages about their own visit.
- A patient who leaves the queue gets a final status message ("visit started", "visit completed"), so a screen never shows a stale position.
- Estimated wait is the queue position multiplied by the average consultation length (15 minutes by default).
- PostgreSQL is the source of truth. If Redis loses its state, the queue is rebuilt from `checked_in_at`.


## Architecture

```mermaid
flowchart LR
    subgraph Client["React + TypeScript"]
        PP[Patient Portal]
        DP[Doctor Portal]
        AD[Admin Dashboard]
    end
    subgraph Backend["FastAPI"]
        REST[REST API]
        WS[WebSocket handler]
        QM[Queue manager]
        SCH[Scheduling service]
        OPT[["C++ optimizer (pybind11)"]]
        PDF[PDF generator]
        AUD[Audit logger]
    end
    PP & DP & AD -->|HTTPS| REST
    PP & DP <-->|WebSocket| WS
    REST --> QM
    REST --> SCH --> OPT
    REST --> PDF
    REST --> AUD
    REST --> DB[(PostgreSQL)]
    AUD --> DB
    QM --> R[(Redis: sorted sets + Pub/Sub)]
    R --> WS
```

### Real-time queue flow

```mermaid
sequenceDiagram
    participant P as Patient
    participant A as FastAPI
    participant DB as PostgreSQL
    participant R as Redis
    participant D as Doctor screen
    P->>A: POST /queue/checkin
    A->>DB: set checked_in_at
    A->>R: ZADD queue:doctor_id
    A->>R: PUBLISH position_update
    R-->>D: WebSocket push (whole queue)
    R-->>P: WebSocket push (own messages only)
    D->>A: PATCH /appointments/id/status = in_progress
    A->>DB: status, started_at
    A->>R: ZREM, re-rank, PUBLISH
    R-->>P: visit_update (final message for the leaving patient)
    R-->>P: position_update (patients behind move up)
```

### Deployment

```mermaid
flowchart LR
    U[Browser] -->|HTTPS| C[Caddy]
    C -->|127.0.0.1:8080| N["nginx<br/>static frontend + /api proxy"]
    N -->|REST + WebSocket| B["FastAPI + C++ optimizer"]
    B --> P[(PostgreSQL 16)]
    B --> R[(Redis 7)]
```

The production stack runs under Docker Compose on a single AWS EC2 instance. Only the nginx container publishes a port, bound to `127.0.0.1`. PostgreSQL, Redis and the backend are not reachable from outside the Compose network. Caddy terminates HTTPS with automatic certificates.

## Engineering decisions

| Decision | Reason | Trade-off |
|---|---|---|
| Custom greedy C++ optimizer instead of OR-Tools | Fast enough to re-run on demand, and the algorithm is explainable end to end | Not guaranteed globally optimal |
| Redis Pub/Sub for queue updates, even on one instance | Scaling to several backend instances needs no redesign of the update path | One extra service to run |
| Double-booking blocked by database unique constraints | Holds under concurrent requests, which application checks alone do not | Conflicts surface as errors the API must translate |
| Queue state follows the appointment, not Redis | PostgreSQL stays authoritative, and a lost Redis entry is rebuilt from `checked_in_at` | An extra read when rebuilding |
| Timestamps stored in UTC, slots generated in the clinic timezone | "Today" and slot boundaries stay correct for clinic staff | Viewers far from the clinic can see a day spill across midnight |
| Explicit `log_access()` calls, not middleware | Only the route knows which record IDs a response returned, so one list of 5 records writes 5 rows | Every new route must remember to call it |
| Audit write in the same transaction as the read | A change or a disclosure can never exist without its trail | An audit failure blocks the read |
| Database connection released before the WebSocket's first `await` | Holding it across the `await` froze the event loop once more than 15 sockets connected | None |
| Unassigned patients charged `urgency x end of day` in the objective | Without the charge, an algorithm scores better by leaving urgent patients unseen | None |

Two bugs shaped the final design:

- **Objective function.** The first benchmark showed the C++ optimizer scoring worse than first come, first served. The cause was that unassigned patients contributed zero to the objective. Charging them the worst possible outcome fixed it in both implementations.
- **WebSocket stall.** A 50-socket test timed out because each handler held a pooled database connection across an `await`. Releasing the connection first fixed it: 200 sockets now connect, and idle-in-transaction connections dropped from 9 to 0.

## Benchmarks

### Optimizer quality and speed

200 patients, 10 doctors, 5 trials, seed 42, identical input for both implementations.

| Implementation | Runtime (mean) | Objective | Assigned |
|---|---:|---:|---:|
| Naive Python, first come first served | 0.170 ms | 384,980 | 170 / 200 |
| C++ greedy optimizer | 0.026 ms | 346,260 | 170 / 200 |
| Difference | 6.5x faster | **10.1% lower** | same |

The objective is the sum of `urgency x scheduled minute` over assigned patients, plus the unassigned charge described above. Both implementations seat the same number of patients because total doctor capacity is fixed, so the improvement comes entirely from who is seen when. The runtimes are fractions of a millisecond, so the objective is the number that matters.

Environment: Intel i9-13980HX, g++ 14.2.0 with `-O3`, CMake 3.31.6 (Release), inside the backend Docker container. The synthetic data and the benchmark script are in `backend/scheduler_engine/benchmark/`.

### Real-time delivery

Measured on the live instance (AWS EC2 t3.small, 2 vCPU, 2 GiB) from inside the backend container, so internet latency is excluded. Each run resets the demo data, checks in a patient and times the message arriving at every open doctor socket. The first run is a warm-up and is discarded.

| Open doctor sockets | Median | p95 | Max |
|---:|---:|---:|---:|
| 1 | 11.9 ms | 17.0 ms | n/a |
| 200 (until the last socket) | 44.2 ms | 49.2 ms | 50.0 ms |

Backend memory grew from about 99 MiB at baseline to about 157 MiB with 200 sockets open.

### API response times

Read-only load against three endpoints for a fixed time, from a Python `asyncio` client on the same instance.

| Concurrent clients | Median | p95 | Throughput | Failed requests |
|---:|---:|---:|---:|---:|
| 1 | 7.6 ms | 10.6 ms | 130 req/s | 0 |
| 5 | 32.5 ms | 120.3 ms | 116 req/s | 0 |
| 20 | 113.7 ms | 304.7 ms | 152 req/s | 0 |

Throughput is flat at roughly 150 req/s. It is one uvicorn process sharing two CPUs with the load generator, so treat it as a conservative figure for this instance, not a scaling claim.

## Data model

```mermaid
erDiagram
    USERS ||--o| DOCTORS : "has profile"
    USERS ||--o| PATIENTS : "has profile"
    PATIENTS ||--o{ APPOINTMENTS : books
    DOCTORS ||--o{ APPOINTMENTS : attends
    APPOINTMENTS ||--o| MEDICAL_RECORDS : "documented in"
    PATIENTS ||--o{ MEDICAL_RECORDS : has
    DOCTORS ||--o{ MEDICAL_RECORDS : writes
    USERS ||--o{ AUDIT_LOGS : performs

    USERS {
        uuid id PK
        string email
        string hashed_password
        enum role
    }
    DOCTORS {
        uuid id PK
        uuid user_id FK
        string name
        string specialization
        time working_hours_start
        time working_hours_end
        int max_daily_patients
    }
    PATIENTS {
        uuid id PK
        uuid user_id FK
        string name
        date dob
        string contact_info
    }
    APPOINTMENTS {
        uuid id PK
        uuid patient_id FK
        uuid doctor_id FK
        int room_id
        timestamptz scheduled_time
        enum status
        int urgency_level
        datetime checked_in_at
        datetime started_at
    }
    MEDICAL_RECORDS {
        uuid id PK
        uuid patient_id FK
        uuid doctor_id FK
        uuid appointment_id FK
        text notes
    }
    AUDIT_LOGS {
        uuid id PK
        uuid user_id FK
        string action
        string target_table
        uuid target_id
        timestamptz timestamp
    }
```

`appointments` carries `UNIQUE (doctor_id, scheduled_time)` and `UNIQUE (room_id, scheduled_time)`. Status is one of `scheduled`, `in_progress`, `completed`, `no_show`. Schema changes are managed with Alembic migrations.

## API overview

Interactive OpenAPI docs are served at `http://localhost:8000/docs` when running the development stack.

| Area | Endpoint | Access |
|---|---|---|
| Auth | `POST /auth/signup` (patients only), `POST /auth/login` | public |
| Doctors | `GET /doctors`, `GET /doctors/{id}/availability?date=` | any signed-in role |
| Appointments | `POST /appointments` | patient (own), admin |
| | `PATCH /appointments/{id}/status` | doctor (own), admin |
| | `GET /patients/{id}/appointments` | patient (own), treating doctor, admin |
| Queue | `POST /queue/checkin`, `GET /queue/position/{appointment_id}` | patient (own), admin |
| | `GET /queue/today` | patient |
| | `WS /ws/queue/{doctor_id}?token=` | doctor (own queue), admin, patient (own messages) |
| Records | `POST /medical-records`, `GET /medical-records?patient_id=` | doctor, patient (own), admin |
| | `GET /documents/{appointment_id}/prescription` | patient (own), doctor, admin |
| Scheduling | `POST /schedule/optimize` | admin |
| Analytics | `GET /analytics/summary?days=` | admin |
| Audit | `GET /audit-logs` | admin |
| Demo | `POST /demo/reset` (admin), `POST /demo/ensure-fresh` (public) | only when `DEMO_MODE=true` |

WebSocket messages:

```json
{ "type": "position_update", "patient_id": "uuid", "position": 2, "estimated_wait_minutes": 30 }
{ "type": "visit_update", "patient_id": "uuid", "appointment_id": "uuid", "status": "in_progress" }
```

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, Uvicorn, SQLAlchemy 2, Alembic, Pydantic |
| Optimization | C++, pybind11, CMake (built inside the backend image) |
| Real time | WebSockets, Redis sorted sets and Pub/Sub |
| Database | PostgreSQL 16 |
| Auth | JWT, bcrypt, role-based dependencies |
| Documents | WeasyPrint |
| Frontend | React, TypeScript, Vite, Tailwind CSS v4, Shadcn/UI, React Big Calendar, Recharts |
| Infrastructure | Docker Compose, nginx, Caddy, AWS EC2 |
| Testing | pytest, FastAPI TestClient |

## Getting started

Requirements: Docker with Compose, and Git.

### Development stack

```bash
git clone https://github.com/prthm412/medi-q.git
cd medi-q
cp .env.example .env
docker compose up --build -d
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.db.seed
```

- App: <http://localhost:5173>
- API docs: <http://localhost:8000/docs>
- Seeded accounts use the password `seed_password_123`, for example `admin@mediq.dev` and `dr.sharma@mediq.dev`.

To load the full demo dataset (visits for today, seeded history and the guided demo page at `/demo`), set `DEMO_MODE=true` in `.env`, then:

```bash
docker compose up -d backend
docker compose exec backend python -m app.db.reset_demo
```

### Production stack

```bash
cp .env.example .env
# set JWT_SECRET (openssl rand -hex 32), POSTGRES_PASSWORD (openssl rand -hex 24) and CLINIC_TIMEZONE
docker compose -f docker-compose.prod.yml up --build -d
```

The site is served on `127.0.0.1:8080`. Point a reverse proxy at that port and forward WebSocket upgrades. The backend refuses to start with the development JWT secret.

### Configuration

| Variable | Purpose | Default |
|---|---|---|
| `JWT_SECRET` | Token signing key | development placeholder |
| `JWT_ALGORITHM` | Token algorithm | `HS256` |
| `CLINIC_TIMEZONE` | IANA zone that defines "today" and slot boundaries | `UTC` |
| `DATABASE_URL` | Development database (`postgresql+psycopg2://`) | see `.env.example` |
| `REDIS_URL` | Redis connection | `redis://redis:6379/0` |
| `POSTGRES_PASSWORD` | Production database password, read on first start only | required |
| `FRONTEND_PORT` | Host port for the production site | `8080` |
| `DEMO_MODE` | Enables demo reset endpoints and the guided demo data | `false` |
| `AVG_CONSULTATION_MINUTES` | Used for estimated wait | `15` |

## Testing

```bash
docker compose exec backend pytest -q
```

- 111 tests at 91% line coverage across 1,296 statements.
- Each test runs inside a rolled-back transaction using SAVEPOINT isolation, and tests use a dedicated Redis database that is flushed around every test.
- Coverage includes the double-booking constraint, the three-role access matrix with denial cases, the queue and WebSocket behavior with a real Redis, audit rows for allowed and denied reads, demo reset, and four optimizer correctness properties: no doctor double-booked, specialization respected, urgency ordering respected and capacity respected.

Re-run the benchmarks:

```bash
docker compose exec backend python scheduler_engine/benchmark/benchmark.py --patients 200 --doctors 10 --trials 5
docker compose exec -T backend python - --runs 30 --clients 200 < backend/benchmarks/queue_benchmark.py
```

The queue benchmark needs `DEMO_MODE=true` and resets demo data on every run, so do not point it at a demo others are using.

## Project structure

```
medi-q/
├── backend/
│   ├── app/
│   │   ├── api/routes/        # auth, patients, doctors, appointments, queue, schedule,
│   │   │                      # documents, medical_records, analytics, audit_logs, demo
│   │   ├── core/              # config, security, Redis client
│   │   ├── models/            # SQLAlchemy models and enums
│   │   ├── schemas/           # Pydantic request and response models
│   │   ├── services/          # scheduling, queue_manager, analytics, audit, demo, pdf_generator
│   │   └── db/                # session, seed, demo reset
│   ├── scheduler_engine/      # C++ optimizer, pybind11 bindings, CMake, benchmark
│   ├── benchmarks/            # queue and API load scripts
│   ├── alembic/               # migrations
│   └── tests/
├── frontend/
│   └── src/
│       ├── api/               # typed API client
│       ├── pages/             # PatientPortal, DoctorPortal, AdminDashboard, Demo
│       └── components/
├── docker-compose.yml         # development
├── docker-compose.prod.yml    # production
└── .env.example
```

## Limitations and roadmap

| Limitation | Notes |
|---|---|
| Greedy optimizer is not globally optimal | An OR-Tools comparison on the same datasets is the natural next experiment |
| `room_id` is a plain integer | The server assigns a room when none is given. There is no rooms table, and the optimizer does not move rooms |
| PDF generation runs in the request path | Would move to a background worker under load |
| Single instance, manual deploys | Updates are `git pull` and a Compose rebuild on the server |
| No rate limiting on signup and login | Planned |

Roadmap: automated build, test and deploy on merge to `main`, uptime monitoring with a metrics endpoint, signup rate limiting, and a multi-worker throughput test.

## Author

**Prathmesh Mathur** | [GitHub](https://github.com/prthm412) | [Portfolio](https://prathmeshmathur.com)