"""Run with python -m unittest test_columns from the repository root."""
import copy
import tempfile
import threading
import unittest
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt, QPoint, QRect
from PySide6.QtWidgets import QApplication

import app
import route
import vision


class WindowCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        home = Path(directory.name)
        self.home = home
        for module in (app, route):
            for key in ("HOME", "LEGACY_HOME"):
                replacement = patch.object(module, key, home if key == "HOME" else home/"legacy")
                replacement.start()
                self.addCleanup(replacement.stop)
        self.window = self.open_window()
        self.window.set_dual(True)
        self.left, self.right = self.window.panels

    def open_window(self):
        window = app.Overlay(online=False)
        window.setAttribute(Qt.WA_DontShowOnScreen, True)
        window.show()
        self.addCleanup(window.close)
        return window


class ColumnTests(WindowCase):
    @unittest.skipUnless(app.WIN, "Windows symbol font fallback")
    def test_fight_controls_avoid_implicit_symbol_fallback(self):
        # A previous grab or another test can warm Qt's font cache, so check
        # the configured fallback instead of asserting a machine-specific time.
        self.left.next.click()
        self.assertFalse(self.left.syncbtn.icon().isNull())
        self.assertEqual(self.left.syncbtn.text(),self.window.status)
        self.left.next.click()
        self.assertEqual(self.left.i,1)
        self.left.choose_mode(route.PILLARS)
        self.left.next.click()
        self.assertFalse(self.left.syncbtn.icon().isNull())
        self.assertEqual(self.left.syncbtn.text(),"Open guide")
        self.assertIn("Segoe UI Symbol",app.symbol("★"))

    def test_same_route_different_progress(self):
        self.left.go(3)
        self.right.go(8)
        self.left.forward()
        self.assertEqual(self.right.i, 8)
        self.assertEqual(self.left.i, 4)
        self.left.choose_mode(route.PDF_MODE)
        self.assertEqual(self.right.mode, "Default")
        self.right.choose_mode(route.PDF_MODE)
        self.left.go(6)
        self.right.go(2)
        self.left.toggle_fold()
        self.assertFalse(self.right.fold)
        restored = self.open_window()
        self.assertEqual([p.i for p in restored.panels], [6, 2])
        self.assertEqual([p.mode for p in restored.panels], [route.PDF_MODE] * 2)

    def test_hidden_column_ignores_pending_capture(self):
        self.right.go(0)
        self.right.enabled = True
        self.right.detector.observe("Castelia")
        self.right.read_epoch = self.right.epoch
        self.right.read = Future()
        self.window.set_dual(False)
        self.window.set_dual(True)
        self.right.read.set_result(("Castelia", "Castelia City"))
        self.window.poll()
        self.assertEqual(self.right.i, 0)

    def test_separate_ocr_engines(self):
        barrier = threading.Barrier(2)
        blank = (bytes(128 * 32 * 3), 128, 32, 128 * 3)

        def engine():
            barrier.wait(timeout=10)
            vision.recognize(blank, ["Castelia"])
            return vision._worker.api

        with ThreadPoolExecutor(2) as workers:
            first = workers.submit(engine)
            second = workers.submit(engine)
            self.assertIsNot(first.result(), second.result())

    def test_shared_frame_and_folded_capture_area(self):
        w = self.window
        self.left.go(0)
        self.right.go(0)
        mid = w.width() // 2
        self.assertEqual(self.left.width(), self.right.width())
        self.assertTrue(w.covers(QRect(w.x()+mid, w.y()+80, 2, 10)))
        self.right.toggle_fold()
        self.application.processEvents()
        image = w.grab().toImage()
        scale = image.devicePixelRatio()
        for x, y, covered in [(mid, 80, True), (mid+50, self.right.height()+20, False),
                              (mid-50, self.right.height()+20, True)]:
            pixel = image.pixelColor(round(x*scale), round(y*scale))
            self.assertEqual(pixel.alpha() > 0, covered)
            self.assertEqual(w.covers(QRect(w.x()+x, w.y()+y, 2, 2)), covered)

    def test_interrupted_animation_keeps_runs_and_opacity(self):
        w = self.window
        w.set_animations(True)
        w.setWindowOpacity(.8)
        self.left.go(2)
        self.right.go(6)
        w.set_dual(False)
        w.toggle_columns()
        w.transition.setCurrentTime(40)
        self.assertTrue(0 < self.right.graphicsEffect().opacity() < 1)
        self.left.exit_button.click()
        w.finish_transition()
        self.assertEqual(w.panels, (self.right,))
        self.assertEqual(w.left.i, 6)
        w.toggle_columns()
        w.set_animations(False)
        self.assertEqual([p.i for p in w.panels], [6, 2])
        self.assertIsNone(w.moving_panel)
        self.assertIsNone(w.right.graphicsEffect())
        self.assertEqual(w.right.pos(), QPoint(app.PANEL_WIDTH+app.PANEL_GAP, 0))
        self.assertAlmostEqual(w.windowOpacity(), .8, places=2)
        self.assertFalse(self.open_window().animations)

    def test_visible_column_reveal(self):
        w=self.window
        self.assertTrue(w.animations)
        w.set_dual(False)
        w.toggle_columns()
        w.transition.pause()
        w.transition.setCurrentTime(w.transition.duration()//2)
        image=w.grab().toImage()
        scale=image.devicePixelRatio()
        mid=w.width()//2
        for x,visible in [(50,True),(mid+50,True),(w.width()-25,False)]:
            self.assertEqual(image.pixelColor(round(x*scale),round(28*scale)).alpha()>0,visible)
        w.finish_transition()
        self.assertTrue(w.right.mask().isEmpty())
        w.toggle_columns(keep=w.right)
        w.transition.pause()
        w.transition.setCurrentTime(w.transition.duration()//2)
        image=w.grab().toImage()
        for x,visible in [(25,False),(mid-50,True),(mid+50,True),(w.width()-25,True)]:
            self.assertEqual(image.pixelColor(round(x*scale),round(28*scale)).alpha()>0,visible)
        w.set_animations(False)
        self.assertIsNone(w.moving_panel)
        self.assertTrue(self.left.mask().isEmpty())

    def test_menu_motion_on_off(self):
        w=self.window
        menu=app.Menu(w.left).submenu("Route")
        menu.setAttribute(Qt.WA_DontShowOnScreen,True)
        menu.addAction(app.TITLES["Default"])
        menu.show()
        menu.fade.setCurrentTime(15)
        early=menu.grab().toImage()
        menu.fade.setCurrentTime(menu.fade.duration())
        final=menu.grab().toImage()
        self.assertNotEqual(early,final)
        for image in (early,final):
            self.assertEqual(image.pixelColor(0,0).alpha(),0)
            self.assertEqual(image.pixelColor(image.width()-1,image.height()-1).alpha(),0)
            self.assertEqual(image.pixelColor(image.width()//2,5).alpha(),255)
        menu.hide()
        w.set_animations(False)
        menu.show()
        self.assertEqual(menu.grab().toImage(),final)
        menu.hide()
        w.toggle_columns()
        self.assertFalse(w.dual)
        self.assertIsNone(w.moving_panel)
        def inspect_menu(root,*args):
            self.assertEqual(root.actions()[0].text(),"Two columns")
            self.assertNotIn("Smart port transfers",[a.text() for a in root.actions()])
            sub=next(a.menu() for a in root.actions() if a.text()=="Animations")
            self.assertEqual([a.text() for a in sub.actions()],["On","Off"])
            sub.actions()[0].trigger()
        with patch.object(app.Menu,"exec",new=inspect_menu):
            w.left.menu()
        self.assertTrue(self.open_window().animations)

    def test_both_settings_menus_and_jump(self):
        for panel in self.window.panels:
            panel.forward()
            panel.scan_note="@a"
            self.assertIn(app.VERSION,panel.brand.toolTip())
            def settings(menu,*args):
                actions={a.text():a for a in menu.actions()}
                self.assertEqual(menu.actions()[0].text(),"Two columns")
                self.assertTrue(actions["Two columns"].isChecked())
                self.assertFalse(any("restart" in name.lower() or "experimental" in name.lower()
                                     for name in actions))
                self.assertFalse(any("Last scan" in name or "@a" in name for name in actions))
                self.assertEqual(menu.actions()[-1].text(),f"{app.APP_NAME} v{app.VERSION}")
                self.assertFalse(menu.actions()[-1].isEnabled())
                city=actions["City tracking"].menu()
                self.assertEqual([a.text() for a in city.actions()],["Select city label…"])
                city.actions()[0].trigger()
                leads=actions["Opponent leads"].menu()
                self.assertIsInstance(leads,app.Menu)
                self.assertEqual(leads.actions()[0].text(),"Select name area…")
                leads.actions()[0].trigger()
            with patch.object(app.Menu,"exec",new=settings),patch.object(panel,"select") as choose:
                panel.menu()
                self.assertEqual(choose.call_count,2)
                self.assertEqual(choose.call_args_list[0].kwargs,{})
                choose.assert_called_with(battle=True)
            def jump(menu,*args):
                self.assertEqual(menu.actions()[0].text(),"Starting items")
                menu.actions()[0].trigger()
            with patch.object(app.Menu,"exec",new=jump):
                panel.jump()
            self.assertTrue(panel.setup)

    def test_city_submenu_only_controls_its_panel(self):
        screen=QApplication.primaryScreen().name()
        for panel in self.window.panels:
            panel.forward()
            panel.finish_select([screen,0,0,180,25])
            panel.set_opponent_area([screen,0,40,300,60])
        for panel in self.window.panels:
            def select_action(text):
                def settings(menu,*args):
                    city=next(a.menu() for a in menu.actions() if a.text()=="City tracking")
                    actions={a.text():a for a in city.actions()}
                    self.assertIn("Reselect city label…",actions)
                    actions[text].trigger()
                with patch.object(app.Menu,"exec",new=settings):
                    panel.menu()
            select_action("Pause city tracking")
            self.assertFalse(panel.enabled)
            select_action("Resume city tracking")
            self.assertTrue(panel.enabled)
            select_action("Clear city selection")
            self.assertIsNone(panel.box)
            self.assertTrue(panel.leads_enabled)
            if panel is self.left:
                self.assertTrue(self.right.enabled)

    def test_select_leads_fits_narrow_panels(self):
        w=self.window
        w.status="Update deferred"
        with patch.object(w,"screen_area",return_value=QRect(0,0,640,700)):
            w.reflow()
            for p in w.panels:
                p.forward()
                p.enabled=True
                p.problem="Capture blocked"
                p.update_status()
            self.application.processEvents()
            for p in w.panels:
                for button in (p.tracker,p.select_leads,p.syncbtn):
                    self.assertGreaterEqual(button.width(),button.sizeHint().width())
                self.assertIn("Pause",p.tracker.accessibleName())
                p.toggle_fold()
                self.assertTrue(p.select_leads.isHidden())

    def test_marker_and_optional(self):
        p=self.left
        p.go(p.find("Cianwood"))
        for optional in (False,True):
            if optional:
                p.go(p.find("Nacrene"))
            stop=p.stops[p.i]
            stop["star"]=True
            p.render()
            content=p.scroll.widget()
            self.assertFalse(any("Guide marker" in label.text() for label in content.findChildren(app.QLabel)))
            self.assertNotIn("Optional",content.findChild(app.Banner).detail)
            self.assertEqual("Optional gym" in content.findChild(app.Banner).toolTip(),optional)

    def test_optional_stars_on_every_surface(self):
        p=self.left
        seen=[]
        for mode in p.modes():
            p.choose_mode(mode)
            for i,stop in enumerate(p.stops):
                if not stop.get("optional"):
                    continue
                seen.append(stop["name"])
                self.assertEqual(app.marked(stop,True),stop["name"]+" ★")
                if i:
                    p.go(i-1)
                    row=p.scroll.widget().findChild(app.Preview)
                    text=" ".join(l.text() for l in row.findChildren(app.QLabel))
                    self.assertIn("★",text)
                    self.assertNotIn("Optional",text)
                else:
                    self.assertTrue(any("Mossdeep ★" in b.text() for b in
                                        p.scroll.widget().findChildren(app.QPushButton)))
                p.go(i)
                banner=p.scroll.widget().findChild(app.Banner)
                self.assertIn("★","".join(l.text() for l in banner.findChildren(app.QLabel)))
                self.assertNotIn("Optional",banner.detail)
                def inspect(menu,*args):
                    options=[b.text() for a in menu.actions() if a.menu() for b in a.menu().actions()]
                    self.assertIn(f"{i+1:02}   {stop['name']} ★",options)
                    self.assertFalse(any("Optional" in opt for opt in options))
                with patch.object(app.Menu,"exec",new=inspect):
                    p.jump()
                p.toggle_fold()
                self.assertIn("★",p.mini_city.text())
                self.assertNotIn("Optional",p.mini.text())
                p.toggle_fold()
        self.assertCountEqual(seen,["Nacrene","Opelucid","Mossdeep","Sootopolis",
                                    "Driftveil","Olivine","Blackthorn","Driftveil"])

    def test_left_close_preserves_right_screen_position_and_run(self):
        w=self.window
        w.set_animations(True)
        self.right.choose_mode(route.LUCKY)
        self.right.go(self.right.find("Driftveil"))
        start=self.right.mapToGlobal(QPoint(0,0))
        self.left.exit_button.click()
        w.transition.pause()
        # The outside edge moves right toward the fixed divider.
        previous=0
        for time in (70,120,190):
            w.transition.setCurrentTime(time)
            self.assertEqual(self.right.mapToGlobal(QPoint(0,0)),start)
            image=w.grab().toImage()
            scale=image.devicePixelRatio()
            y=round(self.left.next.mapTo(w,self.left.next.rect().center()).y()*scale)
            edge=next(x for x in range(image.width()) if image.pixelColor(x,y).alpha())
            self.assertGreater(edge,previous)
            self.assertAlmostEqual(edge,w.reveal.boundingRect().left()*scale,delta=2)
            previous=edge
            # The right end of the mint Next button must remain with the
            # frame, even when Qt composites the fading widgets offscreen.
            point=self.left.next.mapTo(w,QPoint(self.left.next.width()-13,12))
            if point.x()>edge/scale+2:
                color=image.pixelColor(round(point.x()*scale),round(point.y()*scale))
                self.assertGreater(color.green()-color.red(),45)
        w.finish_transition()
        self.assertIs(w.left,self.right)
        self.assertEqual(w.left.mapToGlobal(QPoint(0,0)),start)
        self.assertEqual(w.left.stops[w.left.i]["name"],"Driftveil")

    def test_independent_packing_checks(self):
        p,r=self.left,self.right
        def boxes(panel):
            return {c.text():c for c in panel.scroll.widget().findChildren(app.SupplyCheck)}
        self.assertEqual(set(boxes(p)),{"X Special","X Speed","X Accuracy","Leppa Berry","Potion"})
        self.assertIn("Castelia",boxes(p)["Potion"].toolTip())
        boxes(p)["Potion"].click()
        self.assertFalse(boxes(r)["Potion"].isChecked())
        r.choose_mode(route.PDF_MODE)
        self.assertEqual(set(boxes(r)),{"Ice Heal","Paralyze Heal"})
        boxes(r)["Ice Heal"].click()
        p.choose_mode(route.STANDARD)
        self.assertFalse(boxes(p))
        p.choose_mode(route.PILLARS)
        self.assertEqual(set(boxes(p)),{"X Attack","X Speed","X Special"})
        p.choose_mode(route.LUCKY)
        self.assertEqual(set(boxes(p)),{"X Attack","X Speed","X Special","X Accuracy","Leppa Berry"})
        p.choose_mode("Default")
        p.forward()
        p.show_setup()
        self.assertTrue(boxes(p)["Potion"].isChecked())
        reset=next(b for b in p.scroll.widget().findChildren(app.QPushButton) if b.text()=="Reset")
        reset.click()
        self.assertFalse(boxes(p)["Potion"].isChecked())
        self.assertTrue(boxes(r)["Ice Heal"].isChecked())
        self.assertFalse(boxes(self.open_window().right)["Ice Heal"].isChecked())

    def test_guide_button_uses_the_selected_route(self):
        self.right.choose_mode(route.PDF_MODE)
        self.right.go(0)
        self.left.go(0)
        with patch.object(self.window, "refresh") as refresh, patch.object(self.right, "open_pdf") as pdf:
            self.right.syncbtn.click()
            pdf.assert_called_once()
            refresh.assert_not_called()
            self.left.syncbtn.click()
            refresh.assert_called_once()

    def test_route_menu_and_independent_variant_progress(self):
        menu = app.Menu(self.left)
        self.left.add_routes(menu)
        self.assertEqual([a.text() for a in menu.actions()],
                         ["Starry Dance (Vee)", "Prehistoric 5", "6 Pillars", "Reckless Slash", "7 Hells"])
        choices = menu.actions()[-1].menu().actions()
        self.assertEqual([a.text() for a in choices],
                         ["Standard (no item swap)", "Lucky Girl Syndrome (Meloetta)"])
        self.left.go(4)
        self.right.choose_mode(route.STANDARD)
        self.right.go(12)
        for action, mode, index in [(menu.actions()[2], route.PILLARS, 7),
                                    (menu.actions()[3], route.RECKLESS, 18),
                                    (choices[0], route.STANDARD, 9),
                                    (choices[1], route.LUCKY, 20)]:
            action.trigger()
            self.assertEqual(self.left.mode, mode)
            self.assertTrue(self.left.setup)
            self.left.go(index)
        other = self.open_window()
        self.assertEqual([(p.mode, p.i) for p in other.panels],
                         [(route.LUCKY, 20), (route.STANDARD, 12)])
        for mode, index in [(route.STANDARD, 9), (route.RECKLESS, 18), (route.PILLARS, 7), ("Default", 4)]:
            other.left.choose_mode(mode)
            other.left.prev.click()
            self.assertFalse(other.left.setup)
            self.assertEqual(other.left.i, index)
            self.assertEqual(other.right.i, 12)

    def test_lucky_start_optional_and_item_changes(self):
        p = self.left
        p.choose_mode(route.LUCKY)
        self.assertFalse(p.prev.isEnabled())
        p.next.click()
        self.assertEqual(p.stops[p.i]["name"], "Lavaridge")
        p.show_setup()
        optional = next(b for b in p.scroll.widget().findChildren(app.QPushButton)
                        if "Mossdeep" in b.text())
        optional.click()
        self.assertEqual(p.i, 0)
        p.show_setup()
        p.prev.click()
        self.assertFalse(p.setup)
        self.assertEqual(p.stops[p.i]["name"], "Mossdeep")
        self.assertEqual([s["name"] for s in p.stops if s.get("optional")],
                         ["Mossdeep", "Sootopolis", "Driftveil", "Olivine", "Blackthorn"])
        for town, item in [("Sootopolis", "Specs"), ("Vermilion", "Scarf"),
                           ("Pastoria", "Specs"), ("Goldenrod", "Specs"), ("Dewford", "Scarf")]:
            p.go(p.find(town))
            self.assertIn(item, p.mini.text())
            self.assertEqual(route.meloetta_item(p.stops[p.i]), "Choice " + item)

    def test_local_guides_ignore_starry_updates(self):
        w = self.window
        with patch.object(w, "refresh") as refresh, patch.object(app.QDesktopServices, "openUrl") as opened:
            for mode in app.GUIDES:
                self.left.choose_mode(mode)
                self.left.forward()
                self.left.syncbtn.click()
                self.assertEqual(opened.call_args.args[0].toString(), app.GUIDES[mode]["guide"])
            refresh.assert_not_called()
        self.left.go(15)
        self.right.choose_mode(route.PILLARS)
        self.right.go(8)
        with patch.object(w, "online", True), patch.object(w.network, "submit") as submit:
            w.refresh()
            submit.assert_not_called()
        fresh = copy.deepcopy(w.data)
        fresh["routes"]["Default"].reverse()
        w.apply_download(fresh)
        self.assertEqual([(p.mode,p.i) for p in w.panels], [(route.LUCKY,15), (route.PILLARS,8)])

    def test_guide_data_and_detection(self):
        expected = {route.PILLARS: (31, "Nacrene"), route.STANDARD: (28, "Olivine"),
                    route.LUCKY: (34, "Blackthorn"), route.RECKLESS: (32, "Mahogany")}
        for mode, (count, last) in expected.items():
            stops = app.GUIDES[mode]["stops"]
            names = [s["name"] for s in stops]
            towns = list(dict.fromkeys(map(route.city, stops)))
            self.assertEqual(len(names), count)
            self.assertEqual(len(set(names)), count)
            self.assertEqual(names[-1], last)
            self.assertEqual({s["region"] for s in stops}, route.REGIONS)
            self.assertEqual(len(app.STARTING_ITEMS[mode]), 6)
            order=("Grass","Fire","Water") if mode==route.RECKLESS else ("Fire","Grass","Water")
            self.assertEqual([n for n in names if n.startswith("Striaton")],
                             ["Striaton "+tab for tab in order])
            for s in stops:
                self.assertIn(s["name"], route.LEADERS)
                self.assertEqual(len(s["leads"]), 2)
                if s["lines"][0]==route.MATCH_OPENING:
                    self.assertTrue(s["solves"][0].opening)
                else:
                    self.assertIn(" + ", s["lines"][0])
                self.assertEqual(route.identify(route.city(s)+" City", towns), route.city(s))
                self.assertTrue(app.opening(s,mode))
            first = names.index("Striaton "+order[0])
            self.assertEqual(route.upcoming(stops,first,1), [first+3])
        stops = app.GUIDES[route.PILLARS]["stops"]
        self.assertEqual(route.destination(stops,15,"Olivine"),15)
        self.assertEqual(route.destination(stops,16,"Olivine"),18)
        for mode in (route.STANDARD,route.LUCKY):
            stops = app.GUIDES[mode]["stops"]
            i = next(i for i,s in enumerate(stops) if s["name"] == "Nimbasa")
            self.assertEqual(route.destination(stops,i,"Castelia"),i)

    def test_preview_teams(self):
        p=self.left
        for mode in p.modes():
            p.choose_mode(mode)
            for stop in p.stops:
                plain,rich=app.preview_leads(stop)
                self.assertEqual(plain.count(" + "),1)
                self.assertGreaterEqual(rich.count("color:"),2)
                if mode!=route.PDF_MODE:
                    self.assertEqual(plain," + ".join(stop["leads"]))
                else:
                    for mon in plain.replace(" or "," + ").split(" + "):
                        self.assertIn(mon,app.PDF_NAMES.values())
        p.choose_mode("Default")
        p.go(p.find("Eterna"))
        row=p.scroll.widget().findChild(app.Preview)
        self.assertIn("Blastoise + Weezing",row.accessibleName())
        self.assertIn(app.TINT["Blastoise"],row.sub.text())
        self.assertIn(app.TINT["Weezing"],row.sub.text())
        self.assertNotIn("Fake Out",row.sub.text())
        self.assertIn("Fake Out",row.toolTip())
        row.click()
        self.assertEqual(p.stops[p.i]["name"],"Pastoria")
        self.assertIn("Fake Out",p.mini.text())
        p.choose_mode(route.PDF_MODE)
        p.go(p.find("Pewter"))
        row=p.scroll.widget().findChild(app.Preview)
        self.assertIn("Torkoal + Archeops or Blastoise",row.accessibleName())
        self.assertIn(app.PDF_COLORS["Arch"],row.sub.text())
