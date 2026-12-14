"""Opponent label tests use synthetic text, frames, and isolated Qt panels."""
from concurrent.futures import Future
import unittest
from unittest.mock import patch

import app
import leadscan
import route
import vision
from test_columns import WindowCase


def readings(scan, *names):
    return tuple(leadscan.identify(name, scan.names) for name in names)


def frame(text):
    image = app.QImage(300,48,app.QImage.Format_RGB888)
    image.fill(app.QColor("#202536"))
    painter = app.QPainter(image)
    painter.setFont(app.font(24,600))
    painter.setPen(app.QColor("#ffffff"))
    painter.drawText(10,32,text)
    painter.end()
    return bytes(image.constBits()),300,48,image.bytesPerLine()


class LeadRules(unittest.TestCase):
    def test_exact_label_and_level(self):
        names = {"arcanine"}
        for label in ("Arcanine Lv. 85", "ARCANINE♂ Lv85", "Arcanine ♀ Level 85", "Lv.85 Arcanine"):
            self.assertEqual(leadscan.identify(label,names),leadscan.Opponent("arcanine",85))
        for label in ("", "Enemy Arcanine", "Arcanine used Fire Blast", "Arcanine / Houndoom",
                      "Arcanine Lv. 999", "Arcanine Lv. 0", "Arcani", None):
            self.assertIsNone(leadscan.identify(label,names))
        scan = leadscan.LeadScan(["open","Vs. Lv. 85 Arcanine: move"],1)
        for label in ("Arcanine", "Arcanine", "Arcanine Lv. 84", "Arcanine Lv. 85"):
            scan.observe(readings(scan,label))
            self.assertIsNone(scan.line)
        scan.observe(readings(scan,"Arcanine Lv. 85"))
        self.assertEqual(scan.line,1)

    def test_guide_cases(self):
        data = route.read_json(route.ROOT/"snapshot.json")["routes"]["Default"]
        pdf = route.read_json(route.ROOT/"prehistoric.json")
        for stops,city,names,expected in [
            (data,"Dewford",("Staraptor","Hitmontop"),"Vs. Hitmontop & Staraptor"),
            (data,"Nimbasa",("Stunfisk",),"Vs. Emolga / Stunfisk"),
            (data,"Oreburgh",("Excadrill","Tyranitar"),"Vs. Tyranitar AND Excadrill"),
            (data,"Goldenrod",("Cinccino",),"Vs. Cincinno"),
            (data,"Saffron",("Sigilyph",),"Vs. Sygilyph"),
            (pdf,"Olivine",("Rapidash",),"If Rapidash appears"),
            (pdf,"Pewter",("Toxicroak",),"If Toxicroak"),
            (app.GUIDES[route.PILLARS]["stops"],"Lavaridge",("Houndoom",),"Vs. Houndoom or"),
            (app.GUIDES[route.STANDARD]["stops"],"Fortree",("Altaria",),"Vs. Pelipper or Altaria lead"),
            (app.GUIDES[route.LUCKY]["stops"],"Rustboro",("Relicanth","Tyranitar"),"Vs. Tyranitar with"),
            (app.GUIDES[route.LUCKY]["stops"],"Lavaridge",("Houndoom","Torkoal"),"Vs. Torkoal + Houndoom")
        ]:
            with self.subTest(city=city,names=names):
                lines = next(s["lines"] for s in stops if s["name"]==city)
                scan = leadscan.LeadScan(lines,len(names))
                scan.observe(readings(scan,*names))
                self.assertIsNone(scan.line)
                scan.observe(readings(scan,*names))
                self.assertTrue(lines[scan.line].startswith(expected))

    def test_uncertain_and_non_lead_cases(self):
        for heading in ("Vs. Nidoqueen (Real)", "Vs. Nidoqueen (Zoroark)", "Vs. double Intimidate",
                        "Vs. Granbull with double Intimidate", "If rain", "If Heatran faints",
                        "Vs. Corsola on turn 2", "If neither Donphan nor Rhyperior is out",
                        "Vs. Machamp + Hitmontop with Lv. 71 Donphan"):
            self.assertFalse(leadscan.rules_for(["open",heading+": move"]),heading)
        lines = ["open","Vs. Zapdos + Pelipper: move"]
        self.assertFalse(leadscan.LeadScan(lines,1).rules)
        scan = leadscan.LeadScan(lines,2)
        for _ in range(2):
            scan.observe(readings(scan,"Zapdos",""))
        self.assertIsNone(scan.line)

    def test_conflicts_and_replacements(self):
        lines = ["open","Vs. Pelipper: move","Vs. Pidgeot: other"]
        for pair in [("Pidgeot","Pelipper"),("Farfetchd Lv.80","Swellow Lv.81")]:
            scan=leadscan.LeadScan(lines,2)
            for _ in range(2):
                scan.observe(readings(scan,*pair))
            self.assertTrue(scan.locked)
            for _ in range(2):
                scan.observe(readings(scan,"Pelipper",""))
            self.assertIsNone(scan.line)
        scan=leadscan.LeadScan(lines,1)
        for text in ("Pelipper","","Pelipper","Pidgeot","Pidgeot","Pelipper","Pelipper"):
            scan.observe(readings(scan,text))
        self.assertEqual(scan.line,2)

    def test_isolated_ocr_failures(self):
        with patch.object(vision,"recognize",side_effect=[RuntimeError(),(leadscan.Opponent("x"),"private")]):
            result=vision.scan_panel(1,[],[2],{"x"})
        self.assertTrue(result.city_error)
        self.assertEqual(result.opponents,(leadscan.Opponent("x"),))
        self.assertNotIn("private",repr(result))
        with patch.object(vision,"recognize",side_effect=[("Violet","Violet"),RuntimeError()]):
            result=vision.scan_panel(1,[],[2],{})
        self.assertTrue(result.lead_error)
        self.assertEqual(result.city[0],"Violet")


class LeadPanels(WindowCase):
    def setUp(self):
        super().setUp()
        name=app.QApplication.primaryScreen().name()
        self.one=[name,0,0,150,24]
        self.two=[name,0,30,150,24]

    def submit(self,p,*names,town=None):
        p.read_epoch=p.epoch
        p.read=Future()
        city=(town,town) if town else None
        p.read.set_result(vision.ScanResult(city,readings(p.lead_scan,*names)))
        p.poll()

    def test_synthetic_double_battle_and_city(self):
        p=self.right
        p.choose_mode(route.LUCKY)
        p.forward()
        p.finish_select(self.one,0)
        p.finish_select(self.two,1)
        p.finish_select([self.one[0],0,60,150,24])
        frames={0:frame("Torkoal"),30:frame("Houndoom"),60:frame("Lavaridge City")}
        with patch.object(self.window,"covers",return_value=False), patch.object(
                app,"capture_frame",side_effect=lambda screen,x,y,w,h:frames[y]) as grab:
            for _ in range(2):
                p.capture()
                p.capture()
                p.read.result(timeout=12)
                p.poll()
            self.assertEqual(grab.call_count,6)
            self.assertEqual(p.detector.last,"Lavaridge")
            self.assertEqual(p.lead_scan.line,1)
            self.assertIn("✓",p.lead_labels[1].text())
            self.assertEqual(self.left.i,0)
            p.capture()
            self.assertEqual(grab.call_count,7)  # Only the city after confirmation.
            p.read.result(timeout=12)
            p.poll()
        p.toggle_fold()
        self.assertIn("Hyper Voice + Water Spout",p.mini.text())
        p.rescan.click()
        self.assertIsNone(p.lead_scan.line)
        self.assertNotIn("✓",p.mini.text())

    def test_independent_locks_and_navigation(self):
        for p in (self.left,self.right):
            p.go(2)
            p.set_opponent(0,self.one)
        for _ in range(2):
            self.submit(self.left,"Pelipper")
            self.submit(self.right,"Pidgeot")
        self.assertEqual((self.left.lead_scan.line,self.right.lead_scan.line),(1,2))
        self.left.forward()
        self.assertIsNone(self.left.lead_scan.line)
        self.assertEqual(self.right.lead_scan.line,2)
        self.right.choose_mode(route.PILLARS)
        self.assertIsNone(self.right.lead_scan.line)

    def test_setup_menu_cancel_and_clear(self):
        p=self.right
        def choose(menu,*args):
            leads=next(a.menu() for a in menu.actions() if a.text()=="Opponent leads")
            leads.actions()[0].trigger()
        with patch.object(app.Menu,"exec",new=choose), patch.object(
                app.QMessageBox,"question",return_value=app.QMessageBox.Cancel) as disclosure:
            p.menu()
            disclosure.assert_called_once()
            self.assertFalse(any(p.opponents))
        p.set_opponent(0,self.one)
        p.set_opponent(1,self.two)
        p.finish_select(None,0)
        self.assertEqual(p.opponents[0]["box"],self.one)
        p.set_opponent(0,None)
        self.assertTrue(p.leads_enabled)
        p.set_opponent(1,None)
        self.assertFalse(p.leads_enabled)
        self.assertTrue(p.leadbar.isHidden())

    def test_stale_read_and_capture_gates(self):
        p=self.right
        p.set_opponent(0,self.one)
        with patch.object(app,"capture_frame") as grab:
            p.capture()
            p.go(2)
            self.window.selecting=True
            p.capture()
            self.window.selecting=False
            self.window.set_dual(False)
            p.capture()
            self.window.set_dual(True)
            self.submit(p,"Pidgeot")
            p.read_epoch=p.epoch
            p.read=Future()
            p.lead_toggle.click()
            p.read.set_result(vision.ScanResult(opponents=readings(p.lead_scan,"Pidgeot")))
            p.poll()
            p.capture()
            grab.assert_not_called()
            self.assertIsNone(p.lead_scan.line)
            p.lead_toggle.click()
            with patch.object(self.window,"covers",return_value=True):
                p.capture()
            grab.assert_not_called()
            self.assertIn("Move",p.lead_status.text())
            with patch.object(app,"display_list",return_value=[]):
                p.capture()
            self.assertFalse(p.leads_enabled)

    def test_city_change_discards_old_fight(self):
        p=self.left
        p.set_opponent(0,self.one)
        p.finish_select(self.two)
        p.forward()
        for _ in range(2):
            self.submit(p,"Metagross",town="Violet")
        self.assertEqual(p.i,2)
        self.assertIsNone(p.lead_scan.line)
        self.assertIsNone(p.lead_scan.pending)

    def test_only_boxes_and_preferences_persist(self):
        p=self.right
        p.finish_select(self.one,0)
        p.finish_select(self.two,1)
        p.go(2)
        for _ in range(2):
            self.submit(p,"Pelipper","")
        p.toggle_leads()
        self.assertNotIn("pelipper",(self.home/"settings.json").read_text().lower())
        w=self.open_window()
        self.assertFalse(w.right.leads_enabled)
        self.assertEqual(w.right.opponents[1]["box"],self.two)
        self.assertFalse(any(w.left.opponents))
        w.right.clear_opponents()
        self.assertFalse(any(self.open_window().right.opponents))

    def test_multi_turn_and_folded(self):
        p=self.left
        p.set_opponent(0,self.one)
        # A published update can put the turn sequence below a heading.
        p.stops[p.find("Opelucid")]["lines"]=[
            "Eruption + Blizzard","Vs. Hydreigon:","Fake Out Hydreigon + Explosion",
            "Eruption + Hyper Voice","RNG: Check HP"]
        p.go(p.find("Opelucid"))
        for _ in range(2):
            self.submit(p,"Hydreigon")
        i=p.lead_scan.line
        self.assertIn("#183c3e",p.lead_labels[i+1].styleSheet())
        p.toggle_fold()
        self.assertIn("Fake Out Hydreigon",p.mini.text())
