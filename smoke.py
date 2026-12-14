"""Invoked only by package_release.py inside a temporary extracted Windows build."""
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

root=Path.cwd()
if not root.parent.name.startswith("gym route smoke ") or Path.home()!=root.parent:
    raise RuntimeError("Use package_release.py --smoke for isolated profiles")

import app
import route
import vision
import leadscan

assert Path(app.__file__).parent==root
assert route.HOME.parent==root.parent and route.LEGACY_HOME.parent==root.parent
phase=sys.argv[1]
errors=[]
completed=[]


class OfflineOverlay(app.Overlay):
    def __init__(self):
        super().__init__(online=False)
        self.setAttribute(app.Qt.WA_DontShowOnScreen,True)
        app.QTimer.singleShot(0,self.check)

    def check(self):
        try:
            self.set_animations(False)
            if phase=="save":
                self.set_dual(True)
                assert len(self.available)==5
                for mode in self.available:
                    self.left.choose_mode(mode)
                    self.left.forward()
                    self.left.toggle_fold()
                    assert self.left.mini.text()
                    self.left.toggle_fold()
                self.left.choose_mode("Default")
                self.left.go(self.left.find("Violet"))
                self.left.set_opponent(0,[app.QApplication.primaryScreen().name(),0,0,180,28])
                scan=self.left.lead_scan
                for _ in range(2):
                    scan.observe((leadscan.identify("Pelipper Lv. 80",scan.names),))
                self.left.show_lead()
                assert scan.line is not None and "✓" in self.left.lead_labels[scan.line].text()
                self.left.clear_opponents()
                self.left.choose_mode(route.PILLARS)
                self.right.choose_mode(route.LUCKY)
                self.left.go(4)
                self.right.go(22)
                assert self.grab().width()>0
                vision.recognize((bytes(120*30*3),120,30,360),["Castelia"])
            else:
                assert self.dual
                assert [(p.mode,p.i) for p in self.panels]==[(route.PILLARS,4),(route.LUCKY,22)]
                for panel in self.panels:
                    panel.backward()
                    assert not panel.setup
            assert not self.save_error
            completed.append(True)
        except Exception as error:
            errors.append(error)
        finally:
            self.close()
            app.QApplication.quit()


with patch.object(app,"Overlay",OfflineOverlay), patch.object(route,"urlopen") as net, \
        patch.object(app,"capture_frame") as grab, patch.object(OfflineOverlay,"register_keys") as keys:
    try:
        runpy.run_path("launch.py",run_name="__main__")
    except SystemExit as exc:
        assert exc.code==0
    net.assert_not_called()
    grab.assert_not_called()
    keys.assert_not_called()
if errors:
    raise errors[0]
assert completed
print("Windows packaged launch.py",phase,"passed",app.VERSION,"in a clean path with spaces")
