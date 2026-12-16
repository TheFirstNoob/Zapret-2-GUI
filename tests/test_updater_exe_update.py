"""prepare_exe_update: ASCII bat even when MEI temp path is non-ASCII."""
import hashlib
import zipfile
from pathlib import Path

from core import updater


def _zip_with_exe(tmp_path: Path, data: bytes) -> Path:
    z = tmp_path / "update.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("Zapret2GUI.exe", data)
    return z


def test_non_ascii_mei_path_does_not_break_bat(tmp_path):
    data = b"exe-bytes"
    z = _zip_with_exe(tmp_path, data)
    mei = str(tmp_path / "Иван" / "_MEI123456")
    bat = updater.prepare_exe_update(
        z, tmp_path, exe_sha256=hashlib.sha256(data).hexdigest(),
        mei_dir=mei)
    assert bat.exists()
    text = bat.read_text(encoding="ascii")
    assert "rmdir" not in text  # путь не в %TEMP% - очистку пропускаем
    assert (tmp_path / "Zapret2GUI.exe.new").exists()


def test_ascii_mei_path_still_cleaned(tmp_path):
    data = b"exe-bytes"
    z = _zip_with_exe(tmp_path, data)
    mei = str(tmp_path / "_MEI123456")
    bat = updater.prepare_exe_update(
        z, tmp_path, exe_sha256=hashlib.sha256(data).hexdigest(),
        mei_dir=mei)
    text = bat.read_text(encoding="ascii")
    assert "rmdir" in text

def test_self_update_kills_own_pid_not_all_copies(tmp_path):
    import os
    data = b"exe-bytes"
    z = _zip_with_exe(tmp_path, data)
    bat = updater.prepare_exe_update(
        z, tmp_path, exe_sha256=hashlib.sha256(data).hexdigest())
    text = bat.read_text(encoding="ascii")
    assert "/IM Zapret2GUI.exe" not in text
    assert f"/PID {os.getpid()}" in text

def test_self_update_bat_resets_pyinstaller_env_before_both_starts(tmp_path):
    data = b"exe-bytes"
    z = _zip_with_exe(tmp_path, data)
    bat = updater.prepare_exe_update(
        z, tmp_path, exe_sha256=hashlib.sha256(data).hexdigest(),
        mei_dir=str(tmp_path / "_MEI123456"))
    lines = bat.read_text(encoding="ascii").splitlines()
    env_idx = next(i for i, l in enumerate(lines)
                   if "PYINSTALLER_RESET_ENVIRONMENT=1" in l)
    starts = [i for i, l in enumerate(lines) if l.strip().startswith("start ")]
    assert len(starts) == 2 and env_idx < min(starts)
