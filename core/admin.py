from __future__ import annotations

import ctypes
from ctypes import wintypes
import subprocess
import sys


_shell32 = ctypes.WinDLL("shell32", use_last_error=False)
_shell32.IsUserAnAdmin.restype = wintypes.BOOL

def is_admin() -> bool:
    try:
        return _shell32.IsUserAnAdmin() != 0
    except (AttributeError, OSError):
        return False


def relaunch_as_admin() -> bool:
    if is_admin():
        return True
    try:
        # Windows command-line quoting, а не «пробел -> кавычки»: аргумент
        # с кавычкой/пустой аргумент иначе развалится на CommandLineToArgvW.
        params = subprocess.list2cmdline(sys.argv)
        # ShellExecuteW возвращает код ошибки (<32) при отказе в UAC -
        # без проверки «Нет» в диалоге выглядело бы как успешный запуск.
        ret = _shell32.ShellExecuteW(
            None, "runas", sys.executable, params, None, 1
        )
        # HINSTANCE-успех > 32; c_void_p может вернуть None на отказе.
        if int(ret or 0) <= 32:
            ctypes.windll.user32.MessageBoxW(
                0,
                "Запуск отменён: не выданы права администратора.\n"
                "Zapret 2 требует права администратора для работы WinDivert.",
                "Zapret2 - требуются права администратора", 0x30)
            return False
        return True
    except (AttributeError, OSError):
        return False


# ── Хелперы привилегий ──
# Загрузке драйвера WinDivert нужен включённый SeLoadDriverPrivilege в токене.
# У UAC-elevated Python он часто выключен - включаем до запуска winws2.

SE_PRIVILEGE_ENABLED = 0x00000002
TOKEN_QUERY = 0x0008
TOKEN_ADJUST_PRIVILEGES = 0x0020
_TOKEN_PRIVILEGES_CLASS = 3  # TokenPrivileges


class _LUID(ctypes.Structure):
    _fields_ = [("LowPart", ctypes.c_ulong), ("HighPart", ctypes.c_long)]


class _LUID_AND_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("Luid", _LUID), ("Attributes", ctypes.c_ulong)]


class _TOKEN_PRIVILEGES(ctypes.Structure):
    _fields_ = [("PrivilegeCount", ctypes.c_ulong), ("Privileges", _LUID_AND_ATTRIBUTES * 1)]


# ── Фикс обрезки 64-битных HANDLE в ctypes ──
# ctypes.windll по умолчанию берёт c_int (32 бита) для возвратов и параметров.
# HANDLE на x64 - 64 бита → restype/argtypes задаются явно.
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=False)
_advapi32 = ctypes.WinDLL("advapi32", use_last_error=False)

_kernel32.GetCurrentProcess.restype = wintypes.HANDLE
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL

_kernel32.SetLastError.argtypes = [ctypes.c_ulong]
_kernel32.SetLastError.restype = None

_kernel32.GetLastError.restype = ctypes.c_ulong

_advapi32.OpenProcessToken.restype = wintypes.BOOL
_advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, ctypes.c_ulong, ctypes.POINTER(wintypes.HANDLE)]

_advapi32.LookupPrivilegeValueW.restype = wintypes.BOOL
_advapi32.LookupPrivilegeValueW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.POINTER(_LUID)]

_advapi32.AdjustTokenPrivileges.restype = wintypes.BOOL
_advapi32.AdjustTokenPrivileges.argtypes = [
    wintypes.HANDLE, wintypes.BOOL, ctypes.c_void_p, ctypes.c_ulong,
    ctypes.c_void_p, ctypes.c_void_p,
]

_advapi32.GetTokenInformation.restype = wintypes.BOOL
_advapi32.GetTokenInformation.argtypes = [
    wintypes.HANDLE, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong,
    ctypes.POINTER(ctypes.c_ulong),
]
_advapi32.LookupPrivilegeNameW.restype = wintypes.BOOL
_advapi32.LookupPrivilegeNameW.argtypes = [
    wintypes.LPCWSTR, ctypes.POINTER(_LUID), wintypes.LPWSTR,
    ctypes.POINTER(ctypes.c_ulong),
]

_shell32.ShellExecuteW.restype = wintypes.HINSTANCE
_shell32.ShellExecuteW.argtypes = [
    wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR,
    wintypes.LPCWSTR, ctypes.c_int,
]


def _close_handle(handle) -> None:
    if handle:
        _kernel32.CloseHandle(handle)


def _lookup_privilege_luid(name: str) -> _LUID:
    luid = _LUID()
    if not _advapi32.LookupPrivilegeValueW(None, name, ctypes.byref(luid)):
        raise ctypes.WinError()
    return luid


def enable_privilege(name: str) -> bool:
    token = wintypes.HANDLE()
    try:
        process = _kernel32.GetCurrentProcess()
        _kernel32.SetLastError(0)
        if not _advapi32.OpenProcessToken(
                process, TOKEN_ADJUST_PRIVILEGES | TOKEN_QUERY,
                ctypes.byref(token)):
            print(f"[privilege] OpenProcessToken failed: {_kernel32.GetLastError()}")
            return False

        luid = _lookup_privilege_luid(name)
        tp = _TOKEN_PRIVILEGES()
        tp.PrivilegeCount = 1
        tp.Privileges[0].Luid = luid
        tp.Privileges[0].Attributes = SE_PRIVILEGE_ENABLED

        _kernel32.SetLastError(0)
        ret = _advapi32.AdjustTokenPrivileges(
            token, False, ctypes.byref(tp), ctypes.sizeof(tp), None, None)
        last_err = _kernel32.GetLastError()
        print(f"[privilege] AdjustTokenPrivileges ret={ret}, last_err={last_err}")
        # AdjustTokenPrivileges возвращает TRUE и при частичном назначении;
        # успех - только TRUE + ERROR_SUCCESS.
        return bool(ret) and last_err == 0
    except Exception as e:
        print(f"[privilege] exception: {e}")
        return False
    finally:
        _close_handle(token)

def get_enabled_privileges() -> list[str]:
    token = wintypes.HANDLE()
    try:
        process = _kernel32.GetCurrentProcess()
        if not _advapi32.OpenProcessToken(
                process, TOKEN_QUERY, ctypes.byref(token)):
            return []

        size = ctypes.c_ulong(0)
        _advapi32.GetTokenInformation(
            token, _TOKEN_PRIVILEGES_CLASS, None, 0, ctypes.byref(size))
        if size.value == 0:
            return []
        buf = (ctypes.c_byte * size.value)()
        if not _advapi32.GetTokenInformation(
                token, _TOKEN_PRIVILEGES_CLASS, ctypes.byref(buf), size,
                ctypes.byref(size)):
            return []

        count = ctypes.cast(buf, ctypes.POINTER(ctypes.c_ulong)).contents.value
        enabled = []
        offset = ctypes.sizeof(ctypes.c_ulong)
        luid_size = ctypes.sizeof(_LUID)
        for _ in range(count):
            luid_ptr = ctypes.cast(ctypes.byref(buf, offset),
                                   ctypes.POINTER(_LUID))
            attr_ptr = ctypes.cast(ctypes.byref(buf, offset + luid_size),
                                   ctypes.POINTER(ctypes.c_ulong))
            if attr_ptr.contents.value & SE_PRIVILEGE_ENABLED:
                name_buf = ctypes.create_unicode_buffer(256)
                name_len = ctypes.c_ulong(256)
                if _advapi32.LookupPrivilegeNameW(
                        None, luid_ptr, name_buf, ctypes.byref(name_len)):
                    enabled.append(name_buf.value)
            offset += luid_size + ctypes.sizeof(ctypes.c_ulong)
        return enabled
    except Exception:
        return []
    finally:
        _close_handle(token)
