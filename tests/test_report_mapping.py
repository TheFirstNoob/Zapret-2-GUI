"""report_mapping: разбор ответа redirector.googlevideo.com."""
from core import report_mapping


def test_parse_local_ggc():
    r = report_mapping.parse("178.157.151.63 => rostelecom-led5 (178.157.150.0/23)")
    assert r["ok"] and r["cluster"] == "rostelecom-led5"
    assert r["prefix"] == "178.157.150.0/23"
    assert r["local_gcc"] is True


def test_parse_non_local():
    r = report_mapping.parse("104.28.198.248 => pnpara-aq (104.28.198.0/24)")
    assert r["ok"] and r["cluster"] == "pnpara-aq"
    assert r["local_gcc"] is False


def test_parse_bad():
    assert report_mapping.parse("")["ok"] is False
    assert report_mapping.parse("мусор")["ok"] is False
