"""Совместимость winws2.exe и поставляемых Lua-модулей (1.0.9+).

Проверка не блокирует запуск: она показывает пользователю версию движка,
lua_compat_ver и предупреждает о заведомо несовместимой связке.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

EXPECTED_ENGINE = "1.0.9"
EXPECTED_LUA_COMPAT = "6"
REQUIRED_LUA = ("zapret-lib.lua", "zapret-antidpi.lua", "zapret-auto.lua",
                "zapret-custom.lua", "wssize-compensate.lua",
                "stall_watch.lua")

_VERSION_RE = re.compile(r"github version v(\d+(?:\.\d+)+)", re.IGNORECASE)
_COMPAT_RE = re.compile(r"lua_compat_ver\s+(\d+)", re.IGNORECASE)


def parse_engine_version(text: str) -> tuple[str, str]:
    """(engine_version, lua_compat) из вывода winws2 --version; пустые при сбое."""
    text = str(text or "")
    m = _VERSION_RE.search(text)
    if not m:
        return "", ""
    c = _COMPAT_RE.search(text)
    return m.group(1), (c.group(1) if c else "")


def _find_engine_exe(root: Path) -> Path | None:
    """Найти winws2.exe в том же порядке, что и ZapretController.winws2_path."""
    for candidate in (root / "bin" / "winws2.exe", root / "winws2.exe"):
        if candidate.is_file():
            return candidate
    return None


def engine_compat_info(root_dir: Path | str) -> dict:
    """Версия/хеш winws2.exe, наличие Lua и список предупреждений."""
    root = Path(root_dir)
    exe = _find_engine_exe(root)
    info = {
        "engine_version": "",
        "lua_compat": "",
        "engine_sha256": "",
        "engine_expected": EXPECTED_ENGINE,
        "lua_expected": EXPECTED_LUA_COMPAT,
        "missing_lua": [],
        "compatible": False,
        "warnings": [],
    }
    if exe is not None:
        try:
            h = hashlib.sha256()
            with exe.open("rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            info["engine_sha256"] = h.hexdigest()
        except OSError:
            pass
        try:
            r = subprocess.run(
                [str(exe), "--version"], capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=5,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            version, compat = parse_engine_version((r.stdout or "") + "\n" + (r.stderr or ""))
            info["engine_version"] = version
            info["lua_compat"] = compat
        except (OSError, subprocess.SubprocessError, UnicodeError):
            pass
        if not info["engine_version"]:
            info["warnings"].append("не удалось определить версию winws2.exe")
    else:
        info["warnings"].append("winws2.exe не найден")

    missing = [name for name in REQUIRED_LUA if not (root / "lua" / name).is_file()]
    info["missing_lua"] = missing
    if missing:
        info["warnings"].append("нет Lua: " + ", ".join(missing))
    if info["engine_version"] and info["engine_version"] != EXPECTED_ENGINE:
        info["warnings"].append(
            f"движок {info['engine_version']}, ожидается {EXPECTED_ENGINE}")
    if info["engine_version"] and not info["lua_compat"]:
        info["warnings"].append("lua_compat_ver не определён")
    elif info["lua_compat"] and info["lua_compat"] != EXPECTED_LUA_COMPAT:
        info["warnings"].append(
            f"lua_compat_ver {info['lua_compat']}, ожидается {EXPECTED_LUA_COMPAT}")
    info["compatible"] = not info["warnings"]
    return info

def ws_fixer_requirement(root_dir: Path | str) -> str:
    """Пустая строка, если движок поддерживает stock wssize_fixer, иначе причина."""
    info = engine_compat_info(root_dir)
    if (info["engine_version"] == EXPECTED_ENGINE
            and info["lua_compat"] == EXPECTED_LUA_COMPAT):
        return ""
    current = info["engine_version"] or "не определена"
    compat = info["lua_compat"] or "не определён"
    return (f"youtube_ws_fixer требует winws2 {EXPECTED_ENGINE} "
            f"с lua_compat_ver {EXPECTED_LUA_COMPAT} "
            f"(сейчас: {current}, lua_compat {compat}); "
            f"выключите режим или обновите движок")
