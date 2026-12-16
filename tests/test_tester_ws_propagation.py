"""WS flags must survive tester sub-flows (0.14 regression)."""
import threading
from types import SimpleNamespace

from core import tester
from core.full_analyzer import run_full_analysis
from server import recommend as recommend_mod


def test_verify_with_desync_passes_ws_flags(tmp_path, monkeypatch):
    t = tester.Zapret2Tester(tmp_path)
    t.shutdown_event.clear()
    paths = iter([tmp_path / "probe-list.txt", tmp_path / "probe-preset.txt"])
    captured = {}
    monkeypatch.setattr(tester.tester_probes, "probe_file",
                        lambda *a, **k: next(paths))
    monkeypatch.setattr(t, "_probe_preset_text",
                        lambda rel, with_chdir=False: "--wf-tcp-out\n443\n")
    monkeypatch.setattr(t, "_probe_hostlist_error", lambda *_: "")
    monkeypatch.setattr(t, "_run_profile",
                        lambda *a, **kw: captured.update(kw) or True)
    monkeypatch.setattr(t, "_any_winws2_running", lambda: True)
    monkeypatch.setattr(t, "_ensure_winws2_dead", lambda: None)
    monkeypatch.setattr(t, "_run_domain_tests", lambda *a, **k: [])
    out = t._verify_with_desync(["cdn.example"], None,
                                youtube_ws_segment=True, youtube_ws_fixer=True)
    assert out == {}
    assert captured["youtube_ws_segment"] is True
    assert captured["youtube_ws_fixer"] is True


def test_scan_verify_paths_receive_ws_flags(tmp_path, monkeypatch):
    t = tester.Zapret2Tester(tmp_path)
    t.shutdown_event.clear()
    monkeypatch.setattr(tester.tester_probes, "cleanup_stale_probe_files",
                        lambda *a, **k: None)
    monkeypatch.setattr(tester.tester_probes, "run_tcp1620_tests",
                        lambda *a, **k: [SimpleNamespace(domain="cdn.example",
                                                        status="TCP16_20")])
    monkeypatch.setattr(t, "_any_winws2_running", lambda: True)
    monkeypatch.setattr(t, "_any_winws_running", lambda: False)
    monkeypatch.setattr(t, "_ensure_winws2_dead", lambda: None)
    monkeypatch.setattr(t, "_run_domain_tests",
                        lambda *a, **k: [SimpleNamespace(domain="cdn.example",
                                                        status="OK")])
    captured = {}
    def fake_verify(domains, result_cb, **kw):
        captured.update(kw)
        return {}
    monkeypatch.setattr(t, "_verify_with_desync", fake_verify)
    scan = t.scan_cdn_recommendations(
        lambda *a: None, ab_ipset=False, naked_check=False,
        youtube_ws_segment=True, youtube_ws_fixer=True)
    assert scan.error == ""
    assert captured["youtube_ws_segment"] is True
    assert captured["youtube_ws_fixer"] is True


def test_probe_blobs_passes_ws_flags(tmp_path, monkeypatch):
    t = tester.Zapret2Tester(tmp_path)
    t.shutdown_event.clear()
    captured = []
    monkeypatch.setattr(t, "_ensure_winws2_dead", lambda: None)
    monkeypatch.setattr(t, "_run_profile",
                        lambda *a, **kw: captured.append(kw) or True)
    monkeypatch.setattr(t, "_any_winws2_running", lambda: True)
    monkeypatch.setattr(t, "_run_domain_tests", lambda *a, **k: [])
    monkeypatch.setattr(tester.time, "sleep", lambda *_: None)
    t.probe_blobs(lambda *a: None, ["key"],
                  youtube_ws_segment=True, youtube_ws_fixer=True)
    assert captured and captured[0]["youtube_ws_segment"] is True
    assert captured[0]["youtube_ws_fixer"] is True


def test_full_analysis_passes_ws_flags(monkeypatch):
    calls = []
    class Result:
        ok_count = 1
        fail_count = 0
        success_rate = 100.0
        network_rate = 100.0
        net_ok_count = 1
        net_total = 1
        provider_hop = 0
        provider_ip = ""
        results = []
    class FakeTester:
        shutdown_event = threading.Event()
        def test_profile(self, name, cb, **kw):
            calls.append(kw)
            return Result()
    out = run_full_analysis(FakeTester(), ["default"], threading.Lock(),
                            youtube_ws_segment=True, youtube_ws_fixer=True)
    assert out and calls
    assert all(c.get("youtube_ws_segment") is True for c in calls)
    assert all(c.get("youtube_ws_fixer") is True for c in calls)


def test_recheck_contested_passes_ws_flags(tmp_path, monkeypatch):
    t = tester.Zapret2Tester(tmp_path)
    t.shutdown_event.clear()
    monkeypatch.setattr(recommend_mod, "RATED_HOSTS", ["example.com"])
    best = SimpleNamespace(
        profile_name="default",
        results=[SimpleNamespace(domain="example.com", test_type="http",
                                 status="TIMEOUT")],
    )
    calls = []
    monkeypatch.setattr(t, "_ensure_winws2_dead", lambda: None)
    monkeypatch.setattr(t, "_run_profile",
                        lambda *a, **kw: calls.append(kw) or True)
    monkeypatch.setattr(t, "_any_winws2_running", lambda: True)
    counter = {"n": 0}
    def domains(*a, **kw):
        counter["n"] += 1
        return [SimpleNamespace(domain="example.com",
                                status="TIMEOUT" if counter["n"] == 1 else "OK")]
    monkeypatch.setattr(t, "_run_domain_tests", domains)
    monkeypatch.setattr(recommend_mod, "recommended_blob_keys", lambda: ["key"])
    monkeypatch.setattr(
        recommend_mod, "get_config_manager",
        lambda: SimpleNamespace(load=lambda: SimpleNamespace(fake_blob="")))
    monkeypatch.setattr(recommend_mod.time, "sleep", lambda *_: None)
    recommend_mod.recheck_contested(t, best, {}, lambda *a: None,
                                      youtube_ws_segment=True,
                                      youtube_ws_fixer=True)
    assert calls and calls[0]["youtube_ws_segment"] is True
    assert calls[0]["youtube_ws_fixer"] is True


def test_verify_with_ipset_passes_ws_flags(tmp_path, monkeypatch):
    t = tester.Zapret2Tester(tmp_path)
    t.shutdown_event.clear()
    probe = tmp_path / "ipset-probe.txt"
    captured = {}
    monkeypatch.setattr(tester.tester_probes, "probe_file", lambda *a, **k: probe)
    monkeypatch.setattr(tester.tester_probes, "resolve_ips",
                        lambda d: ["1.2.3.4"])
    monkeypatch.setattr(t, "_run_profile",
                        lambda *a, **kw: captured.update(kw) or True)
    monkeypatch.setattr(t, "_any_winws2_running", lambda: True)
    monkeypatch.setattr(t, "_ensure_winws2_dead", lambda: None)
    monkeypatch.setattr(t, "_run_domain_tests",
                        lambda *a, **k: [SimpleNamespace(domain="cdn.example",
                                                        status="OK")])
    out = t._verify_with_ipset(["cdn.example"], None,
                               youtube_ws_segment=True, youtube_ws_fixer=True)
    assert out == {"cdn.example": "fix"}
    assert captured["youtube_ws_segment"] is True
    assert captured["youtube_ws_fixer"] is True
