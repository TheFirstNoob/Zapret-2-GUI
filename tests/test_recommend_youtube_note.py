"""Recommendation must state that YouTube QUIC hosts are outside network_rate."""
from types import SimpleNamespace

from server.recommend import build_recommendation


def _result(rate=100.0) -> SimpleNamespace:
    return SimpleNamespace(
        profile_name="default", network_rate=rate, net_ok_count=8,
        net_total=8, results=[], provider_hop="", provider_ip="")


def test_recommendation_marks_youtube_outside_rate():
    rec = build_recommendation([_result()], None, {})
    assert rec["verdict"] == "ok"
    assert rec["youtube_in_rate"] is False
