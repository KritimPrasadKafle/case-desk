# Case desk

[![CI](https://github.com/KritimPrasadKafle/case-desk/actions/workflows/ci.yml/badge.svg)](https://github.com/KritimPrasadKafle/case-desk/actions/workflows/ci.yml)

AI-assisted file preparation for visa and education consultancies. A junior
counsellor prepares the student's file, the software checks it against the
current rules, and a licensed reviewer approves it before anything is lodged.
Every step is recorded.

"Case desk" is a working name. First scope: Australian student visas, prepared
by consultancies in Nepal.

> **Status: phase 1, backend foundations.** There is no AI in this repository
> yet, on purpose. Phase 2 adds the document pipeline on top of what is here.
> See [Status](#status) for what has and has not been run.

## Contents

- [What it does today](#what-it-does-today)
- [Tech stack](#tech-stack)
- [Quick start](#quick-start)
- [Try the API](#try-the-api)
- [Configuration](#configuration)
- [Development](#development)
- [Project layout](#project-layout)
- [How it works](#how-it-works)
- [API reference](#api-reference)
- [Status](#status)
- [Roadmap](#roadmap)
- [Security](#security)

## What it does today

| Area | What it does |
| --- | --- |
| Sign-in and roles | Register a consultancy and sign in. Four roles: counsellor, senior, reviewer, admin |
| Tenant isolation | Each consultancy sees only its own data, enforced by PostgreSQL row-level security as well as by the queries |
| Students and cases | Create students, open cases, move a case through its stages |
| Human gate | Only a reviewer or an admin can approve or return a case |
| Document upload | PDF, JPEG and PNG. Size-limited, and the content is checked against the declared type |
| Outbox | The upload and the message announcing it are saved in one transaction; a relay publishes the message |
| Worker | Idempotent handler, three attempts with a delay, then a dead-letter queue |
| Audit trail | Every action is recorded in an append-only table. A database trigger rejects edits and deletes |
| Rules table | Versioned, dated rules. Table only; content and retrieval come in phase 2 |
| Model interface | One `ModelProvider` protocol and a fake for tests. No real provider is wired in yet |

## Tech stack

| Layer | Choice |
| --- | --- |
| Language | Python 3.13 (3.12 or newer works) |
| API | FastAPI, async, Pydantic v2 |
| Database | PostgreSQL 16, SQLAlchemy 2 (async) with asyncpg, Alembic migrations |
| Messaging | RabbitMQ through aio-pika |
| File storage | Local disk in development, any S3-compatible store in production |
| Auth | Argon2 password hashing, JWT access tokens (HS256) |
| Quality | Ruff (lint and format), pytest against a real PostgreSQL |
| Delivery | Docker Compose, GitHub Actions |

## Quick start

You need Docker with Compose, and `make` (optional; the plain commands are
shown too).

```bash
git clone git@github.com:KritimPrasadKafle/case-desk.git
cd case-desk
cp .env.example .env
```

Open `.env` and replace all three values. Generate the token key with
`openssl rand -hex 32`. Then:

```bash
make up          # or: docker compose up --build
```

| What | Where |
| --- | --- |
| Interactive API docs | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |
| RabbitMQ console | http://localhost:15672 (guest / guest, local only) |

Compose starts six services: `db`, `rabbitmq`, `migrate` (runs the migrations
and exits), `api`, `relay` and `worker`.

The database passwords are set the first time the `db` volume is created. If
you change them in `.env` afterwards, run `make reset` (this deletes local
data) so the database is created again with the new values.

## Try the API

Everything except `/health` is under `/api/v1`.

```bash
API=http://localhost:8000/api/v1

# 1. Register a consultancy. You become its admin and get a token back.
TOKEN=$(curl -s $API/auth/register -H 'Content-Type: application/json' -d '{
  "organisation_name": "Demo Consultancy",
  "full_name": "Demo Admin",
  "email": "admin@example.com",
  "password": "a-long-demo-password"
}' | python3 -c 'import sys, json; print(json.load(sys.stdin)["access_token"])')

# 2. Create a student.
STUDENT=$(curl -s $API/students -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"full_name": "Test Student", "consent_given": true}' \
  | python3 -c 'import sys, json; print(json.load(sys.stdin)["id"])')

# 3. Open a case for that student.
CASE=$(curl -s $API/cases -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d "{\"student_id\": \"$STUDENT\"}" \
  | python3 -c 'import sys, json; print(json.load(sys.stdin)["id"])')

# 4. Upload a document (any real PDF, JPEG or PNG).
curl -s $API/cases/$CASE/documents -H "Authorization: Bearer $TOKEN" \
  -F "file=@sample.pdf;type=application/pdf"

# 5. Read the case's audit trail.
curl -s $API/cases/$CASE/audit -H "Authorization: Bearer $TOKEN"
```

After step 4, `make logs` shows the relay publishing the message and the
worker picking the document up.

Use made-up files only. Do not put real student documents into a development
environment.

## Configuration

Two places read settings, and they are separate:

- **`.env` in the repository root** is read by Docker Compose. It holds the
  three secrets below; Compose builds the rest for each container.
- **Environment variables** (or `backend/.env`) are read by the application
  when you run it outside Docker.

### Root `.env` (Docker Compose)

| Variable | Purpose |
| --- | --- |
| `POSTGRES_PASSWORD` | Password of the PostgreSQL superuser. Administration only; the app never uses it |
| `APP_DB_PASSWORD` | Password of the `casedesk` role the app connects as. Not a superuser |
| `JWT_SECRET` | Signing key for access tokens |

### Application settings

| Variable | Default | Purpose |
| --- | --- | --- |
| `ENV` | `development` | `development`, `test` or `production`. Production hides the API docs and refuses the default token key |
| `DATABASE_URL` | `postgresql+asyncpg://casedesk:casedesk@localhost:5432/casedesk` | Must be a role that is not a superuser |
| `JWT_SECRET` | `change-me` | The app will not start in production with the default |
| `JWT_EXPIRES_MINUTES` | `480` | Access token lifetime |
| `ALLOW_REGISTRATION` | `true` | Set to `false` once the consultancies you want exist |
| `STORAGE_BACKEND` | `local` | `local` or `s3` |
| `STORAGE_DIR` | `./var/storage` | Folder for uploads when the backend is `local` |
| `S3_ENDPOINT_URL` | none | Leave empty for AWS; set it for another S3-compatible store |
| `S3_BUCKET` | `casedesk` | Bucket for uploads |
| `S3_ACCESS_KEY`, `S3_SECRET_KEY` | none | Credentials for the bucket |
| `QUEUE_BACKEND` | `memory` | `memory` (tests, no broker) or `rabbitmq` |
| `RABBITMQ_URL` | `amqp://guest:guest@localhost:5672/` | Broker address |
| `DOCUMENT_QUEUE` | `documents.uploaded` | Work queue name. `.retry` and `.dead` queues are derived from it |
| `MAX_UPLOAD_MB` | `15` | Largest accepted upload |

## Development

### Set up

```bash
make install            # creates backend/.venv and installs the app with dev tools
make hooks              # optional: run lint and format checks before each commit
```

### Everyday commands

| Command | What it does |
| --- | --- |
| `make up` | Build and start the whole stack |
| `make down` | Stop it, keeping the data |
| `make reset` | Stop it and delete the local database and uploads |
| `make logs` | Follow the API, relay and worker logs |
| `make test` | Unit and integration tests |
| `make test-unit` | Unit tests only: no database, about a second |
| `make test-integration` | Integration tests against PostgreSQL |
| `make test-e2e` | End-to-end tests against the running stack |
| `make lint` | Ruff lint and format check |
| `make format` | Fix what Ruff can fix and reformat |
| `make migrate` | Apply migrations to the development database |
| `make migration m="add notes to students"` | Generate a migration from model changes |
| `make check` | Everything CI runs: lint, migrations match the models, tests |

### Tests

Three layers, one folder each. A test's folder decides what it may touch.

| Layer | Folder | Needs | What belongs there |
| --- | --- | --- | --- |
| Unit | `tests/unit/` | Nothing | Pure logic: hashing, tokens, upload checks, retry policy, the architecture rules |
| Integration | `tests/integration/` | PostgreSQL | The API and the workers' logic against a real database: isolation, the audit trail, the outbox |
| End-to-end | `tests/e2e/` | The running stack | One journey over real HTTP through the relay, RabbitMQ and the worker |

```bash
make test-unit          # run these constantly
make test               # unit + integration, before every push
make up && make test-e2e
```

Each test is also marked with its layer, so `pytest -m unit` works from `backend/`.
The end-to-end tests are skipped unless `E2E_BASE_URL` is set; `make test-e2e` sets it.

The integration tests use a real PostgreSQL 16, because row-level security
cannot be tested anywhere else. The role must **not** be a superuser: a
superuser bypasses row-level security, and the isolation tests then fail by
design.

With the Docker stack running, the role and a `casedesk_test` database already
exist, and `make test` reads the password from `.env`.

Without Docker, create them once in your own PostgreSQL:

```sql
CREATE ROLE casedesk LOGIN PASSWORD 'casedesk' NOSUPERUSER NOBYPASSRLS;
CREATE DATABASE casedesk OWNER casedesk;
CREATE DATABASE casedesk_test OWNER casedesk;
```

The unit and integration tests need no broker and no S3: they use the
in-memory queue and a temporary folder.

### Changing the database

1. Change the model in `backend/app/modules/<feature>/models.py`.
2. `make migration m="what changed"` and read the generated file.
3. If the new table belongs to a consultancy, add its row-level security policy
   by hand, as migration `0002` does. Autogenerate does not write policies.
4. `make migrate`, then `make check`.

### Adding a feature

Follow the order the existing modules use: model, migration, schemas,
exceptions, service, dependencies, router, register the router in
`app/api/router.py`, tests. Include a test that another consultancy gets a 404.

## Project layout

```
.
├── docker-compose.yml       local stack: db, rabbitmq, migrate, api, relay, worker
├── Makefile                 the commands above
├── db/init-app-role.sh      creates the non-superuser role and the databases
├── .github/workflows/ci.yml lint, migrations, tests on every pull request
└── backend/
    ├── app/
    │   ├── main.py          builds the app; no logic
    │   ├── api/             router (/api/v1), request-ID middleware, error handler
    │   ├── core/            config, database and tenant scoping, security,
    │   │                    storage, queue, logging, shared exceptions
    │   ├── modules/         one folder per business feature
    │   │   └── <feature>/
    │   │       ├── router.py        HTTP only: read the request, call the service
    │   │       ├── schemas.py       request and response shapes
    │   │       ├── service.py       the logic and the queries; no FastAPI imports
    │   │       ├── dependencies.py  reusable checks, e.g. "this case is yours"
    │   │       ├── exceptions.py    the feature's errors
    │   │       └── models.py        its tables
    │   ├── ai/              the AI engine; never imports FastAPI or modules/
    │   └── workers/         document_worker.py, outbox_relay.py
    ├── migrations/          0001 tables, 0002 row-level security and audit trigger
    └── tests/
        ├── unit/            no database, no network
        ├── integration/     the API against a real PostgreSQL
        └── e2e/             the running Docker stack
```

Modules: `auth`, `users`, `organisations`, `students`, `cases`, `documents`,
`rules`, `audit`, `outbox`.

## How it works

### Architecture

A modular monolith organised by business feature. Each module has a thin
router, a service that holds the logic, and its own tables. The AI engine is a
separate package behind interfaces, so the API and the workers can both call
it and tests can swap in a fake. Document processing is event-driven;
everything else is plain request and response.

Four dependency rules are enforced by `tests/unit/test_architecture.py`, which reads
the imports and fails the build when one is broken:

- `ai/` imports neither FastAPI nor `modules/`.
- `core/` imports nothing from `modules/`, `api/` or `workers/`.
- `service.py` files do not import FastAPI.
- `router.py` files do not import SQLAlchemy.

### Tenant isolation

1. Each request runs in one database transaction.
2. After the access token is verified, the transaction sets `app.current_org`
   to the caller's organisation.
3. Row-level security policies on every tenant-owned table compare each row's
   organisation with that setting. Rows that do not match are invisible and
   cannot be written.
4. `FORCE ROW LEVEL SECURITY` makes the policies bind the table owner too.

Superusers bypass row-level security, so the app refuses to start in
production as a superuser.

Sign-in is the one place that must look across consultancies, to find a user
by email. It switches on a narrow, read-only policy on the `users` table for
that lookup and switches it off again.

### From upload to worker

```mermaid
flowchart LR
    A[Upload request] --> B[(PostgreSQL<br/>document + audit event + outbox row<br/>one commit)]
    B --> C[Outbox relay]
    C --> D[RabbitMQ<br/>work queue]
    D --> E[Worker<br/>idempotent handler]
    E --> F[(PostgreSQL<br/>status + audit event)]
    D <-->|failed: wait, then back| G[Retry queue]
    E -->|third failure| H[Dead-letter queue]
```

1. The upload request writes the document row, an audit event and an outbox
   row in one transaction. Either all three exist or none do.
2. The relay reads pending outbox rows (`FOR UPDATE SKIP LOCKED`), publishes
   each to RabbitMQ and marks it published.
3. The worker locks the document row, acts only if its status is still
   `uploaded`, and records what it did.
4. If the worker raises, the message waits in a retry queue and comes back.
   After three attempts it goes to the dead-letter queue for a person to look at.

Delivery is at-least-once at every hop, which is why the handler is idempotent.

### Case stages

`intake` → `documents` → `review` → `approved` or `returned` → `lodged` →
`closed`. Moving a case to `approved` or `returned` requires the reviewer or
admin role.

### Audit trail

Every state change writes a row to `audit_events` in the same transaction as
the change. A trigger rejects `UPDATE` and `DELETE` on that table, and users
or consultancies that have audit history cannot be deleted.

## API reference

All paths are under `/api/v1`. The live reference is at `/docs` when `ENV` is
not `production`.

| Method | Path | Who | Purpose |
| --- | --- | --- | --- |
| POST | `/auth/register` | anyone, while registration is open | Create a consultancy and its first admin |
| POST | `/auth/login` | anyone | Get an access token |
| GET | `/auth/me` | signed in | The current user |
| POST | `/users` | admin | Add a user to the consultancy |
| GET | `/users` | signed in | List the consultancy's users |
| POST | `/students` | signed in | Create a student |
| GET | `/students` | signed in | List students |
| GET | `/students/{student_id}` | signed in | One student |
| POST | `/cases` | signed in | Open a case |
| GET | `/cases` | signed in | List cases |
| GET | `/cases/{case_id}` | signed in | One case |
| PATCH | `/cases/{case_id}/stage` | signed in; reviewer or admin for approve and return | Move a case to another stage |
| GET | `/cases/{case_id}/audit` | signed in | The case's audit trail |
| POST | `/cases/{case_id}/documents` | signed in | Upload a document |
| GET | `/cases/{case_id}/documents` | signed in | List a case's documents |

Errors come back as `{"detail": "..."}`. Every response carries an
`X-Request-ID` header, and the same ID appears on that request's log line.


## Status

Confirmed on a local Kubernetes cluster:

- 87 tests pass: unit, and integration against PostgreSQL 16 with a non-superuser role.
- The end-to-end tests pass: upload, outbox, relay, RabbitMQ, worker.
- Retry and dead-lettering work: a failing job is parked after three attempts.
- Deploys go through Git and Argo CD, with migrations running before new code starts.
- Request metrics and all pod logs are collected (Prometheus, Loki) and shown in Grafana.

**Not run yet:**

- The Docker Compose stack as a whole (the same image runs on Kubernetes).
- The S3 storage backend.
- The GitHub Actions workflow.

**Known gaps:**

- No rate limiting on sign-in, and registration is open by default.
- No password reset or email verification.
- Nothing sweeps documents stuck in `processing`, and there is no tool to re-send dead-lettered jobs.
- No alerts yet, and images are built on a laptop instead of by CI.
- No front end.

## Running on Kubernetes

The manifests are in `k8s/` and are applied by Argo CD. Monitoring is installed
with Helm from the values files in `deploy/monitoring/`.

| Folder | Holds |
| --- | --- |
| `k8s/` | The application: API, relay, worker, PostgreSQL, RabbitMQ, migrations |
| `deploy/argocd/` | The Argo CD Application that keeps the cluster matching `k8s/` |
| `deploy/monitoring/` | Helm values for Prometheus, Grafana, Loki and Alloy, plus the ServiceMonitors |

To deploy a change: build the image under a new tag, write the tag to `newTag`
in `k8s/kustomization.yaml`, commit, push, and sync in Argo CD.



## Roadmap

| Phase | Scope |
| --- | --- |
| 1. Foundations | This repository: tenancy, cases, uploads, outbox, worker, audit trail |
| 2. Document pipeline | Classify and read documents, extract fields with confidence scores, a first set of rule checks, an evaluation set |
| Later | Rule retrieval, the reviewer's screen, a front end, then a pilot with one consultancy |

## Security

- Never commit `.env`. It is git-ignored; keep it that way.
- The application must never connect to PostgreSQL as a superuser.
- Set `ALLOW_REGISTRATION=false` once the consultancies you want exist.
- Use made-up documents in development and tests, never real student files.
- Found a vulnerability? Please email the maintainer instead of opening a
  public issue.

## License

No license has been chosen yet. Until one is added, all rights are reserved.
