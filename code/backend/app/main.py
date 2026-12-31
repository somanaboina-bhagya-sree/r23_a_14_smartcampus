from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from app import models  # noqa: F401
from app.api import auth, complaints, misc
from app.constants import DEPARTMENTS
from app.core.config import settings
from app.core.logging import log
from app.db.session import Base, SessionLocal, engine, ensure_schema


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)  # dev convenience; production uses Alembic migrations
    ensure_schema()  # adds users.roll_no to databases made by an older version
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        for n in DEPARTMENTS:
            if not db.scalar(select(models.Department).where(models.Department.name == n)):
                db.add(models.Department(name=n))
        db.commit()
    try:
        from app.services.retention import purge_old_complaints
        with SessionLocal() as db2:
            purge_old_complaints(db2)
    except Exception:
        log.exception("Retention purge failed (non-fatal)")
    if settings.JWT_SECRET.startswith("dev-only"):
        log.warning("Using insecure dev JWT secret. Set JWT_SECRET in .env")
    yield


app = FastAPI(title="SmartCampus AI API", version="1.0.0", lifespan=lifespan,
              description="Campus complaint management with NLP, priority prediction, YOLO and RAG chatbot.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
for r in (auth.router, complaints.router, misc.router):
    app.include_router(r, prefix="/api/v1")


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/health")
def health():
    from app.ai import text_classifier, priority, yolo_detector
    return {"status": "ok", "text_model": text_classifier._load() is not None,
            "priority_model": priority._load() is not None, "yolo": yolo_detector.available(),
            "gemini": bool(settings.GEMINI_API_KEY),
            "photo_ai": bool(settings.GEMINI_API_KEY or settings.YOLO_WEIGHTS)}


# Serve the built web app (web/dist) from the same server when it exists: `cd web && npm run build`.
# Registered last so /api, /docs and /health keep priority. The app uses hash routing, so no SPA fallback is needed.
WEB_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"
if WEB_DIST.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")
