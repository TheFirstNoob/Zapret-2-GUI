"""Updater must refuse portable updates from a source checkout."""
from server import api_update


class _Ctx:
    pass


def test_update_start_rejects_source_tree(monkeypatch):
    monkeypatch.setattr(api_update, "checkers_busy", lambda: None)
    monkeypatch.setattr(api_update, "begin_operation", lambda *_a: None)
    monkeypatch.setattr(api_update, "end_operation", lambda *_a: None)
    monkeypatch.setattr(api_update, "_runtime_info", lambda: {"portable": False})
    monkeypatch.setattr(api_update.sys, "frozen", False, raising=False)
    monkeypatch.setattr(api_update.STATE, "updater_state", {"running": False})
    monkeypatch.setattr(api_update.STATE, "update_check_cache",
                        {"available": True, "tag": "Pre-Release-0.13"})
    out = api_update.update_start(_Ctx())
    assert out["status"] == "error"
    assert "исходник" in out["message"].lower()
