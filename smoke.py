"""Invoked only by package_release.py inside a temporary extracted Windows build."""
from pathlib import Path
import runpy
import sys
from time import perf_counter
from unittest.mock import patch

root=Path.cwd()
if not root.parent.name.startswith("gym route smoke ") or Path.home()!=root.parent:
    raise RuntimeError("Use package_release.py --smoke for isolated profiles")

import app
import route
from statistics import median

assert Path(app.__file__).parent==root
assert route.HOME.parent==root.parent and route.LEGACY_HOME.parent==root.parent
phase=sys.argv[1]
errors=[]
completed=[]


def label_frame(text):
    image=app.QImage(390,40,app.QImage.Format_RGB888)
    image.fill(app.QColor("#141921"))
    painter=app.QPainter(image)
    painter.setPen(app.QColor("white"))
    painter.setFont(app.font(20,600))
    painter.drawText(5,28,text)
    painter.end()
    return bytes(image.constBits()),image.width(),image.height(),image.bytesPerLine()


def check_tracking(panel):
    # Drive the packaged capture-to-UI path using only in-memory test frames.
    screen=app.QApplication.primaryScreen().name()
    panel.finish_select([screen,0,0,390,40])
    panel.go(0,starting=True)
    for location,expected in [("Olivine City CITY",0),("Goldenrod City CITY",1),
                              ("Goldenrod City INSIDE",1)]:
        pixels=label_frame(location+" · CH 4")
        with patch.object(panel,"frame",return_value=pixels):
            for _ in range(2):
                panel.capture()
                panel.read.result(timeout=12)
                panel.poll()
        assert panel.i==expected and panel.detector.last==location.split()[0],panel.scan_note
    print("Outdoor Olivine to Goldenrod and indoor handoff passed")
    panel.set_opponent_area([screen,0,50,390,40])
    frames={0:label_frame("Violet City INSIDE · CH 4"),
            50:label_frame("Pelipper Lv. 80     Venusaur Lv. 78")}
    timings=[]
    with patch.object(panel,"frame",side_effect=lambda box:frames[box[2]]) as capture:
        for expected in ("Goldenrod","Violet","Violet","Violet"):
            started=perf_counter()
            panel.capture()
            panel.read.result(timeout=12)
            panel.poll()
            timings.append((perf_counter()-started)*1000)
            assert panel.stops[panel.i]["name"]==expected, "City tracking failed"
        assert capture.call_count==8
    line=panel.lead_scan.line
    assert line is not None and "✓" in panel.lead_labels[line].text(), "Lead tracking failed"
    print(f"City + lead OCR passed, first {timings[0]:.1f} ms, warm median {median(timings[1:]):.1f} ms")
    with patch.object(panel,"frame",side_effect=lambda box:frames[box[2]]):
        def replay():
            for _ in range(2):
                panel.capture()
                panel.read.result(timeout=12)
                panel.poll()

        frames[0]=label_frame("Olivine City CH 4")
        replay()
        assert panel.detector.last=="Olivine" and panel.stops[panel.i]["name"]=="Violet"
        frames[0]=label_frame("Blackthorn CityCH 4")
        replay()
        assert panel.stops[panel.i]["name"]=="Blackthorn"
        panel.choose_mode(route.PDF_MODE)
        panel.go(panel.find("Pewter"))
        frames[0]=label_frame("Pewter City CH 4")
        frames[50]=label_frame("Onix Lv. 80     Golem Lv. 78")
        replay()
        assert panel.lead_scan.watching and panel.lead_scan.line is None
        frames[50]=label_frame("Toxicroak Lv. 80     Golem Lv. 78")
        replay()
        line=panel.lead_scan.line
        assert line is not None and "Turn 2 vs. Toxicroak" in panel.lead_labels[line].text()
        assert panel.lead_scan.locked
        print("Harbour heal, outdoor skip and automatic Pewter follow-up passed")
    panel.clear_opponents()
    panel.clear_box()


def check_two_columns(window):
    screen=app.QApplication.primaryScreen().name()
    left,right=window.panels
    frames={0:label_frame("Fortree City CH 4"),
            50:label_frame("Altaria Lv. 80     Onix Lv. 78"),
            100:label_frame("Petalburg City CH 4"),
            150:label_frame("Chansey Lv. 80     Golem Lv. 78")}
    def inspect(menu,*args):
        labels=[a.text() for a in menu.actions()]
        assert labels[0]=="Two columns" and "Starting items / restart" not in labels
        assert "Opponent leads" in labels and "City tracking" in labels
        assert labels[-1]==f"{app.APP_NAME} v{app.VERSION}"
    for panel,mode,y in [(left,route.LUCKY,0),(right,route.PILLARS,100)]:
        panel.choose_mode(mode)
        panel.go(panel.find("Rustboro"))
        with patch.object(app.Menu,"exec",new=inspect):
            panel.menu()
        assert app.VERSION in panel.brand.toolTip()
        assert panel.select_leads.isVisibleTo(window)
        panel.finish_select([screen,0,y,390,40])
        panel.set_opponent_area([screen,0,y+50,390,40])
    assert right.lead_status.text()=="No lead rule"
    timings=[]
    def read(panel,box):
        return frames[box[2]]
    with patch.object(app.RoutePanel,"frame",new=read):
        for i in range(4):
            started=perf_counter()
            window.capture()
            for panel in window.panels:
                panel.read.result(timeout=12)
            window.poll()
            if i>=2:
                timings.append((perf_counter()-started)*1000)
    assert (left.detector.last,right.detector.last)==("Fortree","Petalburg")
    assert left.i==left.find("Fortree") and right.i==right.find("Petalburg")
    assert "Altaria" in left.lead_status.text() and "Chansey" in right.lead_status.text()
    print(f"Both menus and four OCR areas passed, warm median {median(timings):.1f} ms")


class OfflineOverlay(app.Overlay):
    def __init__(self):
        super().__init__(online=False)
        self.setAttribute(app.Qt.WA_DontShowOnScreen,True)
        app.QTimer.singleShot(0,self.check)

    def check(self):
        try:
            self.set_animations(False)
            if phase=="save":
                # Measure before any widget snapshots can warm Qt's font cache.
                for action,index in (("Start",0),("Next fight",1)):
                    started=perf_counter()
                    self.left.next.click()
                    print(f"Cold launch {action} handler {(perf_counter()-started)*1000:.1f} ms")
                    assert not self.left.setup and self.left.i==index
                check_tracking(self.left)
                self.left.show_setup()
                supplies=self.left.scroll.widget().findChildren(app.SupplyCheck)
                assert {c.text() for c in supplies}=={"Ice Heal","Paralyze Heal"}
                supplies[0].click()
                assert supplies[0].isChecked()
                self.set_dual(True)
                check_two_columns(self)
                self.left.go(self.left.find("Driftveil"))
                assert "Optional" not in self.left.scroll.widget().findChild(app.Banner).detail
                self.left.toggle_fold()
                assert "★" in self.left.mini_city.text()
                self.left.toggle_fold()
                assert route.RECKLESS in self.available and len(self.available)==6
                self.left.choose_mode("Default")
                castelia=self.left.find("Castelia")
                stop=self.left.stops[castelia]
                with patch.dict(stop,lines=[stop["lines"][0],"NOTE (2.8%): Use a potion"]):
                    self.left.go(castelia)
                    assert 1 not in self.left.lead_labels
                    assert any("Note (2.8%):</b> Use a potion" in x.text()
                               for x in self.left.scroll.widget().findChildren(app.QLabel))
                print("Uppercase Castelia reminder passed")
                for mode in self.available:
                    self.left.choose_mode(mode)
                    self.left.forward()
                    self.left.toggle_fold()
                    assert self.left.mini.text()
                    self.left.toggle_fold()
                self.left.choose_mode(route.RECKLESS)
                self.left.go(self.left.find("Oreburgh"))
                frames={0:label_frame("Oreburgh City CH 4"),
                        50:label_frame("Tyranitar Lv. 80     Excadrill Lv. 78")}
                with patch.object(self.left,"frame",side_effect=lambda box:frames[box[2]]):
                    for _ in range(2):
                        self.left.capture()
                        self.left.read.result(timeout=12)
                        self.left.poll()
                self.left.toggle_fold()
                assert "Assurance" in self.left.mini.text() and route.MATCH_OPENING not in self.left.mini.text()
                self.left.toggle_fold()
                print("Reckless Slash paired lead and compact solve passed")
                self.left.choose_mode(route.PILLARS)
                self.right.choose_mode(route.LUCKY)
                self.left.go(4)
                self.right.go(22)
                assert self.grab().width()>0
            else:
                assert self.dual
                assert [(p.mode,p.i) for p in self.panels]==[(route.PILLARS,4),(route.LUCKY,22)]
                assert [(p.box[2],p.opponents[0]["box"][2]) for p in self.panels]==[(0,50),(100,150)]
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
