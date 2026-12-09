from core.sys import config
from core.sys.extraction_runner import select_sample
from core.sys.ground_truth import load_manifest


def test_manifest_and_sample_resumes_are_available():
    manifest = load_manifest()
    sample = select_sample()

    assert not manifest.empty
    assert len(sample) == 20
    assert all((config.RESUME_DIR / filename).is_file() for filename in manifest.File)
