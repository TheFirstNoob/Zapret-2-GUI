"""WebView2 preflight must reject runtimes too old for the UI JS."""
import main


def test_webview2_version_supported():
    assert main._webview2_version_supported("158.0.4370.61")
    assert main._webview2_version_supported("105.0.1343.0")
    assert not main._webview2_version_supported("100.0.1185.39")
    assert main._webview2_version_supported("env")
    assert main._webview2_version_supported("dir")
    assert not main._webview2_version_supported("")
    assert not main._webview2_version_supported("garbage")
