from contextlib import closing

from fastapi import APIRouter, HTTPException, Query

from app.backend.schemas import DecisionRequest
from app.backend.services.database import connect, decode, require_database

router = APIRouter(prefix="/api", tags=["review"])


@router.get("/review/queue")
def review_queue():
    require_database()
    with closing(connect()) as con:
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
        item["old_value"] = decode(item["old_value"])
        item["new_value"] = decode(item["new_value"])
        changes.append(item)
    return {"changes": changes}


@router.post("/review/decision")
def review_decision(request: DecisionRequest):
    require_database()
    reviewer = request.reviewer.strip()
    if not reviewer:
        raise HTTPException(status_code=422, detail="Enter a reviewer name to record this decision.")
    from core.sys.change_detection import decide

    with closing(connect()) as con:
        count = decide(con, request.change_ids, request.approve, reviewer)
    return {"decided": count, "status": "approved" if request.approve else "rejected"}


@router.get("/audit")
def audit(limit: int = Query(default=50, ge=1, le=100)):
    require_database()
    from core.sys.change_detection import audit as get_audit

    with closing(connect()) as con:
        rows = get_audit(con, limit=limit)
    for row in rows:
        row["old_value"] = decode(row.get("old_value"))
        row["new_value"] = decode(row.get("new_value"))
    return {"entries": rows}
