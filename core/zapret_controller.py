from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from core.engine_compat import ws_fixer_requirement
from core.launcher import (build_args_from_preset, launch_winws2,
                          prepare_engine_environment, validate_args)



@dataclass
class ZapretStatus:
    running: bool = False
    pid: Optional[int] = None
    strategy: Optional[str] = None


class ZapretController:
    """Управление winws2 текущей установки.

    start/stop не потокобезопасны: их сериализует API (operation_guard).
    status/is_running - read-only и могут вызываться параллельно с ними.
    """

    def __init__(self, root_dir: Path, config_manager=None) -> None:
        self.root_dir = Path(root_dir)
        self.bin_dir = self.root_dir / "bin"
        self.lua_dir = self.root_dir / "lua"
        self.blobs_dir = self.root_dir / "blobs"
        self.lists_dir = self.root_dir / "lists"
        self.current_strategy: Optional[str] = None
        self._winws2_path: Optional[Path] = None
        self._config_manager = config_manager
        self._cached_pid: Optional[int] = None
        self._cached_pid_at: float = 0.0
        # Восстанавливаем last_profile из config
        if self._config_manager is not None:
            cfg = self._config_manager.load()
            if getattr(cfg, "last_profile", ""):
                self.current_strategy = cfg.last_profile

    @property
    def winws2_path(self) -> Optional[Path]:
        if self._winws2_path and self._winws2_path.exists():
            return self._winws2_path
        candidates = [
            self.bin_dir / "winws2.exe",
            self.root_dir / "winws2.exe",
        ]
        for p in candidates:
            if p.exists():
                self._winws2_path = p
                return p
        return None

    def start(self, profile: str, game_filter_mode: str = "off", discord_voice: bool = False, discord_voice_mode: str = "", winws2_debug: bool = False, autohostlist: bool = False, ipset_catchall: bool = False, fake_blob: str = "", discord_alt: bool = False,
              youtube_ws_segment: bool = False, youtube_ws_fixer: bool = False,
              youtube_stall_watch: bool = False) -> tuple[bool, str]:
        """Запустить профиль; last_profile сохраняет вызывающий (API/UI)."""
        if not isinstance(profile, str):
            return False, "Profile must be a preset name string"
        # profile приходит из API/импорта: не даём выйти за presets/.
        if (not profile or "/" in profile or "\\" in profile
                or profile in (".", "..")):
            return False, f"Недопустимое имя пресета: {profile!r}"

        exe_path = self.winws2_path
        if exe_path is None:
            return False, "winws2.exe не найден"

        preset = self.root_dir / "presets" / f"{profile}.txt"
        if not preset.exists():
            return False, f"Пресет '{profile}.txt' не найден"
        if youtube_ws_segment is True and youtube_ws_fixer is True:
            req = ws_fixer_requirement(self.root_dir)
            if req:
                return False, req

        args = build_args_from_preset(
            self.root_dir, self.lua_dir, self.blobs_dir, preset,
            debug=winws2_debug,
            game_filter_mode=game_filter_mode,
            discord_voice=discord_voice,
            discord_voice_mode=discord_voice_mode,
            autohostlist=autohostlist,
            ipset_catchall=ipset_catchall,
            fake_blob=fake_blob,
            discord_alt=discord_alt,
            youtube_ws_segment=youtube_ws_segment,
            youtube_ws_fixer=youtube_ws_fixer,
            youtube_stall_watch=youtube_stall_watch,
        )

        # Валидация ДО остановки текущего запуска: провал проверки не должен
        # оставить пользователя без обхода. Но preflight --intercept=0 сам
        # поднимает WinDivert: на машине с битой/чужой службой драйвера он
        # падал до того, как launch успевал починить драйвер. Готовим
        # окружение (fix_stale_windivert_services + SeLoadDriverPrivilege)
        # ДО проверки, иначе кнопка «Запустить» воспроизводит ошибку установки.
        try:
            prepare_engine_environment(self.root_dir)
        except Exception as e:
            # Не глотать причину: иначе провал подготовки движка выглядит
            # как загадочная ошибка validate_args.
            try:
                from core.applog import log as _log
                _log("zapret", f"prepare_engine_environment: {e!r}")
            except Exception:
                pass
        ok, err = validate_args(exe_path, args, cwd=self.root_dir)
        if not ok:
            return False, err

        self.stop()

        from core.tcp_timestamps import enable_for_engine
        _ts_ok, ts_note = enable_for_engine()

        ok, proc = launch_winws2(self.root_dir, exe_path, args, timeout=5.0)
        if not ok:
            return False, "winws2.exe не удалось запустить (проверьте права администратора)"
        # launch_winws2 уже ждёт живой winws2 до 5 с, но процесс мог умереть
        # между последней проверкой и возвратом - не рапортуем успех мёртвому.
        if proc is not None and proc.poll() is not None:
            return False, (f"winws2.exe завершился сразу после запуска "
                           f"(код {proc.returncode})")

        # кэшируем PID, иначе
        # отрицательный кэш после stop() мог бы на секунду показать «не запущен».
        pid = getattr(proc, "pid", None)
        if pid is not None:
            self._cached_pid = pid
            self._cached_pid_at = time.time()
        else:
            self._cached_pid = None
            self._cached_pid_at = 0.0
        self.current_strategy = profile
        return True, "Запущен" + (f" ({ts_note})" if ts_note else "")

    def stop(self) -> bool:
        """True - остановлен или уже не работал; False - не удалось убить."""
        pid = self.get_running_pid(force=True)
        if pid is None:
            self.current_strategy = None
            return True
        from core.proc import kill_pid
        if kill_pid(pid, timeout=5):
            self._cached_pid = None
            self._cached_pid_at = 0.0
            self.current_strategy = None
            return True
        return False

    def status(self) -> ZapretStatus:
        result = ZapretStatus()
        pid = self.get_running_pid()
        if pid is not None:
            result.running = True
            result.pid = pid
            result.strategy = self.current_strategy
        return result

    def is_running(self) -> bool:
        return self.get_running_pid() is not None

    def get_running_pid(self, force: bool = False) -> Optional[int]:
        now = time.time()
        # _cached_pid_at=0 - «ещё не проверяли»; None с ненулевым at -
        # закэшированное «процесса нет» (иначе status-поллинг сканирует
        # процессы заново на каждом вызове).
        if not force and self._cached_pid_at and (now - self._cached_pid_at) < 1.0:
            return self._cached_pid
        from core.proc import image_pids, process_image_path
        allowed = set()
        for candidate in (self.bin_dir / "winws2.exe",
                          self.root_dir / "winws2.exe"):
            try:
                allowed.add(str(candidate.resolve()).lower())
            except OSError:
                pass
        # path-фильтр: иначе controller временной/второй копии видел и убивал
        # winws2 службы из другой папки (тест с temp root гасил живой сервис).
        for pid in image_pids("winws2.exe", timeout=5):
            path = process_image_path(pid)
            if not path:
                continue
            try:
                if str(Path(path).resolve()).lower() in allowed:
                    self._cached_pid = pid
                    self._cached_pid_at = now
                    return pid
            except OSError:
                continue
        self._cached_pid = None
        self._cached_pid_at = now
        return None
