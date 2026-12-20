# FastAPI Task API

A task-management REST API built with **FastAPI**, **SQLAlchemy**, and
**SQLite**. Users register and log in to get a JWT access token, then
create and manage their own tasks. Every task endpoint is scoped to the
authenticated user, list responses are paginated, and input is validated
with Pydantic schemas.

Built by [Ambati Sesha sai Sahithya](https://github.com/sahithya007).

## Features

- **JWT authentication** — register, log in, and call protected endpoints
  with an `Authorization: Bearer <token>` header. Tokens expire after
  60 minutes by default.
- **Secure password storage** — passwords are hashed with bcrypt
  (random salt per user); plain-text passwords are never stored or
  returned by the API.
- **User-scoped CRUD** — users only ever see and modify their own tasks.
  Another user's task returns `404`, exactly like a task that does not
  exist, so ids cannot be probed.
- **Pagination and filtering** — `limit`/`offset` paging with a `total`
  count, plus `completed` and title `search` filters.
- **Validation and status codes** — Pydantic schemas reject bad input
  with `422`; creates return `201`, deletes `204`, duplicate emails
  `409`, and bad credentials `401`.
- **Task fields** — title, description, completed flag, priority
  (`low` / `medium` / `high`), and an optional due date.
- **Interactive docs** — OpenAPI/Swagger UI at `/docs` once running.

## Tech stack

| Layer | Choice |
| --- | --- |
| Framework | FastAPI |
| Database | SQLite via SQLAlchemy 2.0 ORM |
| Validation | Pydantic v2 |
| Auth | JWT (PyJWT, HS256) + bcrypt password hashing |
| Server | Uvicorn |
| Tests | pytest + FastAPI `TestClient` |

## Project structure

```
fastapi-task-api/
├── app/
│   ├── main.py          # FastAPI app, lifespan table creation, health check
│   ├── config.py        # Settings from environment variables
│   ├── database.py      # Engine, session factory, get_db dependency
│   ├── models.py        # SQLAlchemy models: User, Task
│   ├── schemas.py       # Pydantic request/response schemas
│   ├── security.py      # bcrypt hashing + JWT create/verify
│   ├── deps.py          # get_current_user dependency
│   └── routers/
│       ├── auth.py      # /auth/register, /auth/login, /auth/me
│       └── tasks.py     # /tasks CRUD
├── tests/
│   ├── conftest.py      # Isolated in-memory DB + auth fixtures
│   ├── test_auth.py
│   └── test_tasks.py
├── .env.example
├── requirements.txt
└── README.md
```

## Setup and run

Requires Python 3.10+.

```bash
git clone https://github.com/sahithya007/fastapi-task-api.git
cd fastapi-task-api

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

uvicorn app.main:app --reload
```

The API is now at <http://127.0.0.1:8000> — open
<http://127.0.0.1:8000/docs> for the interactive Swagger UI. The SQLite
database file (`tasks.db`) and its tables are created automatically on
first startup.

### Configuration

Settings come from environment variables (see `.env.example`); the
defaults are for local development only.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./tasks.db` | Any SQLAlchemy database URL |
| `SECRET_KEY` | dev-only placeholder | Signs JWTs — **set a long random value outside local dev** |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Login token lifetime |

Generate a secret key with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

## API endpoints

| Method | Path | Auth | Description | Success |
| --- | --- | --- | --- | --- |
| `GET` | `/` | No | Health check | `200` |
| `POST` | `/auth/register` | No | Create an account | `201` |
| `POST` | `/auth/login` | No | Log in, receive a JWT | `200` |
| `GET` | `/auth/me` | Yes | Current user's profile | `200` |
| `POST` | `/tasks` | Yes | Create a task | `201` |
| `GET` | `/tasks` | Yes | List own tasks (paginated) | `200` |
| `GET` | `/tasks/{id}` | Yes | Get one own task | `200` |
| `PUT` | `/tasks/{id}` | Yes | Replace a task entirely | `200` |
| `PATCH` | `/tasks/{id}` | Yes | Update selected fields | `200` |
| `DELETE` | `/tasks/{id}` | Yes | Delete a task | `204` |

`GET /tasks` query parameters: `limit` (1–100, default 20), `offset`
(default 0), `completed` (`true`/`false`), and `search` (matches the
title). The response is
`{"items": [...], "total": N, "limit": L, "offset": O}`, newest first.

Common error responses: `401` missing/invalid token or bad login,
`404` task not found (or owned by someone else), `409` email already
registered, `422` validation error.

## Example requests

Register:

```bash
curl -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "alice@example.com", "password": "alice-password"}'
# 201 {"id": 1, "email": "alice@example.com", "created_at": "..."}
```

Log in and capture the token:

```bash
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "alice@example.com", "password": "alice-password"}' \
  | python -c "import sys, json; print(json.load(sys.stdin)['access_token'])")
```

Create a task:

```bash
curl -X POST http://127.0.0.1:8000/tasks \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title": "Ship release", "priority": "high", "due_date": "2026-12-31"}'
# 201 {"id": 1, "title": "Ship release", "completed": false, ...}
```

List tasks with pagination:

```bash
curl "http://127.0.0.1:8000/tasks?limit=10&offset=0&completed=false" \
  -H "Authorization: Bearer $TOKEN"
```

Update and delete:

```bash
curl -X PATCH http://127.0.0.1:8000/tasks/1 \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"completed": true}'

curl -X DELETE http://127.0.0.1:8000/tasks/1 \
  -H "Authorization: Bearer $TOKEN"
# 204 No Content
```

## Running the tests

```bash
pytest -q
```

The suite (29 tests) covers registration/login, duplicate and invalid
input, token failures, task CRUD, cross-user isolation, pagination, and
filters. Each test runs against a fresh in-memory SQLite database, so no
setup or cleanup is needed and the real `tasks.db` is never touched.

## Design notes

- **Why `404` instead of `403` for other users' tasks?** A `403` would
  confirm the task exists. Returning `404` for both cases avoids leaking
  information about other users' data.
- **Why JSON login instead of the OAuth2 form flow?** It keeps the API
  uniform (JSON in, JSON out) for non-browser clients; the bearer-token
  scheme still works with Swagger UI's Authorize button.
- **Password length is capped at 72 characters** because bcrypt only
  uses the first 72 bytes — the API rejects longer passwords with `422`
  instead of silently ignoring the extra characters.
- **Emails are normalised to lowercase**, so registration, duplicate
  checks, and login are case-insensitive.
