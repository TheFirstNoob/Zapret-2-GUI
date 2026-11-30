"""Regression tests for the naked-review findings in args_transforms."""
from pathlib import Path

from core.args_transforms import (ArgsCtx, VOICE_PORTS,
                                  _append_wf_udp_ports, _split_segments,
                                  transform_debug, transform_discord_alt,
                                  transform_fake_blob,
                                  transform_gamefilter_segments,
                                  transform_ipset_include_dup,
                                  transform_voice_segment,
                                  transform_voice_udplen_rewrite)


def _ctx(tmp_path: Path, **kw) -> ArgsCtx:
    p = tmp_path
    base = dict(
        root_dir=p, lua_dir=p, blobs_dir=p, lists_dir=p, windivert_dir=p,
        game_filter_mode="off", voice_mode="off", debug=False, fake_blob="",
        autohostlist=False, ipset_catchall=False, discord_alt=False,
        auto_path="", ipset_inc_path="", ipset_excl_path="",
    )
    base.update(kw)
    return ArgsCtx(**base)


def test_split_segments_preserves_empty_edges():
    assert _split_segments([]) == [[]]
    assert _split_segments(["--new"]) == [[], []]
    assert _split_segments(["--new", "a"]) == [[], ["a"]]
    assert _split_segments(["a", "--new", "--new", "b"]) == [
        ["a"], [], ["b"]]


def test_append_wf_udp_ports_does_not_eat_next_option():
    tokens = ["--wf-udp-out", "--new", "443"]
    _append_wf_udp_ports(tokens, "1024-65535")
    assert tokens == ["--wf-udp-out", "--new", "443"]


def test_debug_create_does_not_truncate_raced_file(tmp_path, monkeypatch):
    ctx = _ctx(tmp_path, debug=True)
    log = tmp_path / "debug_winws2.log"
    log.write_text("old", encoding="utf-8")
    orig_exists = Path.exists
    monkeypatch.setattr(
        Path, "exists",
        lambda self: False if self == log else orig_exists(self))
    out = transform_debug([], ctx)
    assert log.read_text(encoding="utf-8") == "old"
    assert out == [f"--debug=@{log}"]


def test_voice_segment_ignores_global_udp_window(tmp_path):
    tokens = ["--wf-udp-out", "443," + VOICE_PORTS, "--filter-tcp", "443"]
    out = transform_voice_segment(tokens, _ctx(tmp_path, voice_mode="fake"))
    assert "--new" in out
    assert f"--filter-udp={VOICE_PORTS}" in out


def test_voice_udplen_ignores_global_udp_window(tmp_path):
    tokens = ["--wf-udp-out", "443," + VOICE_PORTS,
              "--payload", "custom", "--out-range", "-d5",
              "--lua-desync=fake:blob=quic_google"]
    out = transform_voice_udplen_rewrite(tokens, _ctx(tmp_path,
                                                      voice_mode="udplen"))
    assert "custom" in out and "-d5" in out


def test_discord_alt_skips_voice_segment(tmp_path):
    tokens = ["--filter-udp", VOICE_PORTS,
              "--hostlist=C:\\lists\\list-discord.txt",
              "--lua-desync=fake:blob=quic_google"]
    out = transform_discord_alt(tokens, _ctx(tmp_path, discord_alt=True))
    assert not any(":nodrop" in t for t in out)


def test_fake_blob_ignores_marker_in_directory(tmp_path):
    blobs = tmp_path / "blobs"
    blobs.mkdir()
    (blobs / "tls_clienthello_alt.bin").write_bytes(b"x")
    fake_path = blobs / "tls_clienthello_backup" / "quic.bin"
    tokens = ["--blob", f"google_tls:@{fake_path}",
              "--lua-desync=fake:blob=google_tls"]
    out = transform_fake_blob(tokens, _ctx(tmp_path, blobs_dir=blobs,
                                           fake_blob="alt"))
    assert "--lua-desync=fake:blob=google_tls" in out
    assert not any("blob=alt_tls" in t for t in out)


def test_gamefilter_uses_alt_only_when_declared(tmp_path):
    blobs = tmp_path / "blobs"
    blobs.mkdir()
    (blobs / "tls_clienthello_alt.bin").write_bytes(b"x")
    ctx = _ctx(tmp_path, blobs_dir=blobs, fake_blob="alt")
    out = transform_gamefilter_segments(
        ["--blob", "alt_tls:@x", "--new"], _ctx(tmp_path,
                                                game_filter_mode="tcp",
                                                blobs_dir=blobs,
                                                fake_blob="alt"))
    assert any("blob=alt_tls" in t for t in out)
    out2 = transform_gamefilter_segments(
        ["--new"], _ctx(tmp_path, game_filter_mode="tcp", blobs_dir=blobs,
                        fake_blob="alt"))
    assert not any("blob=alt_tls" in t for t in out2)


def test_ipset_duplicate_ignores_marker_in_directory(tmp_path):
    tokens = [r"--hostlist=C:\lists\list-general.txt.bak\other.txt"]
    out = transform_ipset_include_dup(
        tokens, _ctx(tmp_path, ipset_inc_path="user.ipset"))
    assert out == tokens
