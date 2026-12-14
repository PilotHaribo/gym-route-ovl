"""gym-route-ovl — companion overlay. Run with Python 3.12 and PySide6."""
import os
import sys
import re
import json
import time
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path
from route import APP_NAME, VERSION, ROOT, HOME, LEGACY_HOME, URL, LEADERS, Detector, download, load, save, upcoming, city

WIN = sys.platform=="win32"
if WIN and (ROOT/"Runtime"/"PySide6").exists():
    libs = ROOT/"Runtime"/"PySide6"
    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(libs/"plugins"/"platforms")
    dll_path = os.add_dll_directory(str(libs))
from PySide6.QtCore import (Qt, QEvent, QPoint, QPointF, QRect, QTimer, QSize, QUrl,
                            QEasingCurve, QVariantAnimation, QPropertyAnimation)
from PySide6.QtGui import (QColor, QPainter, QPolygon, QLinearGradient, QFont,
                           QIcon, QPixmap, QImage, QDesktopServices, QCursor, QPainterPath, QPen)
from PySide6.QtWidgets import (QWidget, QFrame, QVBoxLayout, QHBoxLayout, QApplication,
    QPushButton, QLabel, QScrollArea, QMenu, QSizePolicy, QProgressBar, QAbstractButton,
    QGraphicsOpacityEffect, QStyle)
from vision import recognize
from route import PDF_MODE, destination

MINT="#70edd1"
TEXT="#f2f6ff"
DIM="#a0b0c9"
GOLD="#ffcf82"
EDGE="#334056"
BASE="#101623"
PANEL="#1b2537"
HEADER="#172133"
ITEM=re.compile(r"^\w+ to (?:Choice |Life Orb|Wide Lens|Covert Cloak)")
TITLES={"Default":"Starry Dance", PDF_MODE:PDF_MODE}

def marked(s,full=False):
    return (s["name"] if full else city(s))+(" ★" if s["star"] else "")

def reminder(line,before=False):
    raw=line.strip("[]")
    prefix="<span style='color:#a0b0c9'>Before   ·   </span>" if before else ""
    note=re.match(r"^(Note:?)(.*)$",raw)
    if note:
        body="<b style='color:#ffcf82'>"+note[1]+"</b>"+escape(note[2])
    elif raw.startswith("RNG"):
        body=escape(raw)
    else:
        body="<b style='color:"+ (MINT if raw.startswith(("Heal","PC Reset")) else GOLD)+"'>"+escape(raw)+"</b>"
    return label(prefix+body,13,"#efe5d8",400,True,True)

PDF_COLORS={"Arch":"#86e4ff","Heatran":"#ffc174","Blast":"#91b6ff","Typh":"#ff959d","Tork":"#a1e898"}

def pair_html(line):
    return re.sub(r"\b(Arch|Heatran|Blast|Typh|Tork)\b(?: \([^()]+\))?",lambda m:
                  f"<span style='color:{PDF_COLORS[m[1]]}'>{m[0]}</span>",escape(line))
TINT={"Blastoise":"#84baff","Vanilluxe":"#94ebff","Weezing":"#cbb0ff",
      "Meloetta":"#ffabd4","Typhlosion":"#ff9896"}

# The first two rows are the Olivine leads. Keep the lists available offline.
STARTING_ITEMS = {
    # https://pokepast.es/982e0a5290d40564
    "Default": [
        ("Typhlosion", "Choice Specs", TINT["Typhlosion"]),
        ("Weezing", "Choice Band", TINT["Weezing"]),
        ("Blastoise", "Choice Scarf", TINT["Blastoise"]),
        ("Meloetta", "Choice Specs", TINT["Meloetta"]),
        ("Vanilluxe", "Choice Scarf", TINT["Vanilluxe"]),
    ],
    # https://pokepast.es/61837e2f18d99656
    PDF_MODE: [
        ("Heatran", "Choice Scarf", PDF_COLORS["Heatran"]),
        ("Typhlosion", "Choice Specs", PDF_COLORS["Typh"]),
        ("Blastoise", "Choice Scarf", PDF_COLORS["Blast"]),
        ("Archeops", "Wide Lens", PDF_COLORS["Arch"]),
        ("Torkoal", "Choice Band", PDF_COLORS["Tork"]),
    ],
}

def opening(stop, mode):
    line=stop["lines"][0]
    if mode==PDF_MODE:
        return pair_html(line)
    left,sep,right=line.partition(" + ")
    if not sep or len(stop["leads"])!=2:
        return escape(line)
    def paint(text,mon):
        return f"<span style='color:{TINT.get(mon,TEXT)}'>{escape(text)}</span>"
    first,second=stop["leads"]
    # A switched-in Pokémon performs the attack at Cinnabar.
    lead,switch,follow=right.partition(" switch to ")
    if switch:
        right_html=paint(lead,second)+switch+paint(follow,follow.split(" ")[0])
    else:
        right_html=paint(right,second)
    return paint(left,first)+" <span style='color:#a0b0c9'>+</span> "+right_html

def font(px,weight=500):
    f=QFont("Segoe UI" if WIN else "DejaVu Sans")
    f.setPixelSize(px)
    f.setWeight(QFont.Weight(weight))
    return f

def label(text,size=13,color=TEXT,weight=500,wrap=False,rich=False):
    w=QLabel()
    w.setTextFormat(Qt.RichText if rich else Qt.PlainText)
    w.setText(text)
    w.setFont(font(size,weight))
    w.setStyleSheet("background:transparent;color:"+color)
    w.setWordWrap(wrap)
    if wrap:
        w.setMinimumWidth(0)
        w.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    return w

def layout(owner=None, horizontal=False, pad=0, spacing=0):
    box=(QHBoxLayout if horizontal else QVBoxLayout)(owner)
    box.setContentsMargins(*((pad,)*4 if type(pad)==int else pad))
    box.setSpacing(spacing)
    return box

def button(text,action,hint="",style="flat",width=None,height=32,size=13):
    b=QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setFont(font(size,600))
    b.setObjectName(style)
    b.setToolTip(hint)
    b.setFixedHeight(height)
    if width:
        b.setFixedWidth(width)
    b.clicked.connect(lambda: action())
    return b

def glyph(name, color=DIM):
    """Draw the small controls at device resolution, independent of symbol fonts."""
    pix = QPixmap(32, 32)
    pix.setDevicePixelRatio(2)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(color), 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    if name == "menu":
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        for x in (3, 8, 13):
            p.drawEllipse(QPointF(x, 8), 1.25, 1.25)
    elif name == "close":
        p.drawLine(4, 4, 12, 12)
        p.drawLine(4, 12, 12, 4)
    elif name in ("minus", "plus"):
        p.drawLine(3, 8, 13, 8)
        if name == "plus":
            p.drawLine(8, 3, 8, 13)
    else:
        points = {"back": [(10, 4), (6, 8), (10, 12)],
                  "next": [(6, 4), (10, 8), (6, 12)],
                  "down": [(4, 6), (8, 10), (12, 6)]}
        p.drawPolyline(QPolygon([QPoint(*xy) for xy in points[name]]))
    p.end()
    return pix

def icon_button(name, action, hint):
    b = button("", action, hint, width=28, height=28)
    b.setIcon(QIcon(glyph(name, TEXT)))
    b.setIconSize(QSize(16, 16))
    b.setAccessibleName(hint)
    return b

def motion_enabled():
    if WIN:
        import ctypes
        enabled = ctypes.c_int()
        # SPI_GETCLIENTAREAANIMATION follows Windows' Animation effects setting.
        if ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0):
            return bool(enabled.value)
    return QApplication.style().styleHint(QStyle.SH_Widget_Animation_Duration) > 0

class Menu(QMenu):
    def __init__(self, parent):
        super().__init__(parent)
        self.host = parent.host
        self.setFont(font(13))
        self.fade = QPropertyAnimation(self, b"windowOpacity", self)
        self.fade.setDuration(110)
        self.fade.setEasingCurve(QEasingCurve.OutCubic)
        self.fade.setStartValue(0.35)
        self.fade.setEndValue(1.0)

    def submenu(self, title):
        child = Menu(self)
        child.setTitle(title)
        self.addMenu(child)
        return child

    def showEvent(self, event):
        super().showEvent(event)
        self.fade.stop()
        if self.host.animations_enabled():
            self.fade.start()
        else:
            self.setWindowOpacity(1)

    def hideEvent(self, event):
        self.fade.stop()
        super().hideEvent(event)

def panel(bg=PANEL,r=10):
    p=QFrame()
    p.setObjectName("surface")
    p.setStyleSheet(f"QFrame#surface{{background:{bg};border-radius:{r}px}}")
    return p

def star(p,x,y,r,color):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    k=max(1,r//3)
    p.drawPolygon(QPolygon([QPoint(x+dx,y+dy) for dx,dy in
        [(0,-r),(k,-k),(r,0),(k,k),(0,r),(-k,k),(-r,0),(-k,-k)]]))

def logo():
    img=QPixmap(60,60)
    img.fill(Qt.transparent)
    p=QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#213b4d"))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(0,0,60,60,16,16)
    star(p,27,32,23,MINT)
    star(p,45,14,9,GOLD)
    p.end()
    return img

class Banner(QWidget):
    def __init__(self, stop, index, total, jump):
        super().__init__()
        self.jump=jump
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(96)
        self.setToolTip("Jump to a gym")
        box=layout(self,pad=(16,8,12,8))
        top=layout(horizontal=True)
        top.addWidget(label(f'{stop["region"]}    /    {index+1:02} of {total:02}',12,MINT,600))
        top.addStretch()
        box.addLayout(top)
        title=escape(city(stop))
        if stop["star"]:
            title+=" <span style='font-size:15px;color:#ffcf82'>★</span>"
        heading=layout(horizontal=True, spacing=4)
        heading.addWidget(label(title,24,TEXT,600,rich=True))
        arrow=label("")
        arrow.setPixmap(glyph("down", TEXT))
        heading.addWidget(arrow)
        heading.addStretch()
        box.addLayout(heading)
        info=LEADERS.get(stop["name"],"Gym")
        if stop.get("note"):
            detail=re.sub(r"^optional(?:, (?:or )?)?","",stop["note"],flags=re.I)
            if detail: info+="   ·   "+detail
        box.addWidget(label(info,12,"#d1e1fc",500))
        for child in self.findChildren(QLabel):
            child.setAttribute(Qt.WA_TransparentForMouseEvents)

    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:
            self.jump()

    def paintEvent(self,event):
        p=QPainter(self)
        w,h=self.width(),self.height()
        p.setPen(Qt.NoPen)
        grad=QLinearGradient(0,0,w,h)
        grad.setColorAt(0,QColor("#1a3246"))
        grad.setColorAt(1,QColor("#323665"))
        p.setBrush(grad)
        p.setRenderHint(QPainter.Antialiasing)
        p.drawRoundedRect(self.rect(),12,12)
        p.setRenderHint(QPainter.Antialiasing,False)
        p.setClipRect(0,0,w,h-10)
        for points,color in [
            ([(0,61),(19,47),(45,64),(84,37),(110,55),(119,52),(170,84)],"#48548b"),
            ([(0,72),(40,49),(69,68),(81,61),(122,84)],"#26385d"),
            ([(0,79),(19,65),(32,71),(65,50),(103,78),(125,72),(159,85)],"#202e50")]:
            p.setBrush(QColor(color))
            p.drawPolygon(QPolygon([QPoint(w-x,y) for x,y in points+[(points[-1][0],94),(0,94)]]))
        for x,y,r in [(27,36,3),(58,45,2),(125,36,5),(100,30,2),(152,59,2),(140,17,2),(75,54,2),(166,24,1)]:
            star(p,w-x,y,r,"#fff2bb" if r>=3 else "#adc1ff")
        p.end()

class Preview(QAbstractButton):
    def __init__(self,stops,i,go):
        super().__init__()
        s=stops[i]
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(lambda:go(i))
        self.setFixedHeight(52)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        self.setToolTip("\n".join([s["name"]]+s["lines"]))
        box=layout(self,True,(8,4,8,4),8)
        num=label(f"{i+1:02}",13,DIM,600)
        num.setAlignment(Qt.AlignCenter)
        num.setFixedSize(32,32)
        num.setStyleSheet("color:#c3d2ee;background:#202c40;border-radius:8px")
        box.addWidget(num)
        details=layout(spacing=2)
        row=layout(horizontal=True,spacing=8)
        row.addWidget(label(city(s),14,TEXT,600))
        if s["star"]:
            row.addWidget(label("★",13,GOLD,700))
        if city(s)=="Striaton":
            row.addWidget(label("·  3 fights",12,DIM,500))
            for fight in stops:
                if city(fight)=="Striaton" and fight is not s and fight["star"]:
                    row.addWidget(label(fight["name"].split()[-1]+" ★",11,GOLD,600))
        row.addStretch()
        row.addWidget(label(s["region"],12,DIM,500))
        details.addLayout(row)
        sub=label("",12,DIM)
        self.line=s["lines"][0]
        self.sub=sub
        sub.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        details.addWidget(sub)
        box.addLayout(details,1)
        arrow=label("")
        arrow.setPixmap(glyph("next"))
        box.addWidget(arrow)
        self.setAccessibleName(f"Jump to {s['name']}")
        for c in self.findChildren(QLabel):
            c.setAttribute(Qt.WA_TransparentForMouseEvents)
    def resizeEvent(self,event):
        self.sub.setText(self.sub.fontMetrics().elidedText(self.line,Qt.ElideRight,self.width()-80))
    def paintEvent(self,event):
        if self.underMouse() or self.hasFocus():
            p=QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(QColor(PANEL))
            p.setPen(QColor(MINT) if self.hasFocus() else Qt.NoPen)
            p.drawRoundedRect(self.rect().adjusted(0,0,-1,-1),8,8)
            p.end()

class Picker(QWidget):
    def __init__(self, screen, callback, side=""):
        super().__init__(None,Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setCursor(Qt.CrossCursor)
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        self.callback=callback
        self.prompt = (side + " panel   ·   " if side else "") + "Drag around the English city name only"
        self.origin=self.rect2=None
    def mousePressEvent(self,e):
        if e.button()!=Qt.LeftButton:
            self.callback(None)
        else:
            self.origin=e.position().toPoint()
    def mouseMoveEvent(self,e):
        if self.origin is not None:
            self.rect2=QRect(self.origin,e.position().toPoint()).normalized().intersected(self.rect())
            self.update()
    def mouseReleaseEvent(self,e):
        if self.origin is None: return
        self.mouseMoveEvent(e)
        r=self.rect2
        if 28<=r.width()<=900 and 9<=r.height()<=180:
            self.callback([self.screen().name(),r.x(),r.y(),r.width(),r.height()])
        else:
            self.origin=self.rect2=None
            self.update()
    def keyPressEvent(self,e):
        if e.key()==Qt.Key_Escape:
            self.callback(None)
    def paintEvent(self,e):
        p=QPainter(self)
        p.fillRect(self.rect(),QColor(6,10,23,98))
        r=self.rect2
        if r:
            p.setCompositionMode(QPainter.CompositionMode_Clear)
            p.fillRect(r,Qt.transparent)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
            p.setPen(QColor(MINT))
            p.drawRect(r)
        rect=QRect(0,0,min(630,self.width()),82)
        rect.moveCenter(self.rect().center())
        if r and r.intersects(rect):
            rect.moveTop(20)
        p.fillRect(rect,QColor(BASE))
        p.setFont(font(16,600))
        p.setPen(QColor(MINT))
        p.drawText(rect.adjusted(0,0,0,-29),Qt.AlignCenter,self.prompt)
        p.setFont(font(12))
        p.setPen(QColor(TEXT))
        p.drawText(rect.adjusted(0,28,0,0),Qt.AlignCenter,"Leave room for longer names. One line, up to 900 × 180.   Esc to cancel.")
        p.end()

CSS="""
QWidget {color:#eef5ff}
QPushButton {color:#d2def1;border:1px solid transparent;border-radius:8px;padding:0 4px;background:transparent}
QPushButton:hover, QPushButton#soft:hover {background:#2b3d59;color:white}
QPushButton#soft {background:#1e2b43}
QPushButton#go {background:#70edd1;color:#102634}
QPushButton#go:hover {background:#a2ffe7}
QPushButton#live {background:#19393d;color:#81f1dc}
QPushButton#live:hover {background:#254f53}
QPushButton:disabled {color:#92a2bb}
QPushButton:focus {border-color:#91dfd1}
QPushButton#go:focus {border-color:#f2f6ff}
QPushButton:pressed, QPushButton#soft:pressed, QPushButton#route:pressed {background:#354660}
QPushButton#go:pressed {background:#57cdb4}
QPushButton#route {text-align:left;color:#edf3ff}
QPushButton#route:hover {background:#26364b}
QToolTip {color:#eef4fe;background:#1a263b;border:1px solid #405276;padding:5px}
QScrollArea {border:0;background:transparent}
QScrollBar:vertical {width:5px;background:transparent}
QScrollBar::handle:vertical {background:#405373;border-radius:2px;min-height:20px}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {background:transparent}
QMenu {background:#172133;border:1px solid #39485f;padding:4px;color:#eef4ff}
QMenu::item {padding:6px 28px;border-radius:6px}
QMenu::item:selected {background:#2b4056;color:#ffffff}
QMenu::item:disabled {color:#a0b0c9}
QMenu::separator {height:1px;background:#334056;margin:4px 8px}
"""

PANEL_WIDTH = 388
PANEL_GAP = 8


class RoutePanel(QWidget):
    def __init__(self, host, cfg, side):
        super().__init__(host)
        self.host = host
        self.cfg = cfg
        self.side = side
        self.setFixedWidth(PANEL_WIDTH)
        self.setFocusPolicy(Qt.ClickFocus)
        self.mode=self.cfg.get("mode","Default")
        if self.mode not in self.modes(): self.mode="Default"
        self.smart=self.cfg.get("smart",True)
        self.transit=False
        self.positions=self.cfg.get("positions",{})
        self.positions.pop("Speedrun",None)
        self.i=self.find(self.cfg.get("gym") if self.cfg.get("mode") in TITLES else self.positions.get(self.mode))
        self.look=self.cfg.get("look",2)
        self.fold=False
        self.setup=True
        self.box=self.cfg.get("box")
        self.enabled=bool(self.box and self.cfg.get("enabled",True))
        self.scan_note = ""
        self.detector = Detector()
        self.reader = ThreadPoolExecutor(1, thread_name_prefix="ocr-" + side)
        self.read = None
        self.epoch=0
        self.pickers=[]
        outer = layout(self, pad=(12,8,12,12), spacing=8)
        bar = layout(horizontal=True, spacing=4)
        self.badge = label("")
        self.badge.setPixmap(logo().scaled(28,28,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        bar.addWidget(self.badge)
        self.brand = label(APP_NAME,14,TEXT,600)
        bar.addWidget(self.brand)
        self.route_title = button("", self.route_menu, "Choose route", "route", height=28)
        self.route_title.setIcon(QIcon(glyph("down")))
        self.route_title.setLayoutDirection(Qt.RightToLeft)
        bar.addWidget(self.route_title)
        bar.addStretch()
        self.mini_city = label("",12,MINT,600)
        bar.addWidget(self.mini_city)
        self.compact = icon_button("minus",self.toggle_fold,"Collapse")
        bar.addWidget(self.compact)
        self.settings = icon_button("menu",lambda: self.menu(anchored=True),"Settings")
        bar.addWidget(self.settings)
        self.exit_button = icon_button("close", self.close_panel, "Exit")
        bar.addWidget(self.exit_button)
        outer.addLayout(bar)
        self.progress=QProgressBar()
        self.progress.setFixedHeight(4)
        self.progress.setTextVisible(False)
        self.progress.setStyleSheet("QProgressBar{background:#24324b;border:0} QProgressBar::chunk{background:#70edd1}")
        outer.addWidget(self.progress)
        self.strip=QWidget()
        strip=layout(self.strip,True,spacing=4)
        self.tracker=button("",self.track,style="soft",height=28,size=12)
        strip.addWidget(self.tracker)
        strip.addStretch()
        self.syncbtn=button("",self.refresh,"Check for route changes now",height=28,size=12)
        strip.addWidget(self.syncbtn)
        outer.addWidget(self.strip)
        self.scroll=QScrollArea()
        self.scroll.viewport().setAutoFillBackground(False)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.addWidget(self.scroll)
        self.mini=label("",14,TEXT,600,True,True)
        outer.addWidget(self.mini)
        foot=layout(horizontal=True,spacing=8)
        self.prev=button("Back",self.backward,"Previous fight","soft",80,36)
        self.jumpbtn=button("Jump",lambda: self.jump(anchored=True),"Choose a gym","soft",80,36)
        self.jumpbtn.setIcon(QIcon(glyph("down")))
        self.jumpbtn.setLayoutDirection(Qt.RightToLeft)
        self.next=button("Next",self.forward,"Next fight","go",height=36)
        self.next.setLayoutDirection(Qt.RightToLeft)
        self.next.setIcon(QIcon(glyph("next","#102634")))
        for b in (self.prev,self.jumpbtn,self.next): foot.addWidget(b)
        outer.insertLayout(2,foot)

    @property
    def stops(self):
        if self.mode == PDF_MODE:
            return self.host.pdf_steps
        return self.host.data["routes"][self.mode]

    def close_panel(self):
        if self.host.dual:
            self.host.toggle_columns(keep=self.host.other(self))
        else:
            self.host.close()

    def route_menu(self):
        menu = Menu(self)
        self.add_routes(menu)
        menu.exec(self.route_title.mapToGlobal(QPoint(0,self.route_title.height())))
        menu.deleteLater()

    def add_routes(self, menu):
        for key in self.modes():
            action = menu.addAction(TITLES[key])
            action.setCheckable(True)
            action.setChecked(self.mode == key)
            action.triggered.connect(lambda checked=False, k=key: self.choose_mode(k))

    def refresh(self):
        if self.mode == PDF_MODE:
            self.open_pdf()
        else:
            self.host.refresh()

    def modes(self):
        return list(TITLES)

    def choose_mode(self,k):
        if k==self.mode: return
        name=self.stops[self.i]["name"]
        self.positions[self.mode]=name
        self.mode=k
        self.i=self.find(self.positions.get(k))
        self.show_setup()
        if k!=PDF_MODE: self.refresh()

    def toggle_smart(self):
        self.smart=not self.smart
        self.reset_scan()
        self.update_status()
        self.persist()

    def find(self,name):
        return next((i for i,s in enumerate(self.stops) if s["name"]==name),0)

    def persist(self):
        self.positions[self.mode]=self.stops[self.i]["name"]
        self.cfg.update(smart=self.smart, positions=self.positions, mode=self.mode,
                        gym=self.stops[self.i]["name"], look=self.look,
                        box=self.box, enabled=self.enabled)
        self.host.persist()

    def show_setup(self):
        self.setup=True
        self.reset_scan()
        self.render()
        self.persist()

    def render_setup(self):
        self.progress.setValue(0)
        self.prev.setIcon(QIcon())
        self.prev.setText("Resume")
        self.prev.setEnabled(self.i>0)
        self.prev.setToolTip("Resume the saved fight" if self.i else "At the first gym")
        self.next.setText("Start  ·  "+city(self.stops[0]))
        self.next.setToolTip("Start from the first gym")
        self.mini_city.hide()
        self.mini.hide()
        self.strip.hide()
        self.scroll.show()
        content=QWidget()
        box=layout(content,spacing=8)
        header=layout(horizontal=True,pad=(4,4,4,0))
        header.addWidget(label("Starting items",18,TEXT,600))
        header.addStretch()
        if self.i:
            header.addWidget(label("Saved  ·  "+self.stops[self.i]["name"],12,DIM,500))
        box.addLayout(header)
        card=panel()
        rows=layout(card,pad=(12,4,12,4))
        for index,(name,item,color) in enumerate(STARTING_ITEMS[self.mode]):
            if index:
                rule=panel("#31405a",0)
                rule.setFixedHeight(1)
                rows.addWidget(rule)
            row=layout(horizontal=True,pad=(0,8,0,8),spacing=8)
            row.addWidget(label(name,14,color,600))
            if index<2 and city(self.stops[0])=="Olivine":
                row.addWidget(label("Lead",12,DIM))
            row.addStretch()
            row.addWidget(label(item,14,TEXT,600))
            rows.addLayout(row)
        box.addWidget(card)
        self.fit_content(content,box)

    def update_header(self):
        compact=self.fold and not self.setup
        dual = self.host.dual and (not self.host.closing_column or self is self.host.moving_panel)
        self.badge.setVisible(not dual)
        self.brand.setText(self.side if dual else APP_NAME)
        self.brand.setVisible(dual or not compact)
        self.brand.setStyleSheet("color:" + (MINT if dual else TEXT))
        self.route_title.setText(TITLES[self.mode])
        self.exit_button.setToolTip("Hide " + self.side.lower() + " panel" if dual else "Exit")
        self.exit_button.setAccessibleName(self.exit_button.toolTip())
        self.compact.setVisible(not self.setup)

    def render(self):
        steps=self.stops
        s=steps[self.i]
        self.progress.setRange(0,len(steps))
        self.update_header()
        if self.setup:
            self.render_setup()
            return
        self.progress.setValue(self.i+1)
        self.prev.setEnabled(True)
        self.prev.setIcon(QIcon(glyph("back")))
        self.prev.setText("Back" if self.i else "Items")
        self.prev.setToolTip("Previous fight" if self.i else "Starting items")
        self.next.setText("Restart run" if self.i==len(steps)-1 else "Next fight")
        self.next.setToolTip("Starting items" if self.i==len(steps)-1 else "Next fight")
        self.compact.setIcon(QIcon(glyph("plus" if self.fold else "minus",TEXT)))
        self.compact.setToolTip("Expand" if self.fold else "Collapse")
        self.compact.setAccessibleName(self.compact.toolTip())
        self.mini_city.setText(f'{self.i+1:02}  {marked(s,True)}')
        self.mini_city.setVisible(self.fold)
        colored=opening(s,self.mode)
        self.mini.setText(colored)
        self.mini.setVisible(self.fold)
        self.strip.setVisible(not self.fold)
        self.scroll.setVisible(not self.fold)
        self.update_status()
        content=QWidget()
        box=layout(content,spacing=8)
        box.addWidget(Banner(s,self.i,len(steps),self.jump))
        if city(s)=="Striaton":
            tabs=layout(horizontal=True,spacing=4)
            for i,t in enumerate(steps):
                if city(t)=="Striaton":
                    tabs.addWidget(button(t["name"].split()[-1]+(" ★" if t["star"] else ""),lambda n=i:self.go(n),
                        LEADERS.get(t["name"],""),"live" if i==self.i else "soft",height=28))
            box.addLayout(tabs)
        for line in s.get("before",[]):
            box.addWidget(reminder(line,True))
        moves=panel()
        body=layout(moves,pad=12,spacing=4)
        if len(s["leads"])==2:
            lead="  <span style='color:#8190ab'>+</span>  ".join(
                f"<span style='color:{TINT.get(mon,TEXT)}'>{escape(mon)}</span>" for mon in s["leads"])
            body.addWidget(label(lead,13,TEXT,600,True,True))
        body.addWidget(label(colored,16,TEXT,600,True,True))
        notes=[]
        first=True
        for line in s["lines"][1:]:
            if line.startswith(("[","Note","RNG")) or ITEM.match(line):
                notes.append(line.strip("[]"))
                continue
            if line.startswith(("Vs.","If ")):
                if first:
                    rule=panel("#31405a",0)
                    rule.setFixedHeight(1)
                    body.addWidget(rule)
                    first=False
                left,sep,right=line.partition(":")
                body.addWidget(label("<b style='color:#adc7ff'>"+escape(left+sep)+"</b>"+escape(right),
                                     13,"#dae3f5",500,True,True))
            else:
                body.addWidget(label(line,13,"#d8e6ff",500,True))
        box.addWidget(moves)
        if notes:
            note=panel("#322b26",9)
            note_box=layout(note,pad=(12,8,12,8),spacing=4)
            for line in notes:
                note_box.addWidget(reminder(line))
            box.addWidget(note)
        indices=upcoming(steps,self.i,self.look)
        if indices:
            heading=label("Up next",13,DIM,600)
            heading.setContentsMargins(8,4,0,0)
            box.addWidget(heading)
            previews=layout(spacing=0)
            for i in indices:
                previews.addWidget(Preview(steps,i,self.go))
            box.addLayout(previews)
        elif self.i==len(steps)-1:
            box.addWidget(label("  Last gym   /   "+TITLES[self.mode],12,MINT,600))
        self.fit_content(content,box)

    def fit_content(self,content,box):
        box.addStretch()
        self.scroll.setWidget(content)
        content.setAutoFillBackground(False)
        content.ensurePolished()
        wanted=box.totalHeightForWidth(self.width()-24)
        if wanted<0:
            wanted=box.sizeHint().height()
        wanted=max(wanted,content.minimumSizeHint().height(),box.totalHeightForWidth(self.width()-29))
        area = self.host.screen_area()
        # Keep the header and controls under the cursor. Only the bottom edge grows.
        top = self.host.y()
        chrome=116 if self.setup else 152
        self.scroll.setFixedHeight(min(max(120,area.bottom()-top+1-chrome),wanted+2))
        self.scroll.verticalScrollBar().setValue(0)
        self.layout().invalidate()
        h=self.layout().totalHeightForWidth(self.width())
        self.setFixedHeight(h if h>0 else self.layout().sizeHint().height())
        self.host.fit_panels()

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton and event.position().y()<44:
            self.host.windowHandle().startSystemMove()
        elif event.button()==Qt.RightButton:
            self.menu()

    def has_panel_focus(self):
        focused = self.host.focusWidget()
        return focused is self or (focused is not None and self.isAncestorOf(focused))

    def shutdown(self):
        for picker in self.pickers:
            picker.close()
        self.reader.shutdown(wait=False, cancel_futures=True)

    def forward(self):
        if self.setup:
            self.go(0)
        elif self.i==len(self.stops)-1:
            self.show_setup()
        else:
            self.go(self.i+1)

    def backward(self):
        if self.setup:
            if self.i: self.go(self.i)
        elif self.i==0:
            self.show_setup()
        else:
            self.go(self.i-1)

    def go(self,index,auto=False):
        if not 0<=index<len(self.stops): return
        self.setup=False
        if not auto: self.transit=False
        if not auto and self.enabled:
            # Suppress the city currently on screen while the user previews/advances.
            self.detector.last=self.detector.candidate or self.detector.last
        self.i=index
        self.render()
        self.persist()

    def toggle_fold(self):
        if self.setup: return
        self.fold=not self.fold
        self.render()

    def jump(self, anchored=False):
        menu=Menu(self)
        menu.addAction("Starting items").triggered.connect(self.show_setup)
        menu.addSeparator()
        group=None
        for i,s in enumerate(self.stops):
            if s["region"]!=group:
                group=s["region"]
                sub=menu.submenu(group)
            act=sub.addAction(f'{i+1:02}   {marked(s,True)}')
            act.setCheckable(True)
            act.setChecked(not self.setup and i==self.i)
            act.triggered.connect(lambda checked=False,n=i:self.go(n))
        anchor = self.jumpbtn.mapToGlobal(QPoint(0,self.jumpbtn.height()+4))
        menu.exec(anchor if anchored else QCursor.pos())
        menu.deleteLater()

    def menu(self, anchored=False):
        m=Menu(self)
        def option(menu,text,fn,checked=None):
            a=menu.addAction(text)
            if checked is not None:
                a.setCheckable(True)
                a.setChecked(checked)
            a.triggered.connect(lambda checked=False:fn())
        def info(text):
            m.addAction(text).setEnabled(False)
        def count(n):
            self.look=n
            self.render()
            self.persist()
        def alpha(a):
            self.host.setWindowOpacity(a)
            self.persist()
        option(m, "Two columns (experimental)", self.host.toggle_columns, self.host.dual)
        self.add_routes(m.submenu("Route   ·   "+TITLES[self.mode]))
        option(m,"Smart port transfers",self.toggle_smart,self.smart)
        option(m,"Starting items / restart",self.show_setup)
        sub=m.submenu("Upcoming cities   ·   "+str(self.look))
        for n in range(6):
            option(sub,str(n),lambda n=n:count(n),self.look==n)
        sub=m.submenu("Opacity")
        for a in [1,.9,.8,.7,.6]:
            option(sub,f"{int(a*100)}%",lambda a=a:alpha(a),abs(self.host.windowOpacity()-a)<.01)
        sub=m.submenu("Animations")
        for title, value in (("System default", None), ("On", True), ("Off", False)):
            option(sub, title, lambda v=value:self.host.set_animations(v),
                   self.host.animations is value)
        m.addSeparator()
        option(m,"Select city label…",self.select)
        if self.box:
            option(m,"Pause tracking" if self.enabled else "Resume tracking",self.track)
        if self.scan_note: info("Last scan   ·   "+self.scan_note[:38])
        if WIN:
            info(self.host.shortcut_hint(self))
        if self.host.dual:
            option(m,"Close both panels", self.host.close)
        m.addSeparator()
        if self.mode==PDF_MODE:
            option(m,"Open Prehistoric 5 PDF",self.open_pdf)
        else:
            info("Route data   ·   "+time.strftime("%d %b %Y, %H:%M",time.localtime(self.host.data["at"])))
            if self.host.warning: info(self.host.warning[:66])
            option(m,"Refresh now",self.refresh)
            option(m,"Open Delibird’s guide",lambda:QDesktopServices.openUrl(QUrl(URL)))
        option(m,"How to use",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(ROOT/"README.txt"))))
        anchor = self.settings.mapToGlobal(QPoint(self.settings.width()-m.sizeHint().width(),
                                                 self.settings.height()+4))
        m.exec(anchor if anchored else QCursor.pos())
        m.deleteLater()

    def update_status(self):
        title="Select city label" if not self.box else "Resume tracking"
        if self.enabled:
            title="●  "+(self.problem or (self.detector.last if self.detector.candidate else None) or "Scanning…")
            if self.transit and self.detector.candidate and not self.problem:
                title+="  ·  Transit"
        self.tracker.setText(title)
        self.tracker.setToolTip(("Pause tracking   ·   "+self.scan_note) if self.enabled else
                               "Select the location text in PokeMMO" if not self.box else "Resume automatic detection")
        self.tracker.setObjectName("live" if self.enabled and not self.problem else "soft")
        self.tracker.style().unpolish(self.tracker)
        self.tracker.style().polish(self.tracker)
        if self.mode==PDF_MODE:
            self.syncbtn.setText("Open PDF  ↗")
            self.syncbtn.setToolTip("Open the included Prehistoric 5 guide")
        else:
            self.syncbtn.setText("↻  "+self.host.status)
            self.syncbtn.setToolTip(self.host.warning or "Click to refresh. Checks every five minutes.")

    problem=""
    def reset_scan(self):
        self.transit=False
        self.epoch+=1
        self.detector=Detector()
        self.scan_note=self.problem=""

    def track(self):
        if not self.box:
            self.select()
            return
        self.enabled=not self.enabled
        self.reset_scan()
        self.update_status()
        self.persist()

    def select(self):
        if self.host.selecting: return
        self.host.selecting = True
        for panel in self.host.panels:
            panel.epoch += 1
        for screen in QApplication.screens():
            p=Picker(screen,self.finish_select,self.side if self.host.dual else "")
            self.pickers.append(p)
            p.show()
            p.raise_()
            p.activateWindow()
        self.host.hide()

    def finish_select(self,r):
        self.host.selecting = False
        self.host.show()
        for p in self.pickers:
            p.hide()
            p.deleteLater()
        self.pickers.clear()
        if r:
            self.box=r
            self.enabled=True
            self.reset_scan()
            self.persist()
        self.update_status()

    def capture(self):
        if self.setup or not self.enabled or self.read or self.host.selecting or QApplication.activePopupWidget(): return
        name,x,y,w,h=self.box
        scr=next((s for s in QApplication.screens() if s.name()==name),None)
        if not scr or not QRect(QPoint(),scr.size()).contains(QRect(x,y,w,h)):
            self.problem="Reselect label"
        elif self.host.covers(QRect(x,y,w,h).translated(scr.geometry().topLeft())):
            self.problem="Move overlay"
        else:
            img=scr.grabWindow(0,x,y,w,h).toImage().convertToFormat(QImage.Format_RGB888)
            if img.isNull():
                self.problem="Capture blocked"
            else:
                self.problem=""
                pixels=(bytes(img.constBits()),img.width(),img.height(),img.bytesPerLine())
                towns=list(dict.fromkeys(city(s) for s in self.stops))
                self.read=self.reader.submit(recognize,pixels,towns)
                self.read_epoch=self.epoch
        if self.problem:
            self.scan_note=self.problem
            self.detector.observe(None)
            self.update_status()

    def open_pdf(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(ROOT/"Prehistoric 5.pdf")))

    def poll(self):
        if self.read and self.read.done():
            try:
                if self.read_epoch==self.epoch and self.enabled and not self.setup and self in self.host.panels:
                    town,self.scan_note=self.read.result()
                    self.scan_note=self.scan_note or "No text found"
                    new=self.detector.observe(town)
                    if new:
                        target,self.transit=destination(self.stops,self.i,new,self.smart)
                        if target!=self.i: self.go(target,True)
            except Exception as e:
                self.problem="OCR error"
                self.scan_note=str(e)[:100]
            self.read=None
            self.update_status()

class Overlay(QWidget):
    """One desktop window. Each column owns its run, detector and OCR worker."""
    def __init__(self, online=True):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowIcon(QIcon(logo()))
        self.setStyleSheet(CSS)
        self.setFont(font(13))
        self.online = online
        self.selecting = False
        self.hotkeys = {}
        self.transition = QVariantAnimation(self)
        self.transition.setEasingCurve(QEasingCurve.OutCubic)
        self.transition.valueChanged.connect(self.blend_panel)
        self.transition.finished.connect(self.finish_transition)
        self.moving_panel = None
        self.data = load()
        self.pdf_steps = json.loads((ROOT/"prehistoric.json").read_text(encoding="utf-8"))
        self.network = ThreadPoolExecutor(1)
        self.fetch = None
        self.status = "Offline copy"
        self.warning = ""
        settings = HOME/"settings.json"
        if not settings.exists():
            settings = LEGACY_HOME/"settings.json"
        try:
            cfg = json.loads(settings.read_text(encoding="utf-8"))
            if not isinstance(cfg, dict):
                cfg = {}
        except (OSError,ValueError):
            cfg = {}
        secondary = cfg.pop("second_panel", {})
        if not isinstance(secondary, dict):
            secondary = {}
        self.dual = bool(cfg.pop("two_columns", False))
        self.animations = cfg.pop("animations", None)
        if not isinstance(self.animations, bool):
            self.animations = None
        self.setWindowOpacity(cfg.pop("alpha",1.0))
        area = QApplication.primaryScreen().availableGeometry()
        self.move(*cfg.pop("pos",[area.right()-PANEL_WIDTH-24,area.top()+80]))
        self.left = RoutePanel(self, cfg, "Left")
        self.right = RoutePanel(self, secondary, "Right")
        self.layout_panels()
        QApplication.instance().installEventFilter(self)
        QApplication.instance().focusChanged.connect(self.update_focus)
        if online:
            self.timer = QTimer(self)
            self.timer.timeout.connect(self.poll)
            self.timer.start(100)
            self.capture_timer = QTimer(self)
            self.capture_timer.timeout.connect(self.capture)
            self.capture_timer.start(550)
            self.sync_timer = QTimer(self)
            self.sync_timer.timeout.connect(self.refresh)
            self.sync_timer.start(300000)
            self.refresh()
            if WIN:
                self.register_keys()

    @property
    def panels(self):
        return (self.left,self.right) if self.dual else (self.left,)

    def other(self, panel):
        return self.right if panel is self.left else self.left

    def screen_area(self):
        screen = QApplication.screenAt(self.pos()+QPoint(36,20)) or QApplication.primaryScreen()
        return screen.availableGeometry()

    def layout_panels(self):
        width = 2*PANEL_WIDTH+PANEL_GAP if self.dual else PANEL_WIDTH
        area = self.screen_area()
        self.setFixedWidth(width)
        self.move(max(area.left(),min(self.x(),area.right()-width+1)),
                  max(area.top(),min(self.y(),area.bottom()-300)))
        self.left.move(0,0)
        self.right.move(PANEL_WIDTH+PANEL_GAP,0)
        self.left.show()
        self.right.setVisible(self.dual)
        for panel in self.panels:
            panel.render()

    def fit_panels(self):
        self.setFixedHeight(max(panel.height() for panel in self.panels))
        self.setWindowTitle(APP_NAME+" — "+" / ".join(TITLES[p.mode] for p in self.panels))
        self.update()

    def frame_heights(self):
        # Absorb small differences (one extra line), but keep the game exposed
        # under a folded panel or a much shorter set of instructions.
        left, right = self.left.height(), self.right.height()
        if self.dual and abs(left-right) <= 48:
            return (max(left,right),)*2
        return left, right

    def paint_frame(self, p, frame):
        p.save()
        p.setClipPath(frame)
        p.fillPath(frame, QColor(BASE))
        p.fillRect(0, 0, self.width(), 40, QColor(HEADER))
        p.restore()
        p.setPen(QColor(EDGE))
        p.setBrush(Qt.NoBrush)
        p.drawPath(frame)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.moving_panel:
            # Keep the stationary run intact as the shared corners and divider
            # blend in. Window opacity remains independent of the transition.
            stationary = self.other(self.moving_panel)
            single = QPainterPath()
            single.addRoundedRect(stationary.x()+0.5, 0.5, PANEL_WIDTH-1, stationary.height()-1, 14, 14)
            self.paint_frame(p, single)
            p.setOpacity(self.effect.opacity())
        mid = self.width() // 2
        left, right = self.frame_heights()
        frame = QPainterPath()
        common = min(left,right) if self.dual else left
        frame.addRoundedRect(0.5, 0.5, self.width()-1, common-1, 14, 14)
        if self.dual and left != right:
            extension = QPainterPath()
            x = 0 if left > right else mid
            extension.addRoundedRect(x+0.5, 0.5, mid-1, max(left,right)-1, 14, 14)
            frame = frame.united(extension)
        self.paint_frame(p, frame)
        if self.dual:
            p.setPen(QColor(EDGE))
            p.drawLine(mid, 0, mid, common-1)
            p.fillRect(mid-6, 12, 12, 20, QColor(HEADER))
            star(p, mid, 22, 6, MINT)
            if self.isActiveWindow() and not self.closing_column:
                active = self.right if self.right.has_panel_focus() else self.left
                p.setBrush(QColor("#264347"))
                p.setPen(Qt.NoPen)
                area = active.brand.geometry().translated(active.pos()).adjusted(-6, 2, 6, -2)
                p.drawRoundedRect(area, 6, 6)
        p.end()

    def animations_enabled(self):
        return motion_enabled() if self.animations is None else self.animations

    @property
    def closing_column(self):
        return self.moving_panel is not None and self.transition.endValue() == 0

    def set_animations(self, value):
        self.animations = value
        if self.moving_panel and not self.animations_enabled():
            self.finish_transition()
        self.persist()

    def toggle_columns(self, keep=None):
        if self.moving_panel:
            self.finish_transition()
        opening = not self.dual
        if not self.isVisible() or not self.animations_enabled():
            self.set_dual(opening, keep)
            return
        if opening:
            self.set_dual(True)
        self.moving_panel = self.other(keep or self.left)
        self.effect = QGraphicsOpacityEffect()
        self.moving_panel.setGraphicsEffect(self.effect)
        self.transition.setDuration(220 if opening else 140)
        self.transition.setStartValue(0.0 if opening else 1.0)
        self.transition.setEndValue(1.0 if opening else 0.0)
        if not opening:
            self.other(self.moving_panel).update_header()
        self.blend_panel(self.transition.startValue())
        self.transition.start()

    def blend_panel(self, value):
        if self.moving_panel:
            self.effect.setOpacity(value)
            direction = 1 if self.moving_panel is self.left else -1
            x = 0 if direction == 1 else PANEL_WIDTH + PANEL_GAP
            self.moving_panel.move(x + direction*round(4*(1-value)), 0)
            self.update()

    def finish_transition(self):
        self.transition.stop()
        panel = self.moving_panel
        self.moving_panel = None
        panel.setGraphicsEffect(None)
        self.effect = None
        if self.transition.endValue() == 0:
            self.set_dual(False, keep=self.other(panel))
        else:
            self.right.move(PANEL_WIDTH+PANEL_GAP,0)
        self.update()

    def set_dual(self, enabled, keep=None):
        if enabled == self.dual:
            return
        if keep is self.right:
            self.move(self.pos()+self.right.pos())
            self.left,self.right = self.right,self.left
            self.left.side,self.right.side = "Left","Right"
        self.dual = enabled
        self.right.epoch += 1
        self.layout_panels()
        if WIN and self.online:
            self.register_keys()
        self.persist()
        if enabled and self.right.mode != PDF_MODE:
            self.refresh()

    def persist(self):
        # Keep the original single-run keys readable by v1.4.
        cfg = dict(self.left.cfg, second_panel=self.right.cfg, two_columns=self.dual,
                   pos=[self.x(),self.y()], alpha=self.windowOpacity())
        if self.animations is not None:
            cfg["animations"] = self.animations
        try:
            save(HOME/"settings.json",cfg)
        except OSError:
            self.warning = "Could not save your settings."

    def covers(self, rect):
        if self.isMinimized():
            return False
        if not self.dual:
            return self.geometry().intersects(rect)
        mid = self.width() // 2
        return any(QRect(self.x()+i*mid, self.y(), mid, h).intersects(rect)
                   for i,h in enumerate(self.frame_heights()))

    def capture(self):
        for panel in self.panels:
            panel.capture()

    def refresh(self):
        if not self.online or self.fetch or all(p.mode==PDF_MODE for p in self.panels):
            return
        self.status = "Checking…"
        self.fetch = self.network.submit(download)
        for panel in self.panels:
            panel.update_status()

    def apply_download(self, fresh):
        changed = fresh["routes"] != self.data["routes"]
        names = {p:p.stops[p.i]["name"] for p in (self.left,self.right)}
        self.data = fresh
        self.status = "Live  "+time.strftime("%H:%M")
        self.warning = ""
        if changed:
            for panel,name in names.items():
                if panel.mode != PDF_MODE:
                    panel.reset_scan()
                    panel.i = panel.find(name)
                    if panel in self.panels:
                        panel.render()
                    panel.persist()
        try:
            save(HOME/"route.json",fresh)
        except OSError:
            self.warning = "Sync succeeded, but the cache could not be saved."

    def poll(self):
        if self.fetch and self.fetch.done():
            try:
                self.apply_download(self.fetch.result())
            except Exception as error:
                self.status = "Saved route"
                self.warning = "Using saved route. "+str(error)[:90]
            self.fetch = None
            for panel in self.panels:
                panel.update_status()
        for panel in (self.left,self.right):
            panel.poll()

    def unregister_keys(self):
        import ctypes
        from ctypes import wintypes
        for key in self.hotkeys:
            ctypes.windll.user32.UnregisterHotKey(wintypes.HWND(int(self.winId())),key)
        self.hotkeys.clear()

    def register_keys(self):
        import ctypes
        from ctypes import wintypes
        self.unregister_keys()
        register = ctypes.windll.user32.RegisterHotKey
        register.argtypes = [wintypes.HWND,ctypes.c_int,wintypes.UINT,wintypes.UINT]
        for side,panel in enumerate(self.panels):
            modifiers = 0x4003 if side==0 else 0x4007  # Ctrl+Alt, plus Shift on the right
            actions = (panel.backward,panel.forward,panel.toggle_fold)
            for offset,(key,action) in enumerate(zip((0x25,0x27,0x20),actions)):
                ident = 101 + side*3 + offset
                if register(int(self.winId()),ident,modifiers,key):
                    self.hotkeys[ident] = action

    def shortcut_hint(self,panel):
        prefix = "Ctrl + Alt" if panel is self.left else "Ctrl + Alt + Shift"
        actions = (panel.backward,panel.forward,panel.toggle_fold)
        keys = [key for key,action in zip(("←","→","Space"),actions) if action in self.hotkeys.values()]
        return prefix+"   ·   "+"  ".join(keys) if keys else "Global shortcuts unavailable"

    def nativeEvent(self,kind,message):
        if WIN:
            from ctypes import wintypes
            msg = wintypes.MSG.from_address(int(message))
            if msg.message==0x312 and msg.wParam in self.hotkeys:
                if not self.selecting:
                    self.hotkeys[msg.wParam]()
                return True,0
        return False,0

    def update_focus(self, previous, current):
        if self.dual:
            self.update()

    def eventFilter(self, watched, event):
        # Intercept arrows before the focused button or scroll area consumes them.
        if (event.type() == QEvent.KeyPress and event.modifiers() == Qt.NoModifier
                and isinstance(watched, QWidget) and watched.window() is self
                and not QApplication.activePopupWidget() and not self.selecting):
            target = self.right if self.dual and self.right.has_panel_focus() else self.left
            action = {Qt.Key_Left:target.backward, Qt.Key_Right:target.forward,
                      Qt.Key_Space:target.toggle_fold}.get(event.key())
            if action:
                action()
                return True
        return super().eventFilter(watched, event)

    def closeEvent(self,event):
        if self.moving_panel:
            self.finish_transition()
        QApplication.instance().removeEventFilter(self)
        QApplication.instance().focusChanged.disconnect(self.update_focus)
        if WIN:
            self.unregister_keys()
        for panel in (self.left,self.right):
            panel.shutdown()
        self.persist()
        self.network.shutdown(wait=False,cancel_futures=True)
        event.accept()


def main():
    app=QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(VERSION)
    window=Overlay()
    window.show()
    return app.exec()

if __name__=="__main__":
    sys.exit(main())
