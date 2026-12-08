"""portable builder must verify the downloaded python embed zip."""
import hashlib

import pytest

import build_portable as bp


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_download_accepts_matching_hash(monkeypatch, tmp_path):
    data = b"embed-zip"
    dest = tmp_path / "python-embed.zip"
    monkeypatch.setattr(bp.urllib.request, "urlretrieve",
                        lambda _u, p: bp.pathlib.Path(p).write_bytes(data))
    bp._download("https://example.invalid/embed.zip", dest, _sha(data))
    assert dest.read_bytes() == data


def test_download_rejects_bad_hash(monkeypatch, tmp_path):
    dest = tmp_path / "python-embed.zip"
    monkeypatch.setattr(bp.urllib.request, "urlretrieve",
                        lambda _u, p: bp.pathlib.Path(p).write_bytes(b"evil"))
    with pytest.raises(RuntimeError, match="sha256"):
        bp._download("https://example.invalid/embed.zip", dest, "0" * 64)
    assert not dest.exists()


def test_download_replaces_stale_cached_file(monkeypatch, tmp_path):
    data = b"fresh-embed"
    dest = tmp_path / "python-embed.zip"
    dest.write_bytes(b"old")
    monkeypatch.setattr(bp.urllib.request, "urlretrieve",
                        lambda _u, p: bp.pathlib.Path(p).write_bytes(data))
    bp._download("https://example.invalid/embed.zip", dest, _sha(data))
    assert dest.read_bytes() == data
