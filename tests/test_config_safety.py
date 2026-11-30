"""config: root_dir ownership, quarantine retention, save failure contract."""
import json

from core.config import AppConfig, ConfigManager


def test_root_dir_is_always_manager_root(tmp_path):
    (tmp_path / "zapret2_config.json").write_text(
        json.dumps({"last_profile": "auto"}), encoding="utf-8")
    cm = ConfigManager(tmp_path)
    cfg = cm.load()
    assert cfg.root_dir == str(tmp_path)
    assert cm.save(cfg) is True
    raw = json.loads((tmp_path / "zapret2_config.json").read_text(encoding="utf-8"))
    assert raw["root_dir"] == str(tmp_path)


def test_quarantine_keeps_previous_bad_file(tmp_path):
    old_bad = tmp_path / "zapret2_config.json.bad"
    old_bad.write_text("old-bad", encoding="utf-8")
    (tmp_path / "zapret2_config.json").write_text("[1, 2]", encoding="utf-8")
    ConfigManager(tmp_path).load()
    assert old_bad.read_text(encoding="utf-8") == "old-bad"
    assert (tmp_path / "zapret2_config.json.bad.1").exists()


def test_save_failure_logs_and_returns_false(tmp_path, monkeypatch):
    used = []
    monkeypatch.setattr("core.config._applog",
                        lambda section, msg: used.append(f"{section}: {msg}"))
    monkeypatch.setattr("core.config.os.replace",
                        lambda *a, **k: (_ for _ in ()).throw(OSError("disk full")))
    assert ConfigManager(tmp_path).save(AppConfig()) is False
    assert any("save failed" in line for line in used)
