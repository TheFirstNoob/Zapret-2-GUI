from __future__ import annotations

from pathlib import Path

from core.args_transforms import (ArgsCtx, VOICE_PORTS,
                                  transform_gamefilter_segments,
                                  transform_voice_udplen_rewrite)


def _ctx(mode: str = "udp", voice_mode: str = "off") -> ArgsCtx:
    p = Path(".")
    return ArgsCtx(
        root_dir=p, lua_dir=p, blobs_dir=p, lists_dir=p, windivert_dir=p,
        game_filter_mode=mode, voice_mode=voice_mode, debug=False, fake_blob="",
        autohostlist=False, ipset_catchall=False, discord_alt=False,
        auto_path="", ipset_inc_path="", ipset_excl_path="",
    )


def test_voice_udplen_consumes_custom_option_values() -> None:
    tokens = ["--filter-udp", VOICE_PORTS, "--payload", "custom_payload",
              "--out-range", "-d5", "--lua-desync=fake:blob=quic_google",
              "--new", "--filter-tcp", "443"]
    out = transform_voice_udplen_rewrite(tokens, _ctx(voice_mode="udplen"))
    assert "custom_payload" not in out
    assert "-d5" not in out
    assert "--payload" not in out
    assert "--out-range" not in out
    assert "--lua-desync=udplen:increment=5:pattern=0xDEADBEEF" in out
    assert out[-2:] == ["--filter-tcp", "443"]


def test_gamefilter_merges_existing_wf_udp_out() -> None:
    tokens = ["--wf-udp-out", "443,19294-19344,50000-50100,1024-65535"]
    out = transform_gamefilter_segments(tokens, _ctx("udp"))
    flags = [i for i, t in enumerate(out) if t == "--wf-udp-out"]
    assert len(flags) == 1
    value = out[flags[0] + 1]
    assert value == "443,19294-19344,50000-50100,1024-65535"
