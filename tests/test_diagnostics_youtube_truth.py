"""Diagnostics must not claim YouTube video works from partial HTTP/TLS data."""
from __future__ import annotations

from core import diagnostics as d


def _run(monkeypatch, checks_hosts, curl, classify=lambda *a, **k: {"kind": "sni_block", "tech": "test"}):
    monkeypatch.setattr(d, "_NET_CHECKS", checks_hosts)
    monkeypatch.setattr(d, "_QUIC_QUIRK_HOSTS", {"i.ytimg.com", "www.youtube.com"})
    monkeypatch.setattr(d, "_curl_code", curl)
    monkeypatch.setattr(d, "classify_block", classify)
    return {c.id: c for c in d._check_net()}


def test_http_fallback_does_not_mark_youtube_green(monkeypatch):
    def curl(host, timeout=6, scheme="https"):
        if host == "www.youtube.com" and scheme == "http":
            return 200
        return None

    checks = _run(monkeypatch, [
        ("www.youtube.com", "YouTube", "youtube"),
    ], curl)
    c = checks["net_www.youtube.com"]
    assert c.status == "warn"
    assert "HTTPS" in c.detail or "видео" in c.detail
    assert "соединение работает" not in c.detail


def test_quirk_youtube_is_not_green_after_http_fallback(monkeypatch):
    def curl(host, timeout=6, scheme="https"):
        if host == "www.youtube.com" and scheme == "http":
            return 200
        return None

    checks = _run(monkeypatch, [
        ("i.ytimg.com", "YouTube CDN", "any"),
        ("www.youtube.com", "YouTube", "youtube"),
    ], curl)
    assert checks["net_i.ytimg.com"].status == "warn"
    assert "YouTube работает" not in checks["net_i.ytimg.com"].detail
    assert "видео" not in checks["net_i.ytimg.com"].detail.lower() or "не подтвержд" in checks["net_i.ytimg.com"].detail.lower()


def test_sni_block_does_not_promise_bypass_will_work(monkeypatch):
    def curl(host, timeout=6, scheme="https"):
        return None

    checks = _run(monkeypatch, [
        ("i.ytimg.com", "YouTube CDN", "any"),
    ], curl)
    c = checks["net_i.ytimg.com"]
    assert "обязан" not in c.detail.lower()
    assert "route" in c.detail.lower() or "ggc" in c.detail.lower() or "allowlist" in c.detail.lower()
