"""Opt-in YouTube WS configuration, scope, and restart wiring (offline)."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import config, launcher, service_manager, update_verify, updater
from server import api_cdn, api_config, api_control, api_service, api_update
from tools import args_golden

ROOT = Path(__file__).resolve().parents[1]
WS_ACTION = "--lua-desync=wssize:wsize=1:scale=1"
RAW = "!tcp or tcp.Syn or tcp.Rst or tcp.Fin or tcp.PayloadLength>0" \
      " or (outbound and tcp.Ack and tcp.DstPort==443)"


def test_youtube_ws_config_default_and_types(tmp_path):
    assert config.ConfigManager(tmp_path).load().youtube_ws_segment is False
    assert config.ConfigManager(tmp_path).load().youtube_ws_fixer is True
    path = tmp_path / "zapret2_config.json"
    for raw, expected in [(True, True), ("on", True), (False, False),
                          ("false", False), ("invalid", False), ([], False)]:
        path.write_text(json.dumps({"youtube_ws_segment": raw}), encoding="utf-8")
        assert config.ConfigManager(tmp_path).load().youtube_ws_segment is expected


def test_config_api_persists_opt_in_and_rejects_non_boolean(tmp_path, monkeypatch):
    cm = config.ConfigManager(tmp_path)
    monkeypatch.setattr(api_config, "get_config_manager", lambda: cm)
    monkeypatch.setattr(api_config, "checkers_busy", lambda: None)
    assert api_config.get_config(None)["config"]["youtube_ws_segment"] is False
    assert api_config.save_config(None, {"youtube_ws_segment": "false"})["status"] == "error"
    assert api_config.save_config(None, {"youtube_ws_segment": True})["status"] == "ok"
    assert config.ConfigManager(tmp_path).load().youtube_ws_segment is True
    assert api_config.get_config(None)["config"]["youtube_ws_segment"] is True
    assert api_config.save_config(None, {"youtube_ws_segment": False})["status"] == "ok"
    assert config.ConfigManager(tmp_path).load().youtube_ws_segment is False


def test_off_matches_preexisting_golden_config_bytes():
    want = json.loads(args_golden.GOLDEN.read_text(encoding="utf-8"))
    for label, case in args_golden._matrix():
        if case.get("youtube_ws_segment"):
            continue  # WS-specific golden cases are asserted separately
        actual, _ = args_golden._build({**case, "youtube_ws_segment": False})
        assert launcher._conf_text(actual).encode() == launcher._conf_text(want[label]).encode(), label


RELEASE_PRESETS = sorted(p.stem for p in (ROOT / "presets").glob("*.txt"))


@pytest.mark.parametrize("preset", RELEASE_PRESETS, ids=lambda p: p)
def test_on_adds_segment_for_every_release_preset(preset):
    preset_path = ROOT / "presets" / f"{preset}.txt"
    baseline, _ = args_golden._build({"preset": preset_path})
    off, _ = args_golden._build({"preset": preset_path, "youtube_ws_segment": False})
    on, _ = args_golden._build({"preset": preset_path, "youtube_ws_segment": True})
    assert launcher._conf_text(off).encode() == launcher._conf_text(baseline).encode()
    assert launcher._conf_text(on).encode() != launcher._conf_text(off).encode()
    assert on.count(WS_ACTION) == 1
    assert any("googlevideo-wssize-test" in a for a in on)


@pytest.mark.parametrize("kind", ["inline", "separate", "file", "already-empty"])
def test_on_merges_existing_raw_filter_without_duplicates(tmp_path, kind):
    predicate = "not loopback or ifIdx==7"
    if kind == "inline":
        raw_args = f"--wf-raw-filter={predicate}\n"
    elif kind == "file":
        raw_file = tmp_path / "raw.txt"
        raw_file.write_text("not loopback\nor ifIdx==7\n", encoding="utf-8")
        raw_args = f"--wf-raw-filter=@{raw_file}\n"
    else:
        raw_args = f"--wf-raw-filter\n{predicate}\n"
    if kind == "already-empty":
        raw_args += "--wf-tcp-empty=1\n"
    preset = tmp_path / "default.txt"
    preset.write_text(raw_args + (ROOT / "presets" / preset.name).read_text(encoding="utf-8"),
                      encoding="utf-8")
    actual, _ = args_golden._build({"preset": preset, "youtube_ws_segment": True})
    # 1.0.9 semantics: keep the user's raw filter untouched, never append
    # the old OR-override predicate (it would be ANDed and kill capture).
    assert not any("outbound and tcp.Ack" in arg for arg in actual)
    assert any("not loopback" in arg or "raw.txt" in arg for arg in actual)
    assert [arg for arg in actual if arg.startswith("--wf-tcp-empty")] == ["--wf-tcp-empty=1"]


def test_on_adds_missing_google_tls_blob_for_custom_preset(tmp_path):
    preset = tmp_path / "custom.txt"
    preset.write_text(
        "--wf-tcp-out\n443\n--lua-init\n@lua/zapret-lib.lua\n\n"
        "--name=stock\n--filter-tcp=443\n--lua-desync=fake:blob=quic_google\n",
        encoding="utf-8")
    on, _ = args_golden._build({"preset": preset, "youtube_ws_segment": True})
    assert "--blob" in on
    assert any(t.startswith("google_tls:@") for t in on)


def _saved_config(root):
    # Explicit legacy fixer=False keeps these tests focused on the segment flag;
    # the app default is now stock wssize_fixer (youtube_ws_fixer=True).
    cm = config.ConfigManager(root)
    assert cm.save(config.AppConfig(youtube_ws_segment=True,
                                    youtube_ws_fixer=False))
    return config.ConfigManager(root)


def test_service_args_use_saved_flag_unless_disabled(tmp_path, monkeypatch):
    cm = _saved_config(tmp_path)
    exe = tmp_path / "bin" / "winws2.exe"
    exe.parent.mkdir()
    for name in (exe.name, "cygwin1.dll", "WinDivert.dll", "WinDivert64.sys"):
        (exe.parent / name).touch()
    presets = tmp_path / "presets"
    presets.mkdir()
    (presets / "default.txt").write_bytes((ROOT / "presets" / "default.txt").read_bytes())
    monkeypatch.setattr(api_service, "get_config_manager", lambda: cm)
    monkeypatch.setattr(api_service, "get_root_dir", lambda: tmp_path)
    monkeypatch.setattr(api_service, "get_controller", lambda: SimpleNamespace(winws2_path=exe))
    monkeypatch.setattr(api_service, "prepare_engine_environment", lambda *a, **k: None)
    monkeypatch.setattr(api_service, "validate_args", lambda *a, **k: (True, ""))
    on, error = api_service.prepare_service_args({})
    assert not error and WS_ACTION in on
    off, error = api_service.prepare_service_args({"youtube_ws_segment": False})
    assert not error and WS_ACTION not in off


def test_direct_start_and_cdn_restart_use_saved_flag(tmp_path, monkeypatch):
    cm = _saved_config(tmp_path)
    captured = []
    ctrl = SimpleNamespace(start=lambda name, **kw: (captured.append(kw) or True, ""))
    monkeypatch.setattr(api_control, "scan_winws_exe", lambda: {"running": False})
    monkeypatch.setattr(api_control, "svc_installed", lambda: False)
    monkeypatch.setattr(api_control, "get_config_manager", lambda: cm)
    monkeypatch.setattr(api_control, "get_controller", lambda: ctrl)
    monkeypatch.setattr(api_cdn, "svc_installed", lambda: False)
    monkeypatch.setattr(api_cdn, "get_controller", lambda: ctrl)
    assert api_control._start_zapret_impl(None, {"profile": "default"})["status"] == "ok"
    assert api_cdn._restart_after_edit(cm.load(), {}) == (True, "")
    assert [flags.get("youtube_ws_segment") for flags in captured] == [True, True]


def test_update_service_compare_uses_saved_flag(tmp_path, monkeypatch):
    _saved_config(tmp_path)
    raw = json.dumps({"artifacts": {"exe": {"sha256": "0" * 64}}}).encode()
    monkeypatch.setattr(updater, "fetch_release_manifest", lambda *a: (raw, "sig"))
    monkeypatch.setattr(update_verify, "verify", lambda *a: True)
    monkeypatch.setattr(updater, "validate_release", lambda *a: "")
    monkeypatch.setattr(updater, "fetch_update", lambda *a, **k: tmp_path / "fixture.zip")
    monkeypatch.setattr(updater, "prepare_exe_update", lambda *a, **k: tmp_path / "fake.bat")
    monkeypatch.setattr(updater, "service_args_stale", lambda *a: False)
    monkeypatch.setattr(service_manager, "is_installed", lambda: True)
    monkeypatch.setattr(service_manager, "status", lambda: "stopped")
    monkeypatch.setattr(service_manager, "_read_stored_binpath", lambda: "original")
    monkeypatch.setattr(api_update, "get_root_dir", lambda: tmp_path)
    monkeypatch.setattr(api_update, "end_operation", lambda *a: None)
    monkeypatch.setattr(api_update.STATE, "updater_state", {})
    seen = {}
    monkeypatch.setattr(launcher, "build_args_from_preset", lambda *a, **k: (seen.update(k) or []))
    api_update.run_update_worker("exe", "fixture", {})
    assert api_update.STATE.updater_state["error"] is None
    assert seen.get("youtube_ws_segment") is True

def _tcp_in_values(args: list[str]) -> list[str]:
    values = []
    for i, arg in enumerate(args):
        if arg == "--wf-tcp-in" and i + 1 < len(args):
            values.append(args[i + 1])
        elif arg.startswith("--wf-tcp-in="):
            values.append(arg.split("=", 1)[1])
    return values


def _tcp_out_values(args: list[str]) -> list[str]:
    values = []
    for i, arg in enumerate(args):
        if arg == "--wf-tcp-out" and i + 1 < len(args):
            values.append(args[i + 1])
        elif arg.startswith("--wf-tcp-out="):
            values.append(arg.split("=", 1)[1])
    return values


@pytest.mark.parametrize("preset", RELEASE_PRESETS, ids=lambda p: p)
def test_on_keeps_inbound_capture_unchanged(preset):
    """winws2 auto-captures SYN/FIN/RST; WS must not add full inbound capture."""
    preset_path = ROOT / "presets" / f"{preset}.txt"
    off, _ = args_golden._build({"preset": preset_path, "youtube_ws_segment": False})
    on, _ = args_golden._build({"preset": preset_path, "youtube_ws_segment": True})
    assert _tcp_in_values(on) == _tcp_in_values(off)
    assert _tcp_out_values(on) == _tcp_out_values(off)
    assert "--wf-tcp-empty=1" in on
    assert not any("outbound and tcp.Ack" in arg for arg in on)


def test_on_keeps_existing_inbound_ports_unchanged(tmp_path):
    preset = tmp_path / "custom.txt"
    preset.write_text(
        "--wf-tcp-out\n443\n--wf-tcp-in\n80\n"
        "--lua-init\n@lua/zapret-lib.lua\n\n"
        "--name=stock\n--filter-tcp=443\n--lua-desync=pass\n",
        encoding="utf-8")
    off, _ = args_golden._build({"preset": preset, "youtube_ws_segment": False})
    on, _ = args_golden._build({"preset": preset, "youtube_ws_segment": True})
    assert _tcp_in_values(on) == _tcp_in_values(off) == ["80"]
    assert on.count("--wf-tcp-in") == 1

FIXER_ACTION = "--lua-desync=wssize_fixer:wsize=1:scale=1"


def test_ws_fixer_mode_selects_stock_action_only_when_opted_in():
    default = ROOT / "presets" / "default.txt"
    legacy, _ = args_golden._build({"preset": default, "youtube_ws_segment": True})
    fixer, _ = args_golden._build({"preset": default, "youtube_ws_segment": True,
                                   "youtube_ws_fixer": True})
    assert WS_ACTION in legacy and FIXER_ACTION not in legacy
    assert "wssize-compensate.lua" in " ".join(legacy)
    assert FIXER_ACTION in fixer and WS_ACTION not in fixer
    assert "wssize-compensate.lua" not in " ".join(fixer)
    # Без сегмента fixer-флаг игнорируется и golden не меняется.
    off, _ = args_golden._build({"preset": default, "youtube_ws_segment": False,
                                 "youtube_ws_fixer": True})
    baseline, _ = args_golden._build({"preset": default})
    assert launcher._conf_text(off) == launcher._conf_text(baseline)


@pytest.mark.parametrize("preset", RELEASE_PRESETS, ids=lambda p: p)
def test_ws_fixer_mode_for_every_release_preset(preset):
    path = ROOT / "presets" / f"{preset}.txt"
    tokens, _ = args_golden._build({"preset": path, "youtube_ws_segment": True,
                                    "youtube_ws_fixer": True})
    assert tokens.count(FIXER_ACTION) == 1
    assert WS_ACTION not in tokens


def test_config_api_persists_ws_fixer_flag(tmp_path, monkeypatch):
    cm = config.ConfigManager(tmp_path)
    monkeypatch.setattr(api_config, "get_config_manager", lambda: cm)
    monkeypatch.setattr(api_config, "checkers_busy", lambda: None)
    # 0.14 default: stock wssize_fixer; legacy remains an explicit opt-out.
    assert api_config.get_config(None)["config"]["youtube_ws_fixer"] is True
    assert api_config.save_config(None, {"youtube_ws_fixer": "yes"})["status"] == "error"
    assert api_config.save_config(None, {"youtube_ws_fixer": False})["status"] == "ok"
    assert config.ConfigManager(tmp_path).load().youtube_ws_fixer is False
    assert api_config.get_config(None)["config"]["youtube_ws_fixer"] is False
    assert api_config.save_config(None, {"youtube_ws_fixer": True})["status"] == "ok"
    assert config.ConfigManager(tmp_path).load().youtube_ws_fixer is True


def test_service_args_pass_ws_fixer_mode(tmp_path, monkeypatch):
    cm = config.ConfigManager(tmp_path)
    # AppConfig default youtube_ws_fixer=True: new configs get stock fixer.
    assert cm.save(config.AppConfig(youtube_ws_segment=True))
    cm = config.ConfigManager(tmp_path)
    exe = tmp_path / "bin" / "winws2.exe"
    exe.parent.mkdir()
    for name in (exe.name, "cygwin1.dll", "WinDivert.dll", "WinDivert64.sys"):
        (exe.parent / name).touch()
    presets = tmp_path / "presets"
    presets.mkdir()
    (presets / "default.txt").write_bytes((ROOT / "presets" / "default.txt").read_bytes())
    monkeypatch.setattr(api_service, "get_config_manager", lambda: cm)
    monkeypatch.setattr(api_service, "get_root_dir", lambda: tmp_path)
    monkeypatch.setattr(api_service, "get_controller", lambda: SimpleNamespace(winws2_path=exe))
    monkeypatch.setattr(api_service, "prepare_engine_environment", lambda *a, **k: None)
    monkeypatch.setattr(api_service, "validate_args", lambda *a, **k: (True, ""))
    monkeypatch.setattr(api_service, "ws_fixer_requirement", lambda root: "")
    on, error = api_service.prepare_service_args({})
    assert not error and FIXER_ACTION in on and WS_ACTION not in on
    legacy, error = api_service.prepare_service_args({"youtube_ws_fixer": False})
    assert not error and WS_ACTION in legacy and FIXER_ACTION not in legacy

def test_ws_fixer_manual_invariants():
    default = ROOT / "presets" / "default.txt"
    tokens, _ = args_golden._build({"preset": default, "youtube_ws_segment": True,
                                    "youtube_ws_fixer": True})
    assert "--wf-tcp-empty=1" in tokens
    assert "--ipcache-hostname=1" in tokens
    assert "wssize-compensate.lua" not in " ".join(tokens)
    i_s1 = tokens.index("--in-range=-s1")
    i_x = tokens.index("--in-range=x")
    i_fix = tokens.index(FIXER_ACTION)
    i_out = tokens.index("--out-range=-d10")
    assert i_s1 < i_x < i_fix < i_out
    # fixer обязан получать пакеты до конца TCP: --out-range не должен
    # стоять между --in-range=x и fixer (manual 1.0.9, wssize_fixer).
    assert not any("--out-range" in t for t in tokens[i_x:i_fix])


def _minimal_fixer_root(tmp_path, monkeypatch):
    cm = config.ConfigManager(tmp_path)
    assert cm.save(config.AppConfig(youtube_ws_segment=True, youtube_ws_fixer=True))
    root = tmp_path
    (root / "bin").mkdir()
    exe = root / "bin" / "winws2.exe"
    exe.write_bytes(b"exe")
    (root / "presets").mkdir()
    (root / "presets" / "default.txt").write_bytes(
        (ROOT / "presets" / "default.txt").read_bytes())
    monkeypatch.setattr(api_service, "get_config_manager",
                        lambda: config.ConfigManager(tmp_path))
    monkeypatch.setattr(api_service, "get_root_dir", lambda: root)
    monkeypatch.setattr(api_service, "get_controller",
                        lambda: SimpleNamespace(winws2_path=exe))
    return root


def test_service_args_reject_ws_fixer_on_old_engine(tmp_path, monkeypatch):
    _minimal_fixer_root(tmp_path, monkeypatch)
    monkeypatch.setattr(api_service, "ws_fixer_requirement",
                        lambda root: "youtube_ws_fixer требует winws2 1.0.9 (сейчас: 1.0.8)")
    args, err = api_service.prepare_service_args({})
    assert args is None
    assert "1.0.9" in err

def test_on_drops_separate_values_of_replaced_globals(tmp_path):
    preset = tmp_path / "default.txt"
    prefix = "--wf-tcp-empty\n0\n--ipcache-hostname\n0\n"
    preset.write_text(prefix + (ROOT / "presets" / "default.txt").read_text(encoding="utf-8"),
                      encoding="utf-8")
    baseline, _ = args_golden._build({"preset": preset})
    on, _ = args_golden._build({"preset": preset, "youtube_ws_segment": True})
    assert not any(t in ("--wf-tcp-empty", "--ipcache-hostname", "0") for t in on)
    assert on.count("--wf-tcp-empty=1") == 1
    assert on.count("--ipcache-hostname=1") == 1
    assert baseline.count("0") == 2 and on.count("0") == 0

def test_args_golden_covers_ws_modes():
    data = json.loads(args_golden.GOLDEN.read_text(encoding="utf-8"))
    assert "ws:default" in data and "ws:fixer" in data
    assert data["ws:default"] != data["preset:default"]
    assert any("wssize_compensate" in tok for tok in data["ws:default"])
    assert any("wssize_fixer" in tok for tok in data["ws:fixer"])
