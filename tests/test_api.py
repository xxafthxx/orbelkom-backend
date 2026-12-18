import os

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test.db"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256"

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.cli import create_admin  # noqa: E402
from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

PRODUCT = {
    "ean_gtin": "4006381333931",
    "brand": "Lumina",
    "category": "Ceiling Lights",
    "sub_category": "LED",
    "description": "Round LED panel, 24 W, 3000 K",
    "specifications": {"wattage": 24, "voltage": 230},
    "wholesale_price": "20.00",
    "retail_price": "34.90",
    "stock_level": 600,
}


@pytest.fixture(autouse=True)
async def fresh_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()
    if os.path.exists("test.db"):
        os.remove("test.db")


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def token(client, email, password="password123", company="Acme Ltd"):
    await client.post("/auth/register", json={"email": email, "company_name": company, "password": password})
    r = await client.post("/auth/token", data={"username": email, "password": password})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def admin_headers(client):
    await create_admin("admin@example.com", "Warehouse", "adminpass123")
    r = await client.post("/auth/token", data={"username": "admin@example.com", "password": "adminpass123"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def test_health(client):
    assert (await client.get("/health")).json() == {"status": "ok"}


async def test_register_login_and_duplicate(client):
    headers = await token(client, "buyer@example.com")
    me = await client.get("/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["email"] == "buyer@example.com"
    dup = await client.post("/auth/register", json={"email": "BUYER@example.com", "company_name": "X",
                                                     "password": "password123"})
    assert dup.status_code == 409
    bad = await client.post("/auth/token", data={"username": "buyer@example.com", "password": "wrong-pass"})
    assert bad.status_code == 401


async def test_catalogue_requires_auth_and_admin_for_writes(client):
    assert (await client.get("/products")).status_code == 401
    customer = await token(client, "buyer@example.com")
    assert (await client.post("/products", json=PRODUCT, headers=customer)).status_code == 403


async def test_product_crud_filters_and_stock(client):
    admin = await admin_headers(client)
    r = await client.post("/products", json=PRODUCT, headers=admin)
    assert r.status_code == 201
    pid = r.json()["id"]
    assert (await client.post("/products", json=PRODUCT, headers=admin)).status_code == 409

    page = (await client.get("/products", params={"category": "Ceiling Lights", "max_price": 25}, headers=admin)).json()
    assert page["total"] == 1 and page["items"][0]["brand"] == "Lumina"
    assert (await client.get("/products", params={"min_price": 30}, headers=admin)).json()["total"] == 0

    r = await client.put(f"/products/{pid}/stock", json={"delta": -600}, headers=admin)
    assert r.json()["stock_level"] == 0 and r.json()["status"] == "out_of_stock"
    assert (await client.put(f"/products/{pid}/stock", json={"delta": -1}, headers=admin)).status_code == 409
    assert (await client.put(f"/products/{pid}/stock", json={}, headers=admin)).status_code == 422


async def test_quote_pricing_and_acceptance(client):
    admin = await admin_headers(client)
    pid = (await client.post("/products", json=PRODUCT, headers=admin)).json()["id"]
    buyer = await token(client, "buyer@example.com")

    small = (await client.post("/quotes", json={"product_id": pid, "quantity": 10}, headers=buyer)).json()
    assert small["unit_price"] == "20.00" and small["total"] == "200.00"
    bulk = (await client.post("/quotes", json={"product_id": pid, "quantity": 500}, headers=buyer)).json()
    assert bulk["unit_price"] == "18.00"
    too_many = await client.post("/quotes", json={"product_id": pid, "quantity": 601}, headers=buyer)
    assert too_many.status_code == 409

    other = await token(client, "other@example.com")
    assert (await client.get("/quotes", headers=other)).json() == []
    assert len((await client.get("/quotes", headers=admin)).json()) == 2

    r = await client.patch(f"/quotes/{bulk['id']}/status", json={"status": "accepted"}, headers=admin)
    assert r.json()["status"] == "accepted"
    stock = (await client.get(f"/products/{pid}", headers=admin)).json()["stock_level"]
    assert stock == 100
    again = await client.patch(f"/quotes/{bulk['id']}/status", json={"status": "rejected"}, headers=admin)
    assert again.status_code == 409
