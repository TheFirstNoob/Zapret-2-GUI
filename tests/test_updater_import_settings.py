"""P2 2026-11-15: импорт настроек не теряет вложенные USER_FILES,
а backup не падает на mtime < 1980."""
import io
import os
import zipfile
from pathlib import Path

from core import updater


def _zip(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


def test_import_settings_keeps_nested_user_files(tmp_path):
    data = _zip({
        "zapret2_config.json": b"{}",
        "lists/list-include-user.txt": b"example.com\n",
        "lists/list-games.txt": b"gw.example\n",
        "lists/list-include-all.txt": b"all.example\n",
        "presets/mine.txt": b"",
        "presets/custom.txt": b"",
        "old.exe": b"skip",
    })
    imported, skipped = updater.import_settings_zip(data, tmp_path)
    assert imported == 5, (imported, skipped)
    assert (tmp_path / "lists" / "list-games.txt").exists()
    assert (tmp_path / "lists" / "list-include-all.txt").exists()
    assert (tmp_path / "presets" / "mine.txt").exists()
    assert not (tmp_path / "presets" / "custom.txt").exists()


def test_backup_survives_pre_1980_mtime(tmp_path):
    f = tmp_path / "zapret2_config.json"
    f.write_text("{}", encoding="utf-8")
    os.utime(f, (0, 0))
    # Не должно быть ValueError: ZIP does not support timestamps before 1980;
    # бэкап пропускается, апдейт не блокируется.
    assert updater._backup_user_files(tmp_path, "0.11") is None


def test_import_skips_release_preset_with_other_case(tmp_path):
    (tmp_path / "presets").mkdir()
    default = tmp_path / "presets" / "default.txt"
    default.write_text("original", encoding="utf-8")
    data = _zip({"presets/Default.txt": b"evil"})
    imported, skipped = updater.import_settings_zip(data, tmp_path)
    assert (imported, skipped) == (0, 1)
    assert default.read_text(encoding="utf-8") == "original"


def test_import_closes_fd_when_zip_open_fails(tmp_path, monkeypatch):
    class FakeInfo:
        filename = "zapret2_config.json"
        file_size = 1

        def is_dir(self):
            return False

    class FakeZip:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def infolist(self):
            return [FakeInfo()]

        def open(self, info):
            raise RuntimeError("password required")

    monkeypatch.setattr(updater.zipfile, "ZipFile", lambda *a, **k: FakeZip())
    imported, skipped = updater.import_settings_zip(b"fake", tmp_path)
    assert (imported, skipped) == (0, 1)
    assert not list(tmp_path.glob(".zapret2_config.json.import.*"))
