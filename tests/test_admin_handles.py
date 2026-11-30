"""admin.py: handle ownership and relaunch quoting."""
import ctypes
from ctypes import wintypes
from types import SimpleNamespace

from core import admin


def _handle_count() -> int:
    k = ctypes.WinDLL("kernel32", use_last_error=False)
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.GetProcessHandleCount.argtypes = [wintypes.HANDLE,
                                        ctypes.POINTER(ctypes.c_ulong)]
    k.GetProcessHandleCount.restype = wintypes.BOOL
    n = ctypes.c_ulong()
    k.GetProcessHandleCount(k.GetCurrentProcess(), ctypes.byref(n))
    return n.value


def test_get_enabled_privileges_does_not_leak_handles():
    for _ in range(3):
        admin.get_enabled_privileges()
    before = _handle_count()
    for _ in range(20):
        admin.get_enabled_privileges()
    assert _handle_count() - before <= 1


def test_relaunch_uses_windows_command_line_quoting(monkeypatch):
    seen = {}

    def fake_shell_exec(hwnd, verb, file, params, cwd, show):
        seen.update(verb=verb, file=file, params=params, show=show)
        return 42

    monkeypatch.setattr(admin, "is_admin", lambda: False)
    monkeypatch.setattr(admin, "_shell32",
                        SimpleNamespace(ShellExecuteW=fake_shell_exec))
    monkeypatch.setattr(admin.sys, "argv",
                        [r"C:\Program Files\Zapret 2\main.py", "--x", "a b"])
    assert admin.relaunch_as_admin() is True
    assert seen["verb"] == "runas"
    assert seen["params"].startswith('"C:\\Program Files\\Zapret 2\\main.py"')
    assert '"a b"' in seen["params"]
