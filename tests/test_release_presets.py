"""Release preset set has one source of truth: core.updater.RELEASE_PRESETS."""
from pathlib import Path

from core.updater import RELEASE_PRESETS

ROOT = Path(__file__).resolve().parents[1]


def test_all_presets_are_explicitly_release_or_custom():
    stems = {p.stem for p in (ROOT / "presets").glob("*.txt")}
    assert stems - {"custom"} == set(RELEASE_PRESETS)
