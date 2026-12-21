"""Offline release checks. No desktop reads, game input, hotkeys or network."""
import copy
import json
import unittest
from concurrent.futures import Future
from unittest.mock import patch

from PySide6.QtCore import QEvent, QRect, Qt
from PySide6.QtGui import QKeyEvent
from shiboken6 import isValid
import app
import route
from test_columns import WindowCase


def snapshot():
    return json.loads((route.ROOT/"snapshot.json").read_text(encoding="utf-8"))


def document():
    pieces = ["<html><style>.a{color:#e06666}.b{color:#8e7cc3}</style>",
              "<h1>Starry Dance Route</h1>"]
    region = None
    for i, stop in enumerate(snapshot()["routes"]["Default"], 1):
        if stop["region"] != region:
            region = stop["region"]
            pieces.append(f"<h2>{region}</h2>")
        pieces.append(f'<p>{i}. {stop["name"]}</p>')
        pieces.append('<p><span class="a">Eruption</span> + <span class="b">Assurance</span></p>')
    return "".join(pieces)+"</html>"


class DataTests(unittest.TestCase):
    def test_live_supplies_and_item_swaps_are_rebuilt(self):
        data=route.validate(snapshot())
        stop=data["routes"]["Default"][2]
        self.assertEqual(stop["after_items"],{"Blastoise":"Choice Specs"})
        stop["lines"]=["Blizzard + Water Spout","Vs. Pelipper: Use X Attack.","[Leppa on Water Spout]"]
        stop["before"]=["Typhlosion to Choice Scarf"]
        current=route.validate(data)["routes"]["Default"][2]
        self.assertEqual(current["consumables"],["X Attack","Leppa Berry"])
        self.assertNotIn("after_items",current)
        self.assertEqual(current["before_items"],{"Typhlosion":"Choice Scarf"})

    def test_cache_normalization(self):
        data = snapshot()
        del data["routes"]["Default"][0]["star"]
        data["routes"]["Speedrun"] = []
        original = copy.deepcopy(data)
        checked = route.validate(data)
        self.assertEqual(original, data)
        self.assertFalse(checked["routes"]["Default"][0]["star"])
        for field, value in [("lines","abc"), ("before",2), ("leads",[3,4]),
                             ("note",None), ("star","yes"), ("optional",1),
                             ("name","Unknown"), ("region","Unknown"), ("lines",[" "])]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                bad = snapshot()
                bad["routes"]["Default"][0][field] = value
                route.validate(bad)
        for t in (True, -1, float("nan"), float("inf"), 10**80):
            with self.subTest(t=t), self.assertRaises(ValueError):
                route.validate(dict(snapshot(), at=t))

    def test_markup(self):
        good = document()
        self.assertEqual(len(route.parse(good)["routes"]["Default"]),31)
        fake = "<html><p>Default Route</p>" + "".join(
            f"<p>{region}</p>"+"".join(f"<p>{n+1}. Unknown{n}</p><p>move</p>"
                for n in range(i*3,i*3+3)) for i,region in enumerate(sorted(route.REGIONS)))+"</html>"
        for i,bad in enumerate([good[:-8],good.replace("2. Goldenrod","7. Goldenrod"),
                good.replace("#e06666","#eeeeee"), good.replace("Olivine","Unknown"),
                good.replace("<p>","<div>").replace("</p>","</div>"),fake,
                good.replace("Kanto","Other Region"), good.replace("1. Olivine","1. Olivine",1).replace("31. Nacrene","New section")]):
            with self.subTest(i=i), self.assertRaises(ValueError):
                route.parse(bad)

    def test_colored_followups(self):
        pair = '<p><span class="a">Eruption</span> + <span class="b">Hyper Voice</span></p>'
        extra = pair.replace("Eruption","then Eruption") + "<p>Vs. Nidoqueen (Real):</p>" + pair*2
        updated = document().replace("<p>2. Goldenrod", extra+"<p>2. Goldenrod")
        first = route.parse(updated)["routes"]["Default"][0]
        self.assertEqual(len(first["lines"]),5)
        self.assertEqual(first["lines"][1],"then Eruption + Hyper Voice")

    def test_labels(self):
        towns = list(dict.fromkeys(map(route.city,snapshot()["routes"]["Default"])))
        valid = {"Violet City":"Violet","Vermillion City":"Vermilion",
                 "12:04 | Castelia City Gym":"Castelia","Stratos City":"Castelia",
                 "Ebenholz City":"Blackthorn","B1ackthorn City":"Blackthorn",
                 "Olivine":"Olivine","Saffronia":"Saffron","GoIdenrod City":"Goldenrod"}
        invalid = ["The violet flower","Vermilion City / Olivine City",
                   "Olivine City and Misty", "Visit Castelia now", "", "City Gym",
                   "Mossdeep City", "Striaton City + Castelia City", "Violet flower",
                   "Fuchsia City / Mossdeep City","???", "New Violet"]
        for order in (towns,towns[::-1]):
            missed = [s for s,v in valid.items() if route.identify(s,order)!=v]
            false = [s for s in invalid if route.identify(s,order)]
            print(f"OCR labels: {len(missed)}/{len(valid)} missed, {len(false)}/{len(invalid)} false")
            self.assertEqual((missed,false),([],[]))
        d = route.Detector()
        for label in ["Violet",None,"Violet","Azalea"]:
            self.assertIsNone(d.observe(label))
        self.assertEqual(d.observe("Azalea"),"Azalea")

    def test_city_hud_suffixes(self):
        self.assertEqual(route.identify("Blackthom City",["Blackthorn"]),"Blackthorn")
        self.assertIsNone(route.identify("Blackthom City",["Violet"]))
        towns=list(dict.fromkeys(map(route.city,snapshot()["routes"]["Default"])))
        for label in ("Violet City INSIDE · CH 4","Violet City INSIDE -CH4",
                      "Violet City INSIDE","Violet City !NSIDE - CH4",
                      "Violet City INS","Violet City INSIDE - CH",
                      "Violet City · CH 4","Violet City CH4","Violet City INSIDE - Cl",
                      "Violet CityCH 4","Violet City~ CH 4","Violet CityCH4"):
            with self.subTest(label=label):
                self.assertEqual(route.identify(label,towns),"Violet")
        for town in towns:
            for suffix in (" INSIDE · CH 4"," · CH 1"," CITY · CH 4"," CITY","CITY - CH4"):
                self.assertEqual(route.identify(town+" City"+suffix,towns),town)
        self.assertEqual(route.identify("Ebenholz City INSIDE - CH2",towns),"Blackthorn")
        for invalid in ("Violet City INSIDE Olivine City", "Visit Violet City INSIDE - CH 4",
                        "Violet City inside the gym", "Violet City INSIDE - CH 4 / Olivine",
                        "Violet City and Castelia City CH4", "INSIDE · CH 4", "Violet City CHALLENGE",
                        "Mossdeep City INSIDE · CH 4", "The violet flower INSIDE - CH4"):
            self.assertIsNone(route.identify(invalid,towns),invalid)

    def test_outdoor_area_marker(self):
        towns=["Olivine","Goldenrod","Lavaridge","Cinnabar","Blackthorn"]
        for label,expected in [
                ("Olivine City CITY · CH 4","Olivine"),
                ("Olivine City <ITV- cH 4","Olivine"),
                ("Goldenrod City City - cH4","Goldenrod"),
                ("Goldenrod City ClTY · CH 12","Goldenrod"),
                ("Goldenrod City CITY - CH","Goldenrod"),
                ("Goldenrod City CIT","Goldenrod"),
                ("Goldenrod CityCITYCH4","Goldenrod"),
                ("Lavaridge Town CITY · CH 1","Lavaridge"),
                ("Lavaridge Town VILLAGE · CH 4","Lavaridge"),
                ("Lavaridge Town VILLAGE - C","Lavaridge"),
                ("Lavaridge Town VILL","Lavaridge"),
                ("Goldenrod CityVILLAGE CH4","Goldenrod"),
                ("Cinnabar Island CITY · CH 2","Cinnabar"),
                ("Ebenholz City CITY · CH 2","Blackthorn")]:
            self.assertEqual(route.identify(label,towns),expected,label)
        for invalid in ("Visit Olivine City CITY - CH 4","Goldenrod City CITY limits",
                        "Goldenrod City VILLAGE Olivine","Visit Goldenrod City VILLAGE",
                        "VILLAGE · CH 4","Lavaridge Town VILLAGER","Olivine City VILLAGE - CHAT",
                        "Goldenrod City CITY Olivine City","Goldenrod City CITY - CH 4 / Olivine",
                        "Goldenrod City CITY CITY","CITY CH4","Violet City CITY CH4",
                        "Goldenrod City CITYHALL","Goldenrod City CITY - CHAT"):
            self.assertIsNone(route.identify(invalid,towns),invalid)

    def test_heal_and_skip_window(self):
        stops = snapshot()["routes"]["Default"]
        for town in ("Olivine","Vermilion","Fuchsia","Cianwood",None):
            self.assertEqual(route.destination(stops,5,town),5)
        self.assertEqual(route.destination(stops,5,"Saffron"),6)
        self.assertEqual(route.destination(stops,5,"Celadon"),7)
        self.assertEqual(route.destination(stops,8,"Vermilion"),8)
        self.assertEqual(route.destination(stops,8,"Cinnabar"),9)
        self.assertEqual(route.destination(stops,8,"Vermilion",route.PILLARS),10)
        rerouted=stops[:9]+stops[10:]
        self.assertEqual(route.destination(rerouted,8,"Vermilion"),9)
        self.assertEqual(route.destination(stops,9,"Vermilion"),10)
        self.assertEqual(route.destination(stops,21,"Striaton"),22)
        self.assertEqual(route.destination(stops,21,"Opelucid"),25)
        self.assertEqual(route.destination(stops,23,"Striaton"),23)
        self.assertEqual(route.destination(stops,30,"Olivine"),30)


def key(widget, code):
    for event in (QEvent.KeyPress,QEvent.KeyRelease):
        if not isValid(widget):  # A preview click replaces the scroll body.
            widget=app.QApplication.focusWidget()
            if not widget:
                return
        app.QApplication.sendEvent(widget,QKeyEvent(event,code,Qt.NoModifier))


def reading(p, town):
    p.read_epoch = p.epoch
    p.read = Future()
    p.read.set_result(app.ScanResult(city=(town,"synthetic")))
    p.poll()


class RegressionTests(WindowCase):
    def test_reminder_format_and_boundaries(self):
        for prefix in ("Note:", "NOTE:", "note:", "nOtE:"):
            text=app.reminder(prefix+" HP < 50% & low PP").text()
            self.assertIn(f"color:{app.GOLD}'>Note:</b> HP &lt; 50% &amp; low PP",text)
        before=app.reminder("[NOTE (5.4%): Check burn]",before=True).text()
        self.assertIn("Before",before)
        self.assertIn("Note (5.4%):</b> Check burn",before)
        for line in ("Noteworthy", "Notebook", "Vs. Note: Switch", "Water Spout + Blizzard"):
            self.assertFalse(app.is_reminder(line))
        for line in ("[Heal #4]", "RNG: Check HP", "Blastoise to Choice Specs", "  NOTE: Heal"):
            self.assertTrue(app.is_reminder(line))

    def test_notes_across_routes_and_columns(self):
        self.assertEqual(set(self.left.modes()),set(app.TITLES))
        for n,mode in enumerate(self.left.modes()):
            p=self.window.panels[n%2]
            p.choose_mode(mode)
            index=p.find("Castelia") if mode=="Default" else p.start_index
            stop=p.stops[index]
            lines=[stop["lines"][0],"NOTE (2.8%): If Blastoise hurt, potion after battle",
                   "Note: Second reminder","nOtE: Third reminder"]
            with self.subTest(mode=mode),patch.dict(stop,lines=lines,solves=()):
                p.go(index)
                self.assertFalse(p.lead_labels)
                p.toggle_fold()
                self.assertTrue(p.details.isVisibleTo(self.window))
                self.assertNotIn("potion",p.mini.text())
                p.details.click()
                self.assertFalse(p.fold)
                reminders=[x.text() for x in p.scroll.widget().findChildren(app.QLabel)
                           if "#322b26" in x.parentWidget().styleSheet()]
                self.assertEqual(len(reminders),3)
                self.assertIn("Note (2.8%):</b> If Blastoise hurt, potion after battle",reminders[0])
                self.assertIn("Note:</b> Second reminder",reminders[1])
                self.assertIn("Note:</b> Third reminder",reminders[2])

    def test_settings(self):
        bad = dict(positions=None,second_panel=dict(positions=3,look=4),pos=[7],
                   alpha="bad",mode=[],look="two",box=["x"],smart=False,two_columns=True)
        route.save(self.home/"settings.json", bad)
        w = self.open_window()
        self.assertFalse(w.left.enabled)
        self.assertFalse(w.left.cfg["smart"])  # Kept for older builds only.
        self.assertEqual([p.look for p in w.panels],[2,4])
        self.assertEqual(w.windowOpacity(),1)
        route.save(self.home/"settings.json",dict(alpha=-2,look=999,pos=[90000,-40]))
        w = self.open_window()
        self.assertAlmostEqual(w.windowOpacity(),.6,places=2)
        self.assertEqual(w.left.look,5)
        self.assertTrue(w.screen_area().contains(w.pos()))

    def test_bad_cache(self):
        bad = snapshot()
        bad["routes"]["Default"][0]["lines"]="bad"
        route.save(self.home/"route.json",bad)
        self.assertEqual(route.load(),route.validate(snapshot()))

    def test_removed(self):
        w = self.window
        self.left.go(4)
        self.right.go(23)
        old = copy.deepcopy(w.data)
        new = copy.deepcopy(old)
        new["routes"]["Default"].pop(4)
        previous = (self.home/"settings.json").read_bytes()
        for _ in range(2):
            w.apply_download(new)
            self.assertEqual(w.data,old)
            self.assertEqual((self.left.i,self.right.i),(4,23))
            self.assertEqual((self.home/"settings.json").read_bytes(),previous)
            self.assertFalse((self.home/"route.json").exists())
            self.assertIn("review",w.status.lower())
        w.apply_download(new,{"Left":"Goldenrod"})
        self.assertEqual((self.left.i,self.right.i),(1,22))
        restored = self.open_window()
        self.assertEqual([p.stops[p.i]["name"] for p in restored.panels],["Goldenrod","Striaton Grass"])

    def test_hidden_and_switched(self):
        w = self.window
        self.right.go(4)
        w.set_dual(False)
        new = copy.deepcopy(w.data)
        new["routes"]["Default"].pop(4)
        w.apply_download(new)
        self.assertEqual(self.right.i,4)
        w.set_dual(True)
        self.right.choose_mode(route.STANDARD)
        w.fetch = Future()
        w.fetch.set_result(new)
        w.poll()
        self.assertEqual(len(w.data["routes"]["Default"]),31)
        self.assertEqual(self.right.positions["Default"],"Blackthorn")
        w.defer_update()
        self.assertIsNone(w.pending)

    def test_write_failure(self):
        w = self.window
        self.left.go(4)
        new = copy.deepcopy(w.data)
        new["routes"]["Default"].reverse()
        with patch.object(app,"save",side_effect=OSError):
            w.apply_download(new)
            self.assertEqual(self.left.i,4)
            self.assertNotEqual(w.data,new)
            self.assertNotIn("Live",w.status)
            self.right.choose_mode(route.LUCKY)
            self.assertTrue(w.save_error)

    def test_manual(self):
        p = self.left
        p.forward()
        p.enabled = True
        p.read_epoch = p.epoch
        p.read = Future()
        p.go(3)
        p.read.set_result(("Violet","Violet"))
        p.poll()
        self.assertIsNone(p.detector.candidate)
        for _ in range(3):
            reading(p,"Violet")
        self.assertEqual(p.i,3)
        reading(p,"Blackthorn")
        self.assertEqual(p.i,3)
        reading(p,"Blackthorn")
        self.assertEqual(p.i,4)

    def test_back_before_first_capture(self):
        p=self.left
        p.go(2)
        p.enabled=True
        p.backward()
        for town in ("Violet","Violet","Goldenrod","Goldenrod"):
            reading(p,town)
            self.assertEqual(p.i,1)
        reading(p,"Violet")
        reading(p,"Violet")
        self.assertEqual(p.i,2)

    def test_keyboard(self):
        p=self.right
        p.go(2)
        p.next.setFocus()
        key(p.next,Qt.Key_Space)
        self.assertEqual(p.i,3)
        key(p.next,Qt.Key_Return)
        self.assertEqual(p.i,4)
        self.assertFalse(p.fold)
        p.setFocus()
        key(p,Qt.Key_Space)
        self.assertTrue(p.fold)
        self.assertTrue(p.tracker.isVisibleTo(self.window))
        key(p,Qt.Key_Left)
        self.assertEqual((self.left.i,p.i),(0,3))

    def test_compact(self):
        p=self.left
        p.choose_mode(route.LUCKY)
        p.go(p.find("Sootopolis"))
        p.toggle_fold()
        self.assertTrue(p.tracker.isVisibleTo(self.window))
        self.assertTrue(p.details.isVisibleTo(self.window))
        p.details.click()
        self.assertFalse(p.fold)
        p.choose_mode("Default")
        p.go(p.find("Nacrene"))
        self.assertTrue(p.stops[p.i]["optional"])

    def test_partial_guides_and_startup(self):
        raw = route.read_json(route.ROOT/"guides.json")
        raw[route.STANDARD]["items"]["Togekiss"]=42
        raw[route.LUCKY]["stops"][2]["leads"]=["Unknown","Blastoise"]
        with patch.object(route,"read_json",return_value=raw):
            self.assertEqual(list(route.load_guides()),[route.PILLARS,route.RECKLESS])
        with patch.object(app,"ROOT",self.home),patch.object(app,"load",side_effect=ValueError("Invalid")):
            w = self.open_window()
            self.assertEqual(w.left.mode,route.PILLARS)
            with patch.object(app,"GUIDES",{}),self.assertRaisesRegex(RuntimeError,"Restore"):
                app.Overlay(False)

    def test_capture_gates(self):
        p=self.right
        p.finish_select([app.QApplication.primaryScreen().name(),0,0,60,15])
        with patch.object(app,"capture_frame",side_effect=OSError) as grab:
            p.capture()
            p.forward()
            p.track()
            p.capture()
            p.track()
            self.window.selecting=True
            p.capture()
            self.window.selecting=False
            self.window.set_dual(False)
            p.capture()
            grab.assert_not_called()
            self.window.set_dual(True)
            p.capture()
            self.assertIn("Capture",p.problem)
            self.assertEqual(grab.call_count,1)
            p.clear_box()
            p.capture()
            self.assertIsNone(self.open_window().right.box)
            self.assertFalse(p.enabled)

    def test_pending_invalidated(self):
        p=self.left
        p.forward()
        p.enabled=True
        for action in (lambda:p.go(3),p.show_setup,
                       lambda:p.choose_mode(route.STANDARD),p.clear_box):
            p.read=Future()
            p.read_epoch=p.epoch
            action()
            self.assertNotEqual(p.epoch,p.read_epoch)
            p.read.set_exception(RuntimeError("private diagnostic"))
            p.poll()
            self.assertNotIn("private",p.scan_note)

    def test_legacy_and_pause(self):
        (self.home/"settings.json").unlink(missing_ok=True)
        route.save(self.home/"legacy"/"settings.json",
                   dict(mode="Default",gym="Blackthorn",look=3,second_panel=dict(look=1)))
        w=self.open_window()
        self.assertEqual(w.left.i,4)
        w.left.finish_select([app.QApplication.primaryScreen().name(),0,0,60,15])
        w.left.track()
        saved=self.open_window()
        self.assertFalse(saved.left.enabled)
        self.assertIsNotNone(saved.left.box)
        self.assertEqual((saved.left.look,saved.right.look),(3,1))
        with patch.object(app,"display_list",return_value=[]):
            self.assertIsNone(self.open_window().left.box)

    def test_refresh_render_failure(self):
        w=self.window
        self.left.go(4)
        new=copy.deepcopy(w.data)
        new["routes"]["Default"].reverse()
        with patch.object(self.right,"render",side_effect=RuntimeError):
            w.apply_download(new)
        self.assertEqual(self.left.i,4)
        self.assertNotEqual(w.data,new)
        self.assertFalse((self.home/"route.json").exists())
        self.assertIn("display",w.warning.lower())

    def test_synthetic_interruption(self):
        w=self.window
        old=copy.deepcopy(w.data)
        for error in (OSError("test"), ValueError("unexpected headings")):
            w.fetch=Future()
            w.fetch.set_exception(error)
            w.poll()
            self.assertEqual(w.data,old)
            self.assertNotIn("Live",w.status)
        self.assertIn("review",w.status.lower())

    def test_backup_and_settings_rollback(self):
        w=self.window
        self.left.go(4)
        new=copy.deepcopy(w.data)
        new["routes"]["Default"].pop(4)
        route.save(self.home/"route.json",w.data)
        settings=(self.home/"settings.json").read_bytes()
        def fail_settings(path,data):
            if path.name=="settings.json":
                raise OSError("no space")
            route.save(path,data)
        with patch.object(app,"save",side_effect=fail_settings):
            w.apply_download(new,{"Left":"Azalea"})
        self.assertEqual(self.left.i,4)
        self.assertEqual(w.data,route.load())
        self.assertEqual(settings,(self.home/"settings.json").read_bytes())
        route.save(self.home/"route.backup.json",new)
        route.save(self.home/"route.json",{})
        self.assertEqual(route.load(),new)

    def test_one_job_and_render_errors(self):
        p=self.left
        p.finish_select([app.QApplication.primaryScreen().name(),0,0,60,15])
        p.forward()
        with patch.object(app,"capture_frame",return_value=(b"",0,0,0)), patch.object(p.reader,"submit",return_value=Future()) as submit:
            p.capture()
            p.capture()
            submit.assert_called_once()
            p.read.set_exception(RuntimeError("private"))
            p.poll()
            self.assertEqual(p.problem,"OCR error")
            self.assertNotIn("private",p.scan_note)
        with patch.object(p,"go",side_effect=RuntimeError):
            reading(p,"Violet")
            reading(p,"Violet")
            self.assertEqual(p.problem,"Display error")
        p.clear_box()
        self.assertNotIn("synthetic",(self.home/"settings.json").read_text())

    def test_narrow_reflow_and_tab(self):
        w=self.window
        p=self.right
        p.choose_mode(route.LUCKY)
        p.go(p.find("Fortree"))
        p.look=5
        with patch.object(w,"screen_area",return_value=QRect(0,0,640,360)):
            w.move(700,300)
            w.reflow()
            self.application.processEvents()
            self.assertLessEqual(w.geometry().right(),639)
            self.assertLessEqual(w.geometry().bottom(),359)
            self.assertGreater(p.scroll.verticalScrollBar().maximum(),0)
            p.next.setFocus()
            key(p.next,Qt.Key_Tab)
            self.assertTrue(p.has_panel_focus())
            self.assertIsNot(w.focusWidget(),p.next)

    def test_preview_and_banner_keyboard(self):
        p=self.right
        p.go(2)
        p.next.setFocus()
        with patch.object(app.Menu,"exec",return_value=None) as menu:
            key(p.next,Qt.Key_J)
            menu.assert_called_once()
        preview=p.findChild(app.Preview)
        preview.setFocus()
        key(preview,Qt.Key_Return)
        self.assertEqual(p.i,3)
        p.findChild(app.Preview).setFocus()
        new=copy.deepcopy(self.window.data)
        new["routes"]["Default"].reverse()
        self.window.apply_download(new)
        self.assertIs(self.window.focusWidget(),p.jumpbtn)

    def test_all_fights(self):
        p=self.right
        for mode,count in zip(app.TITLES,(31,28,31,32,28,34),strict=True):
            p.choose_mode(mode)
            self.assertEqual(len(p.stops),count)
            p.forward()
            self.assertEqual(p.i,p.start_index)
            for i,stop in enumerate(p.stops):
                p.go(i)
                self.application.processEvents()
                self.assertTrue(p.scroll.isVisibleTo(self.window))
                self.assertTrue(p.next.isEnabled())
                self.assertTrue(p.scroll.widget().findChildren(app.Banner))
                p.toggle_fold()
                self.assertTrue(p.mini.text())
                self.assertTrue(p.tracker.isVisibleTo(self.window))
                p.toggle_fold()
            p.forward()
            self.assertTrue(p.setup)
            p.backward()
            self.assertEqual(p.i,count-1)
            p.go(p.find("Striaton Fire"))
            for tab in ("Grass","Water","Fire"):
                button=next(b for b in p.scroll.widget().findChildren(app.QPushButton)
                            if b.text().startswith(tab))
                button.click()
                self.assertEqual(p.stops[p.i]["name"],"Striaton "+tab)

    def test_vee_fuchsia_heal_does_not_skip_cinnabar(self):
        p=self.left
        p.go(p.find("Fuchsia"))
        p.enabled=True
        for town,expected in [("Vermilion","Fuchsia"),("Cinnabar","Cinnabar"),
                              ("Vermilion","Vermilion")]:
            reading(p,town)
            reading(p,town)
            self.assertEqual(p.detector.last,town)
            self.assertEqual(route.city(p.stops[p.i]),expected)

    def test_missing_city_feedback_recovers(self):
        p=self.left
        p.finish_select([app.QApplication.primaryScreen().name(),0,0,180,25])
        p.forward()
        for _ in range(5):
            reading(p,None)
        self.assertIn("Scanning",p.tracker.text())
        reading(p,None)
        self.assertIn("Check label",p.tracker.text())
        self.assertIn("Last scan",p.tracker.toolTip())
        self.assertIn("synthetic",p.tracker.toolTip())
        self.assertTrue(p.enabled)
        self.assertEqual(p.i,0)
        reading(p,"Violet")
        self.assertEqual(p.i,0)
        reading(p,"Violet")
        self.assertEqual(p.i,2)
        self.assertIn("Violet",p.tracker.text())

    def test_detector_integration(self):
        p=self.right
        p.go(3)
        p.look=0
        p.enabled=True
        towns=list(map(route.city,p.stops))
        for s in ("The violet flower","Vermilion City / Olivine City"):
            for _ in range(2):
                reading(p,route.identify(s,towns))
            self.assertEqual(p.i,3)
        for _ in range(2):
            reading(p,"Violet")
        self.assertEqual(p.i,3)
        p.go(5)
        for _ in range(2):
            reading(p,"Violet")
        self.assertEqual(p.i,5)
        for _ in range(2):
            reading(p,"Olivine")
        self.assertEqual(p.i,5)
        for town in ("Vermilion","Fuchsia","Celadon"):
            reading(p,town)
            self.assertEqual(p.i,5)
            reading(p,town)
        self.assertEqual(p.i,7)
        p.look=5
        for town in ("Vermilion","Vermilion","Olivine","Olivine"):
            reading(p,town)
        self.assertEqual(p.i,7)
        p.go(1)
        reading(p,"Violet")
        reading(p,"Violet")
        self.assertEqual(p.i,2)

    def test_launch_check_never_replaces_running_guide(self):
        with patch.object(app.Overlay,"register_keys"), patch.object(
                app.ThreadPoolExecutor,"submit",side_effect=lambda fn:Future()) as submit:
            w=app.Overlay(online=True)
            self.addCleanup(w.close)
            w.timer.stop()
            w.capture_timer.stop()
            self.assertFalse(hasattr(w,"sync_timer"))
            submit.assert_called_once_with(app.download)
            original=copy.deepcopy(w.data)
            fresh=copy.deepcopy(original)
            fresh["routes"]["Default"].reverse()
            w.left.forward()
            w.fetch.set_result(fresh)
            w.poll()
            self.assertEqual(w.data,original)
            self.assertFalse((self.home/"route.json").exists())
            w.set_dual(True)
            w.right.choose_mode(route.PDF_MODE)
            w.right.choose_mode("Default")
            submit.assert_called_once()
            w.left.syncbtn.click()
            self.assertEqual(submit.call_count,2)
            w.fetch.set_result(fresh)
            w.poll()
            self.assertEqual(w.data["routes"],fresh["routes"])
            self.assertEqual(w.left.stops[w.left.i]["name"],"Olivine")

    def test_launch_check_before_start(self):
        w=self.window
        with patch.object(w,"online",True),patch.object(w.network,"submit",return_value=Future()):
            w.refresh(launch=True)
            fresh=copy.deepcopy(w.data)
            fresh["routes"]["Default"].reverse()
            w.fetch.set_result(fresh)
            w.poll()
            self.assertEqual(w.data["routes"],fresh["routes"])

    def test_large_update_stays_pending(self):
        w=self.window
        fresh=copy.deepcopy(w.data)
        fresh["routes"]["Default"]=[s for i,s in enumerate(fresh["routes"]["Default"]) if not i%2]
        w.apply_download(fresh)
        self.assertIsNotNone(w.pending)
        self.assertEqual(len(w.data["routes"]["Default"]),31)
        with patch.object(app.QMessageBox,"question",return_value=app.QMessageBox.Cancel):
            w.show_notices()
        self.assertIsNone(w.pending)
        self.assertEqual(len(w.data["routes"]["Default"]),31)

    def test_saved_missing_on_startup(self):
        data=snapshot()
        data["routes"]["Default"].pop(4)
        route.save(self.home/"route.json",data)
        route.save(self.home/"settings.json",dict(mode="Default",gym="Blackthorn"))
        w=self.open_window()
        self.assertTrue(w.recovery)
        w.left.choose_mode(route.STANDARD)
        self.assertEqual(w.left.positions["Default"],"Blackthorn")

    def test_blocked_duplicate_and_out_of_bounds_boxes(self):
        p=self.right
        p.forward()
        with patch.object(app,"capture_frame") as grab:
            for bbox in (["bad",0,0,50,12], ["x",-1,3,200,40],["x",0,0,3000,20],
                         ["x",150,0,30,10],["x",100,125,30,25]):
                with patch.object(app,"display_list",return_value=[["x",160,135,1.,0,0]]):
                    p.finish_select(bbox)
                    p.capture()
                    self.assertFalse(p.enabled)
            with patch.object(app,"display_list",return_value=[["x",160,135,1.,0,0]]*2):
                p.finish_select(["x",0,0,50,20])
                self.assertIsNone(p.box)
            grab.assert_not_called()

    def test_review_choices_and_repeated_refresh(self):
        w=self.window
        self.left.go(4)
        self.right.go(5)
        fresh=copy.deepcopy(w.data)
        del fresh["routes"]["Default"][4:6]
        w.apply_download(fresh)
        with patch.object(app.QInputDialog,"getItem",side_effect=[("Goldenrod",True),("",False)]):
            w.show_notices()
        self.assertEqual((self.left.i,self.right.i),(4,5))
        w.apply_download(fresh)
        with patch.object(app.QInputDialog,"getItem",side_effect=[("Goldenrod",True),("Violet",True)]):
            w.show_notices()
        self.assertEqual((self.left.i,self.right.i),(1,2))
        w.apply_download(fresh)
        self.assertEqual((self.left.i,self.right.i),(1,2))

    def test_synthetic_pixels(self):
        image=app.QImage(300,48,app.QImage.Format_RGB888)
        image.fill(app.QColor("#202536"))
        painter=app.QPainter(image)
        painter.setFont(app.font(24,600))
        painter.setPen(app.QColor("#ffffff"))
        painter.drawText(10,32,"Castelia City")
        painter.end()
        pixels=(bytes(image.constBits()),300,48,image.bytesPerLine())
        town,_=app.recognize(pixels,["Castelia","Mauville"])
        self.assertEqual(town,"Castelia")

    def test_atomic_save_and_lock(self):
        path=self.home/"route.json"
        route.save(path,{"good":True})
        with self.assertRaises(ValueError):
            route.save(path,{"bad":float("nan")})
        self.assertEqual(route.read_json(path),{"good":True})
        self.assertEqual(list(self.home.glob("*.tmp")),[])
        lock=app.QLockFile(str(self.home/"overlay.lock"))
        self.assertTrue(lock.tryLock(0))
        second=app.QLockFile(str(self.home/"overlay.lock"))
        self.assertFalse(second.tryLock(0))
        lock.unlock()
        self.assertTrue(second.tryLock(0))
        second.unlock()

    def test_bad_cache_fields_fall_through(self):
        for field,value in (("before",3),("leads",[3,4]),("lines","a")):
            data=snapshot()
            data["routes"]["Default"][0][field]=value
            route.save(self.home/"route.json",data)
            notices=[]
            self.assertEqual(route.load(notices),route.validate(snapshot()))
            self.assertTrue(notices)

    def test_cold_restart_and_close_left(self):
        w=self.window
        w.set_animations(False)
        self.left.choose_mode(route.STANDARD)
        self.left.go(7)
        self.right.choose_mode(route.LUCKY)
        self.right.go(22)
        self.left.exit_button.click()
        self.assertIs(w.left,self.right)
        self.assertEqual(w.left.i,22)
        restored=self.open_window()
        self.assertFalse(restored.dual)
        restored.set_dual(True)
        self.assertEqual([(p.mode,p.i) for p in restored.panels],[(route.LUCKY,22),(route.STANDARD,7)])

    def test_selection_and_pending_refresh(self):
        w=self.window
        p=self.left
        p.forward()
        with patch.object(app.QMessageBox,"question",return_value=app.QMessageBox.Cancel):
            p.track()
            self.assertFalse(w.selecting)
        p.finish_select([app.QApplication.primaryScreen().name(),0,0,60,15])
        p.read=Future()
        p.read_epoch=p.epoch
        w.apply_download(copy.deepcopy(w.data))
        p.read.set_result(("Castelia","private scan"))
        p.poll()
        self.assertIsNone(p.detector.candidate)
        self.assertNotIn("private scan",p.scan_note)

    def test_still_visible_city_after_sync(self):
        p=self.right
        p.forward()
        p.enabled=True
        for _ in range(2):
            reading(p,"Violet")
        p.go(4)
        self.window.apply_download(copy.deepcopy(self.window.data))
        for _ in range(2):
            reading(p,"Violet")
        self.assertEqual(p.i,4)

    def test_hide_and_restore_inflight(self):
        p=self.right
        p.forward()
        p.enabled=True
        p.read=Future()
        p.read_epoch=p.epoch
        self.window.hide()
        self.window.show()
        p.read.set_result(("Castelia","previous"))
        p.poll()
        self.assertIsNone(p.detector.candidate)

    def test_keyboard_menu_route(self):
        p=self.right
        p.route_title.setFocus()
        def choose(menu,*args):
            menu.actions()[-1].menu().actions()[-1].trigger()
        with patch.object(app.Menu,"exec",new=choose):
            key(p.route_title,Qt.Key_Return)
        self.assertEqual(p.mode,route.LUCKY)
        self.assertEqual(self.left.mode,"Default")
