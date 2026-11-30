"""browser_quic.py - помощник «QUIC в моём браузере».

Не меняет профиль и настройки браузера. Отдаёт установленные Chromium-
браузеры и адреса их страниц флагов (chrome://flags/#enable-quic и аналоги),
чтобы пользователь сам вставил адрес и включил QUIC. Состояние флага
enable-quic читается из Local State (по возможности).
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

LOCAL = Path(os.environ.get("LOCALAPPDATA", r"C:\Users\Default\AppData\Local"))
ROAMING = Path(os.environ.get("APPDATA", r"C:\Users\Default\AppData\Roaming"))

BROWSERS = (
    {"key": "chrome", "name": "Google Chrome",
     "exe": (Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
             Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
             LOCAL / "Google/Chrome/Application/chrome.exe"),
     "flags": "chrome://flags/#enable-quic",
     "local_state": LOCAL / "Google/Chrome/User Data/Local State"},
    {"key": "edge", "name": "Microsoft Edge",
     "exe": (Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
             Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")),
     "flags": "edge://flags/#enable-quic",
     "local_state": LOCAL / "Microsoft/Edge/User Data/Local State"},
    {"key": "operagx", "name": "Opera GX",
     "exe": (ROAMING / "Opera Software/Opera GX Stable/opera.exe",
             LOCAL / "Programs/Opera GX/opera.exe"),
     "flags": "opera://flags/#enable-quic",
     "local_state": ROAMING / "Opera Software/Opera GX Stable/Local State"},
    {"key": "brave", "name": "Brave",
     "exe": (Path(r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"),
             LOCAL / "BraveSoftware/Brave-Browser/Application/brave.exe"),
     "flags": "brave://flags/#enable-quic",
     "local_state": LOCAL / "BraveSoftware/Brave-Browser/User Data/Local State"},
    {"key": "vivaldi", "name": "Vivaldi",
     "exe": (LOCAL / "Vivaldi/Application/vivaldi.exe",
             Path(r"C:\Program Files\Vivaldi/Application/vivaldi.exe")),
     "flags": "vivaldi://flags/#enable-quic",
     "local_state": LOCAL / "Vivaldi/User Data/Local State"},
)


BROWSER_ORDER = tuple(b["key"] for b in BROWSERS)

# ProgId из HKCU\...\UrlAssociations\https\UserChoice -> наш ключ.
# Opera GX в разных сборках регистрируется по-разному, поэтому префиксов два.
_PROGID_PREFIXES = (
    ("msedgehtm", "edge"),
    ("chromehtml", "chrome"),
    ("operagx", "operagx"),
    ("operastable", "operagx"),
    ("bravehtml", "brave"),
    ("vivaldihtml", "vivaldi"),
)


def _first_existing(paths) -> Optional[Path]:
    for p in paths:
        try:
            if Path(p).is_file():
                return Path(p)
        except OSError:
            continue
    return None


def progid_to_key(progid: str) -> Optional[str]:
    """ProgId браузера по умолчанию -> ключ BROWSERS (или None)."""
    value = (progid or "").strip().lower()
    for prefix, key in _PROGID_PREFIXES:
        if value.startswith(prefix):
            return key
    return None


def read_default_browser_key() -> Optional[str]:
    """Основной браузер Windows (HTTPS-ассоциация) -> ключ BROWSERS."""
    try:
        import winreg
        path = (r"Software\Microsoft\Windows\Shell\Associations"
                r"\UrlAssociations\https\UserChoice")
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            progid, _ = winreg.QueryValueEx(key, "ProgId")
        return progid_to_key(str(progid))
    except (OSError, ImportError):
        return None


def order_with_default(items: list[dict], default_key: Optional[str]) -> list[dict]:
    """Основной браузер — первым; остальные в стабильном порядке BROWSERS."""
    for item in items:
        item["is_default"] = bool(default_key) and item["key"] == default_key
    items.sort(key=lambda item: (
        not item.get("is_default", False),
        BROWSER_ORDER.index(item["key"]) if item["key"] in BROWSER_ORDER else 99,
    ))
    return items


def find_installed() -> list[dict]:
    out = []
    for b in BROWSERS:
        if not _first_existing(b["exe"]):
            continue
        # exe наружу не отдаём: UI нужны только имя/флаги/состояние,
        # а путь к браузеру — лишняя поверхность API.
        out.append({"key": b["key"], "name": b["name"],
                    "flags": b["flags"],
                    "flag_state": read_flag_state(b["local_state"])})
    return order_with_default(out, read_default_browser_key())


def _flag_state_from_labs(labs) -> str:
    if not isinstance(labs, list):
        return "default"
    for item in labs:
        if not isinstance(item, str):
            continue
        name, _, value = item.partition("@")
        if name.strip().lower() not in ("enable-quic", "enable_quic"):
            continue
        if value.strip() == "1":
            return "enabled"
        if value.strip() == "2":
            return "disabled"
        return "default"
    return "default"


def read_flag_state(local_state: Path) -> str:
    """enabled / disabled / default / unknown по Local State браузера."""
    try:
        data = json.loads(Path(local_state).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return "unknown"
    browser = data.get("browser") if isinstance(data, dict) else None
    if not isinstance(browser, dict) or "enabled_labs_experiments" not in browser:
        return "default"
    return _flag_state_from_labs(browser.get("enabled_labs_experiments"))


def _browser(key: str) -> Optional[dict]:
    for b in BROWSERS:
        if b["key"] == key:
            exe = _first_existing(b["exe"])
            if exe:
                return {**b, "exe": str(exe)}
    return None
