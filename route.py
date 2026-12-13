"""Small, read-only client for Delibird's published gym route."""
import json
import re
import time
import unicodedata
from difflib import SequenceMatcher
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
APP_NAME = "gym-route-ovl"
VERSION = "1.5.0-alpha.1"
HOME = Path.home() / ("." + APP_NAME)
LEGACY_HOME = Path.home() / ".starryroute"
URL = "https://docs.google.com/document/d/e/2PACX-1vTMvXyVHj4gsPRpMyqzflq0m7Cv488AmIqfP13S4KJTVV-pc6gSm3_aao2gXHZRkVJbHoJ_iVedtdQG/pub"
REGIONS = {"Kanto", "Johto", "Hoenn", "Sinnoh", "Unova"}
COLORS = {"#e06666":"Typhlosion","#8e7cc3":"Weezing","#3c78d8":"Blastoise",
          "#6fa8dc":"Vanilluxe","#c27ba0":"Meloetta"}
LEADERS = dict(line.split(" ",1) for line in """Olivine Jasmine
Goldenrod Whitney
Violet Falkner
Azalea Bugsy
Blackthorn Clair
Cianwood Chuck
Ecruteak Morty
Mahogany Pryce
Saffron Sabrina
Celadon Erika
Fuchsia Koga
Cinnabar Blaine
Vermilion Lt. Surge
Pewter Brock
Cerulean Misty
Viridian Giovanni
Mauville Wattson
Lavaridge Flannery
Dewford Brawly
Rustboro Roxanne
Fortree Winona
Petalburg Norman
Mossdeep Tate & Liza
Sootopolis Wallace
Oreburgh Roark
Sunyshore Volkner
Veilstone Maylene
Eterna Gardenia
Pastoria Crasher Wake
Hearthome Fantina
Canalave Byron
Snowpoint Candice
Castelia Burgh
Opelucid Drayden / Iris
Mistralton Skyla
Driftveil Clay
Icirrus Brycen
Nimbasa Elesa
Nacrene Lenora""".splitlines())
LEADERS.update({"Striaton Fire":"Chili","Striaton Grass":"Cilan","Striaton Water":"Cress"})
FIX = {"Vermillion":"Vermilion","Iccirus":"Icirrus"}
ALIASES = {
    "Olivine":"Oliviana","Goldenrod":"Dukatia","Violet":"Viola City","Azalea":"Azalea City",
    "Blackthorn":"Ebenholz","Cianwood":"Anemonia","Ecruteak":"Teak City","Mahogany":"Mahagonia",
    "Saffron":"Saffronia","Celadon":"Prismania","Fuchsia":"Fuchsania","Cinnabar":"Zinnoberinsel",
    "Vermilion":"Orania","Cerulean":"Azuria","Pewter":"Marmoria","Mauville":"Malvenfroh",
    "Lavaridge":"Bad Lavastadt","Dewford":"Faustauhaven","Rustboro":"Metarost","Fortree":"Baumhausen",
    "Canalave":"Fleetburg","Oreburgh":"Erzelingen","Sunyshore":"Sonnewik","Veilstone":"Schleiede",
    "Eterna":"Ewigenau","Pastoria":"Weideburg","Hearthome":"Herzhofen","Snowpoint":"Blizzach",
    "Castelia":"Stratos City","Striaton":"Orion City","Opelucid":"Twindrake","Mistralton":"Panaero",
    "Driftveil":"Marea City","Icirrus":"Nevaio","Nimbasa":"Rayono","Nacrene":"Septerna"
}
def city(stop):
    return re.sub(r"^Striaton (Fire|Grass|Water)$", "Striaton", stop["name"])

class Doc(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.palette = {}
        for cls, style in re.findall(r"\.([\w-]+)\s*\{([^}]+)\}", source):
            color = re.search(r"(?:^|;)\s*color:\s*(#[0-9a-fA-F]{6})", style)
            if color and color[1].lower() in COLORS:
                self.palette[cls] = COLORS[color[1].lower()]
        self.lines = []
        self.active = None
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in ("p","li","h1","h2","h3","h4"):
            self.active, self.parts, self.leads, self.mon = tag, [], [], None
        if self.active and tag=="span":
            self.mon = next((self.palette[c] for c in dict(attrs).get("class","").split()
                             if c in self.palette), None)
        if self.active and tag=="br":
            self.parts.append(" ")

    def handle_data(self, data):
        if self.active:
            self.parts.append(data)
            if self.mon and data.strip() and self.mon not in self.leads:
                self.leads.append(self.mon)

    def handle_endtag(self, tag):
        if tag == "span":
            self.mon = None
        if tag == self.active:
            line = " ".join("".join(self.parts).split())
            if line:
                self.lines.append((line, self.leads[:2]))
            self.active = None

def validate(data):
    routes = data["routes"]
    # Older caches also contain an obsolete second table.
    routes.pop("Speedrun",None)
    if "Default" not in routes or not isinstance(data["at"],(int,float)):
        raise ValueError("Missing default route")
    for mode, stops in routes.items():
        if mode!="Default" or not 15 <= len(stops) <= 80:
            raise ValueError("Unexpected route length")
        if {s["region"] for s in stops} != REGIONS or len(set(s["name"] for s in stops)) != len(stops):
            raise ValueError("Incomplete regions or repeated gym")
        for s in stops:
            if not s["lines"] or not all(isinstance(t,str) and len(t)<1000 for t in s["lines"]):
                raise ValueError("Missing or malformed moves")
            if not all(isinstance(s[k],str) for k in ("name","note")) or not isinstance(s["leads"],list):
                raise ValueError("Malformed heading")
    return data

def parse(source):
    if "</html>" not in source.lower():
        raise ValueError("Incomplete download")
    routes = {}
    mode = region = current = None
    for line, leads in Doc(source).lines:
        if line.lower()=="speedrun route":
            break
        if line.lower() in ("default route","starry dance route"):
            mode = "Default"
            routes[mode] = []
            current = region = None
            before = []
        elif mode and line.title() in REGIONS:
            region = line.title()
            current = None
        elif mode and region:
            match = re.fullmatch(r"(\d{1,2})[.)]?\s+([^*(]+?)(\*?)\s*(?:\((.+?)\)\s*v?)?",line)
            if match:
                if int(match[1]) != len(routes[mode])+1:
                    raise ValueError("Nonsequential gym numbers")
                name = match[2].strip()
                current = dict(name=FIX.get(name,name), region=region, note=match[4] or "",
                               star=bool(match[3]), lines=[], leads=[], before=before)
                before = []
                routes[mode].append(current)
            elif current is None:
                before.append(line)
            elif not line.startswith("Cadoiz "):
                if not current["lines"] and re.match(r"^\w+ to (Choice |Life Orb|Wide Lens|Covert Cloak)",line):
                    current["before"].append(line)
                    continue
                if not current["lines"]:
                    current["leads"] = leads
                current["lines"].append(line.replace("Rain Danc e","Rain Dance"))
    return validate(dict(routes=routes,at=int(time.time())))

def download():
    req = Request(URL,headers={"User-Agent":f"{APP_NAME}/{VERSION}", "Cache-Control":"no-cache"})
    with urlopen(req, timeout=12) as res:
        source = res.read(2_000_000).decode("utf-8")
    return parse(source)

def save(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    tmp.replace(path)

def load():
    for path in (HOME/"route.json", LEGACY_HOME/"route.json", ROOT/"snapshot.json"):
        try:
            return validate(json.loads(path.read_text(encoding="utf-8")))
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            pass
    raise ValueError("Missing route. Extract the entire ZIP before starting.")

def upcoming(stops, index, count):
    seen = {city(stops[index])}
    result = []
    for i in range(index+1,len(stops)):
        town = city(stops[i])
        if town not in seen:
            seen.add(town)
            result.append(i)
    return result[:count]

PDF_MODE = "Prehistoric 5"
PORTS = {"Johto":"Olivine","Kanto":"Vermilion","Unova":"Castelia",
         "Sinnoh":"Canalave","Hoenn":"Slateport"}

def destination(stops,index,town,smart=True):
    """Return (fight index, transit). Do not reinterpret a manual selection."""
    if not town or town==city(stops[index]):
        return index,False
    target=next((i for i,s in enumerate(stops) if city(s)==town),None)
    if target is None:
        return index,False
    if not smart or town not in PORTS.values() or target==index+1:
        return target,False
    region=stops[index]["region"]
    # Leaving a region, possibly skipping a trailing optional fight.
    end=index+1
    while end<len(stops) and stops[end]["region"]==region:
        s=stops[end]
        if not (s.get("optional") or "optional" in s["note"].lower()):
            break
        end+=1
    if end<len(stops) and stops[end]["region"]!=region:
        arrival=stops[end]["region"]
        if town in (PORTS[region],PORTS[arrival]):
            return end,target!=end
    # Already showing the destination's first gym (including manual Next).
    if index and stops[index-1]["region"]!=region:
        previous=stops[index-1]["region"]
        if town in (PORTS[previous],PORTS[region]):
            return index,True
    return target,False

def normalize(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii","ignore").decode().lower()
    text = text.translate(str.maketrans("01|5","olls"))
    return re.sub("[^a-z]","",text)

def identify(text, towns):
    raw = normalize(text)
    if len(raw)<4 or len(raw)>65:
        return None
    ranked = {}
    for town in towns:
        key = normalize(town)
        if key in raw or (town in ALIASES and normalize(ALIASES[town]) in raw):
            return town
        # Compare with short windows so a HUD prefix, clock or "City Gym" needn't match.
        if len(key)<6:
            continue
        scores = [SequenceMatcher(None,key,raw[j:j+n]).ratio()
                  for n in range(len(key)-1,len(key)+2) for j in range(len(raw)-n+1)]
        if scores:
            ranked[town] = max(scores)
    best = sorted(ranked,key=ranked.get,reverse=True)
    if best and ranked[best[0]]>=0.84 and (len(best)==1 or ranked[best[0]]-ranked[best[1]]>0.06):
        return best[0]
    return None

class Detector:
    def __init__(self):
        self.last = self.candidate = None
        self.hits = 0

    def observe(self,town):
        if not town or town!=self.candidate:
            self.candidate, self.hits = town, 0
        self.hits += 1
        if town and self.hits>=2 and town!=self.last:
            self.last = town
            return town
        return None
