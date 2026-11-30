"""api_youtube_browser.py - данные о браузерах и адресах их QUIC-флагов."""
from __future__ import annotations

from core import browser_quic
from server.app_state import AppContext


def youtube_browser_info(ctx: AppContext) -> dict:
    browsers = browser_quic.find_installed()
    return {"status": "ok", "browsers": browsers}
