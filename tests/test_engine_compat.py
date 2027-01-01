"""Engine/Lua compatibility guard: parser and warning logic."""
from types import SimpleNamespace

from core import engine_compat as ec


def test_parse_engine_version():
    assert ec.parse_engine_version(
        "github version v1.0.9 (7ed891086e276c9b749825d4d4b4d4e23180a593) lua_compat_ver 6\n"
    ) == ("1.0.9", "6")
    assert ec.parse_engine_version("github version v1.0.8 (abc)\n") == ("1.0.8", "")
    assert ec.parse_engine_version("garbage") == ("", "")


def _root(tmp_path, lua=("zapret-lib.lua", "zapret-antidpi.lua", "zapret-auto.lua",
                         "zapret-custom.lua", "wssize-compensate.lua",
                         "stall_watch.lua")):
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "winws2.exe").write_bytes(b"exe")
    (tmp_path / "lua").mkdir()
    for name in lua:
        (tmp_path / "lua" / name).write_text("-- lua\n", encoding="utf-8")
    return tmp_path


def _version(monkeypatch, text):
    monkeypatch.setattr(ec.subprocess, "run",
                        lambda *a, **k: SimpleNamespace(returncode=0, stdout=text, stderr=""))


def test_engine_compat_ok(tmp_path, monkeypatch):
    _version(monkeypatch, "github version v1.0.9 (abc) lua_compat_ver 6\n")
    info = ec.engine_compat_info(_root(tmp_path))
    assert info["compatible"] is True, info["warnings"]
    assert (info["engine_version"], info["lua_compat"]) == ("1.0.9", "6")
    assert info["engine_sha256"]


def test_engine_compat_warns_on_old_engine(tmp_path, monkeypatch):
    _version(monkeypatch, "github version v1.0.8 (abc) lua_compat_ver 6\n")
    info = ec.engine_compat_info(_root(tmp_path))
    assert info["compatible"] is False
    assert any("1.0.8" in w and "1.0.9" in w for w in info["warnings"])


def test_engine_compat_warns_on_missing_lua(tmp_path, monkeypatch):
    _version(monkeypatch, "github version v1.0.9 (abc) lua_compat_ver 6\n")
    info = ec.engine_compat_info(_root(tmp_path, lua=("zapret-lib.lua",)))
    assert info["compatible"] is False
    assert "zapret-antidpi.lua" in info["missing_lua"]


def test_engine_compat_warns_on_missing_stall_watch(tmp_path, monkeypatch):
    _version(monkeypatch, "github version v1.0.9 (abc) lua_compat_ver 6\n")
    lua = tuple(n for n in ec.REQUIRED_LUA if n != "stall_watch.lua")
    info = ec.engine_compat_info(_root(tmp_path, lua=lua))
    assert info["compatible"] is False
    assert "stall_watch.lua" in info["missing_lua"]

def test_engine_compat_warns_on_unparseable_version(tmp_path, monkeypatch):
    _version(monkeypatch, "garbage\n")
    info = ec.engine_compat_info(_root(tmp_path))
    assert info["compatible"] is False
    assert any("не удалось определить версию" in w for w in info["warnings"])


def test_real_bin_version_contract():
    import pytest
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    if not (root / "bin" / "winws2.exe").is_file():
        pytest.skip("winws2.exe not present")
    info = ec.engine_compat_info(root)
    assert info["engine_version"] == ec.EXPECTED_ENGINE
    assert info["lua_compat"] == ec.EXPECTED_LUA_COMPAT
    assert info["compatible"] is True, info["warnings"]

def test_engine_compat_warns_on_missing_lua_compat(tmp_path, monkeypatch):
    _version(monkeypatch, "github version v1.0.9 (abc)\n")
    info = ec.engine_compat_info(_root(tmp_path))
    assert info["compatible"] is False
    assert any("lua_compat_ver" in w for w in info["warnings"])


def test_engine_compat_finds_root_fallback_exe(tmp_path, monkeypatch):
    root = tmp_path
    (root / "lua").mkdir()
    for name in ec.REQUIRED_LUA:
        (root / "lua" / name).write_text("-- lua\n", encoding="utf-8")
    (root / "winws2.exe").write_bytes(b"exe")
    _version(monkeypatch, "github version v1.0.9 (abc) lua_compat_ver 6\n")
    info = ec.engine_compat_info(root)
    assert info["engine_version"] == "1.0.9"
    assert info["engine_sha256"]
    assert info["compatible"] is True


def test_ws_fixer_requires_compat_ver(tmp_path, monkeypatch):
    _version(monkeypatch, "github version v1.0.9 (abc)\n")
    assert "lua_compat_ver" in ec.ws_fixer_requirement(_root(tmp_path))


def test_tester_blocks_ws_fixer_on_incompatible_engine(tmp_path, monkeypatch):
    from core import tester
    root = _root(tmp_path)
    (root / "presets").mkdir()
    (root / "presets" / "default.txt").write_text("--wf-tcp-out\n443\n",
                                                   encoding="utf-8")
    monkeypatch.setattr(ec, "ws_fixer_requirement", lambda root_dir: "gate reason")
    t = tester.Zapret2Tester(root)
    assert not t._run_profile("default", youtube_ws_segment=True,
                              youtube_ws_fixer=True)
    try:
        t._setup_profile("default", lambda *_: None, lambda *_: None,
                         youtube_ws_segment=True, youtube_ws_fixer=True)
    except tester._TestAbort as exc:
        assert "gate reason" in exc.result.results[0].error
    else:
        raise AssertionError("_setup_profile did not block on engine gate")
