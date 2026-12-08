"""Сборка portable-дистрибутива: GUI вообще без упаковщика — официальный
embeddable Python (pythonw.exe за подписью PSF, чистая репутация у Defender),
а код проекта лежит рядом обычными .py: ни бутлоадера PyInstaller, ни распаковки
во временную папку — облачным эвристикам Defender не за что зацепиться.

Структура:
  portable/
  ├── app/            <- приложение (main.pyw, core/, server/, frontend/, данные)
  ├── python/         <- python-3.13.x-embed-amd64 + pywebview
  ├── install.cmd     <- разовый запуск: ярлыки на рабочем столе и в меню Пуск
  └── README.txt

Запуск: python build_portable.py   (из корня репо)
"""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys
import urllib.request
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent
PORTABLE = ROOT / "portable"
APP = PORTABLE / "app"
PY = PORTABLE / "python"

PY_VER = "3.13.14"
PY_URL = f"https://www.python.org/ftp/python/{PY_VER}/python-{PY_VER}-embed-amd64.zip"
# SHA256 python-3.13.14-embed-amd64.zip (python.org SPDX SBOM, 2026-06-10).
PY_SHA256 = "90b4e5b9898b72d744650524bff92377c367f44bd5fbd09e3148656c080ad907"
PY_SHORT = "".join(PY_VER.split(".")[:2])  # 3.13.14 -> 313 (dll/pth используют короткую форму)

COPY_DIRS = ("bin", "blobs", "lua", "lists", "presets", "windivert", "frontend", "core", "server")

INSTALL_CMD = r"""@echo off
setlocal
cd /d "%~dp0"

echo Creating shortcuts...
powershell -NoProfile -Command ^
  "$ws = New-Object -ComObject WScript.Shell;" ^
  "$icon = '%~dp0app\frontend\logo.ico';" ^
  "$desktop = [Environment]::GetFolderPath('Desktop');" ^
  "$start = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs';" ^
  "foreach ($dir in @($desktop, $start)) {" ^
  "  $s = $ws.CreateShortcut((Join-Path $dir 'Zapret 2 GUI.lnk'));" ^
  "  $s.TargetPath = '%~dp0python\pythonw.exe';" ^
  "  $s.Arguments = 'main.pyw';" ^
  "  $s.WorkingDirectory = '%~dp0app';" ^
  "  $s.IconLocation = $icon;" ^
  "  $s.Save();" ^
  "}"

echo Done. Shortcuts 'Zapret 2 GUI' created on Desktop and in Start Menu.
pause
"""

README_TXT = """Zapret 2 GUI - portable version (no packer, official Python runtime)

Как установить:
  1. Запустите install.cmd ОДИН раз - создаст ярлык 'Zapret 2 GUI'
     на рабочем столе и в меню Пуск.
  2. Запускайте обход через ярлык (от имени администратора
     запросится автоматически).

Ничего не требует установки в систему (кроме драйвера WinDivert
при первом запуске - стандартное предупреждение Windows).

Если Windows пометил файлы как «из интернета» (скачанный из браузера
архив) - делать ничего не нужно: программа снимает метку сама при первом
запуске (иначе система блокирует часть компонентов интерфейса).

Готовый файл hosts (пины GitHub/Discord и т.п.) лежит в app\\hosts.txt:
применяйте вручную, только если он вам нужен (ваши правки в lists\\presets
он не затрагивает).

Обновление версии: замените папку app\\ новыми файлами (сохраняются
ваши правки в lists\\presets - просто не удаляйте их).
"""


def write_runtime_markers(app_dir: pathlib.Path, py_dir: pathlib.Path,
                          requirements: pathlib.Path,
                          python_version: str) -> str:
    """Записать ревизию runtime в python/ (факт) и app/ (требование).

    Ревизия = SHA256(requirements.txt + версия Python): апдейтер сравнивает
    два маркера и понимает, что site-packages устарел (0.10→0.11: niquests/
    qh3 не доехали - H3-проба отдаёт «нет niquests»).
    app/runtime.json лежит в app/, поэтому его доставляет даже старый
    апдейтер 0.10: смешанная установка детектируется, а не живёт молча.
    Возвращает rev.
    """
    from core.updater import (RUNTIME_MARKER_NAME, RUNTIME_PACKAGES,
                              RUNTIME_REQUIRED_NAME, runtime_rev_for)
    rev = runtime_rev_for(requirements.read_bytes(), python_version)
    marker = json.dumps({
        "rev": rev,
        "python": python_version,
        "packages": list(RUNTIME_PACKAGES),
    }, ensure_ascii=False, indent=2) + "\n"
    (py_dir / RUNTIME_MARKER_NAME).write_text(marker, encoding="utf-8")
    required = json.dumps({
        "rev": rev,
        "python": python_version,
    }, ensure_ascii=False, indent=2) + "\n"
    (app_dir / RUNTIME_REQUIRED_NAME).write_text(required, encoding="utf-8")
    return rev


def _file_sha256(path: pathlib.Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _download(url: str, dest: pathlib.Path, expected_sha256: str) -> None:
    expected = expected_sha256.strip().lower()
    if dest.exists() and dest.stat().st_size > 0:
        if _file_sha256(dest) == expected:
            return
        dest.unlink(missing_ok=True)
    print(f"downloading {url}")
    part = dest.with_name(dest.name + ".part")
    part.unlink(missing_ok=True)
    try:
        urllib.request.urlretrieve(url, part)
        got = _file_sha256(part)
        if got != expected:
            raise RuntimeError(
                f"python-embed sha256 mismatch: {got} != {expected}")
        part.replace(dest)
    except BaseException:
        part.unlink(missing_ok=True)
        raise


def main() -> None:
    if PORTABLE.exists():
        shutil.rmtree(PORTABLE)
    PORTABLE.mkdir()
    APP.mkdir()

    # 1. embeddable-рантайм Python
    PY.mkdir()
    tmp_zip = ROOT / "build" / "python-embed.zip"
    tmp_zip.parent.mkdir(exist_ok=True)
    _download(PY_URL, tmp_zip, PY_SHA256)
    with zipfile.ZipFile(tmp_zip) as zf:
        zf.extractall(PY)
    # включаем site-packages
    pth = PY / f"python{PY_SHORT}._pth"
    pth.write_text(f"python{PY_SHORT}.zip\n.\nLib\\site-packages\nimport site\n", encoding="ascii")

    # 2. runtime: ставим pinned-зависимости официальным pip текущего Python
    # в site-packages embeddable-рантайма. Не скачиваем get-pip.py и не
    # разрешаем pip выбирать «свежие» версии - сборка воспроизводимее.
    if sys.version_info[:2] != (3, 13):
        raise SystemExit("build_portable.py требует Python 3.13")
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-compile",
                    "--no-warn-script-location", "--target",
                    str(PY / "Lib" / "site-packages"), "-r",
                    str(ROOT / "requirements.txt")], check=True)

    # 3. код приложения
    for d in COPY_DIRS:
        shutil.copytree(ROOT / d, APP / d)
    shutil.copy2(ROOT / "main.py", APP / "main.pyw")
    # готовый hosts (пины GitHub/Discord и т.п.) - в app/, чтобы апдейтер
    # обновлял его вместе с кодом; применяется вручную
    shutil.copy2(ROOT / "hosts.txt", APP / "hosts.txt")
    # экспериментальные пресеты и генерируемый custom не попадают в дистрибутив
    for p in list((APP / "presets").glob("*.txt")):
        if p.stem.startswith(("exp-", "cand-", "test-", "custom")):
            p.unlink()
    # юзер-файлы: в дистрибутив — пустые шаблоны (реальные не утекают)
    for name in ("list-include-user", "list-exclude-user",
                 "ipset-include-user", "ipset-exclude-user",
                 "list-games", "list-include-all"):
        (APP / "lists" / f"{name}.txt").write_text("", encoding="utf-8")
    # пул-файлы игр (lists/games/*) — рантайм конкретной машины
    shutil.rmtree(APP / "lists" / "games", ignore_errors=True)
    # autohostlist обхода (lists/zapret-auto.txt) - выученные домены
    # сборочной машины; в релиз не уезжает (P2 аудита: privacy). Файл не
    # включаем в архив, а не «обнуляем»: иначе старый апдейтер 0.10 (он не
    # считает его user-файлом) заменил бы выученный список пользователя
    # пустышкой. launcher создаёт пустой файл сам при первом запуске.
    (APP / "lists" / "zapret-auto.txt").unlink(missing_ok=True)

# 3b. манифест обновления (system-файлы + sha256).
    # ПОСЛЕ чистки __pycache__ (шаг 4): иначе манифест перечислял .pyc,
    # которых в zip нет. write_manifest их теперь отсекает сам, но и
    # порядок должен быть верным - манифест описывает ровно то, что уедет.
    sys.path.insert(0, str(ROOT))
    from core.config import VERSION
    from core.updater import write_manifest

    # 4. чистим рантайм (кэши, тесты, pip-скрипты)
    for junk in (PY / "Scripts", PY / "Lib" / "site-packages" / "pip" / "_vendor" / "cache"):
        shutil.rmtree(junk, ignore_errors=True)
    for p in PY.rglob("__pycache__"):
        shutil.rmtree(p, ignore_errors=True)
    for p in APP.rglob("__pycache__"):
        shutil.rmtree(p, ignore_errors=True)

    # 4b. runtime-маркеры: app/runtime.json (требование) + python/ (факт).
    # Сравнение этих ревизий - единственный способ заметить установку, где
    # app/ обновился, а site-packages нет (0.10→0.11: старый апдейтер не
    # умеет python/). Маркер app/ доставляется вместе с кодом.
    runtime_rev = write_runtime_markers(
        APP, PY, ROOT / "requirements.txt", PY_VER)
    print(f"runtime: python {PY_VER}, rev {runtime_rev}")

    # 4c. манифест: app-файлы + секция runtime (sha256 python/**). Апдейтер
    # распакует python/** в python.new и переключит после выхода процесса.
    write_manifest(APP, VERSION, runtime_dir=PY)
    for p in APP.rglob("__pycache__"):
        shutil.rmtree(p, ignore_errors=True)

    # 5. установщик + readme
    (PORTABLE / "install.cmd").write_text(INSTALL_CMD, encoding="ascii")
    (PORTABLE / "README.txt").write_text(README_TXT, encoding="utf-8")
    # лицензии: собственный код (MIT) + уведомления о сторонних компонентах
    shutil.copy2(ROOT / "LICENSE", PORTABLE / "LICENSE.txt")
    shutil.copy2(ROOT / "THIRD_PARTY_NOTICES.md", PORTABLE / "THIRD_PARTY_NOTICES.txt")

    # 6. zip + sha256
    out_zip = ROOT / "Windows build" / "Zapret2GUI-portable.zip"
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(PORTABLE.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(PORTABLE))
    import hashlib
    sha = hashlib.sha256(out_zip.read_bytes()).hexdigest()
    (ROOT / "Windows build" / "Zapret2GUI-portable.zip.sha256").write_text(sha + "\n", encoding="ascii")
    print(f"OK: {out_zip}  ({out_zip.stat().st_size / 1024 / 1024:.1f} MB)")
    print(f"SHA256: {sha}")


if __name__ == "__main__":
    main()