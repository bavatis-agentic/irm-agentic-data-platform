"""FastAPI application entry point."""
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.backend.runtime import ROOT
from app.backend.routers import assistant, employees, resumes, review, system

app = FastAPI(title="IRM staffing desk", version="1.0.0")
for router in (system.router, employees.router, review.router, resumes.router, assistant.router):
    app.include_router(router)

dist = ROOT / "app" / "frontend" / "dist"
if dist.is_dir():
    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(dist / "index.html")

    app.mount("/", StaticFiles(directory=dist), name="frontend")
