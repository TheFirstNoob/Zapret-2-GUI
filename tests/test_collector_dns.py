"""collector: ipconfig DNS parsing must keep IPv6 and continuation lines."""
from core import collector


def test_get_dns_info_reads_continuation_and_ipv6(monkeypatch):
    sample = (
        "Адаптер Ethernet:\n"
        "   DNS-серверы. . . . . . . . . . . : 1.1.1.1\n"
        "                                      DoH: https://cloudflare-dns.com/dns-query\n"
        "                                      8.8.8.8\n"
        "                                      2001:4860:4860::8888\n"
        "   NetBios через TCP/IP. . . . . . . : Включен\n"
    )
    monkeypatch.setattr(collector, "_run", lambda *a, **k: sample)
    got = collector.get_dns_info()
    assert [x["dns"] for x in got] == ["1.1.1.1", "8.8.8.8",
                                       "2001:4860:4860::8888"]
    assert all(x["adapter"] == "Ethernet" for x in got)
