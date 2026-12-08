"""Version sources must not drift (root VERSION vs core.config.VERSION)."""
from pathlib import Path

from core.config import VERSION

ROOT = Path(__file__).resolve().parents[1]


def test_root_version_matches_core_version():
    assert (ROOT / "VERSION").read_text(encoding="utf-8").strip() == VERSION
