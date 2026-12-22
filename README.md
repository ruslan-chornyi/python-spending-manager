# Python Spending Manager

![tests](https://github.com/ruslan-chornyi/python-spending-manager/actions/workflows/tests.yml/badge.svg)

A personal expense tracker with three interfaces: a command-line tool, a Telegram bot, and a REST API. Data is stored in PostgreSQL and the whole stack runs with Docker Compose.

![Bot demo](docs/demo.png)

## Features

- Add expenses with a name, price, and category
- View all expenses and calculate total spending
- Filter expenses by category
- Delete a specific expense
- Multi-user support: every user sees only their own data
- Telegram bot with multi-step dialogs (FSM) for adding and deleting expenses
- REST API built with FastAPI, protected with per-user API keys
- Automated API tests with pytest on a separate test database (80% coverage)
- Deployed to a VPS with Docker Compose, automatically after every push to `main`

## Tech Stack

| Technology | What it is used for |
|---|---|
| Python 3.12 | Main language |
| aiogram | Async Telegram bot framework |
| FastAPI + Pydantic | REST API and request/response validation |
| SQLAlchemy | ORM, database access layer |
| Alembic | Database schema migrations |
| PostgreSQL 16 | Persistent data storage |
| Redis 8 | Bot dialog state (FSM), so a bot restart or deploy does not interrupt a dialog |
| Docker + Docker Compose | Packaging and running the bot, the API and the database |
| python-dotenv | Loading secrets from a `.env` file |
| pytest + pytest-cov + FastAPI TestClient | Automated API tests and coverage |
| GitHub Actions | CI/CD: runs the tests on every push and deploys `main` to the VPS |

## Architecture

```mermaid
flowchart LR
    U[Telegram user] --> B[bot.py - aiogram]
    C[CLI user] --> M[main.py]
    A[API client] --> F[api.py - FastAPI]
    B --> S[app/storage.py]
    M --> S
    F --> S
    S --> D[(PostgreSQL)]
    B --> R[(Redis: dialog state)]
```

All three interfaces share the same data layer (`app/storage.py`), so the business logic is written once.

## Project Structure

```
.
├── alembic/
│   ├── env.py         # Alembic setup: database URL and models
│   └── versions/      # migration files
├── app/
│   ├── db.py          # database engine and session setup
│   ├── models.py      # SQLAlchemy models (Expense, Apikey)
│   ├── schemas.py     # Pydantic schemas for the API
│   ├── states.py      # FSM states for bot dialogs
│   └── storage.py     # all database operations
├── scripts/
│   └── migrate.py     # one-off script: import old expenses.txt into PostgreSQL
├── tests/
│   ├── conftest.py    # test database setup and cleanup fixture
│   └── test_api.py    # API tests
├── api.py             # FastAPI application
├── bot.py             # Telegram bot entry point
├── main.py            # CLI entry point
├── alembic.ini        # Alembic settings
├── Dockerfile
├── docker-compose.yml # bot + API + PostgreSQL + Redis
├── requirements.txt
├── requirements-dev.txt # test-only dependencies
├── pytest.ini         # pytest settings
└── .env.example       # template for environment variables
```

## Quick Start (Docker)

```bash
git clone https://github.com/ruslan-chornyi/python-spending-manager.git
cd python-spending-manager
cp .env.example .env      # on Windows: copy .env.example .env
# edit .env and put your bot token (see below)
docker compose up --build
```

This starts PostgreSQL, Redis, the Telegram bot and the REST API. Before the API starts, `alembic upgrade head` applies any database migrations that have not run yet, so an empty database gets its tables automatically. The database data is kept in a Docker volume, so it survives restarts and rebuilds.

All ports are published on `127.0.0.1` only, so the database and the API are not reachable from the internet.

### Environment variables

| Variable | Description |
|---|---|
| `BOT_TOKEN` | Telegram bot token from [@BotFather](https://t.me/BotFather) |
| `POSTGRES_PASSWORD` | Password for the PostgreSQL user (used when the database is created for the first time) |
| `DATABASE_URL` | PostgreSQL connection string, see `.env.example` for the format. It must use the same password |

Do not put spaces around `=` in the `.env` file: Docker is stricter about this than python-dotenv.

## Bot Commands

| Command | What it does |
|---|---|
| `/add` | Add an expense (asks for name, price, and category step by step) |
| `/all` | Show all your expenses |
| `/total` | Show your total spending |
| `/category` | Filter expenses by category |
| `/delete` | Delete an expense from a numbered list |
| `/top_category` | Show the category you spend the most on |
| `/apikey` | Get a personal key for the REST API (replaces your previous key) |

## REST API

The API is started by Docker Compose together with the bot. To run it on your machine without Docker (the database must be running, for example `docker compose up db`, and `DATABASE_URL` must use `localhost` instead of `db`):

```bash
pip install -r requirements.txt
uvicorn api:app --reload
```

Interactive documentation is available at `http://127.0.0.1:8000/docs`.

![API docs](docs/api-docs.png)

### Authentication

Every `/expenses` request needs an `X-API-Key` header. To get a key, send `/apikey` to the Telegram bot. The key is linked to your Telegram account, so the API shows the same expenses as the bot.

The database stores only a SHA-256 hash of each key, never the key itself, so the bot can show a key only once. Running `/apikey` again creates a new key and turns off the old one.

```bash
curl -H "X-API-Key: YOUR_KEY" http://127.0.0.1:8000/expenses
```

### Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Health check, no key needed |
| GET | `/expenses` | List your expenses |
| GET | `/expenses/total` | Total of your expenses, for example `{"total": 25}` (`0` when you have no expenses) |
| POST | `/expenses` | Create an expense, body: `{"name": "Coffee", "price": 5, "category": "drink"}` (returns 201) |
| DELETE | `/expenses/{expense_id}` | Delete one of your expenses (returns 204) |

| Status | When |
|---|---|
| 401 | The API key is wrong |
| 404 | The expense does not exist or belongs to another user |
| 422 | The `X-API-Key` header is missing or the request body is invalid |

## Tests

The tests use FastAPI's `TestClient` and a separate SQLite database (`test.db`), so they never touch real data. A fixture recreates the tables before every test, so each test starts from an empty database.

```bash
pip install -r requirements-dev.txt
pytest
```

To see the test coverage (currently 80%):

```bash
pytest --cov=app --cov=api --cov-report=term-missing
```

GitHub Actions runs the same tests with coverage on every push and pull request (`.github/workflows/tests.yml`). It also builds an empty database from the Alembic migrations and runs `alembic check`, so a model change without a migration fails the build. The badge at the top of this page shows the result of the latest run.

## Deployment

The bot, the API, PostgreSQL and Redis run on a small VPS (DigitalOcean) with Docker Compose.

Deployment is automatic. After every push to `main`, GitHub Actions runs the tests, and only if they pass, the `deploy` job connects to the server over SSH. The server pulls the new code, rebuilds the containers, removes old images and waits until `/health` answers. The deploy key is stored in GitHub Secrets and is restricted on the server, so it can only run the deploy script and nothing else. The server's host key is checked too.

The API is not exposed to the internet yet. It listens on `127.0.0.1` and I reach it through an SSH tunnel:

```bash
ssh -L 8001:127.0.0.1:8000 user@server
```

Then the docs are available at `http://127.0.0.1:8001/docs`.

## CLI Version

With the database running, you can also use the command-line interface:

```bash
python main.py
```

## What I Learned

Building this project, I practiced OOP, async programming, working with a relational database through an ORM, containerizing an application with Docker, and deploying it to a VPS. With the REST API I learned dependency injection in FastAPI, API key authentication with hashed keys, and testing with pytest, dependency overrides and fixtures. Later I added database migrations with Alembic (including a baseline for a production database that already had data), test coverage, and a CI/CD pipeline that tests every push and deploys `main` to the server automatically.

## Roadmap

- HTTPS with a reverse proxy, so the API can be opened to the internet
- Inline keyboard buttons in the bot instead of text commands