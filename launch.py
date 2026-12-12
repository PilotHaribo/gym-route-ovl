"""Portable launcher with visible diagnostics if a file is missing."""
import ctypes
import os
import traceback
try:
    from app import main
    raise SystemExit(main())
except Exception:
    if os.name!="nt":
        raise
    ctypes.windll.user32.MessageBoxW(None,
        "Extract the full ZIP to a local folder before running the launcher.\n\n"
        +traceback.format_exc()[-1200:], "gym-route-ovl could not start", 16)
