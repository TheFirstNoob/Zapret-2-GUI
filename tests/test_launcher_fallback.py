"""launcher fallback: preflight, bat write errors, cmd quoting."""
from core import launcher


def test_bat_fallback_does_not_bypass_preflight(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(launcher, "launch_winws2_direct",
                        lambda *a, **k: (None, "missing"))
    monkeypatch.setattr(launcher, "_launch_preflight",
                        lambda *a, **k: (False, "bad input"))
    monkeypatch.setattr(launcher, "write_run_bat",
                        lambda *a, **k: calls.append("write"))
    monkeypatch.setattr(launcher, "launch_winws2_bat",
                        lambda *a, **k: calls.append("bat") or True)
    ok, proc = launcher.launch_winws2(
        tmp_path, tmp_path / "winws2.exe", ["x"])
    assert not ok and proc is None
    assert calls == []


def test_bat_write_error_returns_result(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(launcher, "launch_winws2_direct",
                        lambda *a, **k: (None, "Popen failed"))
    monkeypatch.setattr(launcher, "_launch_preflight",
                        lambda *a, **k: (True, ""))
    monkeypatch.setattr(launcher, "write_run_bat",
                        lambda *a, **k: (_ for _ in ()).throw(OSError("disk")))
    monkeypatch.setattr(launcher, "launch_winws2_bat",
                        lambda *a, **k: calls.append("bat") or True)
    ok, proc = launcher.launch_winws2(
        tmp_path, tmp_path / "winws2.exe", ["x"])
    assert not ok and proc is None
    assert calls == []


def test_bat_path_with_ampersand_is_quoted(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(launcher, "_prepare_winws2_launch", lambda root: None)
    monkeypatch.setattr(launcher, "_wait_winws2_alive", lambda *a, **k: False)

    class FakePopen:
        pid = 1

    def fake_popen(cmd, **kwargs):
        seen["cmd"] = cmd
        return FakePopen()

    monkeypatch.setattr(launcher.subprocess, "Popen", fake_popen)
    bat = tmp_path / "QA&Build" / "run.bat"
    assert launcher.launch_winws2_bat(bat, tmp_path) is False
    assert isinstance(seen["cmd"], str)
    assert seen["cmd"].startswith('cmd.exe /s /c ""')
    assert str(bat) in seen["cmd"]
