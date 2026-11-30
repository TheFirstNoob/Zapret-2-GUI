"""HTTP/80 probe: partial reads, context-managed close, failure path."""
from core import youtube_nodes as yn


class _Sock:
    def __init__(self, chunks, fail_send=False):
        self._chunks = list(chunks)
        self.closed = False
        self.fail_send = fail_send

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.closed = True
        return False

    def sendall(self, data):
        if self.fail_send:
            raise ConnectionResetError("reset")

    def recv(self, n):
        return self._chunks.pop(0) if self._chunks else b""


def test_http80_accepts_split_prefix(monkeypatch):
    sock = _Sock([b"HT", b"TP/1.1 200 OK\r\n"])
    monkeypatch.setattr(yn.socket, "create_connection",
                        lambda *a, **k: sock)
    assert yn._http80("192.0.2.1", "rr1---sn-test.googlevideo.com") is True
    assert sock.closed is True


def test_http80_closes_on_send_failure(monkeypatch):
    sock = _Sock([], fail_send=True)
    monkeypatch.setattr(yn.socket, "create_connection",
                        lambda *a, **k: sock)
    assert yn._http80("192.0.2.1", "rr1---sn-test.googlevideo.com") is False
    assert sock.closed is True
