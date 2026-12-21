"""gym-route-ovl — companion overlay. Run with Python 3.12 and PySide6."""
import os
import sys
import re
import json
import time
import route
import state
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
                            QEasingCurve, QVariantAnimation, QLockFile)
from PySide6.QtGui import (QBrush, QColor, QPainter, QPolygon, QLinearGradient, QFont,
                           QIcon, QPixmap, QImage, QDesktopServices, QCursor, QPainterPath, QPen, QRegion)
from PySide6.QtWidgets import (QWidget, QFrame, QVBoxLayout, QHBoxLayout, QApplication,
    QPushButton, QLabel, QScrollArea, QMenu, QSizePolicy, QProgressBar, QAbstractButton,
    QGraphicsOpacityEffect, QInputDialog, QMessageBox, QCheckBox, QGridLayout)
from vision import recognize, scan_panel, ScanResult
from leadscan import LeadScan
from route import PDF_MODE, PILLARS, STANDARD, LUCKY, destination, load_guides, meloetta_item

MINT="#70edd1"
TEXT="#f2f6ff"
DIM="#a0b0c9"
GOLD="#ffcf82"
EDGE="#334056"
BASE="#101623"
PANEL="#1b2537"
HEADER="#172133"
ITEM=re.compile(r"^\w+ to (?:Choice |Life Orb|Wide Lens|Covert Cloak)")
NOTE_PREFIX=re.compile(r"^note\b(?:\s*\(\d+(?:[.,]\d+)?%\))?:?",re.I)
GUIDE_NOTICES = []
GUIDES = load_guides(GUIDE_NOTICES)
TITLES = {"Default": route.STARRY_TITLE, PDF_MODE: PDF_MODE, PILLARS: PILLARS, route.RECKLESS: route.RECKLESS,
          STANDARD: "7 Hells · Standard", LUCKY: "7 Hells · Meloetta"}
HELLS = {STANDARD: "Standard (no item swap)", LUCKY: "Lucky Girl Syndrome (Meloetta)"}

def starred(stop):
    return stop.get("optional",False) or stop["star"]

def marked(s,full=False):
    return (s["name"] if full else city(s))+(" ★" if starred(s) else "")

def is_reminder(line):
    line=line.lstrip()
    return line.startswith(("[","RNG")) or bool(NOTE_PREFIX.match(line) or ITEM.match(line))

def reminder(line,before=False):
    raw=line.strip().strip("[]").strip()
    prefix="<span style='color:#a0b0c9'>Before   ·   </span>" if before else ""
    note=NOTE_PREFIX.match(raw)
    if note:
        body=f"<b style='color:{GOLD}'>{escape(note[0].capitalize())}</b>"+escape(raw[note.end():])
    elif raw.startswith("RNG"):
        body=escape(raw)
    else:
        body="<b style='color:"+ (MINT if raw.startswith(("Heal","PC Reset")) else GOLD)+"'>"+escape(raw)+"</b>"
    return label(prefix+body,13,"#efe5d8",400,True,True)

PDF_COLORS={"Arch":"#86e4ff","Heatran":"#ffc174","Blast":"#91b6ff","Typh":"#ff959d","Tork":"#a1e898"}
PDF_NAMES={"Arch":"Archeops","Heatran":"Heatran","Blast":"Blastoise","Typh":"Typhlosion","Tork":"Torkoal"}

def pair_html(line):
    return re.sub(r"\b(Arch|Heatran|Blast|Typh|Tork)\b(?: \([^()]+\))?",lambda m:
                  f"<span style='color:{PDF_COLORS[m[1]]}'>{m[0]}</span>",escape(line))
TINT={"Blastoise":"#84baff","Vanilluxe":"#94ebff","Weezing":"#cbb0ff",
      "Meloetta":"#ffabd4","Typhlosion":"#ff9896","Togekiss":"#ffce99",
      "Garchomp":"#ace59b","Aerodactyl":"#cbb0ff","Excadrill":"#ffd47d"}

# Preserve the original five-member teams and their Olivine lead order.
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
    **{mode: [(name, item, TINT[name]) for name, item in guide["items"].items()]
       for mode, guide in GUIDES.items()},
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

def font(px,weight=500,symbols=False):
    family="Segoe UI Symbol" if symbols else "Segoe UI"
    f=QFont(family if WIN else "DejaVu Sans")
    f.setPixelSize(px)
    f.setWeight(QFont.Weight(weight))
    return f

# Explicit symbol runs avoid Qt scanning installed fonts on the first fight.
# Adding a fallback family to every font would move the scan to startup.
def symbol(char):
    return f"<span style='font-family:Segoe UI Symbol'>{char}</span>" if WIN else char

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
    elif name == "external":
        p.drawLine(4,12,12,4)
        p.drawPolyline(QPolygon([QPoint(5,4),QPoint(12,4),QPoint(12,11)]))
    elif name == "refresh":
        p.drawArc(3,3,10,10,135*16,-290*16)
        p.drawPolyline(QPolygon([QPoint(4,1),QPoint(4,5),QPoint(8,5)]))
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

class Menu(QMenu):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowFlag(Qt.FramelessWindowHint,True)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.host = parent.host
        self.setFont(font(13))
        self.fade = QVariantAnimation(self)
        self.fade.setDuration(215)
        self.fade.setEasingCurve(QEasingCurve.OutQuad)
        self.fade.setStartValue(0.0)
        self.fade.setEndValue(1.0)
        self.fade.valueChanged.connect(lambda _: self.update())

    def submenu(self, title):
        child = Menu(self)
        child.setTitle(title)
        self.addMenu(child)
        return child

    def showEvent(self, event):
        super().showEvent(event)
        self.fade.stop()
        if self.host.animations:
            self.fade.start()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.host.animations or self.fade.state()!=QVariantAnimation.Running:
            return
        # Paint the reveal over the actual popup, independent of OS window fades.
        t=self.fade.currentValue()
        wash=QLinearGradient(0,0,0,self.height())
        for position,opacity in ((0,1-t),(1,1-t*t)):
            color=QColor(HEADER)
            color.setAlphaF(.95*opacity)
            wash.setColorAt(position,color)
        painter=QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(wash)
        painter.drawRoundedRect(self.rect().adjusted(1,1,-1,-1),8,8)
        painter.end()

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
        self.setToolTip("Jump to a gym (J)")
        box=layout(self,pad=(16,8,12,8))
        top=layout(horizontal=True)
        top.addWidget(label(f'{stop["region"]}    /    {index+1:02} of {total:02}',12,MINT,600))
        top.addStretch()
        box.addLayout(top)
        title=escape(city(stop))
        if starred(stop):
            title+=" <span style='font-size:15px;color:#ffcf82'>"+symbol("★")+"</span>"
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
        self.detail_label=label(info,12,"#d1e1fc",500)
        self.detail=info
        self.setToolTip("Jump to a gym (J)\n"+info+("\nOptional gym" if stop.get("optional") else ""))
        self.detail_label.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        box.addWidget(self.detail_label)
        for child in self.findChildren(QLabel):
            child.setAttribute(Qt.WA_TransparentForMouseEvents)

    def resizeEvent(self,event):
        self.detail_label.setText(self.detail_label.fontMetrics().elidedText(self.detail,Qt.ElideRight,self.width()-30))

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

def preview_leads(stop):
    """Keep guide order and alternatives. The PDF stores its team in the opening line."""
    if stop["leads"]:
        pair=stop["leads"]
        colors=TINT
    else:
        pair=re.sub(r" \([^()]+\)","",stop["lines"][0]).split(" + ")
        colors=PDF_COLORS
    plain=[]
    rich=[]
    for slot in pair:
        choices=slot.split(" or ")
        names=[PDF_NAMES.get(mon,mon) for mon in choices]
        plain.append(" or ".join(names))
        rich.append(" or ".join(f"<span style='color:{colors.get(mon,DIM)}'>{escape(name)}</span>"
                                for mon,name in zip(choices,names)))
    return " + ".join(plain)," + ".join(rich)


class SupplyCheck(QCheckBox):
    """Keep normal checkbox keyboard and screen-reader behavior."""
    def __init__(self,name,gyms):
        super().__init__(name)
        self.setFont(font(13,500))
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(28)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        self.setToolTip("Mentioned at " + ", ".join(gyms))
        self.setAccessibleDescription(self.toolTip())

    def hitButton(self,pos):
        return self.rect().contains(pos)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor(MINT) if self.hasFocus() else Qt.NoPen)
        p.setBrush(QColor("#26364b") if self.underMouse() else Qt.NoBrush)
        p.drawRoundedRect(self.rect().adjusted(1,1,-1,-1),6,6)
        p.setPen(QColor(MINT if self.isChecked() else DIM))
        p.setBrush(QColor(MINT) if self.isChecked() else Qt.NoBrush)
        p.drawRoundedRect(7,7,14,14,4,4)
        if self.isChecked():
            p.setPen(QPen(QColor(BASE),1.8,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            p.drawPolyline(QPolygon([QPoint(10,14),QPoint(13,17),QPoint(18,11)]))
        p.setPen(QColor(MINT if self.isChecked() else TEXT))
        p.drawText(self.rect().adjusted(29,0,-1,0),Qt.AlignVCenter|Qt.AlignLeft,self.text())
        p.end()


class Preview(QAbstractButton):
    def __init__(self,stops,i,go):
        super().__init__()
        s=stops[i]
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(lambda:go(i))
        self.setMinimumHeight(52)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        names,rich=preview_leads(s)
        self.setToolTip("\n".join([s["name"],names]+s["lines"]))
        box=layout(self,True,(8,4,8,4),8)
        num=label(f"{i+1:02}",13,DIM,600)
        num.setAlignment(Qt.AlignCenter)
        num.setFixedSize(32,32)
        num.setStyleSheet("color:#c3d2ee;background:#202c40;border-radius:8px")
        box.addWidget(num)
        details=layout(spacing=2)
        row=layout(horizontal=True,spacing=8)
        row.addWidget(label(city(s),14,TEXT,600))
        if starred(s):
            row.addWidget(label(symbol("★"),13,GOLD,700,rich=True))
        if city(s)=="Striaton":
            row.addWidget(label("·  3 fights",12,DIM,500))
            for fight in stops:
                if city(fight)=="Striaton" and fight is not s and starred(fight):
                    row.addWidget(label(fight["name"].split()[-1]+" "+symbol("★"),11,GOLD,600,rich=True))
        row.addStretch()
        row.addWidget(label(s["region"],12,DIM,500))
        details.addLayout(row)
        self.sub=label(rich,12,DIM,600,wrap=True,rich=True)
        details.addWidget(self.sub)
        box.addLayout(details,1)
        arrow=label("")
        arrow.setPixmap(glyph("next"))
        box.addWidget(arrow)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(f"Jump to {s['name']}, lead with {names}"+(", optional gym" if s.get("optional") else ""))
        if s.get("optional"):
            self.setToolTip("Optional gym\n"+self.toolTip())
        for c in self.findChildren(QLabel):
            c.setAttribute(Qt.WA_TransparentForMouseEvents)
    def paintEvent(self,event):
        if self.underMouse() or self.hasFocus():
            p=QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(QColor(PANEL))
            p.setPen(QColor(MINT) if self.hasFocus() else Qt.NoPen)
            p.drawRoundedRect(self.rect().adjusted(0,0,-1,-1),8,8)
            p.end()

class Picker(QWidget):
    def __init__(self, screen, callback, side="", battle=False):
        super().__init__(None,Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setCursor(Qt.CrossCursor)
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        self.callback=callback
        self.limits=state.BATTLE_LIMIT if battle else state.CITY_LIMIT
        target="both opponent names in one box" if battle else "the English city name only"
        self.hint=("Include levels if visible. Avoid HP bars and battle messages." if battle else
                   "Leave room for longer names. One line only.")
        self.prompt = (side + " panel   ·   " if side else "") + "Drag around " + target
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
        if 28<=r.width()<=self.limits[0] and 9<=r.height()<=self.limits[1]:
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
        p.drawText(rect.adjusted(0,28,0,0),Qt.AlignCenter,self.hint+"   Esc to cancel.")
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
QMenu {background:#172133;border:1px solid #39485f;border-radius:9px;padding:4px;color:#eef4ff}
QMenu::item {padding:6px 28px;border-radius:6px}
QMenu::item:selected {background:#2b4056;color:#ffffff}
QMenu::item:disabled {color:#a0b0c9}
QMenu::separator {height:1px;background:#334056;margin:4px 8px}
"""

PANEL_WIDTH = 388
PANEL_GAP = 8


def display_list():
    return [[s.name(),s.size().width(),s.size().height(),s.devicePixelRatio(),
             s.geometry().x(),s.geometry().y()] for s in QApplication.screens()]


def capture_frame(screen,x,y,w,h):
    img = screen.grabWindow(0,x,y,w,h).toImage().convertToFormat(QImage.Format_RGB888)
    if img.isNull():
        raise OSError("Capture blocked")
    return bytes(img.constBits()),img.width(),img.height(),img.bytesPerLine()


class RoutePanel(QWidget):
    def __init__(self, host, cfg, side):
        super().__init__(host)
        self.host = host
        self.cfg = cfg
        self.side = side
        self.setFixedWidth(PANEL_WIDTH)
        self.setFocusPolicy(Qt.ClickFocus)
        self.mode=self.cfg["mode"]
        if self.mode not in self.modes(): self.mode="Default"
        self.positions=self.cfg.get("positions",{})
        self.packed={}
        self.signature = cfg.get("display")
        self.restore_position()
        self.look=self.cfg.get("look",2)
        self.fold=False
        self.setup=True
        self.box=self.cfg.get("box")
        self.enabled=bool(self.box and self.cfg.get("enabled",True))
        self.opponents=cfg["opponents"]
        self.leads_enabled=cfg["leads_enabled"]
        self.lead_scan=LeadScan([])
        self.lead_key=None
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
        self.brand.setToolTip(f"{APP_NAME} {VERSION}")
        bar.addWidget(self.brand)
        self.route_title = button("", self.route_menu, "Choose route", "route", height=28)
        self.route_title.setIcon(QIcon(glyph("down")))
        self.route_title.setLayoutDirection(Qt.RightToLeft)
        bar.addWidget(self.route_title)
        bar.addStretch()
        self.mini_city = label("",12,MINT,600,rich=True)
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
        self.select_leads=button("Select leads",lambda:self.select(battle=True),
                                 "Draw one box around both opponent names and levels","soft",height=28,size=12)
        self.select_leads.setAccessibleName("Select opponent leads")
        strip.addWidget(self.select_leads)
        strip.addStretch()
        self.syncbtn=button("",self.refresh,"Check for route changes now",height=28,size=12)
        self.syncbtn.setIconSize(QSize(13,13))
        self.refresh_icon=QIcon(glyph("refresh",TEXT))
        self.external_icon=QIcon(glyph("external",TEXT))
        strip.addWidget(self.syncbtn)
        self.details=button("Show notes",self.toggle_fold,"Expand for conditions and reminders","soft",height=28,size=12)
        strip.addWidget(self.details)
        self.alert=button("",host.show_notices,"Show details","soft",height=28,size=12)
        self.alert.hide()
        outer.addWidget(self.alert)
        outer.addWidget(self.strip)
        self.leadbar=QWidget()
        leadbar=layout(self.leadbar,True,spacing=4)
        self.lead_status=label("",12,DIM,600,rich=True)
        self.lead_status.setMinimumWidth(0)
        leadbar.addWidget(self.lead_status,1)
        self.lead_toggle=button("",self.toggle_leads,style="soft",height=26,size=12)
        self.rescan=button("Rescan",self.restart_leads,"Read the opening opponents again","soft",height=26,size=12)
        leadbar.addWidget(self.lead_toggle)
        leadbar.addWidget(self.rescan)
        outer.addWidget(self.leadbar)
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
        self.setFocusPolicy(Qt.StrongFocus)
        self.scroll.setFocusPolicy(Qt.NoFocus)
        for previous,following in zip((self.exit_button,self.prev,self.jumpbtn,self.next,self.alert,self.tracker,self.syncbtn),
                                      (self.prev,self.jumpbtn,self.next,self.alert,self.tracker,self.syncbtn,self.details)):
            QWidget.setTabOrder(previous,following)

    @property
    def stops(self):
        if self.mode == PDF_MODE:
            return self.host.pdf_steps
        if self.mode in GUIDES:
            return GUIDES[self.mode]["stops"]
        return self.host.data["routes"][self.mode]

    @property
    def start_index(self):
        # Mossdeep precedes the first numbered gym in Lucky Girl Syndrome.
        return 1 if self.mode == LUCKY else 0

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
        def choice(parent, key, title):
            action = parent.addAction(title)
            action.setCheckable(True)
            action.setChecked(self.mode == key)
            action.triggered.connect(lambda checked=False: self.choose_mode(key))

        for key in self.modes():
            if key not in HELLS:
                choice(menu, key, TITLES[key])
        if any(key in self.modes() for key in HELLS):
            hells = menu.submenu("7 Hells")
            for key, title in HELLS.items():
                if key in self.modes():
                    choice(hells, key, title)

    def refresh(self):
        if self.mode == PDF_MODE:
            self.open_pdf()
        elif self.mode in GUIDES:
            QDesktopServices.openUrl(QUrl(GUIDES[self.mode]["guide"]))
        else:
            self.host.refresh()

    def modes(self):
        return self.host.available

    def choose_mode(self,k):
        if k==self.mode: return
        if not self.setup:
            self.positions[self.mode]=self.stops[self.i]["name"]
        self.mode=k
        self.restore_position()
        self.show_setup()

    def restore_position(self):
        saved=self.positions.get(self.mode)
        self.i=self.find(saved)
        if saved and saved!=self.stops[self.i]["name"]:
            self.host.recovery.append(f"{self.side}: {saved} is missing from {TITLES[self.mode]}. "
                                      "Start or Jump to choose a new fight. Previous position kept until then.")

    def find(self,name):
        return next((i for i,s in enumerate(self.stops) if s["name"]==name),self.start_index)

    def persist(self):
        if not self.setup or self.mode not in self.positions:
            self.positions[self.mode]=self.stops[self.i]["name"]
        self.cfg.update(positions=self.positions, mode=self.mode,
                        gym=self.positions[self.mode], look=self.look,
                          box=self.box, display=self.signature, enabled=self.enabled,
                          opponents=self.opponents,leads_enabled=self.leads_enabled)
        self.host.persist()

    def show_setup(self):
        self.setup=True
        self.reset_scan()
        self.render()
        self.persist()

    def add_checklist(self,box):
        items=route.checklist(self.stops)
        if not items:
            return
        checked=self.packed.setdefault(self.mode,set())
        checked.intersection_update(items)
        bar=layout(horizontal=True,pad=(4,0,4,0),spacing=8)
        bar.addWidget(label("Consumables",15,TEXT,600))
        count=label("",12,DIM,600)
        bar.addWidget(count)
        bar.addStretch()
        checks=[]
        def reset():
            for check in checks:
                check.setChecked(False)
        clear=button("Reset",reset,"Clear this consumables checklist",height=25,size=12)
        bar.addWidget(clear)
        box.addLayout(bar)
        def update():
            count.setText(f"{len(checked)} of {len(items)}")
            clear.setEnabled(bool(checked))
        def toggle(name,on):
            (checked.add if on else checked.discard)(name)
            update()
        grid=QGridLayout()
        grid.setContentsMargins(0,0,0,0)
        grid.setSpacing(2)
        for i,(name,gyms) in enumerate(items.items()):
            check=SupplyCheck(name,gyms)
            check.setChecked(name in checked)
            check.toggled.connect(lambda on,n=name:toggle(n,on))
            checks.append(check)
            grid.addWidget(check,i//2,i%2)
        for col in (0,1):
            grid.setColumnStretch(col,1)
        box.addLayout(grid)
        update()

    def render_setup(self):
        resume = self.i != self.start_index
        self.progress.setValue(0)
        self.prev.setIcon(QIcon())
        self.prev.setText("Resume")
        self.prev.setEnabled(resume)
        self.prev.setToolTip("Resume the saved fight" if resume else "At the starting gym")
        self.next.setText("Start  ·  "+city(self.stops[self.start_index]))
        self.next.setToolTip("Start from the first regular gym")
        self.mini_city.hide()
        self.mini.hide()
        self.strip.hide()
        self.update_status()
        self.scroll.show()
        content=QWidget()
        box=layout(content,spacing=8)
        if self.host.first_run and self is self.host.left:
            box.addWidget(label("Start, then use ← / → or Jump. Select city label for tracking. Find Two columns in Settings (•••).",13,DIM,500,True))
        header=layout(horizontal=True,pad=(4,4,4,0))
        header.addWidget(label("Starting items",18,TEXT,600))
        header.addStretch()
        if resume:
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
            is_lead = (name in self.stops[self.start_index]["leads"] if self.mode in GUIDES
                       else index < 2 and city(self.stops[0]) == "Olivine")
            if is_lead:
                row.addWidget(label("Lead",12,DIM))
            row.addStretch()
            held=label(item,14,TEXT,600)
            swaps=[f"{when} {s['name']}  ·  {s[key][name]}" for s in self.stops
                   for when,key in (("Before","before_items"),("After","after_items")) if name in s.get(key,{})]
            if swaps:
                held.setToolTip("\n".join(swaps))
                held.setAccessibleDescription(held.toolTip())
                hint=label("Swaps",12,DIM)
                hint.setToolTip(held.toolTip())
                row.addWidget(hint)
            row.addWidget(held)
            rows.addLayout(row)
        box.addWidget(card)
        if self.mode == LUCKY:
            hint = ("Resume with Meloetta holding " + meloetta_item(self.stops[self.i]) + "."
                    if resume else "Bring Choice Specs for Meloetta’s item swaps.")
            box.addWidget(label(hint+"\nCheck Excadrill for Rock Slide before Fuchsia.",13,DIM,500,True))
            extra=button("Start at "+marked(self.stops[0]),lambda: self.go(0),
                         "Optional gym. Lead with Aerodactyl and Excadrill","soft")
            extra.setFont(font(13,600,symbols=True))
            box.addWidget(extra)
        elif self.mode == STANDARD:
            box.addWidget(label("Standard run · No held-item swaps",13,DIM))
        elif self.mode == route.RECKLESS:
            box.addWidget(label("Check Blastoise before starting. Blackthorn calls for Helping Hand, which the linked team omits.",13,DIM,500,True))
        self.add_checklist(box)
        self.fit_content(content,box)

    def update_header(self):
        compact=self.fold and not self.setup
        dual = self.host.dual and (not self.host.closing_column or self is self.host.moving_panel)
        self.badge.setVisible(not dual)
        self.brand.setText(self.side if dual else APP_NAME)
        self.brand.setVisible(dual or (not compact and self.width()>=360))
        self.brand.setStyleSheet("color:" + (MINT if dual else TEXT))
        title = TITLES[self.mode]
        self.route_title.setText(title.replace("7 Hells · ", "7H · ") if compact else title)
        self.route_title.setToolTip("Choose route · " + HELLS.get(self.mode, title))
        syncing=self.mode=="Default"
        icon=self.refresh_icon if syncing else self.external_icon
        self.syncbtn.setIcon(QIcon() if self.width()<360 and not self.select_leads.isHidden() else icon)
        self.syncbtn.setLayoutDirection(Qt.LeftToRight if syncing else Qt.RightToLeft)
        self.exit_button.setToolTip("Hide " + self.side.lower() + " panel" if dual else "Exit")
        self.exit_button.setAccessibleName(self.exit_button.toolTip())
        self.compact.setVisible(not self.setup)

    def render(self):
        steps=self.stops
        s=steps[self.i]
        self.leadbar.setVisible(not self.setup and any(self.opponents))
        self.select_leads.setVisible(not self.setup and not self.fold and not self.opponents)
        key=(self.mode,self.i,self.setup,tuple(s["lines"]),s.get("solves"))
        if self.lead_key!=key:
            self.lead_key=key
            self.lead_scan=LeadScan(s["lines"],s.get("solves"))
        self.lead_labels={}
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
        self.mini_city.setText(f'{self.i+1:02}  {escape(marked(s,True))}'.replace("★",symbol("★")))
        narrow=self.width()<360
        self.mini_city.setVisible(self.fold and not narrow)
        colored=opening(s,self.mode)
        hints = []
        if self.mode == LUCKY and "Meloetta" in s["leads"]:
            hints.append(meloetta_item(s).removeprefix("Choice "))
        prefix = f"<span style='color:{GOLD}'>{' · '.join(hints)} · </span>" if hints else ""
        if narrow:
            prefix=self.mini_city.text()+" · "+prefix
        self.mini.setText(prefix+colored)
        self.mini.setVisible(self.fold)
        self.strip.show()
        self.syncbtn.setVisible(not self.fold)
        important = s.get("before") or len(s["lines"])>1 or s.get("note")
        self.details.setVisible(bool(self.fold and important))
        self.scroll.setVisible(not self.fold)
        self.update_status()
        content=QWidget()
        box=layout(content,spacing=8)
        box.addWidget(Banner(s,self.i,len(steps),self.jump))
        if city(s)=="Striaton":
            tabs=layout(horizontal=True,spacing=4)
            for i,t in enumerate(steps):
                if city(t)=="Striaton":
                    tab=button(t["name"].split()[-1]+(" ★" if starred(t) else ""),lambda n=i:self.go(n),
                               LEADERS.get(t["name"],""),"live" if i==self.i else "soft",height=28)
                    if starred(t):
                        tab.setFont(font(13,600,symbols=True))
                    tabs.addWidget(tab)
            box.addLayout(tabs)
        for line in s.get("before",[]):
            box.addWidget(reminder(line,True))
        moves=panel()
        body=layout(moves,pad=12,spacing=4)
        if len(s["leads"])==2:
            def lead_name(mon):
                name = escape(mon)
                if self.mode == LUCKY and mon == "Meloetta":
                    name += " (" + meloetta_item(s).removeprefix("Choice ") + ")"
                return f"<span style='color:{TINT.get(mon,TEXT)}'>{name}</span>"
            lead="  <span style='color:#8190ab'>+</span>  ".join(map(lead_name, s["leads"]))
            body.addWidget(label(lead,13,TEXT,600,True,True))
        conditional=s["lines"][0]==route.MATCH_OPENING
        body.addWidget(label("Opening options" if conditional else colored,16,TEXT,600,True,True))
        notes=[]
        first=True
        for index,line in enumerate(s["lines"][1:],1):
            if is_reminder(line):
                notes.append(line)
                continue
            solve=self.lead_scan.solves.get(index)
            if solve:
                if first:
                    rule=panel("#31405a",0)
                    rule.setFixedHeight(1)
                    body.addWidget(rule)
                    first=False
                row=label("<b style='color:#adc7ff'>"+escape(solve.condition)+":</b> "+escape(solve.action),
                          13,"#dae3f5",500,True,True)
            else:
                row=label(line,13,"#d8e6ff",500,True)
            self.lead_labels[index]=row
            body.addWidget(row)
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
        self.show_lead()

    def show_lead_status(self):
        scan=self.lead_scan
        self.lead_toggle.setText("Pause" if self.leads_enabled else "Resume")
        self.lead_toggle.setAccessibleName(self.lead_toggle.text()+" opponent tracking")
        status=scan.status if self.leads_enabled else "Leads paused"
        self.lead_status.setText(escape(status).replace("✓",symbol("✓")))
        self.lead_status.setToolTip(status)
        self.rescan.setEnabled(self.leads_enabled and bool(scan.rules))

    def show_lead(self):
        self.show_lead_status()
        scan=self.lead_scan
        if scan.line is None or self.setup:
            return
        lines=self.stops[self.i]["lines"]
        # A heading with no inline move introduces a multi-turn solution.
        end=scan.line+1
        match=scan.solves[scan.line]
        if not match.action:
            while (end<len(lines) and not lines[end].startswith(("Vs.","If "))
                   and not is_reminder(lines[end])):
                end+=1
        elif end in scan.solves:
            if any(r.first==later.first for r in match.opening for later in scan.solves[end].turn2):
                end+=1
        title,solve=match.condition,match.action
        for index in range(scan.line,end):
            row=self.lead_labels.get(index)
            if row:
                row.setStyleSheet("background:#183c3e;color:#f2fffc;border-radius:6px;padding:5px")
                if index==scan.line:
                    row.setTextFormat(Qt.RichText)
                    row.setText(f"<b style='color:{MINT}'>{symbol('✓')} {escape(title)}:</b> {escape(solve)}")
        if self.fold:
            detail=solve.strip() or (lines[scan.line+1] if end>scan.line+1 else "")
            if len(detail)>120:
                detail=detail[:116].rsplit(" ",1)[0]+"…"
            prefix=self.mini.text()+"<br>"
            if lines[0]==route.MATCH_OPENING:
                prefix=self.mini.text().removesuffix(route.MATCH_OPENING)
            self.mini.setText(prefix+f"<span style='color:{MINT}'>{symbol('✓')} {escape(title)}:</span> {escape(detail)}")
        self.resize_body()
        if not self.fold and scan.line in self.lead_labels:
            self.scroll.ensureWidgetVisible(self.lead_labels[scan.line],0,14)

    def fit_content(self,content,box):
        box.addStretch()
        self.scroll.setWidget(content)
        content.setAutoFillBackground(False)
        content.ensurePolished()
        self.resize_body()

    def resize_body(self):
        content=self.scroll.widget()
        if content is None:
            return
        box=content.layout()
        wanted=box.totalHeightForWidth(self.width()-24)
        if wanted<0:
            wanted=box.sizeHint().height()
        wanted=max(wanted,content.minimumSizeHint().height(),box.totalHeightForWidth(self.width()-29))
        area = self.host.screen_area()
        # Keep the header and controls under the cursor. Only the bottom edge grows.
        top = self.host.y()
        chrome=(116 if self.setup else 152)+(0 if self.alert.isHidden() else 36)
        if not self.leadbar.isHidden():
            chrome+=34
        self.scroll.setFixedHeight(min(max(36,area.bottom()-top+1-chrome),wanted+2))
        # Reflow keeps the scroll position. A new body starts at the top.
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
            self.go(self.start_index,starting=True)
        elif self.i==len(self.stops)-1:
            self.show_setup()
        else:
            self.go(self.i+1)

    def backward(self):
        if self.setup:
            if self.i != self.start_index: self.go(self.i,starting=True)
        elif self.i==0:
            self.show_setup()
        else:
            self.go(self.i-1)

    def go(self,index,auto=False,starting=False):
        if not 0<=index<len(self.stops): return
        self.lead_key=None
        if not auto:
            old=self.detector.last or self.detector.candidate
            # Back can be pressed before the first capture finishes. Suppress
            # the city just left, without swallowing the next arrival on Next.
            if not old and not self.setup and index<self.i:
                old=city(self.stops[self.i])
            manual=self.enabled and not starting
            self.reset_scan()
            if manual:
                self.detector=Detector(old)
        self.setup=False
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
            if starred(s):
                act.setFont(font(13,symbols=True))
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
        option(m, "Two columns", self.host.toggle_columns, self.host.dual)
        self.add_routes(m.submenu("Route   ·   "+TITLES[self.mode]))
        sub=m.submenu("Upcoming cities   ·   "+str(self.look))
        for n in range(6):
            option(sub,str(n),lambda n=n:count(n),self.look==n)
        sub=m.submenu("Opacity")
        for a in [1,.9,.8,.7,.6]:
            option(sub,f"{int(a*100)}%",lambda a=a:alpha(a),abs(self.host.windowOpacity()-a)<.01)
        sub=m.submenu("Animations")
        for title, value in (("On", True), ("Off", False)):
            option(sub, title, lambda v=value:self.host.set_animations(v),
                   self.host.animations is value)
        m.addSeparator()
        if self.host.pending:
            option(m,f"Review {route.STARRY_TITLE} update…",self.host.show_notices)
        tracking=m.submenu("City tracking")
        verb="Reselect" if self.box else "Select"
        option(tracking,f"{verb} city label…",self.select)
        if self.box:
            option(tracking,"Pause city tracking" if self.enabled else "Resume city tracking",self.track)
            option(tracking,"Clear city selection",self.clear_box)
        leads=m.submenu("Opponent leads")
        verb="Reselect" if self.opponents else "Select"
        option(leads,f"{verb} name area…",lambda:self.select(battle=True))
        if self.opponents:
            option(leads,"Pause leads" if self.leads_enabled else "Resume leads",self.toggle_leads)
            option(leads,"Clear opponent selection",self.clear_opponents)
        if WIN:
            info(self.host.shortcut_hint(self))
        if self.host.dual:
            option(m,"Close both panels", self.host.close)
        m.addSeparator()
        if self.mode==PDF_MODE:
            option(m,"Open Prehistoric 5 PDF",self.open_pdf)
        elif self.mode in GUIDES:
            option(m,"Open route guide",self.refresh)
            option(m,"Open team on PokéPaste",
                   lambda:QDesktopServices.openUrl(QUrl(GUIDES[self.mode]["team"])))
        else:
            info("Route data   ·   "+time.strftime("%d %b %Y, %H:%M",time.localtime(self.host.data["at"])))
            if self.host.warning: info(self.host.warning[:66])
            option(m,"Refresh now",self.refresh)
            option(m,"Open Delibird’s guide",lambda:QDesktopServices.openUrl(QUrl(URL)))
        option(m,"How to use",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(ROOT/"README.txt"))))
        m.addSeparator()
        info(f"{APP_NAME} v{VERSION}")
        anchor = self.settings.mapToGlobal(QPoint(self.settings.width()-m.sizeHint().width(),
                                                 self.settings.height()+4))
        m.exec(anchor if anchored else QCursor.pos())
        m.deleteLater()

    def update_status(self):
        title="Select city label" if not self.box else "Paused · Resume"
        check_label=self.enabled and not self.problem and self.detector.misses>=6
        if self.enabled and not self.setup:
            if self.problem:
                title=self.problem+" · Pause"
            elif check_label:
                title="Check label · Pause"
            else:
                town=self.detector.last if self.detector.candidate==self.detector.last else None
                title=(town or "Scanning")+" · Pause"
        self.tracker.setAccessibleName(title)
        if check_label:
            hint="Still scanning. No route city matched. Select just the city line above the clock."
        elif self.enabled:
            hint="Pause tracking"
        else:
            hint="Select the location text in PokeMMO" if not self.box else "Resume automatic detection"
        if self.box and self.scan_note:
            hint+=f"\nLast scan   ·   {self.scan_note}"
        self.tracker.setToolTip(hint)
        style="live" if self.enabled and not self.problem and not check_label else "soft"
        if self.tracker.objectName()!=style:
            self.tracker.setObjectName(style)
            self.tracker.style().unpolish(self.tracker)
            self.tracker.style().polish(self.tracker)
        if self.mode==PDF_MODE:
            self.syncbtn.setText("Open PDF")
            self.syncbtn.setToolTip("Open the included Prehistoric 5 guide")
        elif self.mode in GUIDES:
            self.syncbtn.setText("Open guide")
            self.syncbtn.setToolTip("Open " + HELLS.get(self.mode,TITLES[self.mode]) + " in Google Docs")
        else:
            self.syncbtn.setText(self.host.status)
            self.syncbtn.setToolTip(self.host.warning or f"Click to refresh {route.STARRY_TITLE}. No automatic checks during a run.")
        if not self.select_leads.isHidden() and self.width()<360:
            # Keep long diagnostics readable alongside both setup controls.
            available=self.width()-24-8-self.select_leads.sizeHint().width()-self.syncbtn.sizeHint().width()
            if self.tracker.fontMetrics().horizontalAdvance(title)+10>available:
                title=title.removesuffix(" · Pause")
        self.tracker.setText(title)

    problem=""
    def reset_scan(self, keep_city=False):
        self.epoch+=1
        # A sync or temporary hide discards unfinished readings, but the
        # already confirmed label still belongs to the same run.
        self.detector=Detector(self.detector.last if keep_city else None)
        self.scan_note=self.problem=""
        self.lead_scan.pending=None

    def hideEvent(self,event):
        self.reset_scan(keep_city=True)
        super().hideEvent(event)

    def clear_box(self):
        self.box=self.signature=None
        self.enabled=False
        self.reset_scan()
        self.update_status()
        self.persist()

    def track(self):
        if not self.box:
            self.select()
            return
        self.enabled=not self.enabled
        self.reset_scan()
        self.update_status()
        self.persist()

    def restart_leads(self):
        self.epoch+=1
        self.lead_key=None
        self.render()

    def toggle_leads(self):
        self.leads_enabled=not self.leads_enabled
        # Pausing a run must not turn a replacement into a fresh opener.
        self.epoch+=1
        self.lead_scan.pending=None
        self.render()
        self.persist()

    def clear_opponents(self):
        self.opponents=[]
        self.leads_enabled=False
        self.restart_leads()
        self.persist()

    def set_opponent_area(self,box):
        screens=display_list()
        if state.valid_box(box,screens,limits=state.BATTLE_LIMIT):
            display=next(d for d in screens if d[0]==box[0])
            self.opponents=[dict(box=box,display=display)]
            self.leads_enabled=True
        else:
            self.host.recovery.append("Select the opponent names on one display.")
            self.clear_opponents()
            return
        self.restart_leads()
        self.persist()

    def select(self,battle=False):
        if self.host.selecting: return
        if not self.host.capture_acknowledged:
            answer=QMessageBox.question(self,"Select tracking area",
                "City and opponent tracking read fixed screen areas, including windows that cover them. "
                "Images and text stay in memory. Pause before switching tasks. Continue?",
                QMessageBox.Yes | QMessageBox.Cancel,QMessageBox.Cancel)
            if answer != QMessageBox.Yes:
                return
            self.host.capture_acknowledged=True
        self.host.selecting = True
        for panel in self.host.panels:
            panel.reset_scan(keep_city=True)
        for screen in QApplication.screens():
            p=Picker(screen,lambda box:self.finish_select(box,battle),self.side if self.host.dual else "",battle)
            self.pickers.append(p)
            p.show()
            p.raise_()
            p.activateWindow()
        self.host.hide()

    def finish_select(self,r,battle=False):
        self.host.selecting = False
        self.host.show()
        for p in self.pickers:
            p.hide()
            p.deleteLater()
        self.pickers.clear()
        if r:
            if battle:
                self.set_opponent_area(r)
                return
            screens=display_list()
            if not state.valid_box(r,screens):
                self.clear_box()
                return
            self.signature=next(d for d in screens if d[0]==r[0])
            self.box=r
            self.enabled=True
            self.reset_scan()
            self.persist()
        self.update_status()

    def can_read(self):
        return ((self.enabled or self.leads_enabled) and not self.setup and self in self.host.panels and
                self.isVisible() and not self.host.selecting and not self.host.isMinimized())

    def frame(self,box):
        name,x,y,w,h=box
        screen=next(s for s in QApplication.screens() if s.name()==name)
        if self.host.covers(QRect(x,y,w,h).translated(screen.geometry().topLeft())):
            return None
        return capture_frame(screen,x,y,w,h)

    def capture(self):
        if not self.can_read() or self.read or QApplication.activePopupWidget():
            return
        screens=display_list()
        if self.enabled and (not self.signature or not state.valid_box(self.box,screens,self.signature)):
            self.host.recovery.append("Display changed. Select the city label again.")
            self.clear_box()
        if self.leads_enabled and any(not state.valid_box(entry["box"],screens,entry["display"],state.BATTLE_LIMIT)
                                      for entry in self.opponents):
            self.host.recovery.append("Display changed. Select opponent names again.")
            self.clear_opponents()
        pixels=None
        frames=[]
        if self.enabled:
            try:
                pixels=self.frame(self.box)
                self.problem="Move overlay" if pixels is None else ""
            except (OSError,RuntimeError,StopIteration,ValueError):
                self.problem="Capture blocked"
            if self.problem:
                self.scan_note=self.problem
                self.detector.observe(None)
                self.update_status()
        scan=self.lead_scan
        if self.leads_enabled and scan.rules and not scan.locked:
            try:
                frames=[self.frame(entry["box"]) for entry in self.opponents]
                if None in frames:
                    frames=[]
                    scan.interrupt("Move overlay")
            except (OSError,RuntimeError,StopIteration,ValueError):
                scan.interrupt("Lead capture blocked")
            self.lead_status.setText(scan.status)
        if pixels is None and not frames:
            return
        towns=list(dict.fromkeys(city(s) for s in self.stops))
        self.read=self.reader.submit(scan_panel,pixels,towns,frames,scan.names)
        self.read_epoch=self.epoch

    def open_pdf(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(ROOT/"Prehistoric 5.pdf")))

    def poll(self):
        if not self.read or not self.read.done():
            return
        future,self.read=self.read,None
        if self.read_epoch!=self.epoch or not self.can_read():
            return
        try:
            result=future.result()
        except Exception:
            result=ScanResult(city_error=self.enabled,lead_error=self.leads_enabled)
        if result.city_error:
            self.problem="OCR error"
            self.scan_note="Check the OCR runtime and English model."
            self.detector.observe(None)
        elif result.city is not None:
            town,self.scan_note=result.city
            self.problem=""
            self.scan_note=self.scan_note or "No text found"
            new=self.detector.observe(town)
            if new:
                target=destination(self.stops,self.i,new,self.mode)
                if target!=self.i:
                    try:
                        self.go(target,True)
                    except Exception:
                        self.problem="Display error"
                    # The battle labels came from the previous fight.
                    self.update_status()
                    return
        if self.leads_enabled and not self.lead_scan.locked:
            previous=self.lead_scan.line
            if result.lead_error:
                self.lead_scan.interrupt("Lead OCR error")
            elif result.opponents is not None:
                self.lead_scan.observe(result.opponents)
            if previous==self.lead_scan.line:
                self.show_lead_status()
            elif previous is None:
                self.show_lead()
            else:
                # Replace the opening highlight, including the folded text.
                self.render()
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
        self.capture_acknowledged = False
        self.hotkeys = {}
        self.transition = QVariantAnimation(self)
        self.transition.setEasingCurve(QEasingCurve.InOutCubic)
        self.transition.valueChanged.connect(self.blend_panel)
        self.transition.finished.connect(self.finish_transition)
        self.moving_panel = None
        notices = list(GUIDE_NOTICES)
        self.pending = None
        self.save_error = ""
        self.review_error = ""
        self.status = "Offline copy"
        self.warning = ""
        try:
            self.data = load(notices)
        except ValueError as exc:
            self.data = None
            notices.append(str(exc))
        try:
            self.pdf_steps = route.checked_stops(route.read_json(ROOT/"prehistoric.json"),PDF_MODE)
        except (ValueError,OSError):
            self.pdf_steps = []
            notices.append("Prehistoric 5 unavailable. Restore prehistoric.json.")
        self.available = [k for k in TITLES if k in GUIDES or
                          (k == "Default" and self.data) or (k == PDF_MODE and self.pdf_steps)]
        if not self.available:
            raise RuntimeError("No usable route. Restore snapshot.json, prehistoric.json or guides.json from the full ZIP.")
        self.network = ThreadPoolExecutor(1)
        self.fetch = None
        self.launch_check = False
        raw = {}
        self.first_run = True
        for path in (HOME/"settings.json",LEGACY_HOME/"settings.json"):
            try:
                raw = route.read_json(path)
                if not isinstance(raw,dict):
                    raise ValueError
                self.first_run = False
                break
            except FileNotFoundError:
                continue
            except (OSError,ValueError):
                notices.append("Unreadable settings. Trying legacy settings or defaults.")
        area = QApplication.primaryScreen().availableGeometry()
        prefs = state.settings(raw,self.available,display_list(),
                               [area.right()-PANEL_WIDTH-24,area.top()+80],notices)
        self.dual = prefs["dual"]
        self.animations = prefs["animations"]
        self.setWindowOpacity(prefs["alpha"])
        self.move(*prefs["pos"])
        cfg,secondary = prefs["left"],prefs["right"]
        self.recovery = list(dict.fromkeys(notices))
        self.left = RoutePanel(self, cfg, "Left")
        self.right = RoutePanel(self, secondary, "Right")
        self.refit = QTimer(self)
        self.refit.setSingleShot(True)
        self.refit.timeout.connect(self.reflow)
        self.layout_panels()
        self.update_notices()
        QApplication.instance().installEventFilter(self)
        QApplication.instance().focusChanged.connect(self.update_focus)
        if online:
            self.timer = QTimer(self)
            self.timer.timeout.connect(self.poll)
            self.timer.start(100)
            self.capture_timer = QTimer(self)
            self.capture_timer.timeout.connect(self.capture)
            self.capture_timer.start(550)
            self.refresh(launch=True)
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

    def moveEvent(self,event):
        super().moveEvent(event)
        if hasattr(self,"refit"):
            self.refit.start(60)

    def showEvent(self,event):
        super().showEvent(event)
        if not hasattr(self,"observed_screen"):
            self.observed_screen=None
            self.windowHandle().screenChanged.connect(self.watch_screen)
        self.watch_screen(self.windowHandle().screen())

    def watch_screen(self,screen):
        if screen and screen!=self.observed_screen:
            self.observed_screen=screen
            screen.availableGeometryChanged.connect(self.reflow)
            screen.logicalDotsPerInchChanged.connect(self.reflow)
            self.refit.start(60)

    def reflow(self):
        if not self.isVisible():
            return
        if self.width()!=self.target_width():
            self.layout_panels()
        else:
            self.clamp_position()
            for panel in self.panels:
                panel.resize_body()

    def target_width(self):
        available=self.screen_area().width()
        if self.dual:
            return 2*min(PANEL_WIDTH,(available-PANEL_GAP)//2)+PANEL_GAP
        return min(PANEL_WIDTH,available)

    def clamp_position(self):
        area=self.screen_area()
        width=self.width()
        self.move(max(area.left(),min(self.x(),area.right()-width+1)),
                  max(area.top(),min(self.y(),area.bottom()-300)))

    def layout_panels(self):
        width=self.target_width()
        self.setFixedWidth(width)
        column=(width-PANEL_GAP)//2 if self.dual else width
        for p in (self.left,self.right):
            p.setFixedWidth(column)
            p.prev.setFixedWidth(64 if column<360 else 80)
            p.jumpbtn.setFixedWidth(64 if column<360 else 80)
        self.clamp_position()
        self.left.move(0,0)
        self.right.move(column+PANEL_GAP,0)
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
        p.setClipPath(frame,Qt.IntersectClip)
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
            single.addRoundedRect(stationary.x()+0.5, 0.5, stationary.width()-1, stationary.height()-1, 14, 14)
            self.paint_frame(p, single)
            p.setClipRegion(self.reveal)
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

    @property
    def closing_column(self):
        return self.moving_panel is not None and self.transition.endValue() == 0

    def set_animations(self, value):
        self.animations = bool(value)
        if self.moving_panel and not self.animations:
            self.finish_transition()
        self.persist()

    def toggle_columns(self, keep=None):
        if self.moving_panel:
            self.finish_transition()
        opening = not self.dual
        if not self.isVisible() or not self.animations:
            self.set_dual(opening, keep)
            return
        if opening:
            self.set_dual(True)
        self.moving_panel = self.other(keep or self.left)
        self.effect = QGraphicsOpacityEffect()
        self.moving_panel.setGraphicsEffect(self.effect)
        self.transition.setDuration(340 if opening else 265)
        self.transition.setStartValue(0.0 if opening else 1.0)
        self.transition.setEndValue(1.0 if opening else 0.0)
        if not opening:
            self.other(self.moving_panel).update_header()
        self.blend_panel(self.transition.startValue())
        self.transition.start()

    def blend_panel(self, value):
        panel=self.moving_panel
        if panel:
            # Clip from the outer edge toward the surviving panel.
            self.effect.setOpacity(min(1.0,1.3*value))
            hidden=round((panel.width()+PANEL_GAP)*(1-value))
            start=hidden if panel is self.left else 0
            self.reveal=QRegion(start,0,self.width()-hidden,self.height())
            if panel is self.left:
                # A QWidget mask with a nonzero origin shifts Qt's cached
                # opacity pixmap. Clip the fade itself to keep text in place.
                mask=QLinearGradient(start-1,0,start,0)
                mask.setColorAt(0,Qt.transparent)
                mask.setColorAt(1,Qt.black)
                self.effect.setOpacityMask(QBrush(mask))
            else:
                panel.setMask(self.reveal.translated(-panel.pos()))
            self.update()

    def finish_transition(self):
        self.transition.stop()
        panel = self.moving_panel
        self.moving_panel = None
        panel.clearMask()
        panel.setGraphicsEffect(None)
        self.effect = None
        if self.transition.endValue() == 0:
            self.set_dual(False, keep=self.other(panel))
        else:
            self.right.move(self.left.width()+PANEL_GAP,0)
        self.update()

    def set_dual(self, enabled, keep=None):
        if enabled == self.dual:
            return
        if keep is self.right:
            self.move(self.pos()+self.right.pos())
            self.left,self.right = self.right,self.left
            self.left.side,self.right.side = "Left","Right"
        self.dual = enabled
        self.right.reset_scan(keep_city=True)
        self.layout_panels()
        if WIN and self.online:
            self.register_keys()
        self.persist()

    def settings_data(self):
        cfg = dict(self.left.cfg, second_panel=self.right.cfg, two_columns=self.dual,
                   pos=[self.x(),self.y()], alpha=self.windowOpacity())
        cfg["animations"] = self.animations
        return cfg

    def persist(self):
        try:
            save(HOME/"settings.json",self.settings_data())
            self.save_error=""
        except OSError:
            self.save_error="Settings not saved. Check folder access and free space."
        self.update_notices()

    def update_notices(self):
        notice = (self.save_error or self.review_error or
                  (f"Review {route.STARRY_TITLE} update" if self.pending else "") or
                  (self.recovery[0] if self.recovery else ""))
        for panel in self.panels:
            was_hidden=panel.alert.isHidden()
            panel.alert.setText(panel.alert.fontMetrics().elidedText(notice,Qt.ElideRight,panel.width()-44))
            panel.alert.setToolTip(notice)
            panel.alert.setVisible(bool(notice))
            if was_hidden == bool(notice):
                panel.resize_body()
            panel.update_status()

    def defer_update(self):
        self.pending=None
        self.status="Update deferred"
        self.warning="Keeping the current route."
        self.update_notices()

    def show_notices(self):
        messages = [m for m in [self.save_error,self.review_error,*self.recovery] if m]
        if messages:
            QMessageBox.information(self,"Route status","\n".join(messages))
            self.recovery.clear()
            self.review_error=""
            self.update_notices()
        if not self.pending:
            return
        fresh,missing=self.pending
        choices={}
        names=[s["name"] for s in fresh["routes"]["Default"]]
        if len(names)<.75*len(self.data["routes"]["Default"]):
            answer=QMessageBox.question(self,"Review shorter route",
                f"The guide has dropped from {len(self.data['routes']['Default'])} fights to {len(names)}. "
                "Check the original guide before accepting. Use the shorter route?",
                QMessageBox.Yes | QMessageBox.Cancel,QMessageBox.Cancel)
            if answer!=QMessageBox.Yes:
                self.defer_update()
                return
        for side,old in missing.items():
            name,ok=QInputDialog.getItem(self,f"Review {route.STARRY_TITLE} update",
                f"{side} panel no longer has {old} in the new guide.\n"
                "Choose a replacement or cancel to defer the whole update.",names,0,False)
            if not ok:
                self.defer_update()
                return
            choices[side]=name
        self.apply_download(fresh,choices,reviewed=True)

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

    def refresh(self, *, launch=False):
        if not self.online or self.fetch or self.pending or not any(p.mode=="Default" for p in self.panels):
            return
        self.status = "Checking…"
        self.launch_check = launch
        self.fetch = self.network.submit(download)
        for panel in self.panels:
            panel.update_status()

    def reject_update(self,message):
        self.status="Needs review"
        self.warning=self.review_error=message
        self.update_notices()

    def apply_download(self, fresh, choices=None, reviewed=False):
        panels=(self.left,self.right)
        try:
            fresh=route.validate(fresh)
        except ValueError:
            self.reject_update("Guide format changed. Check the original guide. Saved route retained.")
            return
        stops=fresh["routes"]["Default"]
        saved={p.side:p.stops[p.i]["name"] if p.mode=="Default" and not p.setup else p.positions.get("Default")
               for p in panels}
        for p in panels:
            if p.mode=="Default" and not saved[p.side]:
                saved[p.side]=p.stops[p.i]["name"]
        missing,plan=state.reconcile(stops,saved,choices or {})
        if missing or (not reviewed and len(stops)<.75*len(self.data["routes"]["Default"])):
            self.pending=(fresh,missing)
            self.status="Needs review"
            self.warning="The route has changed. Review or defer this update."
            self.update_notices()
            return
        previous=self.data
        changed=fresh["routes"]!=previous["routes"]
        old=[(p,p.i,dict(p.positions),dict(p.cfg)) for p in panels]
        focused=self.focusWidget()
        focus_panel=next((p for p in panels if p.has_panel_focus()),None)
        focus_preview=isinstance(focused,Preview)
        cache=HOME/"route.json"
        phase="display"
        try:
            self.data=fresh
            if changed:
                for p in panels:
                    if p.side not in plan:
                        continue
                    idx=plan[p.side]
                    p.positions["Default"]=stops[idx]["name"]
                    p.cfg["positions"]=p.positions
                    if p.mode=="Default":
                        p.i=idx
                        p.cfg["gym"]=p.positions["Default"]
                for p in self.panels:
                    if p.mode=="Default":
                        p.render()
            phase="cache"
            if cache.exists():
                save(HOME/"route.backup.json",previous)
            had_cache=cache.exists()
            save(cache,fresh)
            if choices:
                phase="settings"
                try:
                    save(HOME/"settings.json",self.settings_data())
                except OSError:
                    if had_cache:
                        (HOME/"route.backup.json").replace(cache)
                    else:
                        cache.unlink(missing_ok=True)
                    raise
        except Exception:
            self.data=previous
            for p,index,positions,cfg in old:
                p.i=index
                p.positions=positions
                p.cfg=cfg
                p.cfg["positions"]=positions
            for p in self.panels:
                if p.mode=="Default" and changed:
                    try:
                        p.render()
                    except Exception:
                        phase="display"
            self.reject_update(f"Update failed ({phase}). Previous route retained.")
            return
        finally:
            if focus_panel and focus_preview:
                focus_panel.jumpbtn.setFocus()
        for p in panels:
            if p.mode=="Default":
                p.reset_scan(keep_city=True)
        self.pending=None
        self.review_error=self.warning=""
        self.status="Live  "+time.strftime("%H:%M")
        self.update_notices()

    def poll(self):
        if self.fetch and self.fetch.done():
            future,self.fetch=self.fetch,None
            try:
                fresh=future.result()
            except ValueError:
                self.reject_update("Guide structure needs review. Open the source guide. Saved route retained.")
            except Exception:
                self.status="Saved route"
                self.warning="Network unavailable. Using the saved route."
                self.update_notices()
            else:
                # The launch request can finish after Start or Resume, even
                # for a run that has since been folded or hidden.
                if self.launch_check and any(p.mode=="Default" and not p.setup for p in (self.left,self.right)):
                    self.status="Refresh now"
                    self.warning="Run started before the launch check finished. Click to refresh."
                    self.update_notices()
                else:
                    self.apply_download(fresh)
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
            if event.key()==Qt.Key_J:
                if not event.isAutoRepeat():
                    target.jump(anchored=True)
                return True
            if isinstance(watched,QAbstractButton):
                if event.key() in (Qt.Key_Return,Qt.Key_Enter):
                    if not event.isAutoRepeat():
                        watched.click()
                    return True
                if event.key()==Qt.Key_Space:
                    return False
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
    HOME.mkdir(parents=True,exist_ok=True)
    lock=QLockFile(str(HOME/"overlay.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        raise RuntimeError("Cannot lock settings. Close the other overlay or check folder access.")
    window=Overlay()
    window.show()
    return app.exec()

if __name__=="__main__":
    sys.exit(main())
