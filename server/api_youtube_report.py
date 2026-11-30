"""api_youtube_report.py - быстрый чек: куда Google направляет ваш IP."""
from __future__ import annotations

from core import report_mapping
from server.app_state import AppContext


def youtube_report_mapping(ctx: AppContext) -> dict:
    res = report_mapping.fetch()
    if not res.get("ok"):
        return {"status": "error", "message": res.get("error") or "не удалось получить ответ",
                "raw": res.get("raw", "")}
    return {"status": "ok", **res}
