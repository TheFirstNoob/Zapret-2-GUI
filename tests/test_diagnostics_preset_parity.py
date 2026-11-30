"""Diagnostics must validate the same args as a real start (parity)."""
from pathlib import Path
from types import SimpleNamespace

from core import diagnostics


def _cfg() -> SimpleNamespace:
    return SimpleNamespace(
        last_profile="default", winws2_debug=False, game_filter_mode="off",
        discord_voice=False, discord_voice_mode="off",
        fake_blob="cloudflare_tls", autohostlist=False, ipset_catchall=False,
        discord_alt=True, youtube_ws_segment=True,
    )


def test_check_preset_passes_runtime_toggles(tmp_path, monkeypatch):
    (tmp_path / "presets").mkdir()
    (tmp_path / "presets" / "default.txt").write_text("--wf-tcp-out\n443\n",
                                                      encoding="utf-8")
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "winws2.exe").write_bytes(b"")
    seen = {}

    def fake_build(root, lua, blobs, preset, **kwargs):
        seen.update(kwargs)
        return ["--wf-tcp-out", "443"]

    monkeypatch.setattr(diagnostics, "build_args_from_preset", fake_build)
    monkeypatch.setattr(diagnostics, "validate_args",
                        lambda *a, **k: (True, ""))
    check = diagnostics._check_preset(tmp_path, _cfg())
    assert check.status == "ok"
    assert seen["fake_blob"] == "cloudflare_tls"
    assert seen["discord_alt"] is True
    assert seen["youtube_ws_segment"] is True
