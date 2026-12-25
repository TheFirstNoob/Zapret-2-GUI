"""api_config.py - домен «конфиг и настройки» (аудит #1, Inc C).

Соглашение: (ctx: AppContext, ...) -> dict; исключения - только ApiError."""
from __future__ import annotations

import threading
from dataclasses import replace
from zipfile import BadZipFile

from core.config import VERSION
from server.api_common import ApiError
from server.app_state import (AppContext, checkers_busy, get_config_manager,
                              get_root_dir)

_CONFIG_LOCK = threading.Lock()


def _busy_or_409() -> None:
    """Правка конфига/импорт во время проверки запрещены - 409.

    Тестер/диагностика/обновление взаимоисключающие: сохранение настроек
    или импорт user-файлов посреди прогона меняли бы условия теста и файлы
    под живым обходом (аудит 2026-11-14, T12/T21)."""
    busy = checkers_busy()
    if busy:
        raise ApiError(409, {"status": "error", "message": busy})


def get_config(ctx: AppContext) -> dict:
    cfg = get_config_manager().load()
    return {"status": "ok", "config": {
        "root_dir": cfg.root_dir,
        "last_profile": cfg.last_profile,
        "game_filter_mode": cfg.game_filter_mode,
        "discord_voice": cfg.discord_voice,
        "discord_voice_mode": cfg.discord_voice_mode,
        "winws2_debug": cfg.winws2_debug,
        "autohostlist": cfg.autohostlist,
        "ipset_catchall": cfg.ipset_catchall,
        "discord_alt": cfg.discord_alt,
        "youtube_ws_segment": cfg.youtube_ws_segment,
        "youtube_ws_fixer": cfg.youtube_ws_fixer,
        "youtube_stall_watch": cfg.youtube_stall_watch,
        "dns_main_primary": cfg.dns_main_primary,
        "dns_main_secondary": cfg.dns_main_secondary,
        "dns_reserve_primary": cfg.dns_reserve_primary,
        "dns_reserve_secondary": cfg.dns_reserve_secondary,
        # fake_blob обязателен в ответе: фронт читает его при старте
        # (app.js loadConfig) и без него селект блока сбрасывается на
        # «Пресет (Google)», а следующий save/restart затирал бы настройку
        # (исторический аудит §2.3).
        "fake_blob": cfg.fake_blob,
        "tour_done": cfg.tour_done,
        "notice_done": cfg.notice_done,
    }}


def save_config(ctx: AppContext, data: dict) -> dict:
    _busy_or_409()
    if not isinstance(data, dict):
        return {"status": "error", "message": "JSON body должен быть объектом"}
    with _CONFIG_LOCK:
        cfg = get_config_manager().load()
        # Копия: ошибка валидации/записи не должна оставлять shared cache
        # изменённым в памяти (аудит 24.10).
        new_cfg = replace(cfg)
        if "last_profile" in data:
            if not isinstance(data["last_profile"], str):
                return {"status": "error", "message": "last_profile должен быть строкой"}
            new_cfg.last_profile = data["last_profile"]
        if "game_filter_mode" in data:
            mode = str(data["game_filter_mode"]).lower()
            if mode not in ("off", "udp", "tcp", "both"):
                return {"status": "error", "message": "Неизвестный GameFilter"}
            new_cfg.game_filter_mode = mode
        if "discord_voice" in data:
            val = bool(data["discord_voice"])
            new_cfg.discord_voice = val
            # Частичный payload {discord_voice:false} без mode раньше оставлял
            # mode="fake", а launcher приоритетно читает mode → голос
            # оставался включён (F-12 2026-11-15).
            if "discord_voice_mode" not in data:
                new_cfg.discord_voice_mode = "fake" if val else "off"
        if "discord_voice_mode" in data:
            mode = str(data["discord_voice_mode"]).lower()
            if mode not in ("off", "fake", "udplen"):
                return {"status": "error", "message": "Неизвестный режим Discord Voice"}
            new_cfg.discord_voice_mode = mode
            new_cfg.discord_voice = mode != "off"
        if "winws2_debug" in data:
            new_cfg.winws2_debug = bool(data["winws2_debug"])
        if "fake_blob" in data:
            fb = str(data["fake_blob"]).strip()
            if fb:
                blobs_dir = get_root_dir() / "blobs"
                alt = blobs_dir / f"tls_clienthello_{fb}.bin"
                if not alt.exists() and fb.startswith("blob_"):
                    alt = blobs_dir / f"tls_clienthello_{fb[5:]}.bin"
                if not alt.exists():
                    return {"status": "error", "message": f"неизвестный блоб: {fb}"}
            new_cfg.fake_blob = fb
        if "autohostlist" in data:
            new_cfg.autohostlist = bool(data["autohostlist"])
        if "ipset_catchall" in data:
            new_cfg.ipset_catchall = bool(data["ipset_catchall"])
        if "discord_alt" in data:
            new_cfg.discord_alt = bool(data["discord_alt"])
        if "youtube_ws_segment" in data:
            value = data["youtube_ws_segment"]
            if not isinstance(value, bool):
                return {"status": "error", "message": "youtube_ws_segment должен быть boolean"}
            new_cfg.youtube_ws_segment = value
        if "youtube_ws_fixer" in data:
            value = data["youtube_ws_fixer"]
            if not isinstance(value, bool):
                return {"status": "error", "message": "youtube_ws_fixer должен быть boolean"}
            new_cfg.youtube_ws_fixer = value
        if "youtube_stall_watch" in data:
            value = data["youtube_stall_watch"]
            if not isinstance(value, bool):
                return {"status": "error", "message": "youtube_stall_watch должен быть boolean"}
            new_cfg.youtube_stall_watch = value
        if "tour_done" in data:
            new_cfg.tour_done = bool(data["tour_done"])
        if "notice_done" in data:
            new_cfg.notice_done = bool(data["notice_done"])
        ok = get_config_manager().save(new_cfg)
        return {"status": "ok"} if ok else {"status": "error",
                                           "message": "Не удалось сохранить конфиг"}


def settings_export(ctx: AppContext) -> dict:
    """Экспорт настроек: config + *-user.txt + юзерские пресеты → один zip."""
    from core.updater import export_settings_zip
    try:
        path = export_settings_zip(get_root_dir())
    except (OSError, RuntimeError, ValueError) as e:
        return {"status": "error", "message": f"Не удалось создать экспорт: {e}"}
    if not path:
        return {"status": "error", "message": "Не удалось создать файл экспорта"}
    return {"status": "ok", "file": str(path), "name": path.name}


def settings_import(ctx: AppContext, data: dict) -> dict:
    """Импорт настроек из zip (base64): только юзер-файлы восстанавливаются."""
    # Импорт пишет user-файлы на месте - во время проверки это 409.
    _busy_or_409()
    import base64
    try:
        zip_data = base64.b64decode(data.get("data") or "")
    except Exception:
        return {"status": "error", "message": "Некорректный файл"}
    if not zip_data:
        return {"status": "error", "message": "Пустой файл"}
    from core.updater import import_settings_zip, read_settings_meta
    try:
        meta = read_settings_meta(zip_data)
        imported, skipped = import_settings_zip(zip_data, get_root_dir())
    except (BadZipFile, OSError, RuntimeError, ValueError) as e:
        return {"status": "error", "message": f"Не удалось импортировать настройки: {e}"}
    # Импортированный config не должен остаться закэшированным старым.
    try:
        cm = get_config_manager()
        cm._config = None  # noqa: SLF001 - намеренная инвалидация кэша
    except Exception:
        pass
    note = ""
    ver = str(meta.get("version") or "")
    if ver and ver != VERSION:
        note = (f" Архив из версии {ver}: настройки перенесены, "
                "недостающие параметры взяты из текущей версии.")
    return {"status": "ok", "imported": imported,
            "skipped": skipped, "source_version": ver,
            "message": f"Восстановлено записей: {imported}." + note
                       + " Перезапустите программу, чтобы применилось."}
