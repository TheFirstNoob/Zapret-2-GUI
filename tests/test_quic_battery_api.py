"""Маршруты QUIC-батареи зарегистрированы (без HTTP)."""
import server.server as S


def test_quic_battery_routes_registered():
    assert "/api/youtube-quic-battery/status" in S._GET_ROUTES
    assert "/api/youtube-quic-battery/report" in S._GET_ROUTES
    assert "/api/youtube-quic-battery/start" in S._POST_ROUTES
    assert "/api/youtube-quic-battery/cancel" in S._POST_ROUTES
