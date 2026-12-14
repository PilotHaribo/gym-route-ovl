"""Run from source with Python 3.12 or the portable Windows interpreter."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
if sys.platform=="win32":
    qt = Path(sys.executable).parent/"PySide6"
    if qt.is_dir():
        os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"]=str(qt/"plugins"/"platforms")
        dlls=os.add_dll_directory(str(qt))
else:
    os.environ.setdefault("QT_QPA_PLATFORM","offscreen")

import app
import route


def check():
    print(sys.version, sys.platform, app.VERSION, "Qt scale",os.getenv("QT_SCALE_FACTOR","system"))
    with tempfile.TemporaryDirectory() as folder:
        app.HOME=route.HOME=Path(folder)/"profile"
        app.LEGACY_HOME=route.LEGACY_HOME=Path(folder)/"legacy"
        with patch.object(route,"urlopen") as net, patch.object(app.Overlay,"register_keys") as keys, \
                patch.object(app,"capture_frame") as grab:
            suite=unittest.defaultTestLoader.discover(str(ROOT))
            result=unittest.TextTestRunner(verbosity=2).run(suite)
            net.assert_not_called()
            keys.assert_not_called()
            grab.assert_not_called()
            return 0 if result.testsRun and result.wasSuccessful() else 1


if __name__=="__main__":
    raise SystemExit(check())
