"""blobs/README.txt must describe the actual blob inventory, not Zapret 1 relics."""
import re
from pathlib import Path


LEGACY_BLOBS = {
    "ACTIVE_DISCORD_UDP.bin",
    "ACTIVE_GAME_UDP.bin",
    "fake_http_ovhcloud.bin",
    "quic_facebook",
    "quic_icloud",
    "quic_initial_dbankcloud_ru.bin",
    "quic_initial_icloud_com.bin",
    "quic_initial_lemana_pro.bin",
    "quic_initial_steam_chat_com.bin",
    "quic_initial_steamcommunity_com.bin",
    "quic_short",
    "stun.bin",
    "stun2.bin",
    "tls_4pda",
    "tls_google_rec",
    "tls_gosuslugi",
    "tls_iana_big",
    "tls_sberbank",
    "zero_1024",
    "zero_256",
    "zero_512",
}


def test_blobs_readme_matches_inventory():
    root = Path(__file__).resolve().parents[1]
    blobs = root / "blobs"
    text = (blobs / "README.txt").read_text(encoding="utf-8")
    named = set(re.findall(r"[A-Za-z0-9_]+\.bin", text))
    assert named
    for name in named:
        assert (blobs / name).is_file(), name
    assert "tls_clienthello_www_google_com.bin" in named
    assert "quic_initial_www_google_com.bin" in named
    assert "1.9.9" not in text and "fake-rnd-dupsid" not in text

    actual = {p.name for p in blobs.iterdir() if p.is_file() and p.name != "README.txt"}
    assert len(actual) == 41
    picker = {p.name for p in blobs.glob("tls_clienthello_*.bin")}
    assert len(picker) == 19
    # 21 historical/experimental payloads are preserved deliberately; deleting
    # them without an explicit decision is a regression (they are not duplicates).
    legacy_blobs = actual - picker - {"quic_initial_www_google_com.bin"}
    assert legacy_blobs == LEGACY_BLOBS


def test_tls_clienthello_records_are_well_formed():
    root = Path(__file__).resolve().parents[1]
    for p in sorted((root / "blobs").glob("tls_clienthello_*.bin")):
        raw = p.read_bytes()
        assert raw[0] == 0x16, p.name
        assert int.from_bytes(raw[3:5], "big") + 5 == len(raw), p.name
