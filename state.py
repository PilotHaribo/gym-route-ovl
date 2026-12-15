"""Pure settings and progress rules. Qt supplies the available screens and routes."""
import math
from route import FIX, LEADERS


def bounded(value, default, low, high):
    if type(value) not in (int,float) or (type(value) is float and not math.isfinite(value)):
        return default
    return max(low,min(high,value))


CITY_LIMIT = (900,180)
BATTLE_LIMIT = (1280,420)


def valid_box(box, displays, signature=None, limits=CITY_LIMIT):
    if not isinstance(box,list) or len(box)!=5 or not isinstance(box[0],str):
        return False
    name,x,y,w,h = box
    if not name or not all(type(v) is int for v in box[1:]):
        return False
    matches = [screen for screen in displays if screen[0]==name]
    if len(matches)!=1 or (signature is not None and matches[0]!=signature):
        return False
    _,width,height,*_ = matches[0]
    return (28<=w<=limits[0] and 9<=h<=limits[1] and x>=0 and y>=0
            and x+w<=width and y+h<=height)


def profile(raw, modes, displays, notices):
    raw = raw if isinstance(raw,dict) else {}
    positions = {}
    saved = raw.get("positions")
    if isinstance(saved,dict):
        for key,value in saved.items():
            if isinstance(value,str) and key!="Speedrun" and 0<len(value)<65:
                positions[key] = FIX.get(value,value)
    mode = raw.get("mode")
    gym = raw.get("gym")
    if isinstance(mode,str) and mode!="Speedrun" and isinstance(gym,str) and gym in LEADERS:
        positions[mode] = gym
    if not isinstance(mode,str) or mode not in modes:
        mode = modes[0]
    box,signature = raw.get("box"),raw.get("display")
    if box is not None and (not signature or not valid_box(box,displays,signature)):
        notices.append("Display or box changed. Select the city label again.")
        box = None
    # Keep old selections separate until redrawn. Never capture the gap between them.
    boxes = raw.get("opponents", [])
    if not isinstance(boxes, list) or len(boxes)>2 or any(
        entry is not None and not (
            isinstance(entry, dict) and entry.get("display") and
            valid_box(entry.get("box"), displays, entry["display"], BATTLE_LIMIT)
        ) for entry in boxes
    ):
        notices.append("Display or box changed. Select opponent names again.")
        boxes = []
    boxes = [entry for entry in boxes if entry]
    return dict(mode=mode,positions=positions,gym=positions.get(mode),
                opponents=boxes, leads_enabled=bool(any(boxes) and raw.get("leads_enabled") is True),
                smart=raw.get("smart") is not False, look=int(bounded(raw.get("look"),2,0,5)),
                box=box,display=signature if box else None,
                enabled=bool(box and raw.get("enabled") is True))


def settings(raw,modes,displays,default_pos,notices):
    raw = raw if isinstance(raw,dict) else {}
    pos = raw.get("pos")
    if not (isinstance(pos,list) and len(pos)==2 and all(type(v) is int and abs(v)<1000000 for v in pos)):
        pos = default_pos
    return dict(left=profile(raw,modes,displays,notices),
                right=profile(raw.get("second_panel"),modes,displays,notices),
                dual=raw.get("two_columns") is True, pos=pos,
                alpha=bounded(raw.get("alpha"),1.0,.6,1.0),
                animations=raw.get("animations") is not False)


def reconcile(stops, saved, choices):
    """Build the whole plan before changing either panel. Never guess a replacement."""
    indices = {stop["name"]: i for i,stop in enumerate(stops)}
    missing = {side:name for side,name in saved.items() if name and name not in indices}
    if any(choices.get(side) not in indices for side in missing):
        return missing, {}
    return {}, {side:indices[choices[side] if side in missing else name]
                for side,name in saved.items() if name}
