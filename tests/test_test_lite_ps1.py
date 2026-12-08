"""Lite self-test must not write the bundled list-exclude.txt (updates overwrite it)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_lite_test_writes_user_exclude_list_without_bom():
    text = (ROOT / "test_lite.ps1").read_text(encoding="utf-8")
    assert "lists\\list-exclude-user.txt" in text
    assert "lists\\list-exclude.txt" not in text
    assert "UTF8Encoding($false)" in text
