from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import pytest

_APP_LOG_TMP = tempfile.TemporaryDirectory(prefix="zapret2_test_logs_")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

@pytest.fixture(autouse=True)
def _isolate_applog(monkeypatch):
    """Keep applog writes out of the working tree during tests."""
    from core import applog
    monkeypatch.setattr(applog, "log_dir", lambda: Path(_APP_LOG_TMP.name))
    yield
