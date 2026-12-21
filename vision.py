"""One local Tesseract engine per OCR worker. No saved frames."""
import os
import re
from threading import local
from dataclasses import dataclass
import leadscan
from route import GYM_REGIONS, ROOT, identify
os.environ.setdefault("OMP_THREAD_LIMIT", "1")
_worker = local()

def _engine():
    import tesserocr
    if not hasattr(_worker, "api"):
        _worker.api = tesserocr.PyTessBaseAPI(path=str(ROOT/"tessdata")+os.sep,lang="eng",
                                             psm=tesserocr.PSM.SINGLE_LINE)
        _worker.api.SetVariable("user_defined_dpi","150")
    return _worker.api


def _city_row(img):
    """Discard a clipped weather row below a clear gap in a city-label box."""
    from PIL import Image
    # On a bright outdoor background isolate the white lettering before
    # resampling, or the scenery fills the gap between the HUD rows.
    brightness = img.resize((1,1)).getpixel((0,0))
    if brightness > 135:
        floor = max(205,min(244,brightness+12))
        img = img.point(lambda v: max(0,(v-floor)*255/(255-floor)))
    if img.height < 18:
        return img
    # Project bright HUD pixels onto the vertical axis at the original resolution.
    ink = img.point(lambda v: 255 if v >= 175 else 0)
    density = ink.resize((1,img.height),Image.Resampling.BOX).tobytes()
    rows = [y for y,value in enumerate(density) if value >= 3]
    for upper,lower in zip(rows,rows[1:]):
        if (lower >= img.height*.70 and lower-upper >= max(5,img.height*.16)
                and upper-rows[0] >= 6):
            return img.crop((0,0,img.width,(upper+lower)//2))
    return img


def _city_ink(rgb,gray):
    """Try outlined HUD lettering at native size before grayscale OCR."""
    from PIL import ImageChops, ImageFilter
    # The city fill is near (239,237,230), including dimmer antialiased
    # edges. Its channel differences separate it from the cooler channel
    # indicator and bright scenery that defeat a global brightness cutoff.
    r,g,b=rgb.split()
    rb=ImageChops.subtract(r,b)
    rg=ImageChops.subtract(r,g)
    warm=rb.point(lambda v: 255 if 5<=v<=11 else 0)
    tint=rg.point(lambda v: 255 if 1<=v<=3 else 0)
    light=gray.point(lambda v: 255 if 185<=v<=245 else 0)
    ink=ImageChops.darker(warm,ImageChops.darker(tint,light))
    # Also handle neutral white lettering. Require all three channels so
    # bright yellow roofs and blue trees don't merge into the text.
    white=ImageChops.darker(r,ImageChops.darker(g,b)).point(lambda v: 255 if v>=248 else 0)
    ink=ImageChops.lighter(ink,white)
    # Allow two pixels to reach the outline from the center of thick strokes.
    low,high=gray.getextrema()
    if low>=125 or high<180:
        return
    darkest=gray.filter(ImageFilter.MinFilter(5))
    ink=ImageChops.darker(ink,darkest.point(lambda v: 255 if v<125 else 0))
    if ink.histogram()[255]>=32:
        yield _city_row(ink)

    # Dim neutral text and warmer cream text can disappear into a bright
    # map. Keep them separate so pale ground doesn't fill in the letters.
    # Only try the stronger of these two masks after a default-color miss.
    neutral=ImageChops.lighter(ImageChops.difference(r,b),ImageChops.difference(r,g))
    neutral=neutral.point(lambda v: 255 if v<=2 else 0)
    cream=ImageChops.darker(ImageChops.subtract(g,b).point(lambda v: 255 if 15<=v<=40 else 0),
                            rg.point(lambda v: 255 if 6<=v<=22 else 0))
    outlined=ImageChops.darker(gray.point(lambda v: 255 if v>=180 else 0),
                               darkest.point(lambda v: 255 if v<95 else 0))
    masks=(ImageChops.darker(outlined,tone) for tone in (neutral,cream))
    alternate=max(masks,key=lambda mask:mask.histogram()[255])
    if alternate.histogram()[255]>=32 and alternate!=ink:
        yield _city_row(alternate)


def _samples(frame, battle=False):
    from PIL import Image, ImageOps
    raw, width, height, stride = frame
    rgb = Image.frombytes("RGB",(width,height),raw,"raw","RGB",stride)
    img = rgb.convert("L")
    if not battle:
        for ink in _city_ink(rgb,img):
            # Keep small HUD type legible without oversizing larger glyphs.
            _,top,_,bottom=ink.getbbox()
            scale=min(4 if bottom-top<11 else 3,1800/width)
            size=(round(width*scale),round(ink.height*scale))
            yield ImageOps.expand(ImageOps.invert(ink.resize(size,Image.Resampling.LANCZOS)),12,255)
        # Preserve both original passes for alternate colors and themes.
        img = _city_row(img)
        height = img.height
    factor = min(3 if battle else 5, max(1, (160 if battle else 84)/height), 1800/width)
    img = img.resize((round(width*factor),round(height*factor)),Image.Resampling.LANCZOS)
    # Isolate white text over the game. A contrast pass also supports shaded UI themes.
    threshold = 222 if img.resize((1,1)).getpixel((0,0)) > 135 else 175
    bw = img.point(lambda v: 0 if v>=threshold else 255)
    gray = ImageOps.autocontrast(img,cutoff=1)
    if gray.resize((1,1)).getpixel((0,0)) < 128:
        gray = ImageOps.invert(gray)
    for sample in (bw,gray):
        yield ImageOps.expand(sample,12,255)


def _location_sample(frame):
    """Separate the large place name from smaller HUD text after a full-line miss."""
    from PIL import Image, ImageChops, ImageFilter, ImageOps
    raw,width,height,stride=frame
    gray=Image.frombytes("RGB",(width,height),raw,"raw","RGB",stride).convert("L")
    # White letters can share the same color as the area and channel labels.
    # Use their dark outline and different type heights instead of the tint.
    outline=gray.filter(ImageFilter.MinFilter(5)).point(lambda v: 255 if v<130 else 0)
    background=gray.resize((1,1),Image.Resampling.BOX).getpixel((0,0))
    cutoff=max(230,min(240,background+45))
    ink=ImageChops.darker(outline,gray.point(lambda v: 255 if v>=cutoff else 0))
    if ink.histogram()[255]<64:
        return None

    def text_height(part,minimum):
        rows=part.resize((1,height),Image.Resampling.BOX).tobytes()
        ys=[y for y,value in enumerate(rows) if value>=minimum]
        return ys[-1]-ys[0]+1 if ys else 0

    # One stray bright pixel in a column should not split a space.
    columns=ink.resize((width,1),Image.Resampling.BOX).tobytes()
    gaps=bytes(value<=round(255/height) for value in columns)
    for gap in re.finditer(b"\x01{4,}",gaps):
        left,right=gap.span()
        if left<32 or width-right<12:
            continue
        place=ink.crop((0,0,(left+right)//2,height))
        large=text_height(place,max(1,round(510/place.width)))
        if large<8 or left<3*large or right-left<large*.4:
            continue
        marker=ink.crop((right,0,min(width,right+2*large),height))
        small=text_height(marker,32)
        if large*.4<=small<=large*.75:
            # Solid high-contrast strokes need less enlargement.
            scale=min(2 if background<100 and large>=12 else 4,1800/place.width)
            size=round(place.width*scale),round(height*scale)
            return ImageOps.expand(ImageOps.invert(place.resize(size,Image.Resampling.LANCZOS)),12,255)
    return None


_CITY_WORDS={town.casefold() for town in GYM_REGIONS}


def _read_location(api,frame,towns,readings):
    """Only trust a complete place name and never discard a conflicting city."""
    sample=_location_sample(frame)
    if sample is None:
        return None
    api.SetImage(sample)
    line=" ".join(api.GetUTF8Text().split())[:100]
    if not re.fullmatch(r"[^\W\d_]+ (?:city|town|island|stadt)[.,]?",line,re.I):
        return None
    match=identify(line,towns)
    if not match:
        return None
    for text in readings:
        words=set(re.findall("[a-z]+",text.casefold()))
        if (words & _CITY_WORDS)-{match.casefold()} or re.search(r"\s[+/]\s(?!CH\b)",text,re.I):
            return None
    return match,line


def recognize(frame, towns):
    api = _engine()
    readings = []
    for sample in _samples(frame):
        api.SetImage(sample)
        line = " ".join(api.GetUTF8Text().split())[:100]
        readings.append(line)
        match = identify(line,towns)
        if match:
            return match, line
    return _read_location(api,frame,towns,readings) or (None,max(readings,key=len))


def read_opponents(frame, names):
    """Look across the whole box, including uneven and stacked nameplates."""
    from tesserocr import PSM
    api = _engine()
    best = ()
    best_score = (0,0,0)
    try:
        for sample,mode in zip(_samples(frame, True),(PSM.SPARSE_TEXT, PSM.SINGLE_BLOCK)):
            api.SetPageSegMode(mode)
            api.SetImage(sample)
            found = leadscan.extract(api.GetUTF8Text(), names)
            # Never combine species from different passes into a made-up pair.
            score = (len({mon.name for mon in found if mon.name}),
                     sum(bool(mon.name and mon.level) for mon in found),len(found))
            if score > best_score:
                best, best_score = found, score
            if score[:2] == (2,2):
                break
    finally:
        api.SetPageSegMode(PSM.SINGLE_LINE)
    return best


@dataclass
class ScanResult:
    city: tuple | None = None
    opponents: tuple | None = None
    city_error: bool = False
    lead_error: bool = False


def scan_panel(city_frame, towns, lead_frames, names):
    """Run both tasks on the panel's existing worker. Never return raw battle text."""
    result = ScanResult()
    if city_frame is not None:
        try:
            result.city = recognize(city_frame, towns)
        except Exception:
            result.city_error = True
    if lead_frames:
        try:
            result.opponents = tuple(mon for frame in lead_frames for mon in read_opponents(frame, names))
        except Exception:
            result.lead_error = True
    return result
