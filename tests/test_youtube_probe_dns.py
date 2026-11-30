"""DNS-выбор тестового окна: системный → DoH fallback."""
from core import youtube_probe as yp


def _reset():
    yp._DNS_CHOICE = None
    yp._DNS_CHOICE_TS = 0.0


def test_choose_dns_prefers_system(monkeypatch):
    _reset()
    monkeypatch.setattr(yp, "_system_dns_ok", lambda: True)
    monkeypatch.setattr(yp, "_doh_ok", lambda *a, **k: False)
    d = yp.choose_dns(force=True)
    assert d["mode"] == "system"
    assert d["provider"] == "системный DNS"


def test_choose_dns_falls_back_to_working_doh(monkeypatch):
    _reset()
    monkeypatch.setattr(yp, "_system_dns_ok", lambda: False)
    monkeypatch.setattr(yp, "_doh_ok",
                        lambda tpl, **k: "dns.google" in tpl)
    d = yp.choose_dns(force=True)
    assert d["mode"] == "doh"
    assert d["provider"] == "Google"
    assert "dns.google" in d["template"]


def test_choose_dns_system_when_all_fail(monkeypatch):
    _reset()
    monkeypatch.setattr(yp, "_system_dns_ok", lambda: False)
    monkeypatch.setattr(yp, "_doh_ok", lambda *a, **k: False)
    d = yp.choose_dns(force=True)
    assert d["mode"] == "system"
    assert "DoH недоступен" in d["note"]


def test_profile_prefs_system_clears_old_doh(monkeypatch, tmp_path):
    _reset()
    default = tmp_path / "Default"
    default.mkdir(parents=True)
    (default / "Preferences").write_text(
        '{"dns_over_https":{"mode":"secure","templates":"https://old"}}',
        encoding="utf-8")
    monkeypatch.setattr(yp, "_system_dns_ok", lambda: True)
    d = yp._write_profile_prefs(tmp_path)
    assert d["mode"] == "system"
    prefs = (default / "Preferences").read_text(encoding="utf-8")
    assert '"mode": "off"' in prefs and "old" not in prefs


def test_profile_prefs_doh_writes_template(monkeypatch, tmp_path):
    _reset()
    monkeypatch.setattr(yp, "_system_dns_ok", lambda: False)
    monkeypatch.setattr(yp, "_doh_ok", lambda tpl, **k: "chrome.cloudflare" in tpl)
    d = yp._write_profile_prefs(tmp_path)
    assert d["mode"] == "doh"
    prefs = (tmp_path / "Default" / "Preferences").read_text(encoding="utf-8")
    assert "cloudflare" in prefs and "secure" in prefs
