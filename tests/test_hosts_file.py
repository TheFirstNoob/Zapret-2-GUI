"""hosts.txt: валидные IP/имена, без дублей; AI geo-unblock на месте."""
import ipaddress
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _entries():
    seen = {}
    for line in (ROOT / "hosts.txt").read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split()
        assert len(parts) >= 2, line
        ipaddress.ip_address(parts[0])
        for host in parts[1:]:
            assert re.fullmatch(r"[A-Za-z0-9_.-]+", host), host
            assert host not in seen, f"дубль {host}: {seen[host]} и {line}"
            seen[host] = line
    return seen


def test_hosts_file_is_valid_and_unique():
    entries = _entries()
    assert "chatgpt.com" in entries
    assert "claude.ai" in entries
    assert "gemini.google.com" in entries
    assert "grok.com" in entries
    github = {h: v for h, v in entries.items() if h.endswith("githubusercontent.com")}
    assert github and all(v.startswith("185.199.108.133 ") for v in github.values())


def test_hosts_discord_media_pins_are_official_cloudflare():
    entries = _entries()
    assert entries["media.discordapp.net"].startswith("162.159.")
    assert entries["images-ext-1.discordapp.net"].startswith("162.159.")
    assert entries["images-ext-2.discordapp.net"].startswith("162.159.")
    assert entries["cdn.discordapp.com"].startswith("162.159.")


def test_hosts_ai_entries_use_expected_proxy_ips():
    entries = _entries()
    assert entries["chatgpt.com"].startswith("217.60.179.6")
    assert entries["api.anthropic.com"].startswith("217.60.179.6")
    assert entries["gemini.google.com"].startswith("48.102.233.174")

def test_hosts_file_eol_consistent_and_date_current():
    raw = (ROOT / "hosts.txt").read_bytes()
    assert raw.count(b"\n") == raw.count(b"\r\n") > 0
    assert "обновлён 2026-12-21" in raw.decode("utf-8")
