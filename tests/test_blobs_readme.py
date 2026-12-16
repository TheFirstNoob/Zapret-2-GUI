"""blobs/README.txt must describe the actual blob inventory, not Zapret 1 relics."""
import re
from pathlib import Path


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
