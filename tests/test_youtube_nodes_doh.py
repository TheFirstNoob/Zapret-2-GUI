"""DoH response parsing: skip malformed A records without dropping the rest."""
import json

from core import youtube_nodes as yn


class _Resp:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self._body


def test_resolve_doh_skips_malformed_records(monkeypatch):
    body = json.dumps({"Answer": [
        {"type": 1, "data": "1.1.1.1"},
        {"type": 1},
        {"type": 1, "data": "example.com"},
        {"type": 1, "data": "2001:4860:4860::8888"},
        {"type": 5, "data": "cname.example.com"},
        {"type": 1, "data": "8.8.8.8"},
    ]}).encode()
    monkeypatch.setattr(yn.urllib.request, "urlopen",
                        lambda *a, **k: _Resp(body))
    assert yn._resolve_doh("rr1---sn-test.googlevideo.com") == [
        "1.1.1.1", "8.8.8.8"]
