"""resolve_ips must recover if the resolver thread cannot start."""
import socket

from core import tester_probes as tp


def _reset(monkeypatch):
    monkeypatch.setattr(tp, "_RESOLVE_CACHE", {})
    monkeypatch.setattr(tp, "_RESOLVE_INFLIGHT", {})
    monkeypatch.setattr(tp, "_RESOLVE_EVENTS", {})
    monkeypatch.setattr(tp, "_RESOLVE_LOCK", __import__("threading").Condition())


def test_resolve_recovers_after_thread_start_failure(monkeypatch):
    _reset(monkeypatch)
    real_start = tp.threading.Thread.start

    def fail_start(self):
        raise RuntimeError("cannot start thread")

    monkeypatch.setattr(tp.threading.Thread, "start", fail_start)
    assert tp.resolve_ips("start-fail.example", timeout=0.2) == []
    monkeypatch.setattr(tp.threading.Thread, "start", real_start)
    monkeypatch.setattr(socket, "getaddrinfo",
                        lambda *_a, **_k: [(socket.AF_INET, socket.SOCK_STREAM,
                                           6, "", ("203.0.113.7", 0))])
    assert tp.resolve_ips("start-fail.example", timeout=1.0) == ["203.0.113.7"]
