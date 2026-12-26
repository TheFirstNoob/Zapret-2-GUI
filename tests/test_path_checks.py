"""Shared install-path/launch-location classifier (cleanup 25.12)."""
from pathlib import Path

from core import path_checks


def test_install_path_ascii_ok():
    assert path_checks.install_path_status(Path(r"C:\Zapret2GUI")) == path_checks.PATH_OK_ASCII


def test_install_path_nonascii_with_short_name_ok(monkeypatch):
    p = Path(r"C:\Пользователь\Zapret2")
    monkeypatch.setattr(path_checks, "short_path", lambda _p: r"C:\ZAPRET~1")
    assert path_checks.install_path_status(p) == path_checks.PATH_OK_SHORT83


def test_install_path_nonascii_without_short_name_warns(monkeypatch):
    p = Path(r"C:\Пользователь\Zapret2")
    monkeypatch.setattr(path_checks, "short_path", lambda _p: str(p))
    assert path_checks.install_path_status(p) == path_checks.PATH_WARN_NONASCII_NO83


def _spot(monkeypatch, root, desktop=None):
    monkeypatch.setattr(path_checks, "known_desktop_dir", lambda: desktop)
    monkeypatch.setattr(path_checks.tempfile, "gettempdir", lambda: r"C:\Temp")
    return path_checks.launch_location_status(Path(root))


def test_launch_location_temp(monkeypatch):
    assert _spot(monkeypatch, r"C:\Temp\zapret2") == path_checks.LOCATION_TEMP


def test_launch_location_desktop(monkeypatch):
    p = r"C:\Users\Test\Desktop"
    assert _spot(monkeypatch, p, Path(p)) == path_checks.LOCATION_DESKTOP


def test_launch_location_downloads_and_documents(monkeypatch):
    assert _spot(monkeypatch, r"C:\Users\Test\Downloads\zapret2") == path_checks.LOCATION_DOWNLOADS
    assert _spot(monkeypatch, r"C:\Users\Test\Documents\zapret2") == path_checks.LOCATION_DOCUMENTS


def test_launch_location_ok(monkeypatch):
    assert _spot(monkeypatch, r"C:\Zapret2GUI") == path_checks.LOCATION_OK
