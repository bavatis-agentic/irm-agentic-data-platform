from contextlib import closing

from fastapi import APIRouter

from app.backend.services.database import connect, database_status, require_database

router = APIRouter(tags=["system"])


@router.get("/api/health")
def health():
    return {"status": "ok"}


@router.get("/api/ready")
def readiness():
    ready, detail = database_status()
    return {"ready": ready, "detail": detail}


@router.get("/api/dashboard")
def dashboard():
    require_database()
    with closing(connect()) as con:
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
