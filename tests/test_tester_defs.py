"""tester_defs: control predicate and CDN source-of-truth."""
from core import tester_defs as td


def test_is_control_covers_all_control_hosts():
    assert all(td.is_control(h) for h in td.CONTROL_HOSTS)
    assert td.is_control("www.vk.ru")
    assert td.is_control("www.cdnjs.cloudflare.com")
    assert not td.is_control("discord.com")
    assert not td.is_control("www.discord.com")
    assert not td.is_control("abcdvk.ru")


def test_cdn_hosts_match_provider_order():
    assert len(td.CDN_HOSTS) == 36
    assert len(set(td.CDN_HOSTS)) == len(td.CDN_HOSTS)
    assert td.CDN_HOSTS[0] == "hyperion-cs.github.io"
    assert td.CDN_HOSTS[-1] == "us.rudder.qntmnet.com"
