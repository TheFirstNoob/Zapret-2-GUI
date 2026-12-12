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


def test_resolve_recovers_after_timer_start_failure(monkeypatch):
    _reset(monkeypatch)
    monkeypatch.setattr(socket, "getaddrinfo",
                        lambda *_a, **_k: [(socket.AF_INET, socket.SOCK_STREAM,
                                           6, "", ("203.0.113.8", 0))])

    class BadTimer:
        def __init__(self, *_a, **_k):
            self.daemon = False

        def start(self):
            raise RuntimeError("cannot start timer")

        def cancel(self):
            pass

    monkeypatch.setattr(tp.threading, "Timer", BadTimer)
    assert tp.resolve_ips("timer-fail.example", timeout=0.5) == []
    assert "timer-fail.example" not in tp._RESOLVE_INFLIGHT
    assert "timer-fail.example" not in tp._RESOLVE_EVENTS


def test_stale_worker_does_not_clobber_new_owner(monkeypatch):
    _reset(monkeypatch)
    key = "stale.example"
    old = __import__("threading").Event()
    new = __import__("threading").Event()
    with tp._RESOLVE_LOCK:
        tp._RESOLVE_INFLIGHT[key] = 1.0
        tp._RESOLVE_EVENTS[key] = old
    tp._expire_inflight(key, old)
    with tp._RESOLVE_LOCK:
        tp._RESOLVE_INFLIGHT[key] = 2.0
        tp._RESOLVE_EVENTS[key] = new
    tp._finish_resolve(key, old, ["198.51.100.1"])
    assert key not in tp._RESOLVE_CACHE
    assert tp._RESOLVE_EVENTS[key] is new
    tp._finish_resolve(key, new, ["203.0.113.9"])
    assert tp._RESOLVE_CACHE[key][1] == ["203.0.113.9"]
    assert key not in tp._RESOLVE_EVENTS
