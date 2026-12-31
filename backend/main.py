from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.database import db_session, init_db
from backend.llm_service import LLMServiceError
from backend.routers.auth import router as auth_router
from backend.routers.evaluation import router as evaluation_router
from backend.routers.sessions import dashboard_router, router as sessions_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize SQLite tables when the server starts."""
    init_db()
    yield


app = FastAPI(
    title="AI Interview Preparation Assistant",
    version="0.1.0",
    lifespan=lifespan,
)


@app.exception_handler(LLMServiceError)
def llm_exception_handler(request: Request, exc: LLMServiceError) -> JSONResponse:
    """Return clean, user-friendly JSON errors for LLM failures."""
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.exception_handler(Exception)
def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Ensure unexpected server errors always return JSON instead of plain text."""
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again."},
    )


@app.get("/api/health")
def health_check() -> dict[str, str]:
    """Verify that the API server and SQLite database are working."""
    with db_session() as conn:
        conn.execute("SELECT 1").fetchone()
    return {"status": "ok", "database": "connected"}


app.include_router(auth_router)
app.include_router(sessions_router)
app.include_router(dashboard_router)
app.include_router(evaluation_router)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/", include_in_schema=False)
def serve_frontend() -> FileResponse:
    """Serve the main HTML page for the web app."""
    return FileResponse(FRONTEND_DIR / "index.html")
