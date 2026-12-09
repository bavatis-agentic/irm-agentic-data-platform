"""HTTP API and production static-file host for the IRM staffing desk."""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import uuid
from contextlib import closing
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sys"))

from irm import config  # noqa: E402

app = FastAPI(title="IRM staffing desk", version="1.0.0")
DATA_DB = config.SQLITE_DB
REQUIRED_TABLES = {
    "employees", "employee_skill_years", "employee_projects", "employee_languages", "change_log",
}
MAX_UPLOAD_BYTES = 20 * 1024 * 1024


class DecisionRequest(BaseModel):
    change_ids: list[int] = Field(min_length=1, max_length=100)
    approve: bool
    reviewer: str = Field(min_length=1, max_length=120)


class QuestionRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1200)
    embedder: Literal["bge", "lsa"] = "lsa"


def _database_status() -> tuple[bool, str]:
    if not DATA_DB.is_file():
        return False, "System of record is missing. Add the employee profile dataset, then run `python run.py build-db`."
    try:
        with sqlite3.connect(DATA_DB) as con:
            tables = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing = sorted(REQUIRED_TABLES - tables)
        if missing:
            return False, f"System of record is incomplete (missing tables: {', '.join(missing)}). Rebuild it with `python run.py build-db`."
    except sqlite3.Error:
        return False, "System of record could not be opened. Check the data volume and database file."
    return True, "System of record is ready."


def _require_database() -> None:
    ready, detail = _database_status()
    if not ready:
        raise HTTPException(status_code=503, detail=detail)


def _connect() -> sqlite3.Connection:
    from irm.change_detection import connect
    return connect(DATA_DB)


def _record_matcher(con):
    import pandas as pd
    from irm.matching import RecordMatcher

    profile = pd.read_sql_query("SELECT code AS Code, fullname AS Fullname FROM employees", con)
    return RecordMatcher(profile)


def _decode(value):
    if value is None:
        return None
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return value


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/ready")
def readiness():
    ready, detail = _database_status()
    return {"ready": ready, "detail": detail}


@app.get("/api/dashboard")
def dashboard():
    _require_database()
    with closing(_connect()) as con:
        employees = con.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
        skills = con.execute("SELECT COUNT(*) FROM employee_skill_years").fetchone()[0]
        pending = con.execute("SELECT COUNT(*) FROM change_log WHERE status='proposed'").fetchone()[0]
        flagged = con.execute("SELECT COUNT(*) FROM change_log WHERE status='proposed' AND needs_review=1").fetchone()[0]
        latest = con.execute(
            """SELECT c.change_id, c.code, e.fullname, c.field, c.status, c.needs_review,
                      c.created_at, c.source_file
               FROM change_log c JOIN employees e ON e.code=c.code
               ORDER BY c.change_id DESC LIMIT 5"""
        ).fetchall()
    return {
        "employees": employees,
        "skill_records": skills,
        "pending_changes": pending,
        "flagged_changes": flagged,
        "recent_changes": [dict(row) for row in latest],
    }


@app.get("/api/employees")
def employees(q: str = Query(default="", max_length=120), limit: int = Query(default=50, ge=1, le=100)):
    _require_database()
    sql = "SELECT e.code, e.fullname, e.domain, e.title FROM employees e"
    params: list[object] = []
    if q.strip():
        sql += """ WHERE lower(e.fullname) LIKE lower(?) OR lower(e.domain) LIKE lower(?)
                   OR lower(e.title) LIKE lower(?) OR EXISTS (
                       SELECT 1 FROM employee_skill_years s WHERE s.code=e.code AND lower(s.skill) LIKE lower(?)
                   )"""
        term = f"%{q.strip()}%"
        params.extend([term, term, term, term])
    sql += " ORDER BY e.fullname LIMIT ?"
    params.append(limit)
    with closing(_connect()) as con:
        rows = con.execute(sql, params).fetchall()
    return {"employees": [dict(row) for row in rows]}


@app.get("/api/employees/{code}")
def employee(code: int):
    _require_database()
    with closing(_connect()) as con:
        row = con.execute(
            "SELECT code, fullname, domain, title, education, major, school, graduation, certificate, yearofissue "
            "FROM employees WHERE code=?", (code,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="No employee with that code was found.")
        record = dict(row)
        record["skills"] = [dict(r) for r in con.execute(
            "SELECT skill, years FROM employee_skill_years WHERE code=? ORDER BY years DESC, skill", (code,)
        )]
        record["projects"] = [dict(r) for r in con.execute(
            "SELECT project, role, technologies FROM employee_projects WHERE code=? ORDER BY ordinal", (code,)
        )]
        record["languages"] = [dict(r) for r in con.execute(
            "SELECT language, level FROM employee_languages WHERE code=? ORDER BY language", (code,)
        )]
    return record


@app.get("/api/review/queue")
def review_queue():
    _require_database()
    with closing(_connect()) as con:
        rows = con.execute(
            """SELECT c.change_id, c.code, e.fullname, c.field, c.old_value, c.new_value, c.kind,
                      c.needs_review, c.note, c.source_file, c.extractor, c.created_at
               FROM change_log c JOIN employees e ON e.code=c.code
               WHERE c.status='proposed'
               ORDER BY c.needs_review DESC, c.code, c.change_id"""
        ).fetchall()
    changes = []
    for row in rows:
        item = dict(row)
        item["old_value"] = _decode(item["old_value"])
        item["new_value"] = _decode(item["new_value"])
        changes.append(item)
    return {"changes": changes}


@app.post("/api/review/decision")
def review_decision(request: DecisionRequest):
    _require_database()
    reviewer = request.reviewer.strip()
    if not reviewer:
        raise HTTPException(status_code=422, detail="Enter a reviewer name to record this decision.")
    from irm.change_detection import decide
    with closing(_connect()) as con:
        count = decide(con, request.change_ids, request.approve, reviewer)
    return {"decided": count, "status": "approved" if request.approve else "rejected"}


@app.get("/api/audit")
def audit(limit: int = Query(default=50, ge=1, le=100)):
    _require_database()
    from irm.change_detection import audit as get_audit
    with closing(_connect()) as con:
        rows = get_audit(con, limit=limit)
    for row in rows:
        row["old_value"] = _decode(row.get("old_value"))
        row["new_value"] = _decode(row.get("new_value"))
    return {"entries": rows}


@app.post("/api/resumes/process")
def process_resume(file: UploadFile = File(...), provider: Literal["textlayer", "gemini"] = "textlayer",
                   prompt: Literal["v1", "v2"] = "v2"):
    _require_database()
    if provider == "gemini" and not config.GEMINI_API_KEY:
        raise HTTPException(status_code=503, detail="Gemini OCR is not configured. Set GEMINI_API_KEY or use text-layer extraction.")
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
    stored.write_bytes(content)
    try:
        from irm.ocr import get_provider
        from irm.pipeline import process_file
        extractor = get_provider("textlayer", version="v2") if provider == "textlayer" else \
            get_provider("gemini", model=config.GEMINI_OCR_MODEL, prompt_version=prompt)
        with closing(_connect()) as con:
            result = process_file(stored, extractor, _record_matcher(con), con)
        return {
            "file": result.file, "ok": result.ok, "match_code": result.match_code,
            "match_method": result.match_method, "match_needs_review": result.match_needs_review,
            "review_fields": result.review_fields, "changeset": result.changeset and {
                "changes": [change.__dict__ for change in result.changeset.changes],
                "untracked_skills": result.changeset.untracked_skills,
            },
            "change_ids": result.change_ids, "latency_s": result.latency_s,
            "errors": result.errors,
        }
    except (ImportError, ModuleNotFoundError) as exc:
        raise HTTPException(status_code=503, detail=f"Resume processing dependencies are unavailable: {exc}") from exc
    finally:
        stored.unlink(missing_ok=True)
        upload_dir.rmdir()


@app.post("/api/assistant/ask")
def ask(request: QuestionRequest):
    _require_database()
    bm25_path = config.INDEX_DIR / "bm25.pkl"
    chroma_path = config.INDEX_DIR / "chroma"
    if not bm25_path.is_file() or not chroma_path.is_dir():
        raise HTTPException(status_code=503, detail="Staffing search indexes are missing. Build them with `python run.py index --embedder lsa` before asking a question.")
    from irm.rag.assistant import AssistantConfig, build
    from irm.guardrails import check_input
    guarded = check_input(request.question)
    if not guarded.allowed:
        return {"text": guarded.refusal, "route": f"guard:{guarded.category}", "sources": [], "offline": not bool(config.GEMINI_API_KEY)}
    assistant = build(request.embedder, AssistantConfig(), DATA_DB)
    if config.GEMINI_API_KEY:
        answer = assistant.ask(request.question)
        return {"text": answer.text, "route": answer.route,
                "sources": [{"id": chunk_id, "text": context}
                            for chunk_id, context in zip(answer.chunk_ids, answer.contexts)],
                "offline": False, "model": answer.model}
    nodes, route = assistant.nodes(request.question)
    return {
        "text": "No Gemini key is configured; showing retrieved resume evidence without a generated answer.",
        "route": route, "offline": True,
        "sources": [{"id": node.node.node_id, "text": node.node.get_content()} for node in nodes],
    }


dist = ROOT / "app" / "frontend" / "dist"
if dist.is_dir():
    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(dist / "index.html")

    app.mount("/", StaticFiles(directory=dist), name="frontend")
