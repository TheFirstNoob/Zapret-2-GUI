"""Tests for core.strategy_builder: family-aware segments and --name parsing."""
from pathlib import Path

from core import strategy_builder as sb


def _preset(header: str, segs: list[tuple[str, str]]) -> str:
    parts = [header, "--new"]
    for name, body in segs:
        parts.append(f"--comment={name}")
        parts.append(body)
        parts.append("--new")
    return "\n".join(parts) + "\n"


def _make_root(tmp_path: Path) -> Path:
    (tmp_path / "lists").mkdir()
    lists = {"discord": "discord.com", "google": "google.com",
             "general": "example.com"}
    for fam, domain in lists.items():
        (tmp_path / "lists" / f"list-{fam}.txt").write_text(
            domain + "\n", encoding="utf-8")
    (tmp_path / "presets").mkdir()
    default = _preset("--wf-tcp-out\n80,443", [
        ("Discord TCP tls", "--lua-desync=default_discord"),
        ("Google TCP tls", "--lua-desync=default_google"),
        ("General TCP", "--lua-desync=default_general"),
        ("Discord Voice", "--filter-udp=19294-19344"),
        ("QUIC Google", "--filter-udp=443"),
    ])
    alt = _preset("--wf-tcp-out\n80,443", [
        ("Discord TCP", "--lua-desync=alt_discord"),
        ("Google TCP", "--lua-desync=alt_google"),
        ("General TCP", "--lua-desync=alt_general"),
    ])
    named = "--wf-tcp-out\n80,443\n--new\n--name\nweird_discord_tcp\n--lua-desync=x\n"
    (tmp_path / "presets" / "default.txt").write_text(default, encoding="utf-8")
    (tmp_path / "presets" / "alt.txt").write_text(alt, encoding="utf-8")
    (tmp_path / "presets" / "named.txt").write_text(named, encoding="utf-8")
    return tmp_path


def test_segment_family_variants():
    assert sb.segment_family("Discord TCP tls") == "discord"
    assert sb.segment_family("Discord TCP") == "discord"
    assert sb.segment_family("weird_discord_tcp") == "discord"
    assert sb.segment_family("Google TCP") == "google"
    assert sb.segment_family("General TCP") == "general"
    assert sb.segment_family("Discord Voice") is None
    assert sb.segment_family("QUIC Google") is None


def test_parse_preset_reads_name(tmp_path: Path):
    root = _make_root(tmp_path)
    _, segs = sb.parse_preset(root / "presets" / "named.txt")
    assert "weird_discord_tcp" in segs


def test_build_custom_picks_segment_by_family(tmp_path: Path):
    root = _make_root(tmp_path)
    results = {
        "default": [
            {"domain": "discord.com", "status": "FAIL", "test_type": "https"},
            {"domain": "google.com", "status": "FAIL", "test_type": "https"},
            {"domain": "example.com", "status": "FAIL", "test_type": "https"},
        ],
        "alt": [
            {"domain": "discord.com", "status": "OK", "test_type": "https"},
            {"domain": "google.com", "status": "OK", "test_type": "https"},
            {"domain": "example.com", "status": "OK", "test_type": "https"},
        ],
    }
    res = sb.build_custom(root, results)
    assert res["error"] is None
    text = (root / "presets" / "custom.txt").read_text(encoding="utf-8")
    assert "alt_discord" in text and "alt_google" in text and "alt_general" in text
    assert "default_discord" not in text
    assert "(из alt)" in text

def test_media_segment_is_not_family_verified():
    assert sb.segment_family("Discord Media TCP") is None


def test_custom_uses_tls_443_not_media_block_for_discord(tmp_path: Path):
    root = _make_root(tmp_path)
    default = _preset("--wf-tcp-out\n80,443", [
        ("Discord Media TCP", "--filter-tcp\n2053,2083,2087,2096,8443"),
        ("Discord TCP tls", "--filter-tcp\n443"),
        ("Google TCP tls", "--filter-tcp\n443"),
        ("General TCP", "--filter-tcp\n443"),
        ("Discord Voice", "--filter-udp\n19294-19344"),
        ("QUIC Google", "--filter-udp\n443"),
    ])
    (root / "presets" / "default.txt").write_text(default, encoding="utf-8")

    assert sb.build_custom(root, {})["error"] is None
    text = (root / "presets" / "custom.txt").read_text(encoding="utf-8")
    # Первый профиль может лежать в header (до первого --new).
    assert ("--comment=Discord TCP tls (из default)\n"
            "--filter-tcp\n443") in text, text

def test_build_custom_never_overwrites_auto_or_pulls_auto_segments(tmp_path: Path):
    """auto.txt - статический пресет; автосборка тестера пишет только custom.txt."""
    root = _make_root(tmp_path)
    auto = root / "presets" / "auto.txt"
    auto_text = ("--wf-tcp-out\n80,443\n--new\n--comment=General TCP\n"
                 "--lua-desync=AUTO_MARKER\n")
    auto.write_text(auto_text, encoding="utf-8")
    res = sb.build_custom(root, {
        "auto": [{"domain": "example.com", "status": "OK", "test_type": "https"}],
        "default": [{"domain": "example.com", "status": "FAIL", "test_type": "https"}],
    })
    assert res["error"] is None
    assert auto.read_text(encoding="utf-8") == auto_text
    custom = (root / "presets" / "custom.txt").read_text(encoding="utf-8")
    assert "AUTO_MARKER" not in custom
    assert "(из auto)" not in custom
