"""Встроенная самодиагностика для пользователя.

Фиксированный набор проверок → структурированный отчёт (чек-лист в GUI).
Закрывает частые вопросы поддержки без разбора логов: права, путь установки,
процесс, служба, валидность пресета, конфликты, связь. У каждой проверки
жёсткий таймаут, исключений наружу нет.
"""
from __future__ import annotations

import json
import re
import socket
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib import request as _urlreq

from core.admin import is_admin
from core.config import AppConfig, DEFAULT_PROFILE, VERSION
from core.engine_compat import engine_compat_info
from core.launcher import build_args_from_preset, validate_args
from core.tester import QUIC_QUIRK_DOMAINS
from core.utils import (known_desktop_dir, short_path, windivert_image_dead,
                        windivert_image_path, windivert_service_state)

_HOSTS_PATH = Path(r"C:\Windows\System32\drivers\etc\hosts")

# Хост аплоада: 403 от Google Storage = соединение живо.
DISCORD_UPLOAD_HOST = "discord-attachments-uploads-prd.storage.googleapis.com"

# Проверки связи: хост, имя, тип ожидаемого кода (канарейка - обязательно 2xx-3xx).
# i.ytimg.com проверяется ДО www.youtube.com, чтобы YouTube TCP-квирк (§17:
# TCP режется везде, браузер идёт через QUIC) объяснялся результатом CDN
# вместо ложного красного креста.
#
# Discord-аплоад-хост ВЫЧЕРСНУТ из чеков (2026-09-12): его путь - клиентский
# QUIC (§15), curl-проба сквозь десинк всегда 000 и неинформативна; постоянная
# серая строка - только шум. Если файлы не отправляются - смотри «Анализ
# приложения» (UDP/захват).
_NET_CHECKS = [
    ("www.google.com", "Интернет (канарейка)", "canary"),
    ("discord.com", "Discord", "any"),
    ("i.ytimg.com", "YouTube CDN", "any"),
    ("www.youtube.com", "YouTube", "youtube"),
]

# QUIC-класс (§15/§17): браузер и клиент Дискорда ходят к этим хостам через
# QUIC/свой TLS, а диагностика пробует «чужой» TLS-клиент (curl/openssl)
# сквозь движок обхода. google-блок (fake + multisplit; drop делает splitter)
# ломает
# сторонний ClientHello - пробы дают 000 при работающем интернете. Для таких
# хостов красный крест = ложный: измеряется чужой клиент, не реальный опыт.
# Единый источник (аудит 2026-10): список - из тестера (QUIC_QUIRK_DOMAINS),
# чтобы диагностика/тестер/фронт не разъезжались. Канарейка google добавлена
# отдельно: «чужой клиент» к ней рвётся тем же google-блоком.
_QUIC_QUIRK_HOSTS = set(QUIC_QUIRK_DOMAINS) | {"www.google.com"}

_DEBUG_LOG_WARN_BYTES = 50 * 1024 * 1024


class Check:
    __slots__ = ("id", "name", "status", "detail", "tech")

    def __init__(self, id: str, name: str, status: str, detail: str = "", tech: str = "") -> None:
        self.id = id
        self.name = name
        self.status = status  # ok | warn | fail | skip
        self.detail = detail  # человекочитаемое объяснение для пользователя
        self.tech = tech      # техническая деталь для отчёта поддержки

    def to_dict(self) -> dict:
        d = {"id": self.id, "name": self.name, "status": self.status, "detail": self.detail}
        if self.tech:
            d["tech"] = self.tech
        return d


def _failed_check(check_id: str, name: str, exc: BaseException,
                  status: str = "skip") -> Check:
    """Чек упал: отчёт не теряем, помечаем проверку невыполненной.

    Раньше ЛЮБОЕ исключение в одной проверке (занятый AV/OneDrive list-файл,
    гонка stat debug-лога, TimeoutError пробы) убивало весь отчёт: в GUI
    приходило "ошибка" вместо чек-листа (аудит 2026-11-14, T21)."""
    reason = f"{type(exc).__name__}: {exc}"
    return Check(check_id, name, status,
                 f"проверка не выполнена: {reason}", tech=reason)


def _safe_check(check_id: str, name: str, fn, *args,
                on_error: str = "skip", **kwargs) -> Check:
    """Один чек под guard'ом: исключение -> Check(on_error) с причиной."""
    try:
        result = fn(*args, **kwargs)
        if not isinstance(result, Check):
            raise TypeError(f"проверка вернула {type(result).__name__}, а не Check")
        return result
    except Exception as e:  # noqa: BLE001 - отчёт должен собраться всегда
        return _failed_check(check_id, name, e, on_error)


def _safe_checks(fn, fallback_id: str, fallback_name: str) -> list[Check]:
    """Групповая проверка (список Check): падение -> один skip-чек."""
    try:
        result = list(fn())
        if any(not isinstance(c, Check) for c in result):
            raise TypeError("групповая проверка вернула не Check")
        return result
    except Exception as e:  # noqa: BLE001
        return [_failed_check(fallback_id, fallback_name, e)]


def _safe_pid(image_name: str) -> Optional[int]:
    """PID процесса для чеков; сбой опроса не должен ронять отчёт."""
    try:
        return _pid_of(image_name)
    except Exception:  # noqa: BLE001
        return None


def _pid_of(image_name: str) -> Optional[int]:
    from core.proc import image_pids
    pids = image_pids(image_name, timeout=5)
    return pids[0] if pids else None


def _curl_code(host: str, timeout: int = 6, scheme: str = "https") -> Optional[int]:
    """HTTP-код через curl; None при таймауте/ошибке транспорта (аудит #6)."""
    from core.probe_http import curl_code
    return curl_code(f"{scheme}://{host}/", timeout=timeout, wall_pad=3,
                     headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})


def _check_engine_compat(root_dir: Path) -> Check:
    """Версия движка и Lua: предупреждаем, но не блокируем запуск."""
    info = engine_compat_info(root_dir)
    tech = (f"engine={info['engine_version'] or '?'} lua_compat={info['lua_compat'] or '?'} "
            f"engine_sha256={info['engine_sha256'] or '?'}")
    if not info["engine_version"]:
        return Check("engine_compat", "Совместимость движка", "warn",
                     "не удалось определить версию winws2.exe", tech=tech)
    if info["warnings"]:
        return Check("engine_compat", "Совместимость движка", "warn",
                     "; ".join(info["warnings"]), tech=tech)
    return Check("engine_compat", "Совместимость движка", "ok",
                 f"winws2 {info['engine_version']} · lua_compat {info['lua_compat']}",
                 tech=tech)


def _check_admin() -> Check:
    admin = is_admin()
    return Check("admin", "Права администратора",
                 "ok" if admin else "fail",
                 "есть" if admin else "нет - WinDivert не загрузится")


def _check_winws2_process(cfg: AppConfig,
                          pid: Optional[int] = None) -> Check:
    """Процесс winws2; pid=None - "не запущен" (опрос делает caller/guard)."""
    if pid is not None:
        strategy = cfg.last_profile or DEFAULT_PROFILE
        return Check("winws2", "Процесс winws2", "ok",
                     f"запущен (PID {pid}), пресет «{strategy}»")
    return Check("winws2", "Процесс winws2", "fail",
                 "не запущен - обход неактивен")


def _check_zapret1() -> Check:
    z1 = _pid_of("winws.exe")
    if z1 is not None:
        return Check("zapret1", "Zapret 1", "warn",
                     f"winws.exe запущен (PID {z1}) - два WinDivert-фильтра конфликтуют")
    return Check("zapret1", "Zapret 1", "ok", "не запущен")


def _check_env() -> Check:
    """Другие DPI-тулзы / VPN-клиенты / туннели (core.conflict_scan)."""
    from core.conflict_scan import scan as scan_conflicts
    from core.conflict_scan import describe as describe_conflicts
    cr = scan_conflicts()
    if cr.hard_conflict:
        return Check("env", "Конфликт DPI-тулзов", "fail",
                     describe_conflicts(cr) or "обнаружен")
    if cr.warnings:
        return Check("env", "Окружение (VPN/туннели)", "warn",
                     describe_conflicts(cr) or "обнаружено")
    return Check("env", "Окружение", "ok", "конфликтов нет")


def _check_tcp_timestamps() -> Check:
    from core.tcp_timestamps import timestamps_enabled as ts_enabled
    if ts_enabled():
        return Check("tcp_ts", "TCP timestamps", "ok",
                     "включены - обход работает в полную силу",
                     tech="timestamps enabled")
    return Check("tcp_ts", "TCP timestamps", "warn",
                 "выключены - часть приёмов обхода молча не работает",
                 tech="timestamps disabled, tcp_ts= silent")


def _check_service() -> Check:
    from core.service_manager import is_installed as svc_installed
    from core.service_manager import status as svc_status
    if not svc_installed():
        return Check("service", "Служба zapret2", "skip",
                     "не установлена - обход только при открытом GUI")
    from core.service_manager import path_status as svc_path_status
    pstate, pmsg = svc_path_status()
    st = svc_status()
    if pstate == "mismatch":
        return Check("service", "Служба zapret2", "warn",
                     "путь службы указывает на другую копию программы - "
                     "переустановите службу, иначе обходит старый exe",
                     tech=pmsg)
    if st == "running":
        return Check("service", "Служба zapret2", "ok", "установлена и работает")
    if _pid_of("winws2.exe") is not None:
        return Check("service", "Служба zapret2", "warn",
                     "служба остановлена в SCM, но winws2 работает "
                     "(запущен вручную)")
    return Check("service", "Служба zapret2", "warn",
                 "установлена, но не запущена (автозапуск после перезагрузки)")


def _check_path(root_dir: Path) -> Check:
    s = str(root_dir)
    if all(ord(c) < 128 for c in s):
        return Check("path", "Путь установки", "ok", s)
    if str(short_path(root_dir)) != s:
        return Check("path", "Путь установки", "ok",
                     f"{s} - кириллица в пути; основной запуск через @conf "
                     "(длинные пути) работает, 8.3-имена доступны для "
                     "bat-фолбэка",
                     tech="non-ASCII path, 8.3 available")
    return Check("path", "Путь установки", "warn",
                 f"{s} - кириллица, 8.3-имена недоступны: основной запуск "
                 "идёт через @conf и обычно работает, bat-фолбэк "
                 "переключится на UTF-8+chcp; при проблемах перенесите "
                 "в C:\\Zapret2GUI\\",
                 tech="non-ASCII path, no 8.3 names (bat fallback -> UTF-8)")


def _check_windivert_files(root_dir: Path) -> Check:
    """WinDivert-файлы на месте? AV (RiskTool-классификация) часто
    УДАЛЯЕТ WinDivert64.sys - winws2 тогда стартует, но перехват не
    открывается: «windivert: error opening filter: file not found»
    (кейс друга 2026-09-13)."""
    bin_dir = root_dir / "bin"
    missing = [f for f in ("winws2.exe", "WinDivert64.sys", "WinDivert.dll")
               if not (bin_dir / f).exists()]
    if missing:
        return Check("windivert_files", "Файлы WinDivert", "fail",
                     f"отсутствуют: {', '.join(missing)} - вероятно, антивирус их "
                     "удалил (WinDivert классифицируется как RiskTool). Добавьте "
                     "папку программы в исключения антивируса и переустановите "
                     "программу из архива",
                     tech=f"missing: {missing}")
    return Check("windivert_files", "Файлы WinDivert", "ok",
                 "winws2.exe + WinDivert64.sys + WinDivert.dll на месте")


def _check_windivert_service(root_dir: Path) -> Check:
    """Драйвер-служба «WinDivert»: ImagePath должен указывать на
    СУЩЕСТВУЮЩИЙ файл (кейс друга: ImagePath на удалённую папку → вечный
    ERROR_FILE_NOT_FOUND при WinDivertOpen)."""
    state = windivert_service_state()
    if state is None:
        return Check("windivert_service", "Служба драйвера WinDivert", "ok",
                     "не установлена - создастся при первом запуске обхода")
    image, start = state
    dead = windivert_image_dead(image)
    if dead:
        return Check("windivert_service", "Служба драйвера WinDivert", "fail",
                     f"службе драйвера указан несуществующий файл: {dead} - "
                     "вероятно, от старой установки (другой zapret/переезд папки). "
                     "Нажмите «Выгрузить драйвер» на главной или перезапустите обход - "
                     "программа исправит путь автоматически",
                     tech=f"ImagePath dead: {image}")
    # Start=4 и DeleteFlag=1 у службы WinDivert - НОРМА: свой драйвер он
    # ставит disabled, грузит напрямую (sc query = RUNNING) и помечает службу
    # на удаление, чтобы она не висела в системе (проверено 2026-09-22).
    # Реальная проблема - только несуществующий файл в ImagePath.
    return Check("windivert_service", "Служба драйвера WinDivert", "ok",
                 f"ImagePath: {windivert_image_path(image)}",
                 tech=f"Start={start}")


def _check_launch_spot(root_dir: Path) -> Check:
    """Болевые места запуска (0.8): из архива (временная папка), Загрузки
    (MOTW), Документы (синхронизация), рабочий стол напрямую (замусоривание)."""
    s = str(root_dir)
    low = s.lower() + "\\"
    try:
        import tempfile as _tempfile
        in_temp = root_dir.resolve().is_relative_to(
            Path(_tempfile.gettempdir()).resolve())
    except OSError:
        in_temp = False
    if in_temp:
        return Check("launch_spot", "Расположение программы", "fail",
                     "программа запущена из архива (временная папка): данные будут "
                     "потеряны при её очистке. Распакуйте ZIP в отдельную папку и "
                     "запускайте оттуда",
                     tech="exe_dir inside %TEMP%")
    if "\\downloads\\" in low or low.rstrip("\\").endswith("\\downloads"):
        return Check("launch_spot", "Расположение программы", "warn",
                     "папка Загрузки: файлы несут пометку «из интернета» (антивирус "
                     "агрессивнее) и часто чистятся - лучше отдельная папка, "
                     "например C:\\Zapret2GUI\\",
                     tech="exe_dir inside Downloads")
    if "\\documents\\" in low or low.rstrip("\\").endswith("\\documents"):
        return Check("launch_spot", "Расположение программы", "warn",
                     "папка Документы может синхронизироваться (OneDrive) и "
                     "блокировать файлы - лучше папка вне синхронизации",
                     tech="exe_dir inside Documents")
    desktop = known_desktop_dir()
    if desktop and root_dir == desktop:
        return Check("launch_spot", "Расположение программы", "warn",
                     "программа лежит прямо на рабочем столе: при первом обновлении "
                     "данных рядом появятся папки и файлы программы - стол замусорится. "
                     "Перенесите в подпапку",
                     tech="exe_dir == Desktop directly")
    return Check("launch_spot", "Расположение программы", "ok", s)


def _check_preset(root_dir: Path, cfg: AppConfig) -> Check:
    profile = cfg.last_profile or DEFAULT_PROFILE
    exe = root_dir / "bin" / "winws2.exe"
    preset = root_dir / "presets" / f"{profile}.txt"
    if not preset.exists():
        return Check("preset", f"Пресет «{profile}»", "fail", "файл не найден")
    if not exe.exists():
        return Check("preset", f"Пресет «{profile}»", "fail", "winws2.exe не найден")
    args = build_args_from_preset(
        root_dir, root_dir / "lua", root_dir / "blobs", preset,
        debug=cfg.winws2_debug, game_filter_mode=cfg.game_filter_mode,
        discord_voice=cfg.discord_voice, discord_voice_mode=cfg.discord_voice_mode,
        fake_blob=getattr(cfg, "fake_blob", ""),
        autohostlist=cfg.autohostlist,
        ipset_catchall=cfg.ipset_catchall,
        discord_alt=getattr(cfg, "discord_alt", False),
        youtube_ws_segment=getattr(cfg, "youtube_ws_segment", False),
        youtube_ws_fixer=getattr(cfg, "youtube_ws_fixer", False),
        youtube_stall_watch=getattr(cfg, "youtube_stall_watch", False),
    )
    # check_lua=False: проверка пресета не должна поднимать WinDivert и
    # валить «Пресет» при битом драйвере (F4 2026-11-15). Драйвер проверяют
    # отдельные чеки windivert_files/windivert_service.
    ok, err = validate_args(exe, args, cwd=root_dir, check_lua=False)
    if ok:
        return Check("preset", f"Пресет «{profile}»", "ok",
                     "конфигурация в порядке",
                     tech=f"validate_args ok, {len(args)} args")
    return Check("preset", f"Пресет «{profile}»", "fail", err)


def _check_debug_log(root_dir: Path, debug_enabled: bool) -> Check:
    log = root_dir / "debug_winws2.log"
    if not log.exists():
        return Check("debug_log", "Debug-лог winws2", "ok", "отсутствует (выключен)")
    size = log.stat().st_size
    if size > _DEBUG_LOG_WARN_BYTES:
        return Check("debug_log", "Debug-лог winws2", "fail",
                     f"{size / 1024 / 1024:.0f} МБ - лог огромен! Выключите DEBUG-тоггл и удалите файл")
    if debug_enabled:
        return Check("debug_log", "Debug-лог winws2", "warn",
                     f"{size / 1024:.0f} КБ - DEBUG включён, это замедляет работу")
    return Check("debug_log", "Debug-лог winws2", "ok",
                 f"{size / 1024:.0f} КБ - остался от прошлого запуска с DEBUG, можно удалить")


def _check_net() -> list[Check]:
    # Все пробы параллельно: TLS-проба сквозь десинк доходит до таймаута (6с)
    # и HTTP-фолбэк добавляет свои секунды - последовательный перебор
    # растягивал этап связи до ~40с. Пары задач по хосту - один этап ~6-8с.
    from concurrent.futures import ThreadPoolExecutor

    executor = ThreadPoolExecutor(max_workers=10)
    futures: dict = {}
    try:
        for host, _name, _kind in _NET_CHECKS:
            futures[host] = {
                "tls": executor.submit(_curl_code, host),
                "http": executor.submit(_curl_code, host, 6, "http"),
            }
    finally:
        executor.shutdown(wait=False)

    checks: list[Check] = []
    for host, name, kind in _NET_CHECKS:
        # Async-проба под guard'ом: сбой/таймаут одной задачи не должен
        # убивать весь чек "Связь" (аудит 2026-11-14, T21).
        try:
            code = futures[host]["tls"].result(timeout=15)
        except Exception as e:  # noqa: BLE001
            checks.append(_failed_check(f"net_{host}", name, e))
            continue
        try:
            http_code = futures[host]["http"].result(timeout=15)
        except Exception:  # noqa: BLE001
            http_code = None
        if code is None or code < 100:
            # Сторонний TLS-клиент (curl/openssl) сквозь движок ломается на
            # google-классе (fake+multisplit рвёт «небраузерный» ClientHello),
            # тогда как реальный опыт идёт через QUIC. Порядок:
            # 1) HTTP-80 фолбэк: живой HTTP = интернет жив;
            # 2) QUIC-квирк-хосты: warn вместо красного креста;
            # 3) если HTTP тоже мёртв - classify_block (SNI-swap) отличает
            #    «десинк ломает клиент/движок не берёт» от реального блока.
            if http_code is not None and http_code >= 100:
                if kind == "youtube" or host == "i.ytimg.com":
                    # HTTP/80 доказывает связность, но не HTTPS/CDN и не
                    # видео-путь: зелёный здесь был ложным подтверждением.
                    checks.append(Check(f"net_{host}", name, "warn",
                                        "сайт отвечает только по HTTP - HTTPS и видео-путь "
                                        "не подтверждены (это не доказательство, что видео работает)",
                                        tech=f"TLS probe: no code; HTTP {http_code} only; "
                                             "video/CDN path NOT measured"))
                else:
                    checks.append(Check(f"net_{host}", name, "ok",
                                        "сайт отвечает (HTTP) - интернет работает",
                                        tech=f"TLS probe: no code (сторонний TLS-клиент "
                                             f"под обходом не проходит, квирк google-класса); "
                                             f"HTTP {http_code} - сеть жива"))
                continue
            quirk = host in _QUIC_QUIRK_HOSTS
            if quirk and kind == "upload_check":
                # проба не измеряет клиентскую функцию: файлы Discord шлёт
                # через QUIC (§15) - curl-путь не показателен ни в какую
                # сторону, врать зелёным/пугать жёлтым нельзя
                checks.append(Check(f"net_{host}", name, "skip",
                                    "автопроверка этот путь не измеряет: клиент Discord "
                                    "отправляет файлы через QUIC. Проверьте отправкой файла "
                                    "в клиенте - если работает, всё в порядке",
                                    tech="curl TLS: no code (сторонний клиент под обходом); "
                                         "этот чек неинформативен для QUIC-пути"))
                continue
            # Классифицируем ВСЕ хосты, квиркные в том числе: у quirk-хоста
            # 000 - свойство чужого TLS-клиента, но это НЕ значит, что сеть
            # жива (канарейка google живёт в том же списке). Раньше такие
            # хосты получали warn вслепую, и при полностью мёртвой сети
            # «Интернет (канарейка)» был жёлтым, а красным выглядел только
            # discord. Маппинг тот же, что у не-квирк-хостов:
            # dns/ip_block/tls_block - реальная блокировка -> fail,
            # sni_block - обход обязан брать -> warn (исторический аудит §2.8).
            kind_block = classify_block(host)
            bkind = kind_block.get("kind", "")
            if bkind == "sni_block":
                checks.append(Check(f"net_{host}", name, "warn",
                                    "IP живой, блокировка по SNI. Проверьте стратегию/списки; "
                                    "если не помогает, это может быть route/allowlist-класс "
                                    "(например GGC/TLS-CH), который desync не лечит",
                                    tech=f"classify: {bkind}; {kind_block.get('tech', '')}"
                                         + ("; quirk google-класса: 000 у curl ожидаем"
                                            if quirk else "")))
            elif quirk and bkind == "ok":
                # Сеть жива (TCP+TLS с настоящим SNI прошли), но чужой
                # TLS-клиент под обходом не проходит - предупреждение, не блок.
                checks.append(Check(f"net_{host}", name, "warn",
                                    "сторонний TLS-клиент не проходит под обходом на этом хосте "
                                    "(известный квирк google-класса). Реальные браузер/клиент идут "
                                    "через QUIC - проверьте в браузере: если работает, всё в порядке",
                                    tech=f"curl TLS: no code; HTTP also dead; classify: {bkind}; "
                                         "IPv4 forced (браузер может ходить по IPv6/QUIC)"))
            else:
                checks.append(Check(f"net_{host}", name, "fail",
                                    "сайт не отвечает - соединение блокируется или обрывается",
                                    tech=f"curl: no HTTP code; classify: {bkind}"))
            continue
        if kind == "canary":
            if 200 <= code < 400:
                checks.append(Check(f"net_{host}", name, "ok",
                                    "сайт отвечает - интернет работает",
                                    tech=f"HTTP {code}"))
            else:
                checks.append(Check(f"net_{host}", name, "warn",
                                    "сайт отвечает, но с необычным ответом - соединение всё же есть",
                                    tech=f"HTTP {code}"))
        else:
            # Любой HTTP-код >= 100 = TLS-соединение прошло DPI.
            # 403/404/520 - штатные ответы CDN на анонимный запрос.
            if code == 403:
                detail = ("соединение работает - код 403 это нормальный ответ CDN "
                          "на анонимный запрос, это не блокировка")
            else:
                detail = "сайт отвечает - соединение работает"
            checks.append(Check(f"net_{host}", name, "ok", detail, tech=f"HTTP {code}"))

    # Зеркальная сторона YouTube-прикола (§17/§22): i.ytimg.com по TCP не
    # проходит (сторонний TLS-клиент под десинком), но youtube.com доступен,
    # а браузер ходит через QUIC - аватары/видео работают.
    if any(c.id == "net_i.ytimg.com" and c.status in ("fail", "warn") for c in checks) and any(
            c.id == "net_www.youtube.com" and c.status == "ok" for c in checks):
        for c in checks:
            if c.id == "net_i.ytimg.com" and c.status in ("fail", "warn"):
                c.status = "warn"
                c.detail = ("YouTube UI доступен, но видео/CDN-путь не подтверждён: сторонняя "
                            "TLS-проба к i.ytimg.com не прошла. Это не значит, что видео работает")
                c.tech = ("TLS probe dropped; www.youtube.com reachable; "
                          "video/QUIC path NOT measured")
    return checks


def classify_block(host: str, timeout: float = 2.5, max_ips: int = 2) -> dict:
    """Определяет тип блока хоста (только stdlib, без curl).

    Пробы по порядку:
    1. DNS-резолв                     -> "dns" (перехват / нет ответа);
    2. TCP-коннект :443 (любой IP)    -> "ip_block" (фильтр на SYN/порту);
    3. TLS-рукопожатие с РЕАЛЬНЫМ SNI -> "ok" (сайт доступен);
    4. TLS к ТОМУ ЖЕ IP с чужим SNI
       (google/cloudflare)            -> "sni_block": IP чист, блок только по
       SNI - именно это обязан обходить десинк; если и чужой SNI не проходит
       -> "tls_block" (блок не по SNI: уровень IP/порта или глубокий DPI).

    SNI-swap - валидатор класса блока, а не гарантия обхода: "sni_block"
    означает лишь, что на том же IP прошёл чужой SNI. Это может быть именно
    SNI-фильтр (тогда desync помогает), но также route/allowlist/geo-блок или
    особенность конкретного сервера; если ни один пресет не пробивает -
    проверяйте route/списки, а не только «силу DPI». Проба ограничена TCP/TLS
    без HTTP-чтения и медиа-байт. Исключений не бросает; сертификаты
    игнорируются (важен сам факт рукопожатия).
    """
    import socket
    import ssl
    from concurrent.futures import ThreadPoolExecutor, as_completed

    steps: dict = {}
    try:
        infos = socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
    except OSError as e:
        return {"kind": "dns",
                "detail": "домен не удалось превратить в IP-адрес - вероятна блокировка DNS",
                "tech": f"getaddrinfo: {e}", "steps": steps}
    ips = list(dict.fromkeys(i[4][0] for i in infos))[:max_ips]
    steps["ips"] = ips

    def _tls(ip: str, sni: str) -> bool:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        try:
            raw = socket.create_connection((ip, 443), timeout=timeout)
            with ctx.wrap_socket(raw, server_hostname=sni):
                return True
        except (OSError, ssl.SSLError):
            return False

    def _probe(ip: str, sni: Optional[str]) -> bool:
        """TCP-коннект, если sni=None; иначе TLS-рукопожатие."""
        if sni is None:
            try:
                s = socket.create_connection((ip, 443), timeout=timeout)
                s.close()
                return True
            except OSError:
                return False
        return _tls(ip, sni)

    def _first_success_ip(ips, sni) -> Optional[str]:
        # НЕ `with`: выход из контекстного менеджера зовёт shutdown(wait=True)
        # и ждёт пробы, застрявшие в чёрной дыре, добавляя ~timeout к каждому
        # шагу. wait=False - пусть умирают сами.
        pool = ThreadPoolExecutor(max_workers=max_ips)
        fut_to_ip = {pool.submit(_probe, ip, sni): ip for ip in ips}
        try:
            for fut in as_completed(fut_to_ip):
                if fut.result():
                    return fut_to_ip[fut]
        finally:
            pool.shutdown(wait=False)
        return None

    tcp_ip = _first_success_ip(ips, None)
    if not tcp_ip:
        return {"kind": "ip_block",
                "detail": "к сайту не открывается соединение - блокировка на уровне IP-адреса",
                "tech": "TCP connect :443 failed", "steps": steps}
    steps["tcp"] = "ok"
    steps["ip"] = tcp_ip

    # TLS-фазы проверяем на одном и том же IP, где прошёл TCP: иначе
    # real/benign могут попасть на разные серверы и дать ложный sni_block.
    real_ok = _probe(tcp_ip, host)
    steps["real_sni"] = "ok" if real_ok else "blocked"
    if real_ok:
        return {"kind": "ok", "detail": "сайт доступен",
                "tech": f"TLS handshake ok ({tcp_ip})", "steps": steps}

    benign = None
    for sni in ("www.google.com", "www.cloudflare.com"):
        if _probe(tcp_ip, sni):
            benign = sni
            break
    steps["benign_sni"] = "ok" if benign else "blocked"
    if benign:
        return {"kind": "sni_block",
                "detail": ("сайт заблокирован по имени - именно такой блок Zapret 2 "
                           "и должен обходить"),
                "tech": (f"real SNI blocked, benign SNI ({benign}) passes "
                         f"on same IP {tcp_ip}; cert not verified"),
                "steps": steps}
    return {"kind": "tls_block",
            "detail": "соединение режется глубже, чем по имени сайта - обход может не помочь",
            "tech": f"TLS blocked on {tcp_ip} even with foreign SNI; cert not verified",
            "steps": steps}


def _check_block_types(net_checks: list[Check]) -> list[Check]:
    """Классифицирует, ПОЧЕМУ упавшие хосты связи заблокированы (не более 1
    хоста, приоритет - youtube: самый частый и информативный кейс)."""
    failed = {c.id.removeprefix("net_"): c for c in net_checks if c.status == "fail"}
    names = {h: n for h, n, _k in _NET_CHECKS}
    if "www.youtube.com" in failed:
        order = ["www.youtube.com"]
    elif "discord.com" in failed:
        order = ["discord.com"]
    else:
        order = list(failed)
    checks: list[Check] = []
    for host in order[:1]:
        info = classify_block(host)
        st = {"ok": "ok", "dns": "fail", "ip_block": "fail",
              "sni_block": "warn", "tls_block": "fail"}.get(info["kind"], "warn")
        name = names.get(host, host)
        checks.append(Check(f"block_{host}", f"Тип блокировки: {name}", st,
                            info["detail"], tech=info.get("tech", "")))
    return checks


def _check_dns_health() -> Check:
    """Обычный 53 / DoT 853 / DoH 443: многие RU-провайдеры травят или режут DNS."""
    import socket as _s
    results = []

    try:
        _s.getaddrinfo("rutracker.org", 443)
        results.append("обычный DNS отвечает")
    except OSError:
        results.append("обычный DNS молчит")

    def _tcp_ok(ip: str, port: int, timeout: float = 3.0) -> bool:
        try:
            with _s.create_connection((ip, port), timeout=timeout):
                return True
        except OSError:
            return False

    dot_ok = _tcp_ok("8.8.8.8", 853) or _tcp_ok("1.1.1.1", 853)
    results.append("защищённый DNS (TCP): " + ("работает" if dot_ok else "недоступен"))

    doh_ok = False
    try:
        req = _urlreq.Request(
            "https://1.1.1.1/dns-query?name=rutracker.org&type=A",
            headers={"Accept": "application/dns-json"},
        )
        with _urlreq.urlopen(req, timeout=4) as resp:
            doh_ok = resp.status == 200
    except Exception:
        doh_ok = False
    results.append("защищённый DNS (HTTPS): " + ("работает" if doh_ok else "недоступен"))

    if dot_ok and doh_ok:
        status, detail = "ok", "; ".join(results)
    elif not dot_ok and not doh_ok and "молчит" in results[0]:
        status, detail = "fail", "; ".join(results) + " - блокируется весь DNS"
    elif not dot_ok and not doh_ok:
        status, detail = "fail", "; ".join(results) + " - защищённый DNS недоступен"
    else:
        status, detail = "warn", "; ".join(results)
    return Check("dns_health", "DNS (обычный и защищённый)", status, detail)


def _hosts_pin_for(host: str) -> Optional[str]:
    """Активная запись hosts для домена (если есть) - для отличия пина от
    реальной DNS-подмены.

    После 18.11.2026 пользователи ставят Discord-хосты в hosts; старый чек
    сравнивал getaddrinfo (читает hosts) с DoH и кричал «DNS подмена, смените
    DNS», хотя менять DNS бесполезно. Возвращаем IP, если домен реально
    присутствует в hosts (не в комментарии).
    """
    target = host.strip().lower().rstrip(".")
    if not target:
        return None
    try:
        lines = _HOSTS_PATH.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        return None
    for line in lines:
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split()
        if len(parts) < 2:
            continue
        names = [n.lower().rstrip(".") for n in parts[1:]]
        if target in names:
            return parts[0]
    return None


def _check_dns_poison() -> Check:
    """Подмена DNS: системный резолвер vs чистый DoH для «заблокированных»
    доменов. Домены выбраны за Cloudflare (anycast - IP одинаковы глобально,
    гео-вариаций нет): непересечение IP-множеств или NXDOMAIN у системы при
    живом ответе DoH = подмена. Если DoH недоступен - проверка невозможна.
    """
    domains = ("rutracker.org", "discord.com")
    poisoned: list[str] = []
    pinned: list[str] = []
    checked = 0
    for h in domains:
        try:
            sys_ips = sorted({i[4][0] for i in socket.getaddrinfo(h, 443, socket.AF_INET)})
        except OSError:
            sys_ips = []
        doh_ips: Optional[list[str]] = None
        try:
            req = _urlreq.Request(
                f"https://1.1.1.1/dns-query?name={h}&type=A",
                headers={"Accept": "application/dns-json"},
            )
            with _urlreq.urlopen(req, timeout=4) as resp:
                data = json.loads(resp.read(8192).decode("utf-8", "replace"))
            doh_ips = [a["data"] for a in data.get("Answer", []) if a.get("type") == 1]
        except Exception:
            doh_ips = None
        if doh_ips is None:
            continue
        checked += 1
        if not sys_ips:
            poisoned.append(f"{h}: системный DNS не отвечает, а чистый резолвит")
        elif not (set(sys_ips) & set(doh_ips)):
            pin = _hosts_pin_for(h)
            if pin:
                pinned.append(f"{h}: hosts -> {pin}")
            else:
                poisoned.append(f"{h}: системный DNS даёт чужие IP ({', '.join(sys_ips[:2])})")
    if checked == 0:
        return Check("dns_poison", "DNS подмена", "skip",
                     "не удалось проверить (защищённый DNS недоступен)")
    if poisoned:
        extra = ("; hosts-пин: " + "; ".join(pinned)) if pinned else ""
        return Check("dns_poison", "DNS подмена", "fail",
                     "; ".join(poisoned) + " - смените DNS на 8.8.8.8 или 1.1.1.1, "
                     "обход без этого работать не будет" + extra,
                     tech=f"system vs DoH mismatch ({checked} domains)")
    if pinned:
        return Check("dns_poison", "DNS подмена", "warn",
                     "; ".join(pinned) + " - это не DNS-подмена, а запись hosts "
                     "(пин/старый воркер). DNS менять не нужно; старую запись можно "
                     "удалить мастером Discord-обхода.",
                     tech=f"hosts pin detected ({checked} domains)")
    return Check("dns_poison", "DNS подмена", "ok",
                 "системный DNS совпадает с чистым резолвером",
                 tech=f"system == DoH for {checked} domains")


def _check_lan_peers() -> Check:
    """Информационный чек: другие активные хосты в LAN (по ARP-кэшу).

    Локальные машины WinDivert друг друга не перехватывают, но ТСПУ видит их
    как одного абонента (один публичный IP за NAT): агрессивные фейки с двух
    ПК складываются в общую пер-IP статистику DPI. Кейс (Zapret 1): два ПК на
    одной Wi-Fi - «стратегии глушили друг друга». Заплатка - подсказка,
    стратегию выбирает пользователь.
    """
    try:
        r = subprocess.run(
            ["arp", "-a"],
            capture_output=True, text=True, encoding="oem", errors="replace",
            timeout=5, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        macs: set[str] = set()
        for m in re.finditer(r"\b([0-9a-f]{2}(?:-[0-9a-f]{2}){5})\b", r.stdout, re.IGNORECASE):
            mac = m.group(1).lower()
            if mac in ("ff-ff-ff-ff-ff-ff", "00-00-00-00-00-00"):
                continue  # broadcast / незавершённая запись
            if int(mac[:2], 16) & 0x01:
                continue  # multicast-адресации
            macs.add(mac)
        # Виртуальные адаптеры (WSL/VirtualBox) дают 1-2 лишних MAC -
        # поэтому чек всегда ok и только информирует.
        if len(macs) >= 2:
            return Check(
                "lan_peers", "Другие устройства в сети", "ok",
                f"в сети есть другие активные устройства ({len(macs)} MAC). "
                "Прямо обходу они не мешают. Но если обход нестабилен и на других "
                "ПК тоже запущен zapret/VPN - включите на всех одну и ту же стратегию: "
                "для провайдера это один адрес, и агрессивные фейки с двух машин "
                "суммируются в общую статистику",
                tech=f"arp macs: {', '.join(sorted(macs))}")
        return Check("lan_peers", "Другие устройства в сети", "ok",
                     "дополнительных хостов в ARP не видно")
    except (subprocess.TimeoutExpired, OSError) as e:
        return Check("lan_peers", "Другие устройства в сети", "skip",
                     f"не удалось проверить: {e}")


_IP_RE = re.compile(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b")


def _check_dns_spoof_servers() -> Check:
    """Какие публичные DNS-серверы подменяют ответы для заблокированных
    доменов (метод dpi-detector): эталон берём через DoH Google, ответы
    серверов - через nslookup (UDP 53 проходит через ТСПУ и может
    перехватываться). Отвечает на вопрос «какой DNS включить»."""
    test_domain = "rutor.info"
    servers = [("8.8.8.8", "Google"), ("1.1.1.1", "Cloudflare"),
               ("77.88.8.8", "Яндекс"), ("9.9.9.9", "Quad9")]
    try:
        from core.probe_http import curl_result
        res = curl_result(
            "https://dns.google/resolve?name=%s&type=A" % test_domain,
            timeout=8, wall_pad=4, body_mode=True, encoding="utf-8")
        clean = {a for a in _IP_RE.findall(res.body)
                 if not a.startswith(("127.", "10.", "192.168."))}
        if not clean:
            return Check("dns_spoof", "DNS-подмена по серверам", "skip",
                         "эталонный ответ не получен (DoH недоступен)")
        spoofed, clean_srv = [], []
        for ip, name in servers:
            r2 = subprocess.run(
                ["nslookup", "-type=A", test_domain, ip],
                capture_output=True, text=True, encoding="oem", errors="replace",
                timeout=8, creationflags=subprocess.CREATE_NO_WINDOW)
            answers = {a for a in _IP_RE.findall(r2.stdout or "")
                       if a != ip and not a.startswith(("127.", "10.", "192.168."))}
            if not answers:
                clean_srv.append(name + " - не отвечает")
            elif answers & clean:
                clean_srv.append(name + " - чисто")
            else:
                spoofed.append(name + " (" + ", ".join(sorted(answers))[:40] + ")")
        if spoofed:
            return Check("dns_spoof", "DNS-подмена по серверам", "warn",
                         "подмену ответов ловят: " + "; ".join(spoofed)
                         + " - эти DNS включать не стоит; чистые: "
                         + "; ".join(clean_srv),
                         tech="clean=" + str(sorted(clean)))
        return Check("dns_spoof", "DNS-подмена по серверам", "ok",
                     "проверенные серверы отвечают корректно: " + "; ".join(clean_srv))
    except (subprocess.TimeoutExpired, OSError) as e:
        return Check("dns_spoof", "DNS-подмена по серверам", "skip",
                     "не удалось проверить: " + str(e))


def _system_resolve_ips(domain: str) -> list[str]:
    """A-адреса домена через СИСТЕМНЫЙ резолвер (пусто при ошибке)."""
    try:
        return sorted({a[4][0] for a in socket.getaddrinfo(
            domain, None, socket.AF_INET, socket.SOCK_STREAM) if a[4]})
    except OSError:
        return []


def _doh_resolve_ips(domain: str) -> list[str]:
    """A-адреса через DoH dns.google (эталон; пусто при ошибке)."""
    try:
        from core.probe_http import curl_result
        res = curl_result(
            "https://dns.google/resolve?name=%s&type=A" % domain,
            timeout=8, wall_pad=4, body_mode=True, encoding="utf-8")
        return [a for a in _IP_RE.findall(res.body or "")
                if not a.startswith(("127.", "10.", "192.168."))]
    except Exception:
        return []


def _check_dns_spoof_system() -> Check:
    """Подменяется ли СИСТЕМНЫЙ резолвер (дополнение к проверке публичных
    DNS-серверов выше). Кейс 12.10: www.youtube.com не резолвится у всех
    клиентов (спуф ТСПУ), под DoH-резолвом жив. Сигналы: система не отдаёт
    адрес (а DoH отдаёт), отдаёт мусор (0.x/127.x), либо для не-CDN
    канарейки rutor.info ответы не пересекаются с эталоном (метод
    dpi-detector; для youtube не применяем - пул CDN ротируется)."""
    issues: list[str] = []
    baseline_ok = False
    for dom, strict in (("rutor.info", True), ("www.youtube.com", False)):
        sys_ips = _system_resolve_ips(dom)
        doh_ips = _doh_resolve_ips(dom)
        if doh_ips:
            baseline_ok = True
        bogus = [ip for ip in sys_ips if ip.startswith(("0.", "127."))]
        if bogus:
            issues.append(f"{dom}: мусорные адреса ({', '.join(bogus[:3])})")
        elif not sys_ips and doh_ips:
            issues.append(f"{dom}: система не резолвит, DoH знает "
                          f"{len(doh_ips)} адр.")
        elif strict and sys_ips and doh_ips and not (set(sys_ips) & set(doh_ips)):
            issues.append(f"{dom}: ответы системы не совпадают с эталоном")
    if issues:
        return Check("dns_spoof_system", "Системный DNS (спуф)", "warn",
                     "; ".join(issues) + " - включите DoH в браузере или "
                     "смените DNS-сервер", tech="; ".join(issues))
    if not baseline_ok:
        return Check("dns_spoof_system", "Системный DNS (спуф)", "skip",
                     "эталон DoH недоступен - проверить не удалось")
    return Check("dns_spoof_system", "Системный DNS (спуф)", "ok",
                 "системный резолвер отвечает согласованно с DoH")


def run_diagnostics(root_dir: Path, cfg: AppConfig, progress_cb=None) -> dict:
    """Полный отчёт диагностики.

    Каждая проверка выполняется под своим guard'ом (аудит 2026-11-14, T21):
    исключение внутри одного чека превращается в Check(status=skip/warn) с
    причиной, остальные проверки и отчёт формируются как обычно. Раньше
    одно исключение (занятый файл, гонка stat, таймаут пробы) убивало отчёт
    целиком и пользователь получал "ошибка" вместо чек-листа.
    """
    root_dir = Path(root_dir)
    profile = cfg.last_profile or DEFAULT_PROFILE

    checks: list[Check] = []

    def _notify(name: str) -> None:
        if progress_cb is not None:
            try:
                progress_cb(name)
            except Exception:  # noqa: BLE001 - прогресс не должен ронять отчёт
                pass

    def _add(ck: Check) -> None:
        checks.append(ck)
        _notify(ck.name)

    def _add_safe(check_id: str, name: str, fn, *args,
                  on_error: str = "skip") -> None:
        # Per-check guard: одно падение не убивает отчёт целиком.
        _add(_safe_check(check_id, name, fn, *args, on_error=on_error))

    _add(Check("version", "Версия", "ok", VERSION))
    _add_safe("engine_compat", "Совместимость движка",
              _check_engine_compat, root_dir)

    # права
    _add_safe("admin", "Права администратора", _check_admin)

    # путь установки
    _add_safe("path", "Путь установки", _check_path, root_dir)
    _add_safe("launch_spot", "Расположение программы",
              _check_launch_spot, root_dir)

    # winws2.exe + WinDivert64.sys + WinDivert.dll (AV удаляет sys - кейс друга)
    _add_safe("windivert_files", "Файлы WinDivert",
              _check_windivert_files, root_dir)
    _add_safe("windivert_service", "Служба драйвера WinDivert",
              _check_windivert_service, root_dir)

    # процесс zapret2: PID опрашиваем ОДИН раз (чек службы раньше сканировал
    # tasklist повторно - аудит 2026-11-14)
    _add_safe("winws2", "Процесс winws2",
              _check_winws2_process, cfg, _safe_pid("winws2.exe"))

    # конфликт с Zapret 1
    _add_safe("zapret1", "Zapret 1", _check_zapret1)

    # скан окружения: другие DPI-тулзы / VPN-клиенты / туннели
    _add_safe("env", "Окружение", _check_env, on_error="warn")

    # LAN-соседи (информационно; кейс «два ПК глушили друг друга»)
    _add_safe("lan_peers", "Другие устройства в сети", _check_lan_peers)

    # DNS-серверы, которые подменяют ответы для заблокированных доменов
    _add_safe("dns_spoof", "DNS-подмена по серверам",
              _check_dns_spoof_servers)

    # Спуф СИСТЕМНОГО резолвера (кейс 12.10: youtube «мёртв» на DNS-спуфе)
    _add_safe("dns_spoof_system", "Системный DNS (спуф)",
              _check_dns_spoof_system)

    # TCP timestamps (при выключенных ts-fooling молча не работает)
    _add_safe("tcp_ts", "TCP timestamps", _check_tcp_timestamps)

    # служба: падение опроса - warn (как раньше: может скрывать реальную
    # проблему, а не быть просто «не проверено»)
    _add_safe("service", "Служба zapret2", _check_service, on_error="warn")

    # валидация пресета
    _add_safe("preset", f"Пресет «{profile}»", _check_preset, root_dir, cfg)

    # debug-лог
    _add_safe("debug_log", "Debug-лог winws2", _check_debug_log,
              root_dir, bool(cfg.winws2_debug))

    # связь (независимо от обхода; контекст - в чеке winws2)
    _notify("Связь (канарейки)")
    net_checks = _safe_checks(_check_net, "net", "Связь (канарейки)")
    checks.extend(net_checks)

    # тип блока упавших хостов: DNS vs IP vs SNI
    _notify("Тип блокировки")
    checks.extend(_safe_checks(lambda: _check_block_types(net_checks),
                               "block_types", "Тип блокировки"))

    # DNS: обычный резолвер vs DoT (853) vs DoH (443)
    _add_safe("dns_health", "DNS (обычный и защищённый)", _check_dns_health)

    # DNS-подмена: системный резолвер vs чистый DoH на заблокированных доменах
    _add_safe("dns_poison", "DNS подмена", _check_dns_poison)

    summary = {"ok": 0, "warn": 0, "fail": 0, "skip": 0}
    for c in checks:
        summary[c.status] = summary.get(c.status, 0) + 1

    return {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "elapsed_sec": None,
        "summary": summary,
        "checks": [c.to_dict() for c in checks],
    }


def format_report_text(report: dict) -> str:
    """Текстовый отчёт для копирования в поддержку."""
    icon = {"ok": "[OK]  ", "warn": "[ВНИМ]", "fail": "[FAIL]", "skip": "[----]"}
    lines = [
        f"Zapret2 GUI - диагностика {report.get('timestamp', '')} (v{VERSION})",
        "",
    ]
    for c in report.get("checks", []):
        line = f"{icon.get(c['status'], '[??]')} {c['name']}"
        if c.get("detail"):
            line += f" - {c['detail']}"
        if c.get("tech"):
            line += f"  [{c['tech']}]"
        lines.append(line)
    s = report.get("summary", {})
    lines += ["", f"Итог: OK={s.get('ok', 0)}, внимание={s.get('warn', 0)}, ошибок={s.get('fail', 0)}"]
    return "\n".join(lines)
