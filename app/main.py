
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from app.database import create_tables
from app.api.ask import ask_router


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
app.include_router(ask_router)


CHAT_PAGE = Path(__file__).parent / "static" / "chat.html"


@app.get("/chat", include_in_schema=False)
def chat_page():
    return FileResponse(CHAT_PAGE, media_type="text/html")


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