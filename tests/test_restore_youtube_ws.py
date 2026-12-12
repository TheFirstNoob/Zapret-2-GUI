"""Restore paths must keep the saved YouTube WS opt-in."""
from types import SimpleNamespace

from core import config
from server import tester_flow


class _State:
    def set_progress(self, *args, **kwargs):
        pass


def test_restore_protection_passes_saved_youtube_ws_flag(tmp_path, monkeypatch):
    cm = config.ConfigManager(tmp_path)
    assert cm.save(config.AppConfig(youtube_ws_segment=True))
    captured: dict = {}
    ctrl = SimpleNamespace(start=lambda profile, **kwargs: (captured.update(kwargs) or True, ""))
    monkeypatch.setattr(tester_flow, "get_config_manager", lambda: cm)
    monkeypatch.setattr(tester_flow, "get_controller", lambda: ctrl)
    ok, _note = tester_flow.restore_protection_after_naked_status(True, False, _State(), False)
    assert ok is True
    assert captured.get("youtube_ws_segment") is True
