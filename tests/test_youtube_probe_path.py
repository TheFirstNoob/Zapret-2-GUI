"""YouTube probe must escape apostrophes/wildcards in the PowerShell profile filter."""
from types import SimpleNamespace

from core import youtube_probe as yp


def _command(monkeypatch, profile):
    profile.mkdir(parents=True)
    calls = []
    monkeypatch.setattr(yp.subprocess, "run",
                        lambda cmd, **kw: calls.append(cmd) or SimpleNamespace())
    yp._kill_tree(None, profile)
    assert calls
    return calls[0][-1]


def test_kill_tree_escapes_profile_for_powershell(tmp_path, monkeypatch):
    command = _command(monkeypatch, tmp_path / "O'Brien" / "yt profile")
    assert "O''Brien" in command
    assert "*O'Brien*" not in command


def test_ps_like_escape_handles_all_wildcards():
    assert yp._ps_like_escape("a*b?c[d]") == "a[*]b[?]c[[]d[]]"


def test_kill_tree_escapes_brackets_for_powershell(tmp_path, monkeypatch):
    command = _command(monkeypatch, tmp_path / "a[b]" / "yt profile")
    assert "[[]b[]]" in command
    assert "*a[b]*" not in command
