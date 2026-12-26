"""Pure path hazards classification shared by main startup and diagnostics.

No UI, no logging, no filesystem writes. The callers decide whether to show a
message box, write an applog line, or return a diagnostics Check.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from core.utils import known_desktop_dir, short_path

PATH_OK_ASCII = "ok_ascii"
PATH_OK_SHORT83 = "ok_short83"
PATH_WARN_NONASCII_NO83 = "warn_nonascii_no83"

LOCATION_OK = "ok"
LOCATION_TEMP = "temp"
LOCATION_DESKTOP = "desktop"
LOCATION_DOWNLOADS = "downloads"
LOCATION_DOCUMENTS = "documents"


def install_path_status(root_dir: Path) -> str:
    """Classify an install path by its non-ASCII / 8.3 usability."""
    s = str(root_dir)
    if all(ord(c) < 128 for c in s):
        return PATH_OK_ASCII
    if str(short_path(root_dir)) != s:
        return PATH_OK_SHORT83
    return PATH_WARN_NONASCII_NO83


def launch_location_status(root_dir: Path) -> str:
    """Classify the launch location: temp (archive), desktop, downloads, documents."""
    s = str(root_dir)
    low = s.lower() + "\\"
    try:
        in_temp = root_dir.resolve().is_relative_to(
            Path(tempfile.gettempdir()).resolve())
    except OSError:
        in_temp = False
    if in_temp:
        return LOCATION_TEMP
    desktop = known_desktop_dir()
    if desktop and root_dir == desktop:
        return LOCATION_DESKTOP
    if "\\downloads\\" in low or low.rstrip("\\").endswith("\\downloads"):
        return LOCATION_DOWNLOADS
    if "\\documents\\" in low or low.rstrip("\\").endswith("\\documents"):
        return LOCATION_DOCUMENTS
    return LOCATION_OK
