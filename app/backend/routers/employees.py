from contextlib import closing

from fastapi import APIRouter, HTTPException, Query

from app.backend.services.database import connect, require_database

router = APIRouter(prefix="/api/employees", tags=["employees"])


@router.get("")
def employees(q: str = Query(default="", max_length=120), limit: int = Query(default=50, ge=1, le=100)):
    require_database()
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
    with closing(connect()) as con:
        rows = con.execute(sql, params).fetchall()
    return {"employees": [dict(row) for row in rows]}


@router.get("/{code}")
def employee(code: int):
    require_database()
    with closing(connect()) as con:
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
