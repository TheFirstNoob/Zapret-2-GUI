"""Помощник QUIC в браузере: разбор флага и маршруты (офлайн)."""
from core import browser_quic as bq


def test_flag_state_parse(tmp_path):
    p = tmp_path / "Local State"
    p.write_text('{"browser": {"enabled_labs_experiments": ["enable-quic@1"]}}',
                 encoding="utf-8")
    assert bq.read_flag_state(p) == "enabled"
    p.write_text('{"browser": {"enabled_labs_experiments": ["enable-quic@2"]}}',
                 encoding="utf-8")
    assert bq.read_flag_state(p) == "disabled"
    p.write_text('{"browser": {"enabled_labs_experiments": ["other@1"]}}',
                 encoding="utf-8")
    assert bq.read_flag_state(p) == "default"
    p.write_text('{"browser": {}}', encoding="utf-8")
    assert bq.read_flag_state(p) == "default"
    assert bq.read_flag_state(tmp_path / "missing") == "unknown"


def test_progid_mapping_and_default_order():
    assert bq.progid_to_key("MSEdgeHTM") == "edge"
    assert bq.progid_to_key("ChromeHTML") == "chrome"
    assert bq.progid_to_key("OperaGXStable") == "operagx"
    assert bq.progid_to_key("FirefoxURL") is None
    items = [{"key": "edge"}, {"key": "chrome"}, {"key": "brave"}]
    out = bq.order_with_default(items, "chrome")
    assert [x["key"] for x in out] == ["chrome", "edge", "brave"]
    assert [x["is_default"] for x in out] == [True, False, False]
    assert [x["key"] for x in bq.order_with_default(items, None)] ==         ["chrome", "edge", "brave"]


def test_youtube_browser_routes_registered():
    import server.server as S
    assert "/api/youtube-browser/info" in S._GET_ROUTES
    # Запуск страниц флагов/ярлыков убран: deep-link chrome://flags из CLI
    # открывает пустую вкладку, а ярлык пользователю не нужен.
    assert "/api/youtube-browser/open-flags" not in S._POST_ROUTES
    assert "/api/youtube-browser/shortcut" not in S._POST_ROUTES
