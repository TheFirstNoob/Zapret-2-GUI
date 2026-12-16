"""Snapshot/journal and post-restart restore for in-app updates."""
from types import SimpleNamespace

from core import update_restore as ur
from core.config import AppConfig, ConfigManager


def _root(tmp_path):
    (tmp_path / "presets").mkdir()
    (tmp_path / "presets" / "default.txt").write_text("--wf-tcp-out\n443\n", encoding="utf-8")
    (tmp_path / "presets" / "alt.txt").write_text("--wf-tcp-out\n443\n", encoding="utf-8")
    ConfigManager(tmp_path).save(AppConfig(last_profile="alt"))
    return tmp_path


def _journal(tmp_path, **kw):
    data = {"v": ur.JOURNAL_VERSION, "kind": "portable", "to_version": "0.14",
            "profile": "alt", "service_installed": False,
            "service_was_running": False, "controller_was_running": False,
            "was_running": False}
    data.update(kw)
    ur.write_journal(tmp_path, data)
    return data


def test_capture_snapshot_records_profile_and_running_state(tmp_path, monkeypatch):
    _root(tmp_path)
    from core import service_manager
    monkeypatch.setattr(service_manager, "is_installed", lambda: True)
    monkeypatch.setattr(service_manager, "status", lambda: "running")
    snap = ur.capture_snapshot(tmp_path, "exe", "0.14")
    assert snap["profile"] == "alt"
    assert snap["service_was_running"] is True and snap["was_running"] is True
    assert ur.read_journal(tmp_path) == snap


def test_finish_restore_starts_service_with_new_args_and_clears_journal(
        tmp_path, monkeypatch):
    _root(tmp_path)
    _journal(tmp_path, service_installed=True, service_was_running=True,
             was_running=True)
    calls = []
    monkeypatch.setattr(ur, "_build_service_args",
                        lambda root, cfg, profile: calls.append(profile) or ["NEWARG"])
    from core import service_manager
    monkeypatch.setattr(service_manager, "start",
                        lambda args: calls.append(args) or (True, "ok"))
    monkeypatch.setattr("server.app_state.get_controller",
                        lambda: SimpleNamespace(current_strategy=None))
    res = ur.finish_update_restore(tmp_path)
    assert res["restored"] is True and res["started"] is True
    assert res["mode"] == "service" and res["profile"] == "alt"
    assert calls == ["alt", ["NEWARG"]]
    assert ur.read_journal(tmp_path) is None


def test_finish_restore_starts_controller_when_that_was_running(tmp_path, monkeypatch):
    _root(tmp_path)
    _journal(tmp_path, controller_was_running=True, was_running=True)
    seen = {}
    def fake_start(profile, cfg):
        seen["profile"] = profile
        return True, "started"
    monkeypatch.setattr(ur, "_start_controller", fake_start)
    res = ur.finish_update_restore(tmp_path)
    assert res["restored"] is True and res["mode"] == "controller"
    assert seen["profile"] == "alt"
    assert ur.read_journal(tmp_path) is None


def test_finish_restore_does_not_start_when_bypass_was_stopped(tmp_path, monkeypatch):
    _root(tmp_path)
    _journal(tmp_path)
    from core import service_manager
    monkeypatch.setattr(service_manager, "start",
                        lambda *a: (_ for _ in ()).throw(AssertionError))
    res = ur.finish_update_restore(tmp_path)
    assert res["restored"] is True and res["started"] is False
    assert ur.read_journal(tmp_path) is None


def test_finish_restore_keeps_journal_on_service_start_failure(tmp_path, monkeypatch):
    _root(tmp_path)
    _journal(tmp_path, service_installed=True, service_was_running=True,
             was_running=True)
    monkeypatch.setattr(ur, "_build_service_args", lambda *a: ["ARG"])
    from core import service_manager
    monkeypatch.setattr(service_manager, "start", lambda args: (False, "boom"))
    monkeypatch.setattr(service_manager, "install", lambda **k: (False, "boom2"))
    res = ur.finish_update_restore(tmp_path)
    assert res["restored"] is False and "boom" in res["error"]
    assert ur.read_journal(tmp_path) is not None


def test_finish_restore_falls_back_to_default_profile(tmp_path, monkeypatch):
    _root(tmp_path)
    ConfigManager(tmp_path).save(AppConfig(last_profile="gone"))
    _journal(tmp_path, profile="gone", controller_was_running=True,
             was_running=True)
    seen = {}
    monkeypatch.setattr(ur, "_start_controller",
                        lambda p, c: seen.setdefault("p", p) and (True, "ok"))
    res = ur.finish_update_restore(tmp_path)
    assert res["restored"] is True and seen["p"] == "default"
    assert ConfigManager(tmp_path).load().last_profile == "default"


def test_finish_restore_exe_waits_for_data_version_marker(tmp_path, monkeypatch):
    _root(tmp_path)
    _journal(tmp_path, kind="exe")
    (tmp_path / "data_version.txt").write_text("0.0", encoding="utf-8")
    res = ur.finish_update_restore(tmp_path)
    assert res["restored"] is False and "data_version" in res["error"]
    assert ur.read_journal(tmp_path) is not None


def test_stop_for_update_calls_unload_unconditionally(tmp_path, monkeypatch):
    actions = ["WindDivert: выгружен (stop, без перезагрузки)"]
    monkeypatch.setattr(ur, "windivert_emergency_unload", lambda: actions)
    ok, msg, got = ur.stop_for_update(tmp_path, {"was_running": False})
    assert ok is True and got == actions


def test_stop_for_update_fails_when_driver_is_busy(tmp_path, monkeypatch):
    monkeypatch.setattr(ur, "windivert_emergency_unload",
                        lambda: ["WindDivert: драйвер занят - stop не помог"])
    ok, msg, got = ur.stop_for_update(tmp_path, {"was_running": False})
    assert ok is False and "занят" in msg

def test_stop_for_update_orders_service_stop_then_ctrl_then_unload(tmp_path, monkeypatch):
    calls = []
    from core import service_manager, tester_proc
    monkeypatch.setattr(service_manager, "stop",
                        lambda: calls.append("svc") or (True, "ok"))
    monkeypatch.setattr("server.app_state.get_controller",
                        lambda: SimpleNamespace(
                            stop=lambda: calls.append("ctrl") or True))
    monkeypatch.setattr(tester_proc, "any_winws2_running", lambda: False)
    monkeypatch.setattr(ur, "windivert_emergency_unload",
                        lambda: calls.append("wd") or [
                            "WindDivert: выгружен (stop, без перезагрузки)"])
    ok, msg, actions = ur.stop_for_update(
        tmp_path, {"service_was_running": True,
                   "controller_was_running": False, "was_running": True})
    assert ok, msg
    assert calls == ["svc", "ctrl", "wd"]
    assert actions == ["WindDivert: выгружен (stop, без перезагрузки)"]
