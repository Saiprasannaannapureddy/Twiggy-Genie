from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from fastapi import FastAPI

from backend.app.core.database import Base, engine
from backend.app.models import db_models

from backend.mcp_server import (
    mcp_app,
    mcp_starlette_app
)

from backend.app.routers.auth_router import router as auth_router
from backend.app.routers.order_router import router as order_router
from backend.app.routers.cart_router import router as cart_router
from backend.app.routers.restaurant_router import router as restaurant_router
from backend.app.routers.menu_router import router as menu_router
from backend.app.routers.search_router import router as search_router
from backend.app.routers.genie_router import router as genie_router

from backend.app.services.catalog_service import get_dataset_summary


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp_starlette_app.router.lifespan_context(mcp_starlette_app):
        yield


app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering application",
    version="1.0.0",
    lifespan=lifespan
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "https://twiggy-genie-cyan-ten.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


app.include_router(auth_router)
app.include_router(restaurant_router)
app.include_router(menu_router)
app.include_router(search_router)
app.include_router(cart_router)
app.include_router(order_router)
app.include_router(genie_router)

app.mount("/mcp", mcp_app)

Base.metadata.create_all(bind=engine)


@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie!",
        "status": "API is running successfully"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }


@app.get("/dataset-summary")
def dataset_summary():
    return get_dataset_summary()
