"""One local Tesseract engine per OCR worker. No saved frames."""
import os
from threading import local
from dataclasses import dataclass
import leadscan
from route import ROOT, identify
os.environ.setdefault("OMP_THREAD_LIMIT", "1")
_worker = local()

def recognize(frame, towns, matcher=identify):
    import tesserocr
    from PIL import Image, ImageOps
    if not hasattr(_worker, "api"):
        _worker.api = tesserocr.PyTessBaseAPI(path=str(ROOT/"tessdata")+os.sep,lang="eng",
                                             psm=tesserocr.PSM.SINGLE_LINE)
        _worker.api.SetVariable("user_defined_dpi","150")
    api = _worker.api
    raw, width, height, stride = frame
    img = Image.frombytes("RGB",(width,height),raw,"raw","RGB",stride).convert("L")
    factor = min(5, max(1, 84/height), 1800/width)
    img = img.resize((round(width*factor),round(height*factor)),Image.Resampling.LANCZOS)
    # Isolate white text over the game. A contrast pass also supports shaded UI themes.
    threshold = 222 if img.resize((1,1)).getpixel((0,0)) > 135 else 175
    bw = img.point(lambda v: 0 if v>=threshold else 255)
    gray = ImageOps.autocontrast(img,cutoff=1)
    if gray.resize((1,1)).getpixel((0,0)) < 128:
        gray = ImageOps.invert(gray)
    readings = []
    unknown = None
    for sample in (bw,gray):
        api.SetImage(ImageOps.expand(sample,12,255))
        line = " ".join(api.GetUTF8Text().split())[:100]
        readings.append(line)
        match = matcher(line,towns)
        if isinstance(match,leadscan.Opponent) and not match.name:
            unknown = match
        elif match:
            return match, line
    return unknown, max(readings,key=len)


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
            result.opponents = tuple(recognize(frame, names, leadscan.identify)[0]
                                     for frame in lead_frames)
        except Exception:
            result.lead_error = True
    return result
