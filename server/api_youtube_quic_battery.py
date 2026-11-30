"""api_youtube_quic_battery.py - тестовая QUIC-батарея (native vs обход).

Короткая job-модель: старт -> поллинг статуса. На время native-плеча служба
останавливается; воркер гарантированно возвращает её в исходное состояние.
Лог пишется в logs/quic_battery_<job>.json и доступен через report.
"""
from __future__ import annotations

import json
from pathlib import Path

from core import quic_battery
from server.app_state import AppContext, get_root_dir


def youtube_quic_battery_start(ctx: AppContext, data: dict) -> dict:
    return quic_battery.battery_start(ctx, data or {})


def youtube_quic_battery_status(ctx: AppContext) -> dict:
    return quic_battery.battery_status(ctx)


def youtube_quic_battery_cancel(ctx: AppContext, data: dict) -> dict:
    return quic_battery.battery_cancel(ctx, data or {})


def youtube_quic_battery_report(ctx: AppContext) -> dict:
    st = quic_battery.battery_status(ctx)
    log_path = str(st.get("log") or "")
    if not log_path:
        return {"status": "error", "message": "Лог ещё не создан"}
    p = Path(log_path)
    if not p.is_file():
        return {"status": "error", "message": "Файл лога не найден"}
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as e:
        return {"status": "error", "message": f"Не удалось прочитать лог: {e}"}
    try:
        json.loads(text)
    except ValueError:
        return {"status": "error", "message": "Лог повреждён"}
    return {"status": "ok", "log": str(p), "size": len(text), "text": text}
