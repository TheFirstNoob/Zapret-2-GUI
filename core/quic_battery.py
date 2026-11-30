"""quic_battery.py - тестовая проверка QUIC: native vs обход + сбор логов.

Не меняет пресеты и конфиг: на время native-плеча служба останавливается и
гарантированно возвращается в исходное состояние. Лог пишется в
logs/quic_battery_<job>.json — его пользователь отправляет разработчику.

Зачем: отличить SNI-based блок QUIC Initial (native 0/N, с обходом N/N) от
route-class/иной причины (native проходит, обход не меняет). Это ключевой
различитель для жалоб «новые видео не играют».
"""
from __future__ import annotations

import hashlib
import json
import socket
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

from core import quic_raw
from core import report_mapping
from core import service_manager
from core import youtube_delivery as yd
from core import youtube_probe
from server.app_state import (AppContext, begin_operation, checkers_busy,
                              end_operation, get_root_dir)

_LOCK = threading.Lock()
_JOB: Optional[dict] = None
_CANCEL = threading.Event()

PROBES_PER_TARGET = 15
DEFAULT_HOSTS = (
    "rr1---sn-aj5goc-5x.googlevideo.com",
    "rr3---sn-gvnuxaxjvh-axqd.googlevideo.com",
)
MAX_HOSTS = 3
TIMEOUT_S = 3.0


def _set(**fields) -> None:
    with _LOCK:
        if _JOB is not None:
            _JOB.update(fields)


def _job_snapshot() -> dict:
    with _LOCK:
        return dict(_JOB) if _JOB else {"state": "idle"}


def _resolve(host: str) -> list[str]:
    try:
        infos = socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_DGRAM)
        out = []
        for info in infos:
            ip = info[4][0]
            if ip not in out:
                out.append(ip)
        return out
    except OSError:
        return []


def _run_arm(targets: list[tuple[str, str]], label: str,
             progress) -> dict:
    probes = []
    ok = 0
    for host, ip in targets:
        for _ in range(PROBES_PER_TARGET):
            if _CANCEL.is_set():
                return {"arm": label, "cancelled": True, "ok": ok,
                        "total": len(probes), "targets": targets, "probes": probes}
            progress(f"{label}: {host} -> {ip}")
            r = quic_raw.quic_probe(ip, 443, sni=host, timeout=TIMEOUT_S)
            # Только расшифрованный ServerHello = подтверждённый Initial.
            good = bool(r.get("server_hello", r.get("ok")))
            if good:
                ok += 1
            probes.append({
                "host": host,
                "ip": ip,
                "ok": good,
                "server_hello": good,
                "retry": int(r.get("retry") or 0),
                "vn": int(r.get("vn") or 0),
                "handshake": int(r.get("handshake") or 0),
                "n_datagrams": r.get("n_datagrams"),
                "ms": r.get("elapsed_ms"),
                "details": (r.get("details") or [])[:3],
            })
    return {"arm": label, "cancelled": False, "ok": ok,
            "total": len(probes), "targets": targets,
            "retry": sum(p.get("retry", 0) for p in probes),
            "vn": sum(p.get("vn", 0) for p in probes),
            "probes": probes}


def _target_stats(arm: Optional[dict]) -> list[dict]:
    """Сводка по целям: host/ip -> ok/total (для лога и UI)."""
    if not arm:
        return []
    stats: dict[tuple[str, str], dict] = {}
    for p in arm.get("probes") or []:
        key = (p.get("host", ""), p.get("ip", ""))
        s = stats.setdefault(key, {"host": key[0], "ip": key[1], "ok": 0, "total": 0})
        s["total"] += 1
        if p.get("ok"):
            s["ok"] += 1
    return list(stats.values())


def _verdict(native: Optional[dict], bypass: Optional[dict]) -> dict:
    if native and native.get("error") == "служба не остановлена":
        ok = (bypass or {}).get("ok", 0)
        total = (bypass or {}).get("total", 0)
        return {"code": "service_not_controlled",
                "text": "Не удалось остановить службу (она принадлежит другой копии "
                        "программы) — native-плечо недоступно. С обходом: "
                        f"{ok}/{total}. Запустите проверку из установленной копии, "
                        "которой принадлежит служба."}
    if not native or not bypass or not native.get("total") or not bypass.get("total"):
        return {"code": "inconclusive",
                "text": "Недостаточно данных: плечо native или bypass не выполнено"}
    n_ok, n_total = native["ok"], native["total"]
    b_ok, b_total = bypass["ok"], bypass["total"]
    if n_ok == 0 and b_ok >= b_total * 0.8:
        return {"code": "sni_block_bypass_works",
                "text": "SNI-based блок QUIC Initial: без обхода 0 успехов, с обходом — "
                        "почти все. Наш QUIC-fake работает; если видео всё равно не играет — "
                        "проблема в доставке/кэше, а не в Initial."}
    if n_ok >= n_total * 0.8:
        return {"code": "quic_not_blocked",
                "text": "QUIC Initial проходит и без обхода: SNI-based блока нет, "
                        "обход ничего не меняет. Причина жалобы — другая."}
    if b_ok >= b_total * 0.8:
        return {"code": "partial_block_bypass_works",
                "text": "Блок частичный: native проходит частично, с обходом — почти все."}
    return {"code": "bypass_fails",
            "text": "С обходом QUIC Initial тоже не проходит: другой тип блокировки "
                    "(route/роутер/OVPN-подобная фильтрация), нужны логи и сеть."}


def _engine_hash(root: Path) -> str:
    exe = Path(root) / "bin" / "winws2.exe"
    try:
        return hashlib.sha256(exe.read_bytes()).hexdigest()
    except OSError:
        return ""


def _app_version() -> str:
    try:
        from core.config import VERSION
        return str(VERSION)
    except Exception:  # noqa: BLE001
        return ""


def battery_start(ctx: AppContext, data: dict) -> dict:
    global _JOB
    data = data or {}
    url = str(data.get("url") or "").strip()
    video_id = yd.parse_video_id(url) if url else ""
    busy = checkers_busy()
    if busy:
        return {"status": "error", "message": busy}
    with _LOCK:
        if _JOB is not None and _JOB.get("state") in ("starting", "running"):
            return {"status": "error", "message": "Проверка уже выполняется"}
    busy = begin_operation("youtube-quic-battery")
    if busy:
        return {"status": "error", "message": busy}

    job_id = uuid.uuid4().hex[:12]
    _CANCEL.clear()
    with _LOCK:
        _JOB = {"job_id": job_id, "state": "starting", "phase": "подготовка",
                "error": "", "log": "", "result": None,
                "started": time.time(), "finished": 0.0}
    root = Path(get_root_dir())

    def _worker() -> None:
        was_running = False
        stopped_by_us = False
        try:
            def _p(text: str) -> None:
                _set(phase=text)

            _set(state="running", phase="проверка report_mapping")
            mapping = report_mapping.fetch()

            _set(phase="поиск медиа-хостов")
            hosts: list[str] = []
            if video_id:
                try:
                    hosts = youtube_probe.discover_media_hosts(video_id, progress=_p)
                except Exception as e:  # noqa: BLE001
                    _set(phase=f"поиск хостов не удался ({type(e).__name__})")
            if not hosts:
                hosts = list(DEFAULT_HOSTS)
                _p("ролик не открылся — беру стандартные googlevideo-хосты")
            hosts = hosts[:MAX_HOSTS]

            targets: list[tuple[str, str]] = []
            for h in hosts:
                ips = _resolve(h)
                if not ips:
                    continue
                for ip in ips[:2]:
                    targets.append((h, ip))
            if not targets:
                _set(state="error", phase="ошибка",
                     error="Не удалось разрешить ни один googlevideo-хост",
                     finished=time.time())
                return

            was_running = service_manager.status() == "running"
            native: Optional[dict] = None
            if was_running:
                _p("остановка службы для native-плеча")
                ok_stop, msg_stop = service_manager.stop()
                stopped_by_us = bool(ok_stop) and service_manager.status() != "running"
                if not stopped_by_us:
                    _p(f"не удалось остановить службу: {msg_stop}")
            else:
                stopped_by_us = service_manager.status() != "running"

            if stopped_by_us:
                _p("проверка native (без обхода)")
                native = _run_arm(targets, "native", _p)
            else:
                native = {"arm": "native", "error": "служба не остановлена", "ok": 0,
                          "total": 0, "probes": []}

            need_restore = was_running
            if need_restore:
                _p("возврат службы")
                try:
                    service_manager.start()
                except Exception as e:  # noqa: BLE001
                    _set(phase=f"ошибка запуска службы: {e}")
                for _ in range(20):
                    if service_manager.status() == "running":
                        break
                    time.sleep(0.25)
            time.sleep(0.5)

            bypass: Optional[dict] = None
            if service_manager.status() == "running":
                _p("проверка с обходом")
                bypass = _run_arm(targets, "bypass", _p)
            else:
                bypass = {"arm": "bypass", "error": "служба не запущена",
                          "ok": 0, "total": 0, "probes": []}

            verdict = _verdict(native, bypass)
            cancelled = _CANCEL.is_set()
            log = {
                "app": "Zapret2GUI",
                "app_version": _app_version(),
                "engine_sha256": _engine_hash(root),
                "job_id": job_id,
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                "video_id": video_id,
                "hosts": hosts,
                "targets": [{"host": h, "ip": ip} for h, ip in targets],
                "service_was_running": was_running,
                "service_restored": service_manager.status() == "running",
                "cancelled": cancelled,
                "report_mapping": mapping,
                "targets_native": _target_stats(native),
                "targets_bypass": _target_stats(bypass),
                "native": native,
                "bypass": bypass,
                "verdict": verdict,
            }
            logs = root / "logs"
            logs.mkdir(parents=True, exist_ok=True)
            log_path = logs / f"quic_battery_{job_id}.json"
            log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2),
                                encoding="utf-8")
            _set(state="cancelled" if cancelled else "done", phase="готово",
                 log=str(log_path),
                 result={"native_ok": native.get("ok"), "native_total": native.get("total"),
                         "bypass_ok": bypass.get("ok"), "bypass_total": bypass.get("total"),
                         "targets": len(targets),
                         "hosts": hosts,
                         "report_mapping": mapping,
                         "targets_native": _target_stats(native),
                         "targets_bypass": _target_stats(bypass),
                         "verdict": verdict},
                 finished=time.time())
        except Exception as e:  # noqa: BLE001
            _set(state="error", phase="ошибка",
                 error=f"{type(e).__name__}: {e}", finished=time.time())
        finally:
            try:
                if was_running and service_manager.status() != "running":
                    service_manager.start()
            except Exception:  # noqa: BLE001
                pass
            end_operation("youtube-quic-battery")

    threading.Thread(target=_worker, daemon=True, name="quic-battery").start()
    return {"status": "ok", "job_id": job_id, "state": "starting"}


def battery_status(ctx: AppContext) -> dict:
    return _job_snapshot()


def battery_cancel(ctx: AppContext, data: dict) -> dict:
    _CANCEL.set()
    _set(phase="отмена...")
    return {"status": "ok"}
