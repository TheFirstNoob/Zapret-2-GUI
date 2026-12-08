"""Regression: CDN A/B scan must use the saved YouTube WS flag (NameError)."""
from types import SimpleNamespace

from core import tester as tester_mod
from core.tester import Zapret2Tester


def _result(domain: str) -> SimpleNamespace:
    return SimpleNamespace(domain=domain, status="OK")


def test_cdn_ab_scan_accepts_youtube_ws_flag(monkeypatch, tmp_path):
    t = Zapret2Tester(tmp_path)
    t.shutdown_event.clear()
    calls: list[dict] = []
    monkeypatch.setattr(tester_mod.tester_probes, "cleanup_stale_probe_files",
                        lambda *_a, **_k: None)
    monkeypatch.setattr(tester_mod.tester_probes, "run_tcp1620_tests",
                        lambda *_a, **_k: [])
    monkeypatch.setattr(t, "_any_winws2_running", lambda: True)
    monkeypatch.setattr(t, "_any_winws_running", lambda: False)
    monkeypatch.setattr(t, "_ensure_winws2_dead", lambda: None)
    monkeypatch.setattr(t, "_run_domain_tests",
                        lambda *_a, **_k: [_result("cdn.example")])
    monkeypatch.setattr(t, "_run_profile",
                        lambda *_a, **kw: calls.append(kw) or True)

    scan = t.scan_cdn_recommendations(
        lambda *_a: None, ab_ipset=True, naked_check=False,
        youtube_ws_segment=True)

    assert scan.error == ""
    assert scan.ab_done is True
    assert calls and calls[0]["youtube_ws_segment"] is True
