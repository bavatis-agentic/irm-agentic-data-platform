import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.backend import api_conn as api
from app.backend.runtime import config
from app.backend.services import database
from app.backend.services.data_ingestion.resume_processing import _record_matcher


def make_database(path: Path) -> None:
    with sqlite3.connect(path) as con:
        con.executescript("""
            CREATE TABLE employees (
                code INTEGER PRIMARY KEY, fullname TEXT, domain TEXT, title TEXT,
                education TEXT, major TEXT, school TEXT, graduation INTEGER,
                certificate TEXT, yearofissue INTEGER
            );
            CREATE TABLE employee_skill_years (code INTEGER, skill TEXT, years REAL);
            CREATE TABLE employee_projects (
                code INTEGER, ordinal INTEGER, project TEXT, role TEXT, technologies TEXT
            );
            CREATE TABLE employee_languages (code INTEGER, language TEXT, level TEXT);
            CREATE TABLE change_log (
                change_id INTEGER PRIMARY KEY AUTOINCREMENT, code INTEGER, field TEXT,
                old_value TEXT, new_value TEXT, source_file TEXT, source_sha256 TEXT,
                extractor TEXT, status TEXT, reviewer TEXT, created_at TEXT, decided_at TEXT
            );
            INSERT INTO employees VALUES (101, 'Avery Nguyen', 'Engineering', 'Senior', 'BS', 'Computing', 'State University', 2020, NULL, NULL);
            INSERT INTO employee_skill_years VALUES (101, 'Python', 4.0);
            INSERT INTO change_log (code, field, old_value, new_value, source_file, status)
                VALUES (101, 'skill:Python', '3.0', '4.0', 'avery.pdf', 'proposed');
        """)


def test_readiness_explains_missing_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATA_DB", tmp_path / "missing.db")
    client = TestClient(api.app)

    response = client.get("/api/ready")

    assert response.status_code == 200
    assert response.json() == {
        "ready": False,
        "detail": "System of record is missing. Add the employee profile dataset, then run `python run.py build-db`.",
    }
    assert client.get("/api/dashboard").status_code == 503


def test_real_employee_search_and_review_decision_is_audited(tmp_path, monkeypatch):
    db = tmp_path / "irm.db"
    make_database(db)
    monkeypatch.setattr(database, "DATA_DB", db)
    client = TestClient(api.app)

    assert client.get("/api/ready").json()["ready"] is True
    assert client.get("/api/employees?q=python").json()["employees"] == [{
        "code": 101, "fullname": "Avery Nguyen", "domain": "Engineering", "title": "Senior",
    }]
    pending = client.get("/api/review/queue").json()["changes"]
    assert pending[0]["new_value"] == 4.0
    response = client.post("/api/review/decision", json={
        "change_ids": [pending[0]["change_id"]], "approve": True, "reviewer": "HR reviewer",
    })
    assert response.json() == {"decided": 1, "status": "approved"}
    assert client.get("/api/review/queue").json()["changes"] == []
    audit = client.get("/api/audit").json()["entries"]
    assert audit[0]["reviewer"] == "HR reviewer"
    assert audit[0]["status"] == "approved"


def test_search_does_not_expose_sensitive_employee_fields(tmp_path, monkeypatch):
    db = tmp_path / "irm.db"
    make_database(db)
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE hr_sensitive (code INTEGER, income REAL, phone TEXT)")
        con.execute("INSERT INTO hr_sensitive VALUES (101, 999999, '+1-555-0100')")
    monkeypatch.setattr(database, "DATA_DB", db)
    client = TestClient(api.app)

    result = client.get("/api/employees").json()["employees"][0]

    assert result == {"code": 101, "fullname": "Avery Nguyen", "domain": "Engineering", "title": "Senior"}


def test_resume_matching_uses_the_system_of_record_without_source_csv(tmp_path, monkeypatch):
    db = tmp_path / "irm.db"
    make_database(db)
    monkeypatch.setattr(database, "DATA_DB", db)
    with closing(database.connect()) as con:
        matcher = _record_matcher(con)

    matched = matcher.match(SimpleNamespace(employee_code=101, full_name="Avery Nguyen"))
    assert matched.code == 101


def test_staffing_question_explains_missing_search_index(tmp_path, monkeypatch):
    db = tmp_path / "irm.db"
    make_database(db)
    monkeypatch.setattr(database, "DATA_DB", db)
    monkeypatch.setattr(config, "INDEX_DIR", tmp_path / "missing-index")
    client = TestClient(api.app)

    response = client.post("/api/assistant/ask", json={"question": "Find Python experience"})

    assert response.status_code == 503
    assert "python run.py index --embedder lsa" in response.json()["detail"]
