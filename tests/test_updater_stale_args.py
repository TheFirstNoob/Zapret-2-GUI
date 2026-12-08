"""Service args staleness: compare stored @conf tokens with freshly built args."""
from core import updater as up


def test_service_args_stale_reads_conf(tmp_path):
    conf = tmp_path / "service_run.conf"
    conf.write_text("--wf-tcp-out\n443\n--lua-init=@lua/x.lua\n", encoding="utf-8")
    stored = f'"C:\\App\\winws2.exe" "@{conf}"'
    fresh = ["--wf-tcp-out", "443", "--lua-init=@lua/x.lua"]
    assert up.service_args_stale(stored, fresh) is False


def test_service_args_stale_detects_change(tmp_path):
    conf = tmp_path / "service_run.conf"
    conf.write_text("--wf-tcp-out\n443\n", encoding="utf-8")
    stored = f'"C:\\App\\winws2.exe" "@{conf}"'
    assert up.service_args_stale(stored, ["--wf-tcp-out", "80"]) is True


def test_service_args_stale_missing_conf_is_not_stale(tmp_path):
    stored = f'"C:\\App\\winws2.exe" "@{tmp_path / "missing.conf"}"'
    assert up.service_args_stale(stored, ["--a"]) is False
