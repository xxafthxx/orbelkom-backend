# Orbelkom Backend

![tests](https://github.com/xxafthxx/orbelkom-backend/actions/workflows/tests.yml/badge.svg)

An async **FastAPI + PostgreSQL** backend for a B2B wholesale catalogue. It covers product inventory with
data-quality fields, stock management, JWT-authenticated wholesale customers and quote requests with volume
pricing.

## Features

- **Product catalogue** with EAN/GTIN, brand, category, JSON specifications, wholesale, retail and cost prices,
  warehouse location, logistics data and a data-confidence score for imported or scraped records
- **Search, filtering and pagination** by text, category, brand, price range, status and stock
- **Stock management**: set an absolute level or apply a delta. Product status (`active` or `out_of_stock`)
  follows the stock level automatically, and stock can never go negative.
- **Quotes**: customers request a quantity. The price is computed on the server from the catalogue and volume
  tiers (5% off at 100+, 10% off at 500+), never taken from the client. Accepting a quote reserves the stock.
- **Auth**: OAuth2 password flow with JWT bearer tokens and bcrypt-hashed passwords. Customers and admins have
  different permissions.
- **Configuration from the environment** (`pydantic-settings`), with no secrets in the code
- **Tests**: an async pytest suite against an in-process app and SQLite, run on GitHub Actions

## Stack

Python 3.11+ · FastAPI · SQLAlchemy 2.0 (async) · asyncpg · PostgreSQL · Pydantic v2 · PyJWT · bcrypt · pytest

## Quick start

```bash
git clone https://github.com/xxafthxx/orbelkom-backend.git
cd orbelkom-backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # set SECRET_KEY and DATABASE_URL
docker compose up -d                                   # local PostgreSQL (optional)
python -m app.cli create-admin admin@example.com "Warehouse"   # asks for a password
uvicorn app.main:app --reload
```

Interactive docs: http://localhost:8000/docs

## API

| Method | Path | Who | Description |
|---|---|---|---|
| `POST` | `/auth/register` | public | Create a wholesale customer account |
| `POST` | `/auth/token` | public | Log in (OAuth2 form) and receive a JWT |
| `GET` | `/auth/me` | user | Current account |
| `GET` | `/products` | user | Search, filter and paginate the catalogue |
| `GET` | `/products/{id}` | user | Product details |
| `POST` | `/products` | admin | Create a product |
| `PATCH` | `/products/{id}` | admin | Partially update a product |
| `PUT` | `/products/{id}/stock` | admin | Set the stock (`stock_level`) or adjust it (`delta`) |
| `POST` | `/quotes` | user | Request a quote. The price is computed on the server. |
| `GET` | `/quotes` | user | Own quotes (admins see all) |
| `PATCH` | `/quotes/{id}/status` | admin | Accept or reject. Accepting reserves stock. |
| `GET` | `/health` | public | Health check |

## Project layout

```
app/
  main.py          app factory, CORS, routers
  config.py        settings from environment / .env
  database.py      async engine, session dependency
  models.py        SQLAlchemy models: User, Product, Quote
  schemas.py       Pydantic request/response models
  security.py      bcrypt, JWT, auth dependencies
  cli.py           create-admin command
  routers/         auth, products (+ stock), quotes
tests/test_api.py  end-to-end API tests
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Production notes

Tables are created on startup for convenience. A real deployment should use Alembic migrations, a strong
`SECRET_KEY` and a restricted `CORS_ORIGINS`.

---

© xxafthxx. All rights reserved. The source is published for portfolio purposes.
