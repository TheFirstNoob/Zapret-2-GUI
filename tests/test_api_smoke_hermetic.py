"""api_smoke must run against a temporary root, not the real repository."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_api_smoke_uses_temporary_root():
    text = (ROOT / "tools" / "api_smoke.py").read_text(encoding="utf-8")
    assert "tempfile.mkdtemp" in text
    assert "init(str(REPO)" not in text
    assert "shutil.rmtree(smoke_root" in text
