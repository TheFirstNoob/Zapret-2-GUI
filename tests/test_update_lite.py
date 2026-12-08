"""lite update notifier must compare against the published release.json, not draft VERSION."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_lite_updater_reads_published_manifest():
    text = (ROOT / "update_lite.ps1").read_text(encoding="utf-8")
    assert "release.json" in text
    assert "main/VERSION" not in text
    assert "ConvertFrom-Json" in text
