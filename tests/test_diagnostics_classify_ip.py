"""classify_block must keep one TCP IP across TLS phases."""
import socket
import ssl

from core import diagnostics


class _Sock:
    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _Ctx:
    check_hostname = False
    verify_mode = ssl.CERT_NONE

    def wrap_socket(self, raw, server_hostname=None):
        if server_hostname == "example.com":
            raise ssl.SSLError("real SNI blocked")
        return raw


def test_uses_the_tcp_success_ip_for_sni_phase(monkeypatch):
    calls = []

    def getaddrinfo(host, port, *a, **k):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "",
                 ("1.1.1.1", 443)),
                (socket.AF_INET, socket.SOCK_STREAM, 6, "",
                 ("2.2.2.2", 443))]

    def create_connection(addr, timeout=None):
        calls.append(addr)
        if addr[0] == "1.1.1.1":
            raise OSError("blocked")
        return _Sock()

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(socket, "create_connection", create_connection)
    monkeypatch.setattr(ssl, "SSLContext", lambda *a, **k: _Ctx())

    res = diagnostics.classify_block("example.com")
    assert res["kind"] == "sni_block"
    assert res["steps"]["ip"] == "2.2.2.2"
    assert res["steps"]["benign_sni"] == "ok"
    # TCP phase probes both addresses; TLS phases must stay on the winner.
    assert calls.count(("2.2.2.2", 443)) >= 3
