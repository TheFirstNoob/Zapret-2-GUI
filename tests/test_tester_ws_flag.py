"""Tester must pass youtube_ws_segment into the built engine args."""
from pathlib import Path

from core import tester


def test_run_profile_passes_ws_flag(tmp_path, monkeypatch):
    root = tmp_path
    (root / "bin").mkdir()
    (root / "bin" / "winws2.exe").write_bytes(b"")
    (root / "presets").mkdir()
    (root / "presets" / "default.txt").write_text("--wf-tcp-out\n443\n",
                                                  encoding="utf-8")
    (root / "lua").mkdir()
    (root / "blobs").mkdir()
    seen = {}

    def fake_build(*args, **kwargs):
        seen.update(kwargs)
        return ["--wf-tcp-out", "443"]

    monkeypatch.setattr(tester, "build_args_from_preset", fake_build)
    monkeypatch.setattr(tester, "launch_winws2",
                        lambda *a, **k: (True, None))
    monkeypatch.setattr(tester.tester_proc, "wait_windivert_free",
                        lambda: None)

    obj = tester.Zapret2Tester(root)
    assert obj._run_profile("default", youtube_ws_segment=True)
    assert seen["youtube_ws_segment"] is True
