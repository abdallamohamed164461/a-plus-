"""FastAPI application composition and middleware registration."""
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.core.settings import settings
from app.routers import admin, auth, dean, dev, doctor, student
def create_app() -> FastAPI:
    """Creates the server with contract-compatible routers and CORS origins."""
    app=FastAPI(title="A Plus API")
    app.add_middleware(CORSMiddleware,allow_origins=list(settings.cors_origins),allow_credentials=True,allow_methods=["*"],allow_headers=["*"])
    app.include_router(auth.router)
    app.include_router(student.router)
    app.include_router(doctor.router)
    app.include_router(admin.router)
    app.include_router(dean.router)
    if settings.app_env in {"dev","test"}: app.include_router(dev.router)
    uploads_dir = Path(__file__).resolve().parents[1] / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(uploads_dir)), name="uploads")
    return app
app=create_app()
