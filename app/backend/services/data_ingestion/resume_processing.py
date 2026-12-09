from contextlib import closing
from pathlib import Path


def _record_matcher(con):
    import pandas as pd
    from core.sys.matching import RecordMatcher

    profile = pd.read_sql_query("SELECT code AS Code, fullname AS Fullname FROM employees", con)
    return RecordMatcher(profile)


def process_resume(stored_file: Path, provider: str, prompt: str) -> dict:
    from app.backend.services.database import connect
    from app.backend.runtime import config
    from core.sys.ocr import get_provider
    from core.sys.pipeline import process_file

    extractor = get_provider("textlayer", version="v2") if provider == "textlayer" else \
        get_provider("gemini", model=config.GEMINI_OCR_MODEL, prompt_version=prompt)
    with closing(connect()) as con:
        result = process_file(stored_file, extractor, _record_matcher(con), con)
    return {
        "file": result.file,
        "ok": result.ok,
        "match_code": result.match_code,
        "match_method": result.match_method,
        "match_needs_review": result.match_needs_review,
        "review_fields": result.review_fields,
        "changeset": result.changeset and {
            "changes": [change.__dict__ for change in result.changeset.changes],
            "untracked_skills": result.changeset.untracked_skills,
        },
        "change_ids": result.change_ids,
        "latency_s": result.latency_s,
        "errors": result.errors,
    }
