"""Portable launcher with visible diagnostics if a file is missing."""
import ctypes
import os
import sys
try:
    from app import main
    raise SystemExit(main())
except Exception as error:
    if os.name!="nt":
        raise
    if isinstance(error,(ImportError,FileNotFoundError)):
        hint="A component is missing. Restore the complete ZIP in a new folder."
    elif isinstance(error,PermissionError):
        hint="Check write access to your home folder and read access to the application."
    elif isinstance(error,RuntimeError):
        hint=str(error)[:240]
    else:
        hint=f"Startup failed ({type(error).__name__}). Run Runtime\\python.exe app.py for details."
    ctypes.windll.user32.MessageBoxW(None,hint,"gym-route-ovl could not start",16)
    sys.exit(1)
