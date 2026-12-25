"""Opt-in YouTube stall observer (0.14): config, scoped args and raw filter."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from core import config, launcher
from core.youtube_watch_ranges import build_win_divert_raw_part
from server import api_config
from tools import args_golden

ROOT = Path(__file__).resolve().parents[1]


def test_stall_watch_config_default_and_types(tmp_path):
    assert config.ConfigManager(tmp_path).load().youtube_stall_watch is False
    path = tmp_path / "zapret2_config.json"
    for raw, expected in [(True, True), ("on", True), (False, False),
                          ("false", False), ("invalid", False), ([], False)]:
        path.write_text(json.dumps({"youtube_stall_watch": raw}), encoding="utf-8")
        assert config.ConfigManager(tmp_path).load().youtube_stall_watch is expected


def test_stall_watch_config_api_roundtrip(tmp_path, monkeypatch):
    cm = config.ConfigManager(tmp_path)
    monkeypatch.setattr(api_config, "get_config_manager", lambda: cm)
    monkeypatch.setattr(api_config, "checkers_busy", lambda: None)
    assert api_config.get_config(None)["config"]["youtube_stall_watch"] is False
    assert api_config.save_config(None, {"youtube_stall_watch": "false"})["status"] == "error"
    assert api_config.save_config(None, {"youtube_stall_watch": True})["status"] == "ok"
    assert config.ConfigManager(tmp_path).load().youtube_stall_watch is True
    assert api_config.get_config(None)["config"]["youtube_stall_watch"] is True
    assert api_config.save_config(None, {"youtube_stall_watch": False})["status"] == "ok"
    assert config.ConfigManager(tmp_path).load().youtube_stall_watch is False


def _build_direct(tmp_path: Path, **kwargs):
    shutil.copytree(ROOT / "lists", tmp_path / "lists")
    (tmp_path / "games.json").write_text('{"games": []}', encoding="utf-8")
    args = launcher.build_args_from_preset(
        tmp_path, ROOT / "lua", ROOT / "blobs", ROOT / "presets" / "default.txt",
        lists_dir=tmp_path / "lists", windivert_dir=ROOT / "windivert", **kwargs)
    return args


@pytest.mark.parametrize("preset", sorted(p.stem for p in (ROOT / "presets").glob("*.txt")))
def test_off_is_unchanged_and_on_attaches_youtube_observer(preset):
    p = ROOT / "presets" / f"{preset}.txt"
    off, _ = args_golden._build({"preset": p, "youtube_stall_watch": False})
    base, _ = args_golden._build({"preset": p})
    assert off == base
    on, _ = args_golden._build({"preset": p, "youtube_stall_watch": True})
    actions = [a for a in on if a.startswith("--lua-desync=stall_watch")]
    assert len(actions) == 2
    assert all(a.startswith("--lua-desync=stall_watch:tag=ws_off") for a in actions)
    # auto preset has its own wf-tcp-in; the observer must not add any inbound capture.
    assert sum(a.startswith("--wf-tcp-in") or a.startswith("--wf-udp-in") for a in on) == sum(
        a.startswith("--wf-tcp-in") or a.startswith("--wf-udp-in") for a in off)


def test_on_inserts_observer_after_hostlist_and_restores_payload_state(tmp_path):
    args = _build_direct(tmp_path, youtube_stall_watch=True)
    idxs = [i for i, a in enumerate(args) if a.startswith("--lua-desync=stall_watch")]
    assert len(idxs) == 2

    for i in idxs:
        start = max([j for j in range(i) if args[j] == "--new"], default=-1) + 1
        prior = args[start:i]
        assert any(a.startswith("--hostlist=") and a.lower().endswith("list-google.txt")
                   for a in prior), prior
        assert "--in-range=a" in prior
        assert "--out-range=a" in prior
        assert "--payload=all" in prior

    # TCP profile restores payload=all; QUIC profile restores quic_initial.
    assert "--payload=quic_initial" in args
    assert sum(a.startswith("--lua-init=") and "stall_watch.lua" in a for a in args) == 1
    raw = [a for a in args if a.startswith("--wf-raw-part=")]
    assert len(raw) == 1
    assert raw[0].endswith("runtime\\youtube_stall_watch.wf")
    assert any(a.startswith("--writable=") and a.endswith("logs\\youtube_stall_watch") for a in args)

    wf = (tmp_path / "runtime" / "youtube_stall_watch.wf").read_text(encoding="utf-8")
    assert wf.startswith("inbound and ")
    assert "tcp.SrcPort==443" in wf and "udp.SrcPort==443" in wf
    assert "ip.SrcAddr" in wf and "outbound" not in wf
    assert "209.85.226.148" not in wf  # represented as ranges, not individual addresses
    assert (tmp_path / "logs" / "youtube_stall_watch").is_dir()


def test_ws_modes_get_tag_and_third_observer(tmp_path):
    for fixer, tag in ((False, "ws_legacy"), (True, "ws_fixer")):
        args = _build_direct(tmp_path / tag, youtube_ws_segment=True,
                             youtube_ws_fixer=fixer, youtube_stall_watch=True)
        actions = [a for a in args if a.startswith("--lua-desync=stall_watch")]
        assert len(actions) == 3
        assert all(a.endswith("tag=" + tag) for a in actions)


def test_raw_filter_covers_known_bad_and_working_google_prefixes():
    wf = build_win_divert_raw_part()
    # 209.85.226.148 / 173.194.153.98 / 74.125.100.74 are in Google goog.json.
    assert "ip.SrcAddr>=209.85.128.0" in wf
    assert "ip.SrcAddr>=173.194.0.0" in wf
    assert "ip.SrcAddr>=74.125.0.0" in wf
    assert "ip.SrcAddr>=178.66.83.0" in wf  # observed SPb GGC prefix
    assert len(wf) < 16000
