"""Снимок и восстановление состояния обхода после in-app обновления (0.14+).

Перед любым изменением файлов update worker пишет updates/pending_update.json:
выбранный пресет, было ли что-то запущено (служба / прямой controller).
После перезапуска main вызывает finish_update_restore(): он читает журнал,
поднимает службу с НОВЫМИ аргументами (пресет мог измениться в релизе) или
запускает controller с сохранённым профилем, затем удаляет журнал.
Если обновление прервалось до/во время apply, worker вызывает тот же finish,
чтобы вернуть старый обход. Журнал переживает аварийный выход и ретраится
на следующем старте.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from core.config import ConfigManager, DEFAULT_PROFILE
from core.utils import windivert_emergency_unload

JOURNAL_NAME = "pending_update.json"
JOURNAL_VERSION = 1


def journal_path(root_dir) -> Path:
    return Path(root_dir) / "updates" / JOURNAL_NAME


def write_journal(root_dir, data: dict) -> Path:
    p = journal_path(root_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    os.replace(tmp, p)
    return p


def read_journal(root_dir):
    try:
        data = json.loads(journal_path(root_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("v") != JOURNAL_VERSION:
        return None
    return data


def clear_journal(root_dir) -> None:
    try:
        journal_path(root_dir).unlink(missing_ok=True)
    except OSError:
        pass


def capture_snapshot(root_dir, kind: str, to_version: str) -> dict:
    """Зафиксировать профиль и состояние обхода ДО остановки."""
    from core import service_manager
    cfg = ConfigManager(root_dir).load()
    profile = str(getattr(cfg, "last_profile", "") or DEFAULT_PROFILE)
    installed = False
    svc_running = False
    try:
        installed = bool(service_manager.is_installed())
    except Exception:  # noqa: BLE001
        installed = False
    try:
        svc_running = service_manager.status() == "running"
    except Exception:  # noqa: BLE001
        svc_running = False
    ctrl_running = False
    if not svc_running:
        try:
            from server.app_state import get_controller
            ctrl_running = bool(get_controller().status().running)
        except Exception:  # noqa: BLE001
            ctrl_running = False
    data = {
        "v": JOURNAL_VERSION,
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        "kind": str(kind),
        "to_version": str(to_version or ""),
        "profile": profile,
        "service_installed": bool(installed or svc_running),
        "service_was_running": bool(svc_running),
        "controller_was_running": bool(ctrl_running),
        "was_running": bool(svc_running or ctrl_running),
    }
    write_journal(root_dir, data)
    return data


def stop_for_update(root_dir, snapshot: dict) -> tuple[bool, str, list[str]]:
    """Остановить обход и безусловно выгрузить WinDivert (после stop)."""
    from core import service_manager
    errors: list[str] = []
    if snapshot.get("service_was_running"):
        try:
            res = service_manager.stop()
            if isinstance(res, tuple) and len(res) >= 2 and not res[0]:
                errors.append(str(res[1]))
        except Exception as e:  # noqa: BLE001
            errors.append(f"stop service: {e!r}")
    if snapshot.get("was_running"):
        try:
            from server.app_state import get_controller
            ctrl = get_controller()
            if not ctrl.stop():
                errors.append("controller.stop() не остановил winws2")
        except Exception:  # noqa: BLE001 - state может быть не инициализирован в тесте
            pass
    if snapshot.get("was_running"):
        try:
            from core.tester_proc import any_winws2_running
            deadline = time.time() + 5.0
            while time.time() < deadline and any_winws2_running():
                time.sleep(0.1)
            if any_winws2_running():
                errors.append("winws2 не остановился за 5 с")
        except Exception as e:  # noqa: BLE001
            errors.append(f"wait winws2: {e!r}")
    # ВАЖНО: не гейтить по changed_windivert_files - загруженный драйвер
    # мешает копированию даже неизменившихся WinDivert*.sys/dll.
    try:
        actions = list(windivert_emergency_unload() or [])
    except Exception as e:  # noqa: BLE001
        actions = [f"windivert: exception {e!r}"]
    bad = [a for a in actions if "занят" in a or "нужна перезагрузка" in a
           or "exception" in a]
    errors.extend(bad)
    msg = "; ".join(errors) if errors else "обход остановлен, WinDivert выгружен"
    return not errors, msg, actions


def _choose_profile(root_dir: Path, cfg, wanted: str) -> tuple[str, bool]:
    broken = False
    for cand in (wanted, getattr(cfg, "last_profile", ""), DEFAULT_PROFILE):
        p = str(cand or "").strip()
        if not p or p in (".", "..") or "/" in p or "\\" in p:
            continue
        if (root_dir / "presets" / f"{p}.txt").is_file():
            return p, (p != getattr(cfg, "last_profile", ""))
    return DEFAULT_PROFILE, broken


def _build_service_args(root_dir: Path, cfg, profile: str) -> list[str]:
    from core.launcher import build_args_from_preset
    return build_args_from_preset(
        root_dir, root_dir / "lua", root_dir / "blobs",
        root_dir / "presets" / f"{profile}.txt",
        lists_dir=root_dir / "lists",
        windivert_dir=root_dir / "windivert",
        debug=cfg.winws2_debug, game_filter_mode=cfg.game_filter_mode,
        discord_voice=cfg.discord_voice,
        discord_voice_mode=cfg.discord_voice_mode,
        autohostlist=cfg.autohostlist, ipset_catchall=cfg.ipset_catchall,
        fake_blob=cfg.fake_blob, discord_alt=cfg.discord_alt,
        youtube_ws_segment=bool(getattr(cfg, "youtube_ws_segment", False)),
        youtube_ws_fixer=bool(getattr(cfg, "youtube_ws_fixer", False)),
        youtube_stall_watch=bool(getattr(cfg, "youtube_stall_watch", False)),
    )


def _start_controller(profile: str, cfg) -> tuple[bool, str]:
    from server.app_state import get_controller
    return get_controller().start(
        profile,
        game_filter_mode=cfg.game_filter_mode,
        discord_voice=cfg.discord_voice,
        discord_voice_mode=cfg.discord_voice_mode,
        fake_blob=cfg.fake_blob,
        winws2_debug=cfg.winws2_debug,
        autohostlist=cfg.autohostlist,
        ipset_catchall=cfg.ipset_catchall,
        discord_alt=cfg.discord_alt,
        youtube_ws_segment=bool(getattr(cfg, "youtube_ws_segment", False)),
        youtube_ws_fixer=bool(getattr(cfg, "youtube_ws_fixer", False)),
        youtube_stall_watch=bool(getattr(cfg, "youtube_stall_watch", False)),
    )


def finish_update_restore(root_dir) -> dict:
    """Выполнить отложенное восстановление после рестарта (идемпотентно)."""
    root_dir = Path(root_dir)
    j = read_journal(root_dir)
    if not j:
        return {"restored": False, "started": False}
    try:
        from core.config import VERSION
        if j.get("kind") == "exe":
            dv = root_dir / "data_version.txt"
            marker = dv.read_text(encoding="utf-8").strip() if dv.exists() else ""
            if marker != str(VERSION):
                return {"restored": False, "started": False,
                        "error": f"данные обновления ещё не применены "
                                 f"(data_version={marker!r}, VERSION={VERSION!r})"}
        cfg = ConfigManager(root_dir).load()
        profile, _changed = _choose_profile(root_dir, cfg, str(j.get("profile") or ""))
        if getattr(cfg, "last_profile", "") != profile:
            try:
                cfg.last_profile = profile
                ConfigManager(root_dir).save(cfg)
            except Exception:  # noqa: BLE001
                pass
        started = False
        mode = "none"
        msg = ""
        if j.get("service_was_running"):
            from core import service_manager
            args = _build_service_args(root_dir, cfg, profile)
            ok, msg = service_manager.start(args)
            mode = "service"
            if not ok:
                try:
                    ok, msg2 = service_manager.install(root_dir=root_dir,
                                                       args=args)
                    msg = msg2 or msg
                except Exception as e:  # noqa: BLE001
                    msg = f"{msg}; install: {e!r}"
            if not ok:
                return {"restored": False, "started": False, "mode": mode,
                        "profile": profile, "error": str(msg)}
            started = True
            try:
                from server.app_state import get_controller
                get_controller().current_strategy = profile
            except Exception:  # noqa: BLE001
                pass
        elif j.get("controller_was_running"):
            ok, msg = _start_controller(profile, cfg)
            mode = "controller"
            started = bool(ok)
            if not ok:
                return {"restored": False, "started": False, "mode": mode,
                        "profile": profile, "error": str(msg)}
        clear_journal(root_dir)
        return {"restored": True, "started": started, "mode": mode,
                "profile": profile, "message": str(msg)}
    except Exception as e:  # noqa: BLE001
        return {"restored": False, "started": False, "error": repr(e)}
