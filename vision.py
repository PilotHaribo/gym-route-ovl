"""One local Tesseract engine per OCR worker. No saved frames."""
import os
from threading import local
from route import ROOT, identify
os.environ.setdefault("OMP_THREAD_LIMIT", "1")
_worker = local()

def recognize(frame, towns):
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
    for sample in (bw,gray):
        api.SetImage(ImageOps.expand(sample,12,255))
        line = " ".join(api.GetUTF8Text().split())[:100]
        readings.append(line)
        town = identify(line,towns)
        if town:
            return town, line
    return None, max(readings,key=len)
