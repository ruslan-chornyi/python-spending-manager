# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

A personal expense tracker with three front-ends (Telegram bot, FastAPI REST API, CLI) that all share one SQLAlchemy/PostgreSQL data layer. It is a learning project: the owner writes the code, so act as a mentor. Give hints and explain the reasoning first, and write full solutions only when asked.

## Commands

```bash
docker compose up --build        # PostgreSQL + Redis + bot + API (api runs `alembic upgrade head` before uvicorn)
docker compose up db             # database only, for running the API/CLI on the host
uvicorn api:app --reload         # REST API, docs at http://127.0.0.1:8000/docs
docker compose up --build bot    # bot (needs REDIS_URL, which only docker-compose.yml sets)
python main.py                   # CLI
alembic upgrade head             # apply migrations
alembic revision --autogenerate -m "..."   # new migration; always read the generated file before running it
pytest --cov=app --cov=api --cov-report=term-missing   # tests with coverage
```

Tests use SQLite `test.db` and build tables with `Base.metadata.create_all` (tests/conftest.py), not Alembic. CI (.github/workflows/tests.yml) runs pytest, then `alembic upgrade head` + `alembic check` on an empty SQLite file to catch model changes without a migration. No linter config yet.

`.env` holds the real bot token. Never read it (it is denied in `.claude/settings.json`). Use `.env.example` for the variable format. Its `DATABASE_URL` uses host `db`, which only resolves inside Compose. A process running on the host needs `localhost:5432` instead.

## Architecture

- `app/db.py`: engine, `SessionLocal`, `Base`. Sessions use `expire_on_commit=False`, which lets ORM objects be returned and read after the `with SessionLocal()` block closes. `api.py` relies on this when it returns `new_expense` after `save_expense`.
- `app/storage.py`: the only place that touches the DB. Every function opens its own short-lived **sync** session, and the async bot and async API handlers call it directly. `save_expense` lowercases `category`, and all category filtering assumes lowercase.
- `app/models.py`: `Expense` (UUID string PK, `user_id` BigInteger = Telegram user id) and `Apikey` (stores only a SHA-256 `key_hash`).
- Schema changes go through Alembic only (`alembic/`; `alembic/env.py` takes the URL from `DATABASE_URL` and imports `app.models`). The first revision `106b09d61e6c` is a baseline of `expenses` + `api_keys`. The production DB already had those tables, so it was stamped, not upgraded. Nothing in the app calls `create_all` any more.

### Per-interface user identity

- **Bot** (`bot.py`, aiogram 3, `RedisStorage` FSM: dialog state lives in the `redis` service and survives bot restarts; `redis` stays `<8` until aiogram allows more): identity is `message.from_user.id`. The multi-step dialogs use the states in `app/states.py`. Every state handler cancels when the input starts with `/`. `/delete` stores the user's own expense ids in FSM data and maps the chosen number to an id.
- **API** (`api.py`): identity comes from the `X-API-Key` header via the `get_current_user` dependency (key → hash → `api_keys.user_id`). Users get a key from the bot's `/apikey` command (`create_api_key(user_id)` replaces any old key).
- **CLI** (`main.py`): writes with `user_id=0`, but reads via `load_expense()`, which returns **all** users' expenses.

### Misc

- `scripts/migrate.py` was a one-off import of the legacy `data/expenses.txt`. It opens a relative `../data/...` path.
- The Dockerfile uses `python:3.12-slim`. All requirements are pinned with `==`; new packages must be pinned too. `opentelemetry-api` is pinned on purpose (see the comment in requirements.txt).
