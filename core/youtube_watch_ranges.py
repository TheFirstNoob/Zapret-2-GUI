"""IPv4 ranges used to scope YouTube stall-watch inbound capture.

GOOGLE_IPV4_RANGES: prioritised subset (74) of published goog.json snapshot
(2026-12-25), capped so the final WinDivert filter fits its instruction limit:
the final chosen set (74 Google + 4 GGC = 78 ranges) opens with WinDivert err 0.
Tests with google-only ranges: 80 OK, 85 -> ERROR_INVALID_PARAMETER 87.
Kept first: known googlevideo prefixes, then Google ranges in order.
EXTRA_GGC_IPV4_RANGES: observed local GGC prefixes (best-effort). These
prefixes are ISP-hosted and may cover address space broader than Google's
own ranges; the Lua observer logs only YouTube hostnames, other flows from
these prefixes are ignored and not written to the log.
"""
from __future__ import annotations

GOOGLE_IPV4_RANGES = (
    '74.125.0.0/16',
    '173.194.0.0/16',
    '209.85.128.0/17',
    '142.250.0.0/15',
    '172.217.0.0/16',
    '216.58.192.0/19',
    '108.177.0.0/17',
    '172.253.0.0/16',
    '216.239.32.0/19',
    '172.102.8.0/21',
    '172.110.32.0/21',
    '8.34.208.0/20',
    '8.35.192.0/20',
    '8.228.0.0/14',
    '8.232.0.0/14',
    '8.236.0.0/15',
    '23.236.48.0/20',
    '23.251.128.0/19',
    '34.0.0.0/15',
    '34.2.0.0/16',
    '34.3.0.0/23',
    '34.3.3.0/24',
    '34.3.4.0/24',
    '34.3.8.0/21',
    '34.3.16.0/20',
    '34.3.32.0/19',
    '34.3.64.0/18',
    '34.4.0.0/14',
    '34.8.0.0/13',
    '34.16.0.0/12',
    '34.32.0.0/11',
    '34.64.0.0/10',
    '34.128.0.0/10',
    '35.184.0.0/13',
    '35.192.0.0/14',
    '35.196.0.0/15',
    '35.198.0.0/16',
    '35.199.0.0/17',
    '35.199.128.0/18',
    '35.200.0.0/13',
    '35.208.0.0/12',
    '35.224.0.0/12',
    '35.240.0.0/13',
    '35.252.0.0/14',
    '64.15.112.0/20',
    '64.233.160.0/19',
    '66.102.0.0/20',
    '66.249.64.0/19',
    '70.32.128.0/19',
    '72.14.192.0/18',
    '74.114.24.0/21',
    '104.154.0.0/15',
    '104.196.0.0/14',
    '104.237.160.0/19',
    '107.167.160.0/19',
    '107.178.192.0/18',
    '108.59.80.0/20',
    '108.170.192.0/18',
    '130.211.0.0/16',
    '136.22.2.0/23',
    '136.22.4.0/23',
    '136.22.8.0/21',
    '136.22.16.0/20',
    '136.22.160.0/20',
    '136.22.176.0/21',
    '136.22.184.0/23',
    '136.22.186.0/24',
    '136.23.0.0/17',
    '136.64.0.0/11',
    '136.107.0.0/16',
    '136.108.0.0/14',
    '136.112.0.0/13',
    '136.120.0.0/22',
    '136.121.8.0/21',
)

EXTRA_GGC_IPV4_RANGES = (
    '178.66.83.0/24',
    '78.37.65.0/24',
    '217.116.142.0/24',
    '178.157.128.0/18',
)


def build_win_divert_raw_part() -> str:
    """WinDivert `--wf-raw-part` for inbound 443 from the goog.json subset and
    observed local GGC prefixes (78 ranges total)."""
    import ipaddress
    nets = [ipaddress.ip_network(c) for c in (GOOGLE_IPV4_RANGES + EXTRA_GGC_IPV4_RANGES)]
    conds = []
    for n in nets:
        if n.version != 4:
            continue
        lo, hi = int(n.network_address), int(n.broadcast_address)
        a, b = ipaddress.IPv4Address(lo), ipaddress.IPv4Address(hi)
        if lo == hi:
            conds.append(f"ip.SrcAddr=={a}")
        else:
            conds.append(f"(ip.SrcAddr>={a} and ip.SrcAddr<={b})")
    return "inbound and (tcp.SrcPort==443 or udp.SrcPort==443) and (" + " or ".join(conds) + ")"
