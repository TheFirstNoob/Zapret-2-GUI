"""resolve_ips must wait for an in-flight resolve instead of returning []."""
import socket
import threading

from core import tester_probes as tp


def _reset(monkeypatch):
    monkeypatch.setattr(tp, "_RESOLVE_CACHE", {})
    monkeypatch.setattr(tp, "_RESOLVE_INFLIGHT", {})


def test_inflight_resolve_returns_worker_result(monkeypatch):
    _reset(monkeypatch)
    started = threading.Event()
    release = threading.Event()

    def fake_getaddrinfo(*_a, **_k):
        started.set()
        release.wait(2.0)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "",
                 ("203.0.113.5", 0))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    out = {}

    def call(name):
        out[name] = tp.resolve_ips("inflight.example", timeout=2.0)

    t1 = threading.Thread(target=call, args=("first",))
    t1.start()
    assert started.wait(1.0)
    t2 = threading.Thread(target=call, args=("second",))
    t2.start()
    t2.join(0.15)
    assert t2.is_alive(), out  # до фикса второй поток уже вернул []
    release.set()
    t1.join(2.0)
    t2.join(2.0)
    assert out["first"] == ["203.0.113.5"]
    assert out["second"] == ["203.0.113.5"]
