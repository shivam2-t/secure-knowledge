
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import create_tables
from app.auth.routes import router as auth_router
from app.api.ask import router as search_router, ask_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    yield


app = FastAPI(
    title="Secure Knowledge Assistant",
    description="Secure company document assistant",
    version="1.0.0",
    lifespan=lifespan
)


# Register API routers
app.include_router(auth_router)
app.include_router(search_router)
app.include_router(ask_router)


@app.get("/")
def home():
    return {
        "message": "Secure Knowledge Assistant API is running",
        "status": "healthy",
        "version": "1.0.0"
    }
@app.get("/health")
def health():
    return {
        "status": "healthy"
    }