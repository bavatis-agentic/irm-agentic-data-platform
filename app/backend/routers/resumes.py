import re
import uuid
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.backend.runtime import config
from app.backend.services.data_ingestion.resume_processing import process_resume
from app.backend.services.database import require_database

router = APIRouter(prefix="/api/resumes", tags=["resumes"])
MAX_UPLOAD_BYTES = 20 * 1024 * 1024


@router.post("/process")
def process_resume_upload(
    file: UploadFile = File(...),
    provider: Literal["textlayer", "gemini"] = "textlayer",
    prompt: Literal["v1", "v2"] = "v2",
):
    require_database()
    if provider == "gemini" and not config.GEMINI_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="Gemini OCR is not configured. Set GEMINI_API_KEY or use text-layer extraction.",
        )
    name = Path(file.filename or "resume.pdf").name
    if Path(name).suffix.lower() != ".pdf":
        raise HTTPException(status_code=415, detail="Only PDF resumes are supported.")
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Resume exceeds the 20 MB upload limit.")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="The uploaded file is not a valid PDF.")

    upload_dir = config.INTERIM / "uploads" / uuid.uuid4().hex
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored = upload_dir / re.sub(r"[^A-Za-z0-9._-]", "_", name)
    try:
        stored.write_bytes(content)
        try:
            return process_resume(stored, provider, prompt)
        except (ImportError, ModuleNotFoundError) as exc:
            raise HTTPException(
                status_code=503,
                detail=f"Resume processing dependencies are unavailable: {exc}",
            ) from exc
    finally:
        stored.unlink(missing_ok=True)
        upload_dir.rmdir()
