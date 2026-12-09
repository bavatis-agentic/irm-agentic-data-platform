import json
import sqlite3
from contextlib import closing

from fastapi import HTTPException

from app.backend.runtime import config

DATA_DB = config.SQLITE_DB
REQUIRED_TABLES = {
    "employees",
    "employee_skill_years",
    "employee_projects",
    "employee_languages",
    "change_log",
}


def database_status() -> tuple[bool, str]:
    if not DATA_DB.is_file():
        return False, "System of record is missing. Add the employee profile dataset, then run `python run.py build-db`."
    try:
        with sqlite3.connect(DATA_DB) as con:
            tables = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing = sorted(REQUIRED_TABLES - tables)
        if missing:
            names = ", ".join(missing)
            return False, f"System of record is incomplete (missing tables: {names}). Rebuild it with `python run.py build-db`."
    except sqlite3.Error:
        return False, "System of record could not be opened. Check the data volume and database file."
    return True, "System of record is ready."


def require_database() -> None:
    ready, detail = database_status()
    if not ready:
        raise HTTPException(status_code=503, detail=detail)


def connect() -> sqlite3.Connection:
    from core.sys.change_detection import connect as connect_database

    return connect_database(DATA_DB)


def decode(value):
    if value is None:
        return None
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return value
