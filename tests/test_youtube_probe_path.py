"""YouTube probe must escape apostrophes in the PowerShell profile filter."""
from types import SimpleNamespace

from core import youtube_probe as yp


def test_kill_tree_escapes_profile_for_powershell(tmp_path, monkeypatch):
    profile = tmp_path / "O'Brien" / "yt profile"
    profile.mkdir(parents=True)
    calls = []
    monkeypatch.setattr(yp.subprocess, "run",
                        lambda cmd, **kw: calls.append(cmd) or SimpleNamespace())
    yp._kill_tree(None, profile)
    assert calls
    command = calls[0][-1]
    assert "O''Brien" in command
    assert "*O'Brien*" not in command
