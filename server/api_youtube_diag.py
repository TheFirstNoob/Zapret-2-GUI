"""api_youtube_diag.py - «Собрать отчёт одной кнопкой» для YouTube-проблем.

Пользователю не нужно искать DevTools/Protocol: отчёт собирает всё сам —
текущий пресет и службу, report_mapping, фактический protocol/h3 и медиа-хосты
из уже открытого окна QUIC (через его debug-порт), проверку узлов кэшей и
последний лог QUIC-батареи. Результат — один JSON в logs/ для отправки.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from pathlib import Path

from core import report_mapping, service_manager, youtube_nodes
from core.config import VERSION
from server.app_state import (AppContext, begin_operation, checkers_busy,
                              end_operation, get_controller, get_root_dir,
                              ui_debug)

OPERATION = "youtube-diagnostics"
_LOCK = threading.Lock()
_STATE: dict = {"state": "idle", "phase": "", "error": "", "log": "",
                "result": None, "started": 0.0, "finished": 0.0}


def _set(**kw) -> None:
    with _LOCK:
        _STATE.update(kw)


def _engine_hash(root: Path) -> str:
    try:
        h = hashlib.sha256()
        with open(Path(root) / "bin" / "winws2.exe", "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return ""


def _latest_battery(root: Path) -> dict:
    try:
        logs = sorted((Path(root) / "logs").glob("quic_battery_*.json"),
                      key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        logs = []
    note = ("Последний существующий лог батареи. Отчёт НЕ запускает батарею: "
            "она останавливает службу и запускается отдельно.")
    if not logs:
        return {"found": False, "ran_by_report": False, "note": note}
    try:
        data = json.loads(logs[0].read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {"found": True, "ran_by_report": False, "file": logs[0].name,
                "error": str(e)[:200], "note": note}
    return {"found": True, "ran_by_report": False, "file": logs[0].name,
            "data": data, "note": note}


def _media_hosts(qres: dict, sample: dict) -> list[str]:
    hosts: list[str] = []
    for src in ((sample or {}).get("hosts"), (qres or {}).get("hosts")):
        for h in src or []:
            if isinstance(h, str) and h.endswith(".googlevideo.com") and h not in hosts:
                hosts.append(h)
    return hosts[:8]


def collect(root: Path) -> dict:
    """Собрать диагностический отчёт (без сети/службы — только чтение)."""
    from server import api_youtube_quic

    root = Path(root)
    out: dict = {
        "app": "Zapret2GUI",
        "version": VERSION,
        "engine_sha256": _engine_hash(root),
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "schema": "youtube_diag/1",
        "one_button": {
            "collects": [
                "версия/движок/пресет/статус запуска",
                "report_mapping (Google: куда направлен IP)",
                "protocol/h3, медиа-хосты и Remote Address из открытого окна QUIC",
                "проверку узлов кэша найденных пулов (IPv4, TCP/TLS/HTTP80)",
                "последний существующий лог QUIC-батареи (только чтение)",
            ],
            "does_not_run": ["QUIC-батарею", "изменение hosts", "перезапуск службы"],
            "note": ("Батарея в отчёт не входит как запуск: только чтение её "
                     "последнего JSON-лога, если он есть."),
        },
    }
    try:
        st = get_controller().status()
        out["preset"] = getattr(st, "strategy", "") or ""
        out["service_running"] = bool(getattr(st, "running", False))
    except Exception as e:  # noqa: BLE001
        out["preset_error"] = f"{type(e).__name__}: {e}"[:200]
    try:
        out["service_status"] = service_manager.status()
    except Exception as e:  # noqa: BLE001
        out["service_status"] = f"error: {type(e).__name__}"
    if (out.get("service_running")
            and out.get("service_status") == "not_installed"):
        out["service_note"] = ("Обход запущен как процесс, служба не установлена "
                               "(portable/GUI-режим). Для native-плеча батареи "
                               "нужна установленная служба.")
    try:
        out["report_mapping"] = report_mapping.fetch()
    except Exception as e:  # noqa: BLE001
        out["report_mapping"] = {"ok": False, "error": str(e)[:200]}

    q = api_youtube_quic.youtube_quic_status(None)
    qres = q.get("result") or {}
    port = int(qres.get("port") or 0)
    sample: dict = {}
    if port and q.get("state") == "done":
        try:
            from core import youtube_probe
            sample = youtube_probe.sample_session(port, seconds=8.0)
        except Exception as e:  # noqa: BLE001
            sample = {"error": f"{type(e).__name__}: {e}"[:200]}
    hosts = _media_hosts(qres, sample)
    out["quic"] = {
        "state": q.get("state"),
        "phase": q.get("phase"),
        "url": qres.get("url"),
        "port": port,
        "h3_share": qres.get("h3_share"),
        "mode": qres.get("mode") or ("force" if qres.get("force_quic")
                                     else "plain" if qres else ""),
        "force_quic": qres.get("force_quic"),
        "note": ("mode=force — окно с принудительным QUIC; mode=plain — то же "
                 "окно без флага, проверка «пошёл бы QUIC сам»."),
        "dns": qres.get("dns") or {},
        "media_check": qres.get("media_check") or {},
        "hosts": hosts,
        "sample": sample,
    }
    scans: list[dict] = []
    pools: list[str] = []
    for host in hosts:
        pool = youtube_nodes.parse_pool(host)
        if pool and pool not in pools:
            pools.append(pool)
    for pool in pools[:2]:
        try:
            scans.append(youtube_nodes.scan_pool(pool, check_http=True))
        except Exception as e:  # noqa: BLE001
            scans.append({"pool": pool, "error": f"{type(e).__name__}: {e}"[:200]})
    out["node_scans"] = scans
    if not pools:
        out["nodes_note"] = ("Медиа-хосты не найдены (окно QUIC не открыто/не "
                             "играло) — узлы не проверялись.")
    out["battery"] = _latest_battery(root)
    return out


def youtube_diagnostics_collect(ctx: AppContext) -> dict:
    busy = checkers_busy()
    if busy:
        return {"status": "error", "message": f"Сейчас занято: {busy}"}
    with _LOCK:
        if _STATE["state"] == "running":
            return {"status": "error", "message": "Отчёт уже собирается"}
        _STATE.update({"state": "running", "phase": "сбор данных", "error": "",
                       "log": "", "result": None, "started": time.time(),
                       "finished": 0.0})
    busy_op = begin_operation(OPERATION)
    if busy_op:
        _set(state="error", error=str(busy_op), finished=time.time())
        return {"status": "error", "message": str(busy_op)}
    root = Path(get_root_dir())

    def _worker() -> None:
        try:
            _set(phase="сбор данных")
            report = collect(root)
            logs = root / "logs"
            logs.mkdir(parents=True, exist_ok=True)
            path = logs / f"youtube_diag_{time.strftime('%Y%m%d_%H%M%S')}.json"
            path.write_text(json.dumps(report, ensure_ascii=False, indent=2),
                            encoding="utf-8")
            _set(state="done", phase="готово", log=str(path),
                 result={"log": str(path), "size": path.stat().st_size,
                         "h3_share": (report.get("quic") or {}).get("h3_share"),
                         "hosts": (report.get("quic") or {}).get("hosts")},
                 finished=time.time())
        except Exception as e:  # noqa: BLE001
            ui_debug(f"youtube diag: {e}")
            _set(state="error", phase="ошибка",
                 error=f"{type(e).__name__}: {e}", finished=time.time())
        finally:
            end_operation(OPERATION)

    try:
        threading.Thread(target=_worker, daemon=True).start()
    except Exception:
        end_operation(OPERATION)
        _set(state="error", error="Не удалось запустить поток")
        return {"status": "error", "message": "Не удалось запустить"}
    return {"status": "ok"}


def youtube_diagnostics_status(ctx: AppContext) -> dict:
    with _LOCK:
        return {"status": "ok", **_STATE}
