"""Sanity for shipped ipset-all: fresh Flowseal/PR #19737 base (2026-12-16)."""
import gzip
import ipaddress
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _lines():
    with gzip.open(ROOT / "lists" / "ipset-all.txt.gz", "rt", encoding="utf-8") as f:
        return [ln.strip() for ln in f if ln.strip()]


def test_ipset_base_is_fresh_flowseal_2026_12():
    lines = _lines()
    assert len(lines) == 34859
    assert len(set(lines)) == 34859
    nets = [ipaddress.ip_network(x, strict=False) for x in lines]
    assert sum(n.version == 4 for n in nets) == 27201
    assert sum(n.version == 6 for n in nets) == 7658
    assert "34.64.0.0/10" in lines       # Google Cloud AS396982 coverage
    assert "2a04:7200::/29" in lines     # AS396982 IPv6 sample
