"""report_mapping.py - куда Google направляет ваш IP (redirector.googlevideo.com).

Служебная страница Google: отдаёт "<внешний IP> => <кластер> (<префикс>)".
По кластеру видно, обслуживает ли вас локальный GGC оператора
(rostelecom-/megafon-/comstar-/ertelecom-/transtelecom-/vimpelcom-...)
или другое плечо (Cloudflare/CDN/зарубеж). Одна HTTPS-страница, ~КБ.
"""
from __future__ import annotations

import re
import urllib.request

URL = "https://redirector.googlevideo.com/report_mapping?di=no"

LOCAL_PREFIXES = (
    "rostelecom-", "megafon-", "comstar-", "ertelecom-",
    "transtelecom-", "vimpelcom-", "beeline-", "mts-",
)


def parse(text: str) -> dict:
    raw = (text or "").strip().splitlines()[0].strip() if (text or "").strip() else ""
    m = re.match(r"^(\S+)\s*=>\s*([^\s(]+)\s*(?:\(([^)]*)\))?", raw)
    if not m:
        return {"ok": False, "raw": raw, "ip": "", "cluster": "", "prefix": ""}
    ip, cluster, prefix = m.group(1), m.group(2), (m.group(3) or "")
    local = any(cluster.lower().startswith(p) for p in LOCAL_PREFIXES)
    return {"ok": True, "raw": raw, "ip": ip, "cluster": cluster,
            "prefix": prefix, "local_gcc": local,
            "kind": "local" if local else "unknown"}


def fetch(timeout: float = 10.0) -> dict:
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "Zapret2GUI-diagnostics"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(4096).decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "raw": ""}
    out = parse(body)
    out.setdefault("error", "")
    return out
