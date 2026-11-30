"""Opt-in YouTube window experiments do not rewrite the stock profiles."""
from pathlib import Path

import pytest

from core.launcher import build_args_from_preset
from server import app_state

ROOT = Path(__file__).resolve().parents[1]
BASES = ("default", "default-alt")


@pytest.mark.parametrize("base", BASES)
@pytest.mark.parametrize("catchall", [False, True], ids=["targeted", "catchall"])
def test_youtube_ws_copies_add_only_a_media_profile(tmp_path, base, catchall):
    lists = tmp_path / "lists"
    lists.mkdir()
    (lists / "list-include-user.txt").write_text("unrelated.example\n", encoding="utf-8")
    (lists / "list-exclude-user.txt").write_text("skip.googlevideo.com\n", encoding="utf-8")
    (lists / "ipset-include-user.txt").write_text("192.0.2.0/24\n", encoding="utf-8")
    (tmp_path / "games.json").write_text('{"games": []}', encoding="utf-8")

    def build(name):
        return build_args_from_preset(
            tmp_path, ROOT / "lua", ROOT / "blobs", ROOT / "presets" / f"{name}.txt",
            windivert_dir=ROOT / "windivert", ipset_catchall=catchall,
            autohostlist=catchall, game_filter_mode="udp" if catchall else "off",
        )

    stock = build(base)
    trial = build(f"{base}-test-yt")
    extra_globals = [
        "--ipcache-hostname=1",
        "--wf-tcp-empty=1",
        "--wf-raw-filter=(!tcp or tcp.Syn or tcp.Rst or tcp.Fin or tcp.PayloadLength>0"
        " or (outbound and tcp.Ack and tcp.DstPort==443))",
        f"--lua-init=@{ROOT / 'lua'}\\wssize-compensate.lua",
    ]
    start = trial.index("--name=googlevideo-wssize-test")
    stop = trial.index("--new", start)
    assert all(trial.index(arg) < start for arg in extra_globals)
    assert [t for t in trial[:start] if t not in extra_globals] + trial[stop + 1:] == stock
    assert trial[start:stop] == [
        "--name=googlevideo-wssize-test",
        "--filter-tcp=443",
        "--hostlist-domains=googlevideo.com",
        "--hostlist-exclude",
        f"{lists}\\list-exclude-user.txt",
        "--payload=all",
        "--in-range=-s1",
        "--lua-desync=wssize_compensate",
        "--in-range=x",
        "--lua-desync=wssize:wsize=1:scale=1",
        "--out-range=-d10",
        "--payload=tls_client_hello",
        "--lua-desync=fake:blob=google_tls:tcp_ts=-1000:repeats=6",
        "--lua-desync=multisplit:pos=1,midsld:seqovl=681:seqovl_pattern=google_tls",
    ]
    assert (ROOT / "lua" / "wssize-compensate.lua").is_file()


def test_youtube_ws_copies_are_visible_in_ui(monkeypatch):
    monkeypatch.setattr(app_state, "get_root_dir", lambda: ROOT)
    assert {f"{base}-test-yt" for base in BASES} <= set(app_state.ui_presets())
