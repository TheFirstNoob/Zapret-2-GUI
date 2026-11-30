"""QUIC-батарея: native vs обход, лог и восстановление службы (без сети)."""
import json
import time

from core import quic_battery as qb


def test_battery_native_vs_bypass(monkeypatch, tmp_path):
    state = {"running": True}

    monkeypatch.setattr(qb, "get_root_dir", lambda: str(tmp_path))
    monkeypatch.setattr(qb, "checkers_busy", lambda: None)
    monkeypatch.setattr(qb, "begin_operation", lambda name: None)
    monkeypatch.setattr(qb, "end_operation", lambda name: None)
    monkeypatch.setattr(qb, "PROBES_PER_TARGET", 3)
    monkeypatch.setattr(qb, "MAX_HOSTS", 1)
    monkeypatch.setattr(qb, "DEFAULT_HOSTS", ("rr1---sn-aj5goc-5x.googlevideo.com",))
    monkeypatch.setattr(qb, "_resolve", lambda host: ["127.0.0.1"])

    def fake_status():
        return "running" if state["running"] else "stopped"

    def fake_stop():
        state["running"] = False
        return True, "остановлен"

    def fake_start():
        state["running"] = True
        return True, "запущен"

    monkeypatch.setattr(qb.service_manager, "status", fake_status)
    monkeypatch.setattr(qb.service_manager, "stop", fake_stop)
    monkeypatch.setattr(qb.service_manager, "start", fake_start)

    def fake_probe(ip, port, sni, timeout=3.0):
        # native: служба остановлена -> DPI блокирует; с обходом -> проходит
        return {"ok": state["running"], "n_datagrams": 3 if state["running"] else 0,
                "elapsed_ms": 10.0, "details": ["ServerHello"] if state["running"] else []}

    monkeypatch.setattr(qb.quic_raw, "quic_probe", fake_probe)

    res = qb.battery_start(None, {})
    assert res["status"] == "ok"
    deadline = time.time() + 10
    while time.time() < deadline:
        st = qb.battery_status(None)
        if st.get("state") in ("done", "error", "cancelled"):
            break
        time.sleep(0.05)
    st = qb.battery_status(None)
    assert st["state"] == "done", st
    assert st["result"]["native_ok"] == 0
    assert st["result"]["bypass_ok"] == st["result"]["bypass_total"] == 3
    assert st["result"]["verdict"]["code"] == "sni_block_bypass_works"
    log = json.loads(open(st["log"], encoding="utf-8").read())
    assert log["service_restored"] is True
    assert log["native"]["total"] == 3
    assert state["running"] is True, "служба должна быть восстановлена"


def test_battery_cancel(monkeypatch, tmp_path):
    monkeypatch.setattr(qb, "get_root_dir", lambda: str(tmp_path))
    monkeypatch.setattr(qb, "checkers_busy", lambda: None)
    monkeypatch.setattr(qb, "begin_operation", lambda name: None)
    monkeypatch.setattr(qb, "end_operation", lambda name: None)
    monkeypatch.setattr(qb, "PROBES_PER_TARGET", 5)
    monkeypatch.setattr(qb, "MAX_HOSTS", 1)
    monkeypatch.setattr(qb, "_resolve", lambda host: ["127.0.0.1"])
    monkeypatch.setattr(qb.service_manager, "status", lambda: "running")
    monkeypatch.setattr(qb.service_manager, "stop", lambda: (True, "стоп"))
    monkeypatch.setattr(qb.service_manager, "start", lambda: (True, "старт"))

    def slow_probe(*a, **kw):
        time.sleep(0.02)
        return {"ok": False, "n_datagrams": 0, "elapsed_ms": 5.0, "details": []}

    monkeypatch.setattr(qb.quic_raw, "quic_probe", slow_probe)
    qb.battery_start(None, {})
    qb.battery_cancel(None, {})
    deadline = time.time() + 10
    while time.time() < deadline:
        st = qb.battery_status(None)
        if st.get("state") in ("done", "error", "cancelled"):
            break
        time.sleep(0.05)
    assert qb.battery_status(None)["state"] == "cancelled"


def test_battery_service_not_controlled(monkeypatch, tmp_path):
    """Служба из другой копии: native пропущен, вердикт объясняет причину."""
    monkeypatch.setattr(qb, "get_root_dir", lambda: str(tmp_path))
    monkeypatch.setattr(qb, "checkers_busy", lambda: None)
    monkeypatch.setattr(qb, "begin_operation", lambda name: None)
    monkeypatch.setattr(qb, "end_operation", lambda name: None)
    monkeypatch.setattr(qb, "PROBES_PER_TARGET", 3)
    monkeypatch.setattr(qb, "MAX_HOSTS", 1)
    monkeypatch.setattr(qb, "DEFAULT_HOSTS", ("rr1---sn-aj5goc-5x.googlevideo.com",))
    monkeypatch.setattr(qb, "_resolve", lambda host: ["127.0.0.1"])
    monkeypatch.setattr(qb.service_manager, "status", lambda: "running")
    monkeypatch.setattr(qb.service_manager, "stop", lambda: (False, "mismatch"))
    monkeypatch.setattr(qb.service_manager, "start", lambda: (True, "запущен"))
    monkeypatch.setattr(qb.quic_raw, "quic_probe",
                        lambda *a, **k: {"ok": True, "n_datagrams": 3,
                                         "elapsed_ms": 9.0, "details": ["ServerHello"]})
    qb.battery_start(None, {})
    deadline = time.time() + 10
    while time.time() < deadline:
        st = qb.battery_status(None)
        if st.get("state") in ("done", "error", "cancelled"):
            break
        time.sleep(0.05)
    st = qb.battery_status(None)
    assert st["state"] == "done"
    assert st["result"]["verdict"]["code"] == "service_not_controlled"
    assert st["result"]["bypass_ok"] == st["result"]["bypass_total"] == 3


def test_retry_vn_not_counted_as_success(monkeypatch):
    """Retry/Version Negotiation — ответ сервера, но не подтверждённый ServerHello."""
    monkeypatch.setattr(qb, "PROBES_PER_TARGET", 2)
    monkeypatch.setattr(qb.quic_raw, "quic_probe",
                        lambda *a, **k: {"ok": True, "server_hello": False,
                                         "retry": 1, "vn": 0, "handshake": 0,
                                         "n_datagrams": 1, "elapsed_ms": 5.0,
                                         "details": ["Retry"]})
    arm = qb._run_arm([("rr1---sn-x.googlevideo.com", "1.2.3.4")], "native",
                      lambda *_: None)
    assert arm["ok"] == 0 and arm["total"] == 2
    assert arm["retry"] == 2
