"""WebView2 preflight must reject runtimes too old for the UI JS."""
from pathlib import Path

import main


def test_webview2_version_supported():
    assert main._webview2_version_supported("158.0.4370.61")
    assert main._webview2_version_supported("105.0.1343.0")
    assert not main._webview2_version_supported("100.0.1185.39")
    assert main._webview2_version_supported("env")
    assert main._webview2_version_supported("dir")
    assert not main._webview2_version_supported("")
    assert not main._webview2_version_supported("garbage")


def test_version_key_orders_numerically():
    assert main._version_key("105.0.1343.0") < main._version_key("158.0.4370.61")
    assert main._version_key("99.999.1.1") < main._version_key("100.0.0.0")


def test_pick_newest_version_not_first(monkeypatch):
    versions = ["100.0.0.0", "158.0.4370.61", "120.0.1.0"]
    assert main._pick_newest_version(versions) == "158.0.4370.61"


def test_runtime_prefers_newest_registry_value(monkeypatch):
    monkeypatch.setattr(main, "_webview2_registry_versions",
                        lambda: ["100.0.0.0", "158.0.4370.61"])
    assert main._webview2_runtime_version() == "158.0.4370.61"


def test_dir_runtime_reads_msedgewebview2_file_version(tmp_path, monkeypatch):
    app = tmp_path / "Microsoft" / "EdgeWebView" / "Application"
    old = app / "100.0.0.0"
    new = app / "158.0.4370.61"
    old.mkdir(parents=True)
    new.mkdir(parents=True)
    (old / "msedgewebview2.exe").write_bytes(b"old")
    (new / "msedgewebview2.exe").write_bytes(b"new")
    monkeypatch.setattr(main, "_webview2_registry_versions", lambda: [])
    monkeypatch.setattr(main, "_file_version",
                        lambda p: "100.0.0.0" if "100.0.0.0" in str(p) else "158.0.4370.61")
    monkeypatch.delenv("WEBVIEW2_BROWSER_EXECUTABLE_FOLDER", raising=False)
    monkeypatch.setenv("ProgramFiles(x86)", str(tmp_path))
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    assert main._webview2_runtime_version() == "158.0.4370.61"
