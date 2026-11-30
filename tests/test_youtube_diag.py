"""Отчёт одной кнопкой: сбор данных без UI и сети (моки)."""
import json

from server import api_youtube_diag as d
from server import api_youtube_quic


class _Ctx:
    pass


def test_collect_gathers_sections(monkeypatch, tmp_path):
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "quic_battery_x.json").write_text(json.dumps({
        "verdict": {"code": "sni_block_bypass_works"}, "native": {"ok": 0, "total": 15},
        "bypass": {"ok": 15, "total": 15}}), encoding="utf-8")

    class _St:
        strategy = "default-alt"
        running = True

    class _Ctl:
        def status(self):
            return _St()

    monkeypatch.setattr(d, "get_controller", lambda: _Ctl())
    monkeypatch.setattr(d.service_manager, "status", lambda: "running")
    monkeypatch.setattr(d.report_mapping, "fetch",
                        lambda: {"ok": True, "cluster": "rostelecom-led5",
                                 "kind": "local"})
    monkeypatch.setattr(api_youtube_quic, "youtube_quic_status", lambda ctx: {
        "status": "ok", "state": "done",
        "result": {"url": "https://youtube.com/watch?v=x", "port": 0,
                   "h3_share": 1.0, "mode": "force", "force_quic": True,
                   "hosts": ["rr1---sn-gvnuxaxjvh-axqz.googlevideo.com"]}})
    monkeypatch.setattr(d.youtube_nodes, "scan_pool",
                        lambda pool, **kw: {"pool": pool, "mode": "partial",
                                            "nodes": [], "alive": 4, "dead": 4})

    out = d.collect(tmp_path)
    assert out["preset"] == "default-alt" and out["service_running"] is True
    assert out["report_mapping"]["cluster"] == "rostelecom-led5"
    assert out["quic"]["h3_share"] == 1.0
    assert out["quic"]["hosts"] == ["rr1---sn-gvnuxaxjvh-axqz.googlevideo.com"]
    assert out["node_scans"][0]["pool"] == "sn-gvnuxaxjvh-axqz"
    assert out["battery"]["found"] is True
    assert out["battery"]["data"]["native"]["total"] == 15
    assert out["battery"]["ran_by_report"] is False
    assert out["schema"] == "youtube_diag/1"
    assert out["one_button"]["does_not_run"] == ["QUIC-батарею",
                                                 "изменение hosts",
                                                 "перезапуск службы"]
    assert out["quic"]["mode"] == "force"  # в моке mode не задан, force default


def test_diagnostics_routes_registered():
    import server.server as S
    assert "/api/youtube-diagnostics/status" in S._GET_ROUTES
    assert "/api/youtube-diagnostics/collect" in S._POST_ROUTES


def test_collect_start_and_status(monkeypatch, tmp_path):
    monkeypatch.setattr(d, "get_root_dir", lambda: tmp_path)
    monkeypatch.setattr(d, "checkers_busy", lambda: None)
    monkeypatch.setattr(d, "begin_operation", lambda name: None)
    monkeypatch.setattr(d, "end_operation", lambda name: None)
    monkeypatch.setattr(d, "collect", lambda root: {"ts": "t", "quic": {"h3_share": 0.5,
                                                                       "hosts": []}})
    out = d.youtube_diagnostics_collect(_Ctx())
    assert out["status"] == "ok"
    import time
    deadline = time.time() + 10
    while time.time() < deadline:
        st = d.youtube_diagnostics_status(_Ctx())
        if st["state"] in ("done", "error"):
            break
        time.sleep(0.03)
    st = d.youtube_diagnostics_status(_Ctx())
    assert st["state"] == "done", st
    assert st["result"]["log"].endswith(".json")
    assert st["result"]["h3_share"] == 0.5
