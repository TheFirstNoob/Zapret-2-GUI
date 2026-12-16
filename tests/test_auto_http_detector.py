"""Auto preset must let 1.0.9 standard_success_detector see http_reply.

Без http_reply в --payload circular не вызывается на входящий HTTP-ответ,
и новая проверка «http reply без DPI-редиректа = успех» остаётся мёртвой.
"""
from pathlib import Path

from tools import args_golden

ROOT = Path(__file__).resolve().parents[1]


def test_auto_general_payload_includes_http_reply_before_circular():
    tokens, _ = args_golden._build({"preset": ROOT / "presets" / "auto.txt"})
    payload = "tls_client_hello,http_req,http_reply"
    assert payload in tokens
    i_payload = tokens.index(payload)
    i_circ = max(i for i, t in enumerate(tokens)
                 if t.startswith("--lua-desync=circular:"))
    assert i_payload < i_circ
