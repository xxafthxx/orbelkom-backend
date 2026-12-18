from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .database import create_tables
from .routers import auth, products, quotes


@asynccontextmanager
async def lifespan(app: FastAPI):
    # For a real deployment, replace this with Alembic migrations.
    await create_tables()
    yield


settings = get_settings()
app = FastAPI(
    title="Orbelkom Backend",
    description="B2B product catalogue, stock management and wholesale quotes.",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(products.router)
app.include_router(quotes.router)


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok"}
