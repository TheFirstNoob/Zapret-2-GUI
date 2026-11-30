"""Controller state: path safety, negative PID cache, stop semantics."""
from core import proc
from core import zapret_controller as zc


def _ctrl(tmp_path):
    return zc.ZapretController(tmp_path)


def test_profile_traversal_rejected(tmp_path):
    ok, err = _ctrl(tmp_path).start("../evil")
    assert not ok
    assert "Недопустимое имя пресета" in err


def test_missing_pid_is_cached(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(proc, "image_pids",
                        lambda *a, **k: calls.append(1) or [])
    ctrl = _ctrl(tmp_path)
    assert ctrl.get_running_pid() is None
    assert ctrl.get_running_pid() is None
    assert len(calls) == 1


def test_stop_returns_true_when_already_stopped(tmp_path):
    ctrl = _ctrl(tmp_path)
    ctrl.current_strategy = "default"
    assert ctrl.stop() is True
    assert ctrl.current_strategy is None


def test_start_caches_managed_pid(tmp_path, monkeypatch):
    (tmp_path / "presets").mkdir()
    (tmp_path / "presets" / "default.txt").write_text("", encoding="utf-8")
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "winws2.exe").write_text("", encoding="utf-8")

    class FakeProc:
        pid = 4242
        returncode = None

        def poll(self):
            return None

    monkeypatch.setattr(zc, "prepare_engine_environment", lambda root: None)
    monkeypatch.setattr(zc, "validate_args", lambda *a, **k: (True, ""))
    monkeypatch.setattr(zc, "launch_winws2", lambda *a, **k: (True, FakeProc()))
    monkeypatch.setattr(proc, "image_pids", lambda *a, **k: [])
    ctrl = _ctrl(tmp_path)
    assert ctrl.start("default")[0] is True
    assert ctrl.get_running_pid() == 4242
