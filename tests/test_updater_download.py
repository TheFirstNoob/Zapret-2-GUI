"""_download must enforce wall-clock deadline and max_bytes (no network)."""
from pathlib import Path

import pytest

from core import updater as up


class _Resp:
    def __init__(self, chunks):
        self.chunks = list(chunks)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, _n):
        return self.chunks.pop(0) if self.chunks else b""


def test_download_rejects_oversize(monkeypatch, tmp_path):
    monkeypatch.setattr(up.urllib.request, "urlopen",
                        lambda *a, **k: _Resp([b"x" * 16, b""]))
    dest = tmp_path / "x.zip"
    with pytest.raises(RuntimeError, match="большой"):
        up._download("https://example.invalid/x", dest, max_bytes=10)
    assert not dest.read_bytes() or len(dest.read_bytes()) <= 16


def test_download_enforces_wall_clock(monkeypatch, tmp_path):
    clock = iter([0.0, 5.0])
    monkeypatch.setattr(up.time, "monotonic", lambda: next(clock, 5.0))
    monkeypatch.setattr(up.urllib.request, "urlopen",
                        lambda *a, **k: _Resp([b"data", b""]))
    with pytest.raises(TimeoutError):
        up._download("https://example.invalid/x", tmp_path / "x.zip", timeout=1)
