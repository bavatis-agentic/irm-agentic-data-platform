from core.sys.ground_truth import load_profile
from core.sys.matching import RecordMatcher
from core.sys.schema import ResumeExtraction

M = RecordMatcher(load_profile())


def test_code_and_name_agree():
    r = M.match(ResumeExtraction(employee_code=10001, full_name="Sample Candidate"))
    assert r.code == 10001 and r.method == "code" and not r.needs_review


def test_code_name_conflict_goes_to_review():
    r = M.match(ResumeExtraction(employee_code=10001, full_name="Other Sample Candidate"))
    assert r.method == "code_name_conflict" and r.needs_review


def test_name_fallback_and_fuzzy():
    assert M.match(ResumeExtraction(full_name="Sample Candidate")).code == 10001
    r = M.match(ResumeExtraction(full_name="Sample Candidte"))      # OCR transposition
    assert r.code == 10001 and r.method == "fuzzy_name" and r.needs_review
    assert M.match(ResumeExtraction(full_name="Nobody Known")).method == "unmatched"
