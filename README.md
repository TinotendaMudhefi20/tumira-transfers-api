# Tumira Transfers API

A small money-transfer system: customers send USD to recipients they have saved, and the
service works out the fee, stores the transfer as `PENDING`, and lets a pending transfer be
cancelled. It has a REST API and a simple web page on top of it, both served by the same app. I built it as the take-home practical for the Wiremit Graduate Trainee (Engineering)
role. It is a learning/assessment project and is not Wiremit's system.

**Where I focused:** backend correctness and data integrity. I spent most of my time on exact
money handling, a schema that refuses bad data by itself, and tests that try to break both. I
also wanted a setup that starts cleanly from a fresh clone (Docker + CI), so the demo is boring
in the good way.

## Contents

- [Web interface](#the-web-interface) · [Architecture](#architecture) · [Technology choices](#technology-choices) · [Database design](#database-design)
- [Fee calculation](#fee-calculation) · [API](#api) · [Assumptions](#assumptions)
- [Security and data integrity](#security-and-data-integrity)
- [Run it locally](#run-it-locally-no-docker-no-postgresql) · [Run it with Docker](#run-it-with-docker) · [Tests](#run-the-tests) · [Sample requests](#sample-requests) · [SQL queries](#the-sql-queries)
- [Known limitations](#known-limitations) · [What I would do next](#what-i-would-do-next)

## Architecture

One Django project with one app (`transfers`). It is a small modular monolith with a layer per job:

```
HTTP (views.py) -> validation (serializers.py) -> rules + DB (services.py) -> models.py
                                         \-> money.py, lifecycle.py   (pure Python, no Django)
```

| File | Job |
|---|---|
| `transfers/money.py` | Limits, `calculate_fee`, `build_quote`. No Django imports. |
| `transfers/lifecycle.py` | Statuses and which transitions are allowed. |
| `transfers/services.py` | Create, get, cancel, list. Transactions and business rules live here. |
| `transfers/serializers.py` | Checks the shape of requests and renders responses. No business rules. |
| `transfers/views.py` | Thin: parse, call a service, return a response. Also serves the web page. |
| `transfers/ui/index.html` | The web interface: one static page with plain JavaScript that calls the API. |
| `transfers/errors.py` | Domain errors, and the single handler that gives every error the same JSON shape. |
| `transfers/models.py` | Unmanaged models mapped onto the tables in `db/schema.sql`. |
| `db/` | `schema.sql`, `seed.sql`, `queries.sql` (PostgreSQL), plus SQLite copies in `db/sqlite/`. |
| `tests/` | Fee tests, endpoint tests, and tests that hit the schema constraints directly. |

I did not add repositories or interfaces. The ORM is called straight from the services, because
a layer that only forwards calls would be more to explain and no more useful.

## Technology choices

- **Python 3.12, Django 5.2, Django REST Framework.** Plain `APIView` classes and explicit URLs, no
  ViewSets or routers: five endpoints don't need them.
- **PostgreSQL 16** for real constraints and exact `NUMERIC` money.
- **`schema.sql` is the source of truth, and the Django models are `managed = False`.** The brief
  asks for `schema.sql`, and Django migrations would be a second description of the same tables
  that could drift. Docker and the test suite both load the same file, so the CHECK constraints
  are tested for real. Trade-off: no migrations yet (see "What I would do next").
- **pytest + pytest-django**, **ruff**, **gunicorn**, **Docker Compose**, **GitHub Actions**.
  Only four runtime dependencies: Django, DRF, psycopg and gunicorn. No admin, sessions or auth
  apps are installed.

## Database design

Three tables, see `db/schema.sql`.

- **customers**: `id`, `full_name`, `email` (unique ignoring case), `created_at`.
- **recipients**: `id`, `customer_id` (FK), `full_name`, `phone_number`, `created_at`.
- **transfers**: `id`, `customer_id`, `recipient_id`, `amount`, `fee`, `total` (all `NUMERIC(10,2)`),
  `status`, `created_at`, `updated_at`.

What the database enforces on `transfers`, regardless of the application:

| Rule | How |
|---|---|
| Status is one of the four values | `CHECK (status IN (...))` |
| Amount is between 10.00 and 1000.00 | `CHECK` |
| Fee is at least 2.00 | `CHECK` |
| `total = amount + fee` | `CHECK` |
| **The recipient belongs to the transfer's customer** | Composite foreign key `(recipient_id, customer_id) -> recipients(id, customer_id)` |
| Nothing cascades away | `ON DELETE RESTRICT` on every foreign key |

The composite foreign key is the part I like most: even if my code had an ownership bug, Postgres
would refuse the row. I deliberately did **not** put the 3% formula in a CHECK, because a future
rate change would make old, correct rows invalid.

Indexes: `transfers (customer_id, created_at DESC)` for the customer listing, and a small partial
index on `created_at WHERE status = 'PENDING'` for the "stuck transfers" query.

## Fee calculation

`fee = max(round_half_up(amount * 0.03, 2 decimals), 2.00)`. The customer pays `amount + fee`.

- All money is `decimal.Decimal`. `calculate_fee` raises `TypeError` for floats, so a float cannot
  sneak in by accident.
- **Rounding: half-up.** Python's default for `Decimal` is half-even ("banker's rounding"), which
  turns a fee of 10.005 into 10.00. A customer expects 10.01 on a receipt, and Postgres `round()`
  also rounds half away from zero. Amounts have at most 2 decimal places, so `amount * 0.03` has at
  most 4 and the multiplication is exact. `333.50` is the test that shows the difference.
- Amounts with more than 2 decimal places are rejected (400), not silently rounded.

**What was wrong with the original function:**

1. `amount * 0.3` is 30%, not 3%.
2. `fee == 2` is a comparison that does nothing, not an assignment, so the minimum was never applied.
3. `round(fee)` rounds to a whole number, so cents were lost and the result was an `int`.
4. It used floats, which cannot represent most decimal amounts exactly.

Tests (`tests/test_money.py`) cover the five expected values from the brief, the boundaries around
the minimum fee (66.66, 66.67, 66.84), half-cent rounding, invalid inputs, and a loop over **every
cent from 10.00 to 1000.00** checking fee >= 2.00, two decimal places and `total == amount + fee`.

## API

All errors have one shape: `{"error": {"code": "...", "message": "...", "details": {...}}}`.
Money is returned as strings (`"100.00"`), never JSON floats.

| Endpoint | Success | Errors |
|---|---|---|
| `GET /health` | `200 {"status": "ok"}` | `503 {"status": "error"}` if the database cannot be reached |
| `POST /transfers` | `201` + `Location` header, returns the transfer | `400` invalid input (amount, ids, unknown customer, recipient not owned by customer, bad JSON) |
| `GET /transfers/{id}` | `200` | `404` |
| `PATCH /transfers/{id}/cancel` | `200` with the updated transfer | `404`, or `409` if the transfer is not `PENDING` |
| `GET /customers/{id}/transfers` | `200` array, newest first | `404` unknown customer, `400` invalid `?status=` |
| `GET /customers` | `200` array of `{id, fullName}` | |
| `GET /customers/{id}/recipients` | `200` array of `{id, fullName}` | `404` unknown customer |
| `GET /quote?amount=100.00` | `200 {"amount","fee","total"}` | `400` same amount rules as `POST /transfers` |

The first five rows are the endpoints from the brief. The last three are read-only helpers that the
web page needs (who can I pick, who can they send to, what will it cost). They expose only ids and names.

`POST /transfers` body: `{"customerId": 1, "recipientId": 1, "amount": "100.00"}`.
`?status=` is case-insensitive (`paid` works) and an unknown value is a `400` listing the valid ones,
not silently ignored.

**Cancelling** is a single `UPDATE ... WHERE id = ? AND status = 'PENDING'`. If no row changed, I look
the transfer up to decide between 404 and 409. Two simultaneous cancels cannot both win, and no
explicit locking is needed. Allowed transitions are written down in `transfers/lifecycle.py`.

## Assumptions

The brief left a few things open. This is what I decided:

- An unknown `customerId` on `POST /transfers` is `400` (it is bad input). An unknown customer on
  `GET /customers/{id}/transfers` is `404`, so it can be told apart from a customer with no transfers.
- "Recipient does not exist" and "recipient belongs to someone else" return the **same** message, so
  the API does not reveal which recipient ids exist for other customers.
- Query (b) leaves out `CANCELLED` and `FAILED` transfers, because no money moved and no fee was
  earned. It is one line to change (see `db/queries.sql`).
- Times are UTC, so "this month" starts at midnight UTC (Harare is UTC+2).
- No authentication in this version, so the API trusts the `customerId` it is given.
- Customers and recipients are created by the seed data; the brief has no endpoints for them.
- The amount limits (10-1000) are fixed rules in v1, in both the code and the schema.

## Security and data integrity

**Implemented**

- Exact `Decimal` money; floats rejected.
- Strict validation: types, ranges, 2 decimal places, NaN/Infinity, ids bounded to the BIGINT range.
- ORM only, so every query is parameterised. No string-built SQL.
- Database constraints listed above, including the ownership foreign key.
- Transfer creation runs in a transaction; cancellation is one atomic conditional update.
- Safe errors: no stack traces or database messages in responses, `DEBUG` is off by default, and
  `/health` does not leak connection details.
- Logs contain ids and outcomes only, never request bodies, names or emails.
- No secrets in Git: `.env` is ignored and `.env.example` holds placeholders. `SECRET_KEY` and the
  database password are required, so the app refuses to start without them.
- Docker: the API runs as a non-root user, the database port is bound to `127.0.0.1` only.

**Not implemented (so this is not production-ready)**

- Authentication and authorisation, rate limiting, TLS.
- Idempotency keys, so a retried `POST` creates a duplicate transfer.
- An audit trail of status changes.
- A least-privilege database role, a secrets manager, dependency scanning.
- Real payment processing: nothing moves a transfer from `PENDING` to `PAID`.

## The web interface

Open http://127.0.0.1:8000/ once the server is running (locally or in Docker).

- Pick a customer at the top right ("Signed in as"; there is no login, see limitations).
- **Send money:** choose a saved recipient, type an amount, and the fee and total appear as you type.
  The preview comes from the server (`GET /quote`), so the page never calculates money itself.
  Errors from the API, such as an amount below 10.00, are shown under the form.
- **Transfers:** the customer's transfers, newest first, with a status filter. A `PENDING` transfer
  has a **Cancel** button. If it has already changed state, the API's 409 message is shown.
- Customer 4 has no recipients and no transfers, to show the empty states.

The page is one HTML file with no build step and no framework. Everything from the API is written
into the page with `textContent`, never as HTML.

## Run it locally (no Docker, no PostgreSQL)

For trying the API on a laptop with nothing but Python. This uses SQLite instead of PostgreSQL.
On Windows (Command Prompt):

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-local.txt
copy .env.sqlite.example .env
python manage.py init_local_db
python manage.py runserver
```

Then open http://127.0.0.1:8000/ for the web interface (or `/health` for the API). On Mac/Linux use `source .venv/bin/activate` and `cp` instead of `copy`.

| Command | What it does |
|---|---|
| `python manage.py init_local_db` | Creates `tumira.sqlite3` from `db/sqlite/schema.sql` and loads the sample data. `--reset` starts over. |
| `python manage.py show_queries` | Runs the three queries from the brief and prints the results as tables. |
| `pytest` | Runs the test suite. |

The settings read `.env` automatically (real environment variables win), so there is nothing to
`source` or `set`.

**SQLite is a convenience, not the target.** PostgreSQL is what Docker and CI use. SQLite has no
exact decimal type, so there the money columns are stored as numbers and the `total = amount + fee`
check allows half a cent of float noise. The application still does all money maths with `Decimal`.
`db/sqlite/` mirrors `db/` and has to be kept in step with it. Two tests that check the PostgreSQL
seed and query files are skipped in SQLite mode.

## Run it with Docker

Requires Docker with Compose.

```bash
cp .env.example .env        # then change the password and secret key
docker compose up --build
```

This starts Postgres (loading `db/schema.sql` and `db/seed.sql` on first run) and the API at
http://127.0.0.1:8000. The API waits for the database to be healthy before it starts.

```bash
curl http://127.0.0.1:8000/health
```

The seed scripts only run when the database volume is empty. To start again from scratch:
`docker compose down -v && docker compose up --build`.

Sample data: 4 customers (ids 1-4, customer 4 has never sent a transfer), 5 recipients, and 12
transfers covering all four statuses and every fee tier. Timestamps are relative to "now", so the
queries always have rows to show.

## Run the tests

The tests need a PostgreSQL server (they create and drop their own `test_...` database from `db/schema.sql`).
The simplest source of one is the compose database:

```bash
cp .env.example .env
docker compose up -d db                     # Postgres on 127.0.0.1:5432

python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
ruff check .
```

The settings load `.env` themselves, so no extra step is needed. `.env` needs `DATABASE_ENGINE=postgres`
and `POSTGRES_HOST=localhost` (the defaults in `.env.example`). To test against SQLite instead, see
"Run it locally".

CI (`.github/workflows/ci.yml`) runs ruff and pytest against a Postgres service on every push, then
a second job builds the Docker images, starts the stack, calls `/health`, creates a transfer and
runs `queries.sql`.

## Sample requests

```bash
# Create a transfer (fee 3.00, total 103.00)
curl -i -X POST http://127.0.0.1:8000/transfers \
  -H 'Content-Type: application/json' \
  -d '{"customerId": 1, "recipientId": 1, "amount": "100.00"}'
# HTTP/1.1 201 Created
# {"id":13,"customerId":1,"recipientId":1,"amount":"100.00","fee":"3.00","total":"103.00","status":"PENDING",...}

# Invalid amount -> 400
curl -X POST http://127.0.0.1:8000/transfers -H 'Content-Type: application/json' \
  -d '{"customerId": 1, "recipientId": 1, "amount": "5.00"}'
# {"error":{"code":"validation_error","message":"Invalid input.","details":{"amount":["Amount must be at least 10.00."]}}}

# Recipient that belongs to a different customer -> 400
curl -X POST http://127.0.0.1:8000/transfers -H 'Content-Type: application/json' \
  -d '{"customerId": 1, "recipientId": 3, "amount": "50.00"}'

# Get, cancel, cancel again (409)
curl http://127.0.0.1:8000/transfers/13
curl -X PATCH http://127.0.0.1:8000/transfers/13/cancel
curl -i -X PATCH http://127.0.0.1:8000/transfers/13/cancel
# HTTP/1.1 409 Conflict
# {"error":{"code":"invalid_transfer_state","message":"Transfer 13 is CANCELLED and cannot be cancelled. Only PENDING transfers can be cancelled."}}

# A customer's transfers, newest first, optionally filtered
curl 'http://127.0.0.1:8000/customers/1/transfers'
curl 'http://127.0.0.1:8000/customers/1/transfers?status=pending'
```

## The SQL queries

`db/queries.sql` holds the three queries from the brief, each with a comment:
(a) PENDING transfers older than one hour with customer and recipient names,
(b) total amount and fees per customer this month, highest first,
(c) customers who have never sent a transfer.

With the stack running:

```bash
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < db/queries.sql
```

## Known limitations

- No authentication: anyone can create or cancel a transfer for any customer id.
- A retried `POST /transfers` makes a duplicate (no idempotency key).
- `GET /customers/{id}/transfers` is not paginated.
- Only `PENDING -> CANCELLED` is reachable through the API. `PAID` and `FAILED` exist in the schema
  and lifecycle table but nothing sets them yet.
- No endpoints or screens to create customers or recipients.
- The web page has no login: it lets you act as any customer, which is only acceptable for a demo.
- No migrations: schema changes mean editing `schema.sql` by hand (and the SQLite copy in `db/sqlite/`).
- Trailing slashes are not accepted (`/transfers/` is a 404).

## What I would do next

1. Authentication, and take the customer from the token instead of the request body.
2. Idempotency keys on `POST /transfers`, backed by a unique constraint.
3. A status-history table so every change is auditable, and `PAID`/`FAILED` transitions driven by a
   payment provider.
4. Pagination on the list endpoint.
5. Proper migrations (for example Django-managed schema plus a check that `schema.sql` matches).
6. OpenAPI documentation, structured logging with request ids, and a least-privilege database role.
