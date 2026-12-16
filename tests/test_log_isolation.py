"""Tests must not append to the repository logs/zapret2.log."""
from pathlib import Path

from core import applog


def test_applog_is_isolated_from_repo_logs():
    repo_log = Path(__file__).resolve().parents[1] / "logs" / "zapret2.log"
    assert applog.log_path().resolve() != repo_log.resolve()
    applog.log("test-isolation", "probe")
    assert applog.log_path().is_file()
