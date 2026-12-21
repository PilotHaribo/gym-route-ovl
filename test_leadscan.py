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


def battle_image(left,right,stacked=False,offset=0):
    image = app.QImage(300 if stacked else 580,100 if stacked else 48+offset,app.QImage.Format_RGB888)
    image.fill(app.QColor("#202536"))
    painter = app.QPainter(image)
    painter.setFont(app.font(24,600))
    painter.setPen(app.QColor("#ffffff"))
    painter.drawText(10,32,left)
    painter.drawText(10 if stacked else 300,82 if stacked else 32+offset,right)
    painter.end()
    return bytes(image.constBits()),image.width(),image.height(),image.bytesPerLine()


def scenery(text,terrain,inside=False,offset=0,white=False,shade="#efede6",marker="CITY"):
    image=app.QImage(246,30,app.QImage.Format_RGB888)
    painter=app.QPainter(image)
    palettes=[
        ("#69a579","#d8da9b","#aac164","#f3dfae"),
        ("#85c9f5","#fffbed","#f4f4ef","#e7f1f8"),
        ("#82837e","#e8e1da","#c49d7d","#f0e2d5"),
        ("#364946","#6b9046","#d8e77d","#daedc0"),
        ("#181820",)*4,
        ("#409da4",)*4,
    ]
    for y in range(0,30,6):
        for x in range(0,246,7):
            color=palettes[terrain][(x//7+y//6+offset)%4]
            painter.fillRect(x,y,7,6,app.QColor(color))
    def draw(x,y,line,size,color):
        painter.setFont(app.font(size,600))
        painter.setPen(app.QColor("#12141d"))
        for dx,dy in [(1,1),(0,1),(1,0),(-1,0),(0,-1),(-1,-1)]:
            painter.drawText(x+dx,y+dy,line)
        painter.setPen(app.QColor(color))
        painter.drawText(x,y,line)
        return painter.fontMetrics().horizontalAdvance(line)
    x=draw(5,19,text,17,"#ffffff" if white else shade)
    draw(11+x,16,("INSIDE" if inside else marker)+" · CH 4",13,"#ffffff" if white else "#d1d6e0")
    painter.end()
    return bytes(image.constBits()),image.width(),image.height(),image.bytesPerLine()


class LeadRules(unittest.TestCase):
    def test_outlined_locations_on_patterned_scenery(self):
        towns=list(route.GYM_REGIONS)
        for terrain in range(4):
            for name in ("Violet City","Lavaridge Town","Cinnabar Island","Blackthorn City"):
                for indoor in (False,True):
                    box=scenery(name,terrain,indoor)
                    result,text=vision.recognize(box,towns)
                    self.assertEqual(result,name.split()[0],(terrain,indoor,name,text))
            for invalid in ("","Route 12","Visit Violet City","Violet City + Olivine","New Mauville"):
                self.assertIsNone(vision.recognize(scenery(invalid,terrain),towns)[0],invalid)
        self.assertIsNone(vision.recognize(scenery("Violet City",1),["Olivine"])[0])

    def test_smaller_marker_with_unreadable_channel(self):
        towns=list(route.GYM_REGIONS)
        for label,expected in [("Saffron City","Saffron"),("Celadon City","Celadon"),
                               ("Fuchsia City","Fuchsia"),("Lavaridge Town","Lavaridge"),
                               ("Violet City + Olivine",None),("Violet City INSIDE Olivine",None),
                               ("Visit Violet City",None),("Mau...",None),("Route 12",None)]:
            raw,_,_,stride=scenery(label,4,white=True,marker="VIZAGE")
            f=(raw[:stride*29],209,29,stride)
            found,text=vision.recognize(f,towns)
            self.assertEqual(found,expected,(label,text))

    def test_outdoor_label_color_variations(self):
        towns=list(route.GYM_REGIONS)
        for shade in ("#dedede","#ffefcd"):
            for terrain in range(4):
                for label,expected in [("Violet City","Violet"),("Mauville City","Mauville"),
                                       ("Route 12",None),("Visit Violet City",None)]:
                    found,text=vision.recognize(scenery(label,terrain,shade=shade),towns)
                    self.assertEqual(found,expected,(shade,terrain,label,text))

    def test_reckless_slash_conditions(self):
        stops={s["name"]:s for s in app.GUIDES[route.RECKLESS]["stops"]}
        self.assertEqual(stops["Fortree"]["leads"],["Vanilluxe","Meloetta"])
        self.assertEqual(set(route.checklist(stops.values())),{"X Attack","X Special","X Accuracy"})
        self.assertEqual([s["name"] for s in stops.values() if s.get("optional")],["Driftveil"])
        self.assertEqual({name for name,s in stops.items() if s["lines"][0]==route.MATCH_OPENING},
                         {"Oreburgh","Sunyshore","Vermilion","Pewter","Mahogany"})
        for name,pair,expected in [
                ("Lavaridge",("Arcanine Lv. 84",),None),
                ("Lavaridge",("Arcanine Lv. 85",),"X Special"),
                ("Oreburgh",("Excadrill","Tyranitar"),"Assurance"),
                ("Oreburgh",("Excadrill",),None),
                ("Fortree",("Noctowl","Altaria"),"turn 3"),
                ("Pastoria",("Feraligatr",),"Eruption"),
                ("Azalea",("Scizor","Butterfree"),None),
                ("Azalea",("Butterfree","Yanmega"),"Assurance"),
                ("Ecruteak",("Hypno","Ariados"),"Incinerate"),
                ("Mistralton",("Pelipper",),None),
                ("Mahogany",("Walrein",),"Sunny Day")]:
            stop=stops[name]
            scan=leadscan.LeadScan(stop["lines"],stop.get("solves"))
            for _ in range(2):
                scan.observe(readings(scan,*pair))
            if expected:
                self.assertIsNotNone(scan.line,(name,pair))
                self.assertIn(expected,scan.solves[scan.line].action)
            else:
                self.assertIsNone(scan.line,(name,pair))

    def test_structured_conditions_ignore_display_wording(self):
        entry={"condition":"An alternate opening","action":"Use turn 2 move.",
               "opening":[["Golem","Onix"],[{"name":"Arcanine","level":85}]],"turn2":"Corsola"}
        solve=leadscan.read_solve(1,entry)
        with patch.object(leadscan,"rules_for",side_effect=AssertionError):
            scan=leadscan.LeadScan(["open",solve.text()],[solve])
            self.assertEqual(scan.names,{"golem","onix","arcanine","corsola"})
            self.assertFalse(scan.openers[0].matches(readings(scan,"Golem")))
            self.assertTrue(scan.openers[0].matches(readings(scan,"Onix","Golem")))
            self.assertFalse(scan.openers[1].matches(readings(scan,"Arcanine Lv. 84")))
            self.assertEqual(scan.followups[0].first.name,"corsola")
        for field,value in [("opening","Onix"),("opening",[[]]),("opening",[["A","B","C"]]),
                            ("turn2",{"name":"Onix","level":True}),("turn3","Typhlosion"),
                            ("action",None),("condition","")]:
            with self.subTest(field=field),self.assertRaises(ValueError):
                leadscan.read_solve(1,dict(entry,**{field:value}))

    def test_migrated_conditions_match_original_guides(self):
        pdf=route.checked_stops(route.read_json(route.ROOT/"prehistoric.json"),route.PDF_MODE)
        for stops,count in [(pdf,6),(app.GUIDES[route.PILLARS]["stops"],45),
                            (app.GUIDES[route.STANDARD]["stops"],7),(app.GUIDES[route.LUCKY]["stops"],25)]:
            total=0
            for s in stops:
                scan=leadscan.LeadScan(s["lines"],s.get("solves",()))
                self.assertEqual(scan.openers,leadscan.rules_for(s["lines"]))
                self.assertEqual(scan.followups,tuple(leadscan.followup_rules(s["lines"])))
                total+=len(scan.openers)
            self.assertEqual(total,count)
    def test_outdoor_city_pixels(self):
        towns=["Violet","Blackthorn","Goldenrod"]
        for background in ("#101721","#66af72","#99cadd","#bedaca","#f1f1f1"):
            for town in towns:
                image=app.QImage(293,35,app.QImage.Format_RGB888)
                image.fill(app.QColor(background))
                painter=app.QPainter(image)
                def draw(x,y,text,size):
                    painter.setFont(app.font(size,600))
                    painter.setPen(app.QColor("#15151a"))
                    for dx,dy in [(1,1),(0,1),(1,0),(-1,0),(0,-1)]:
                        painter.drawText(x+dx,y+dy,text)
                    painter.setPen(app.QColor("white"))
                    painter.drawText(x,y,text)
                    return painter.fontMetrics().horizontalAdvance(text)
                draw(6+draw(5,19,town+" City",17),16,"CH 4",13)
                draw(25,42,"Thu 16:46   Winter   Clear",14)
                painter.end()
                pixels=bytes(image.constBits()),293,35,image.bytesPerLine()
                found,text=vision.recognize(pixels,towns)
                self.assertEqual(found,town,(background,text))

    def test_exact_label_and_level(self):
        names = {"arcanine"}
        for label in ("Arcanine Lv. 85", "ARCANINE♂ Lv85", "Arcanine ♀ Level 85", "Lv.85 Arcanine"):
            self.assertEqual(leadscan.identify(label,names),leadscan.Opponent("arcanine",85))
        for label in ("", "Enemy Arcanine", "Arcanine used Fire Blast", "Arcanine / Houndoom",
                      "Arcanine Lv. 999", "Arcanine Lv. 0", "Arcani", None):
            self.assertIsNone(leadscan.identify(label,names))
        scan = leadscan.LeadScan(["open","Vs. Lv. 85 Arcanine: move"])
        for label in ("Arcanine", "Arcanine", "Arcanine Lv. 84", "Arcanine Lv. 85"):
            scan.observe(readings(scan,label))
            self.assertIsNone(scan.line)
        scan.observe(readings(scan,"Arcanine Lv. 85"))
        self.assertEqual(scan.line,1)

    def test_guide_cases(self):
        data = route.read_json(route.ROOT/"snapshot.json")["routes"]["Default"]
        pdf = route.checked_stops(route.read_json(route.ROOT/"prehistoric.json"),route.PDF_MODE)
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
                stop = next(s for s in stops if s["name"]==city)
                lines = stop["lines"]
                scan = leadscan.LeadScan(lines,stop.get("solves"))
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
        scan = leadscan.LeadScan(lines)
        for _ in range(2):
            scan.observe(readings(scan,"Zapdos",""))
        self.assertIsNone(scan.line)

    def test_only_explicit_turn_two_conditions(self):
        routes={"Default":route.read_json(route.ROOT/"snapshot.json")["routes"]["Default"],
                route.PDF_MODE:route.checked_stops(route.read_json(route.ROOT/"prehistoric.json"),route.PDF_MODE),
                **{name:g["stops"] for name,g in app.GUIDES.items()}}
        matches={}
        for mode,stops in routes.items():
            for stop in stops:
                second=leadscan.LeadScan(stop["lines"],stop.get("solves")).followups
                if second:
                    matches[mode,stop["name"]]={rule.first.name for rule in second}
        self.assertEqual(matches,{(route.PDF_MODE,"Pewter"):{"toxicroak"},
                                  (route.LUCKY,"Sootopolis"):{"corsola"},
                                  (route.LUCKY,"Driftveil"):{"seismitoad"}})

    def test_conflicts_and_replacements(self):
        lines = ["open","Vs. Pelipper: move","Vs. Pidgeot: other"]
        for pair in [("Pidgeot","Pelipper"),("Farfetchd Lv.80","Swellow Lv.81")]:
            scan=leadscan.LeadScan(lines)
            for _ in range(2):
                scan.observe(readings(scan,*pair))
            self.assertTrue(scan.locked)
            for _ in range(2):
                scan.observe(readings(scan,"Pelipper",""))
            self.assertIsNone(scan.line)
        scan=leadscan.LeadScan(lines)
        for text in ("Pelipper","","Pelipper","Pidgeot","Pidgeot","Pelipper","Pelipper"):
            scan.observe(readings(scan,text))
        self.assertEqual(scan.line,2)

    def test_partial_openings_cannot_become_late_starry_matches(self):
        lines=route.read_json(route.ROOT/"snapshot.json")["routes"]["Default"][2]["lines"]
        for label in ("Farfetch'd Lv. 80\nArticuno Lv. 82","Articuno Lv. 82"):
            scan=leadscan.LeadScan(lines)
            rivals=leadscan.extract(label,scan.names)
            self.assertEqual(len(rivals),len(label.splitlines()))
            for _ in range(2):
                scan.observe(rivals)
            self.assertTrue(scan.locked)
            for _ in range(2):
                scan.observe(readings(scan,"Pelipper Lv. 80"))
            self.assertIsNone(scan.line)
        scan=leadscan.LeadScan(lines)
        with patch.object(leadscan,"monotonic",side_effect=[0,60,61,67]):
            scan.observe(())
            scan.observe(readings(scan,"Articuno Lv. 82"))
            scan.observe(())
            scan.observe(readings(scan,"Pelipper"))
            self.assertTrue(scan.locked)
            self.assertIsNone(scan.line)

    def test_combined_area_and_city_ocr_mode(self):
        names={"arcanine","houndoom"}
        for stacked,offset in [(False,0),(True,0),(False,40)]:
            image=battle_image("Arcanine Lv. 85","Houndoom Lv. 80",stacked,offset)
            self.assertCountEqual(vision.read_opponents(image,names),[
                leadscan.Opponent("arcanine",85),leadscan.Opponent("houndoom",80)])
            self.assertEqual(vision.recognize(frame("Violet City"),["Violet"])[0],"Violet")

    def test_only_one_name_matters(self):
        scan=leadscan.LeadScan(["open","Vs. Pelipper: move","Vs. Pidgeot: other"])
        scan.observe(vision.read_opponents(battle_image("Pelipper","Venusaur Lv. 80"),scan.names))
        self.assertIsNone(scan.line)
        scan.observe(vision.read_opponents(battle_image("","Pelipper"),scan.names))
        self.assertEqual(scan.line,1)
        self.assertFalse(leadscan.extract("Pelipper used Rain Dance",scan.names))
        self.assertFalse(leadscan.extract("PelipperXYZ",scan.names))

    def test_isolated_ocr_failures(self):
        with patch.object(vision,"recognize",side_effect=RuntimeError()), patch.object(
                vision,"read_opponents",return_value=(leadscan.Opponent("x"),)):
            result=vision.scan_panel(1,[],[2],{"x"})
        self.assertTrue(result.city_error)
        self.assertEqual(result.opponents,(leadscan.Opponent("x"),))
        self.assertNotIn("private",repr(result))
        with patch.object(vision,"recognize",return_value=("Violet","Violet")), patch.object(
                vision,"read_opponents",side_effect=RuntimeError()):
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

    def test_vee_lavaridge_level_from_battle_area(self):
        p=self.left
        p.go(p.find("Lavaridge"))
        for level,stacked in [("85",False),("85",True),("84",True),("86",False),("",False)]:
            p.set_opponent_area(self.two)
            pair=["Arcanine"+(" Lv. "+level if level else ""),"Torkoal Lv. 80"]
            if stacked:
                pair.reverse()
            with patch.object(p,"frame",return_value=battle_image(*pair,stacked)):
                for _ in range(2):
                    p.capture()
                    p.read.result(timeout=10)
                    p.poll()
            if level=="85":
                row=p.lead_labels[p.lead_scan.line]
                self.assertIn("Lv. 85 Arcanine",row.text())
                self.assertIn("Helping Hand",row.text())
                self.assertIn("✓",row.text())
            else:
                self.assertIsNone(p.lead_scan.line)

    def test_vee_saffron_celadon_fuchsia_outdoors(self):
        p=self.left
        p.go(p.find("Saffron"))
        p.finish_select([self.one[0],11,32,209,29])
        for expected in ("Celadon","Fuchsia"):
            before=p.i
            for attempt in range(8):
                label="Route 7" if attempt<6 else expected+" City"
                raw,_,_,stride=scenery(label,4,white=True,marker="VILLAGE")
                with patch.object(p,"frame",return_value=(raw[:stride*29],209,29,stride)):
                    p.capture()
                    p.read.result(timeout=10)
                    p.poll()
                if attempt==5:
                    self.assertIn("Check label",p.tracker.text())
                    self.assertIn("Still scanning",p.tracker.toolTip())
                if attempt<7:
                    self.assertEqual(p.i,before)
            self.assertEqual(route.city(p.stops[p.i]),expected,p.scan_note)

    def test_olivine_to_goldenrod_before_entering_gym(self):
        # Replay the filmed route with the CITY marker visible to Tesseract.
        p=self.left
        p.forward()
        p.finish_select([self.one[0],0,0,246,30])
        for i,(town,terrain,inside) in enumerate([
                ("Olivine",5,False),("Olivine",4,False),
                ("Goldenrod",4,False),("Goldenrod",5,False),
                ("Goldenrod",4,True),("Goldenrod",4,True)]):
            pixels=scenery(town+" City",terrain,inside,white=True)
            with patch.object(p,"frame",return_value=pixels):
                p.capture()
                p.read.result(timeout=10)
                p.poll()
            self.assertEqual(p.i,0 if i<3 else 1,(i,p.scan_note))
            if i==1 or i>=3:
                self.assertEqual(p.detector.last,town,p.scan_note)
        self.assertEqual(self.right.i,0)

    def test_recover_outdoors_while_reading_opponents(self):
        p=self.left
        p.choose_mode(route.RECKLESS)
        p.forward()
        p.finish_select([self.one[0],0,0,246,30])
        p.set_opponent_area(self.two)
        blank=scenery("Route 12",1)
        lead=battle_image("","")
        for i in range(10):
            outdoor=scenery("Lavaridge Town",i%4,inside=i>=8,offset=i)
            with patch.object(p,"frame",side_effect=[blank if i<6 else outdoor,lead]):
                p.capture()
                p.read.result(timeout=10)
                p.poll()
            if i==5:
                self.assertIn("Check label",p.tracker.text())
            self.assertEqual(p.i,0 if i<7 else 1)
        self.assertEqual(p.detector.last,"Lavaridge")
        self.assertIsNone(p.lead_scan.line)

    def test_indoor_city_during_lead_scans(self):
        p=self.left
        p.go(p.find("Goldenrod"))
        p.finish_select([self.one[0],0,0,293,35])
        p.set_opponent_area(self.two)
        city=app.QImage(293,35,app.QImage.Format_RGB888)
        city.fill(app.QColor("#141921"))
        painter=app.QPainter(city)
        painter.setPen(app.QColor("#ffffff"))
        painter.setFont(app.font(17,600))
        painter.drawText(5,18,"Violet City")
        painter.setFont(app.font(13,600))
        painter.drawText(105,16,"INSIDE · CH 4")
        painter.drawText(25,41,"Thu 16:46 · Winter · Clear")
        painter.end()
        frames={0:(bytes(city.constBits()),293,35,city.bytesPerLine()),
                30:battle_image("Pelipper","Venusaur",stacked=True)}
        with patch.object(self.window,"covers",return_value=False), patch.object(
                app,"capture_frame",side_effect=lambda screen,x,y,w,h:frames[y]):
            for index in ("Goldenrod","Violet","Violet","Violet"):
                p.capture()
                p.read.result(timeout=12)
                p.poll()
                self.assertEqual(p.stops[p.i]["name"],index,p.scan_note)
        self.assertIn("Violet",p.tracker.text())
        self.assertEqual(p.lead_scan.line,1)
        self.assertEqual(self.right.i,0)

    def test_synthetic_double_battle_and_city(self):
        p=self.right
        p.choose_mode(route.LUCKY)
        p.forward()
        p.finish_select(self.one,battle=True)
        p.finish_select([self.one[0],0,60,150,24])
        frames={0:battle_image("Torkoal","Houndoom"),60:frame("Lavaridge City")}
        with patch.object(self.window,"covers",return_value=False), patch.object(
                app,"capture_frame",side_effect=lambda screen,x,y,w,h:frames[y]) as grab:
            for _ in range(2):
                p.capture()
                p.capture()
                p.read.result(timeout=12)
                p.poll()
            self.assertEqual(grab.call_count,4)
            self.assertEqual(p.detector.last,"Lavaridge")
            self.assertEqual(p.lead_scan.line,1)
            self.assertIn("✓",p.lead_labels[1].text())
            self.assertEqual(self.left.i,0)
            p.capture()
            self.assertEqual(grab.call_count,5)  # Only the city after confirmation.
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
            p.set_opponent_area(self.one)
        for _ in range(2):
            self.submit(self.left,"Pelipper")
            self.submit(self.right,"Pidgeot")
        self.assertEqual((self.left.lead_scan.line,self.right.lead_scan.line),(1,2))
        self.left.toggle_leads()
        self.left.toggle_leads()
        for _ in range(2):
            self.submit(self.left,"Pidgeot")
        self.assertEqual(self.left.lead_scan.line,1)
        self.left.forward()
        self.assertIsNone(self.left.lead_scan.line)
        self.assertEqual(self.right.lead_scan.line,2)
        self.right.choose_mode(route.PILLARS)
        self.assertIsNone(self.right.lead_scan.line)

    def test_second_turn_is_scoped_to_the_current_fight(self):
        p=self.left
        p.set_opponent_area(self.one)
        for mode,town,target,opener in [(route.PDF_MODE,"Pewter","Toxicroak",None),
                                        (route.LUCKY,"Sootopolis","Corsola","Lapras"),
                                        (route.LUCKY,"Driftveil","Seismitoad","Sableye")]:
            p.choose_mode(mode)
            p.go(p.find(town))
            for _ in range(2):
                self.submit(p,"Articuno Lv. 82")
            self.assertTrue(p.lead_scan.watching)
            self.assertEqual(p.lead_scan.names,{target.lower()})
            self.assertIn("Watching "+target,p.lead_status.text())
            for name in (target,"",opener or "Articuno",opener or "Articuno",target):
                self.submit(p,name)
                self.assertIsNone(p.lead_scan.line)
            self.submit(p,target)
            line=p.lead_scan.line
            self.assertIsNotNone(line)
            self.assertTrue(p.lead_scan.locked)
            self.assertEqual(p.lead_labels[line].textFormat(),app.Qt.RichText)
            self.assertIn("✓",p.lead_labels[line].text())
            p.toggle_fold()
            self.assertIn(target,p.mini.text())
            if town=="Pewter":
                self.assertIn("Heatran (Plume) + Typh (Plume)",p.mini.text())
                self.assertNotIn("swap Blast",p.mini.text())
            p.toggle_fold()
            p.forward()
            self.assertFalse(p.lead_scan.watching)
            self.assertIsNone(p.lead_scan.line)

    def test_followup_replaces_only_the_opening_highlight(self):
        p=self.left
        p.set_opponent_area(self.one)
        p.choose_mode(route.LUCKY)
        p.go(p.find("Sootopolis"))
        for _ in range(2):
            self.submit(p,"Lapras")
        self.assertTrue(p.lead_scan.watching)
        p.toggle_fold()
        with patch.object(leadscan,"monotonic",return_value=10**9):
            for _ in range(6):
                self.submit(p,"Vaporeon Lv. 80")
            self.assertEqual(p.mini.text().count("✓"),1)
            for _ in range(2):
                self.submit(p,"Corsola")
        self.assertIn("Corsola",p.mini.text())
        self.assertNotIn("Lapras",p.mini.text())
        p.toggle_fold()
        self.assertEqual(sum("✓" in r.text() for r in p.lead_labels.values()),1)
        p.choose_mode(route.PDF_MODE)
        p.go(p.find("Pewter"))
        for _ in range(2):
            self.submit(p,"Toxicroak")
        self.assertTrue(p.lead_scan.locked)
        self.assertIn("swap Blast",p.lead_labels[p.lead_scan.line].text())
        self.assertIn("#183c3e",p.lead_labels[p.lead_scan.line+1].styleSheet())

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
        p.set_opponent_area(self.one)
        p.finish_select(None,battle=True)
        self.assertEqual(p.opponents[0]["box"],self.one)
        p.clear_opponents()
        self.assertFalse(p.leads_enabled)
        self.assertTrue(p.leadbar.isHidden())

    def test_capture_warning_shared_until_restart(self):
        with patch.object(app,"Picker"),patch.object(app.QMessageBox,"question",
                side_effect=[app.QMessageBox.Cancel,app.QMessageBox.Yes,app.QMessageBox.Yes]) as question:
            self.left.select()
            self.assertFalse(self.window.selecting)
            self.right.select(battle=True)
            self.right.finish_select(self.one,battle=True)
            self.right.clear_opponents()
            self.left.select()
            self.left.finish_select(self.two)
            self.right.select(battle=True)
            self.right.finish_select(None,battle=True)
            self.assertEqual(question.call_count,2)
            other=self.open_window()
            other.left.select()
            other.left.finish_select(None)
            self.assertEqual(question.call_count,3)

    def test_rustboro_select_leads_on_either_panel(self):
        left,right=self.left,self.right
        for p,mode,box in [(left,route.LUCKY,self.one),(right,route.PILLARS,self.two)]:
            p.choose_mode(mode)
            p.go(p.find("Rustboro"))
            self.assertTrue(p.select_leads.isVisibleTo(self.window))
            with patch.object(p,"select") as select:
                p.select_leads.click()
                select.assert_called_once_with(battle=True)
            p.finish_select(box,battle=True)
            self.assertTrue(p.select_leads.isHidden())
            self.assertTrue(p.leadbar.isVisibleTo(self.window))
        self.assertIn("Scanning",left.lead_status.text())
        self.assertEqual(right.lead_status.text(),"No lead rule")
        self.assertFalse(right.rescan.isEnabled())
        right.forward()
        self.assertTrue(right.rescan.isEnabled())
        self.assertIn("Scanning",right.lead_status.text())
        for _ in range(2):
            self.submit(left,"Tyranitar","Relicanth")
            self.submit(right,"Chansey")
        left.detector.observe("Rustboro")
        left.detector.observe("Rustboro")
        self.window.capture_acknowledged=True
        with patch.object(app,"Picker"):
            right.select(battle=True)
            right.finish_select(None,battle=True)
        self.assertEqual(left.detector.last,"Rustboro")
        self.assertTrue(left.lead_scan.locked)
        self.assertEqual(right.opponents[0]["box"],self.two)
        right.clear_opponents()
        self.assertTrue(right.select_leads.isVisibleTo(self.window))
        self.assertFalse(left.select_leads.isVisibleTo(self.window))
        self.assertIn("Tyranitar",left.lead_status.text())

    def test_four_areas_in_parallel_and_independent_pause(self):
        import threading
        w=self.window
        left,right=w.panels
        frames={0:frame("Fortree City"),50:battle_image("Altaria","Golem",True),
                160:frame("Petalburg City"),210:battle_image("Chansey","Onix",True)}
        for p,mode,y in [(left,route.LUCKY,0),(right,route.PILLARS,160)]:
            p.choose_mode(mode)
            p.go(p.find("Fortree" if p is left else "Petalburg"))
            p.finish_select([self.one[0],0,y,300,48])
            p.set_opponent_area([self.one[0],0,y+50,300,100])
        barrier=threading.Barrier(2)
        def scan(*args):
            barrier.wait(timeout=10)
            return vision.scan_panel(*args)
        def cycle():
            w.capture()
            for p in w.panels:
                if p.read:
                    p.read.result(timeout=12)
            w.poll()
        with patch.object(w,"covers",return_value=False),patch.object(
                app,"capture_frame",side_effect=lambda screen,x,y,width,h:frames[y]) as grab:
            with patch.object(app,"scan_panel",side_effect=scan):
                cycle()
                cycle()
            self.assertEqual(grab.call_count,8)
            self.assertEqual((left.detector.last,right.detector.last),("Fortree","Petalburg"))
            self.assertIn("Altaria",left.lead_status.text())
            self.assertIn("Chansey",right.lead_status.text())
            left.track()
            left.toggle_leads()
            right.rescan.click()
            grab.reset_mock()
            cycle()
            self.assertEqual([call.args[2] for call in grab.call_args_list],[160,210])
            cycle()
            self.assertIn("Chansey",right.lead_status.text())
            self.assertTrue(left.lead_scan.locked)
            self.assertFalse(left.leads_enabled)
            self.assertFalse(left.enabled)
            self.assertEqual(left.i,left.find("Fortree"))

    def test_stale_read_and_capture_gates(self):
        p=self.right
        p.set_opponent_area(self.one)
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
        p.set_opponent_area(self.one)
        p.finish_select(self.two)
        p.forward()
        for _ in range(2):
            self.submit(p,"Metagross",town="Violet")
        self.assertEqual(p.i,2)
        self.assertIsNone(p.lead_scan.line)
        self.assertIsNone(p.lead_scan.pending)

    def test_only_boxes_and_preferences_persist(self):
        p=self.right
        p.finish_select(self.one,battle=True)
        p.finish_select(self.two,battle=True)
        p.go(2)
        for _ in range(2):
            self.submit(p,"Pelipper","")
        p.toggle_leads()
        self.assertNotIn("pelipper",(self.home/"settings.json").read_text().lower())
        w=self.open_window()
        self.assertFalse(w.right.leads_enabled)
        self.assertEqual(len(w.right.opponents),1)
        self.assertEqual(w.right.opponents[0]["box"],self.two)
        self.assertFalse(any(w.left.opponents))
        w.right.clear_opponents()
        self.assertFalse(any(self.open_window().right.opponents))

    def test_legacy_boxes_stay_separate_until_redrawn(self):
        display=next(d for d in app.display_list() if d[0]==self.one[0])
        entries=[dict(box=b,display=display) for b in (self.one,self.two)]
        route.save(self.home/"settings.json",dict(opponents=entries,leads_enabled=True))
        p=self.open_window().left
        self.assertEqual(p.opponents,entries)
        self.assertTrue(p.leads_enabled)
        area=[self.one[0],0,0,320,205]
        p.set_opponent_area(area)
        self.assertEqual(self.open_window().left.opponents,[dict(box=area,display=display)])
        self.assertFalse(app.state.valid_box(area,[display]))

    def test_note_ends_multi_turn_highlight(self):
        p=self.left
        p.set_opponent_area(self.one)
        index=p.find("Opelucid")
        lines=["Eruption + Blizzard","Vs. Hydreigon:","Fake Out + Explosion",
               "nOtE: Check HP","Eruption + Hyper Voice"]
        with patch.dict(p.stops[index],lines=lines):
            p.go(index)
            for _ in range(2):
                self.submit(p,"Hydreigon")
            self.assertIn("#183c3e",p.lead_labels[2].styleSheet())
            self.assertNotIn(3,p.lead_labels)
            self.assertNotIn("#183c3e",p.lead_labels[4].styleSheet())
            p.toggle_fold()
            self.assertIn("Fake Out",p.mini.text())
            self.assertNotIn("Check HP",p.mini.text())

    def test_multi_turn_and_folded(self):
        p=self.left
        p.set_opponent_area(self.one)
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
