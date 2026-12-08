"""Main server must bind port 0 itself, not race a probe socket."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_main_binds_port_zero_and_uses_server_port():
    text = (ROOT / "main.py").read_text(encoding="utf-8")
    assert 'create_server("127.0.0.1", 0)' in text
    assert "httpd.server_port" in text
    assert "def _find_free_port" not in text
