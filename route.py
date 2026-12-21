"""Small, read-only client for Delibird's published gym route."""
import json
import leadscan
import re
import time
import tempfile
from urllib.parse import urlsplit
import unicodedata
from difflib import SequenceMatcher
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
APP_NAME = "gym-route-ovl"
VERSION = "2.0.3"
STARRY_TITLE = "Starry Dance (Vee)"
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

def string(value, limit=999, empty=False):
    if (not isinstance(value, str) or len(value) > limit or "\0" in value
            or not empty and not value.strip()):
        raise ValueError("Invalid guide text")
    return value


def strings(value, limit=60):
    if not isinstance(value, list) or len(value) > limit:
        raise ValueError("Expected a list of instructions")
    return [string(t) for t in value]


# The known fight identities, independent of order and which gyms a route skips.
GYM_REGIONS = {name: region for region, names in {
    "Johto": "Olivine Goldenrod Violet Azalea Blackthorn Cianwood Ecruteak Mahogany",
    "Kanto": "Saffron Celadon Fuchsia Cinnabar Vermilion Pewter Cerulean Viridian",
    "Hoenn": "Mauville Lavaridge Dewford Rustboro Fortree Petalburg Mossdeep Sootopolis",
    "Sinnoh": "Oreburgh Sunyshore Veilstone Eterna Pastoria Hearthome Canalave Snowpoint",
    "Unova": "Castelia Opelucid Mistralton Driftveil Icirrus Nimbasa Nacrene Striaton",
}.items() for name in names.split()}


SUPPLIES = {
    "X Special":r"X[ .-]?(?:Special|Sp\.?\s*Atk|SpA)",
    "X Attack":r"X[ .-]?(?:Attack|Atk)",
    "X Speed":r"X[ .-]?Speed",
    "X Accuracy":r"X[ .-]?Accuracy",
    "Leppa Berry":r"Leppa(?: Berr(?:y|ies))?",
    "Potion":r"Potions?",
    "Ice Heal":r"Ice Heal",
    "Paralyze Heal":r"Paraly[sz]e Heal",
}


def mentioned_supplies(lines):
    text="\n".join(lines)
    return [name for name,pattern in SUPPLIES.items() if re.search(r"\b"+pattern+r"\b",text,re.I)]


def checklist(stops):
    return {name:[s["name"] for s in stops if name in s["consumables"]]
            for name in SUPPLIES if any(name in s["consumables"] for s in stops)}


MATCH_OPENING = "Check opponent leads"


def read_instructions(raw,mode):
    entries=raw.get("lines")
    if not isinstance(entries,list) or not 1<=len(entries)<=60:
        raise ValueError("Invalid instructions")
    # Some guides give only matchup-specific plays. Never recommend the
    # first alternative as a default while the opponent is still unknown.
    if mode==RECKLESS and isinstance(entries[0],dict) and entries[0].get("opening"):
        entries=[MATCH_OPENING,*entries]
    lines,solves=[],[]
    for i,entry in enumerate(entries):
        if isinstance(entry,dict) and mode!="Default":
            solve=leadscan.read_solve(i,entry)
            solves.append(solve)
            entry=solve.text()
        lines.append(string(entry))
    return lines,tuple(solves)


def checked_stops(stops, mode, team=()):
    if not isinstance(stops, list) or not 15 <= len(stops) <= len(LEADERS):
        raise ValueError("Unexpected route length")
    seen, result = set(), []
    for raw in stops:
        if not isinstance(raw, dict):
            raise ValueError("Invalid fight")
        name = string(raw.get("name"), 64).strip()
        name = FIX.get(name, name)
        region = string(raw.get("region"), 20)
        if name in seen or name not in LEADERS or GYM_REGIONS[city(dict(name=name))] != region:
            raise ValueError("Unknown, misplaced or repeated gym")
        seen.add(name)
        note = string(raw.get("note", ""), 160, empty=True)
        lines,solves = read_instructions(raw,mode)
        if not lines or any(type(raw.get(k, False)) is not bool for k in ("star", "optional")):
            raise ValueError("Invalid instructions or flags")
        leads = strings(raw.get("leads"), 2)
        if mode == PDF_MODE:
            if leads:
                raise ValueError("Unexpected PDF lead format")
        else:
            allowed = set(team)
            if mode == STANDARD and name == "Cinnabar":
                allowed.add("Any teammate")
            if mode == LUCKY and name == "Sootopolis":
                allowed.add("Aerodactyl or Typhlosion")
            conditional=lines[0]==MATCH_OPENING and solves and solves[0].opening
            if len(set(leads)) != 2 or not set(leads) <= allowed or not (conditional or " + " in lines[0]):
                raise ValueError("Review opening moves and lead colors")
        stop = dict(name=name, region=region, note=note, star=raw.get("star",False),
                    before=strings(raw.get("before",[])), leads=leads, lines=lines)
        if solves:
            stop["solves"]=solves
        # Rebuild metadata on every live import, including legacy saved routes.
        if mode=="Default" or "consumables" not in raw:
            supplies=mentioned_supplies(stop["before"]+lines)
        else:
            supplies=strings(raw["consumables"],len(SUPPLIES))
            if not set(supplies)<=SUPPLIES.keys():
                raise ValueError("Unknown consumable")
        stop["consumables"]=supplies
        for key,texts in (("before_items",stop["before"]),("after_items",lines)):
            if mode=="Default":
                changes={m[1]:m[2] for line in texts if
                         (m:=re.fullmatch(r"(\w+) to (Choice \w+|Life Orb|Wide Lens|Covert Cloak)",line))}
            else:
                changes=raw.get(key,{})
                if not isinstance(changes,dict) or not set(changes)<=set(team):
                    raise ValueError("Invalid held item changes")
                for item in changes.values():
                    string(item,40)
            if changes:
                stop[key]=dict(changes)
        if raw.get("optional") or re.match(r"optional\b", note, re.I):
            stop["optional"] = True
        result.append(stop)
    if {s["region"] for s in result} != REGIONS:
        raise ValueError("Incomplete regions")
    return result


def validate(data):
    if not isinstance(data, dict):
        raise ValueError("Invalid route document")
    routes, at = data.get("routes"), data.get("at")
    if (not isinstance(routes, dict) or set(routes)-{"Default","Speedrun"}
            or type(at) not in (int,float) or not 0 < at < 32503680000):
        raise ValueError("Invalid route or timestamp")
    stops = checked_stops(routes.get("Default"), "Default", COLORS.values())
    return dict(at=at, routes={"Default":stops})

def parse(source):
    if not isinstance(source,str) or "</html>" not in source.lower():
        raise ValueError("Incomplete download")
    routes = {}
    mode = region = current = None
    for line, leads in Doc(source).lines:
        if line.lower()=="speedrun route":
            break
        if line.lower() in ("default route","starry dance route"):
            if mode:
                raise ValueError("Duplicate route heading")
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
            elif re.match(r"^\d+[.)]\s", line):
                raise ValueError("Changed fight layout")
            elif current is None:
                before.append(line)
            elif not line.startswith("Cadoiz "):
                if not current["lines"] and re.match(r"^\w+ to (Choice |Life Orb|Wide Lens|Covert Cloak)",line):
                    current["before"].append(line)
                    continue
                if not current["lines"]:
                    current["leads"] = leads
                elif leads and " + " in line and not line.lower().startswith(("vs.", "if ", "then ")):
                    # A second opening after a stray heading may be a lost fight.
                    # Preserve multi-turn sequences under a matchup or another move.
                    previous = current["lines"][-1]
                    if " + " not in previous and not previous.lower().startswith(("vs.", "if ")):
                        raise ValueError("Changed fight layout")
                current["lines"].append(line.replace("Rain Danc e","Rain Dance"))
    return validate(dict(routes=routes,at=int(time.time())))

def download():
    req = Request(URL,headers={"User-Agent":f"{APP_NAME}/{VERSION}", "Cache-Control":"no-cache"})
    with urlopen(req, timeout=12) as res:
        source = res.read(2_000_000).decode("utf-8")
    return parse(source)

def save(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name+".",
                                     suffix=".tmp", delete=False) as stream:
        tmp = Path(stream.name)
    try:
        tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except RecursionError as exc:
        raise ValueError("Too deeply nested JSON") from exc


def load(notices=None):
    for path in (HOME/"route.json", HOME/"route.backup.json", LEGACY_HOME/"route.json", ROOT/"snapshot.json"):
        try:
            return validate(read_json(path))
        except FileNotFoundError:
            continue
        except (OSError,ValueError):
            if notices is not None:
                notices.append(f"Invalid {STARRY_TITLE} data. Trying the next saved copy.")
    raise ValueError(f"{STARRY_TITLE} unavailable. Restore snapshot.json.")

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
PILLARS = "6 Pillars"
RECKLESS = "Reckless Slash"
STANDARD = "7 Hells Standard"
LUCKY = "7 Hells Meloetta"

TEAMS = {
    PILLARS: {"Blastoise","Togekiss","Garchomp","Typhlosion","Vanilluxe","Weezing"},
    RECKLESS: {"Vanilluxe","Meloetta","Weezing","Aerodactyl","Typhlosion","Blastoise"},
    STANDARD: {"Aerodactyl","Togekiss","Excadrill","Typhlosion","Blastoise","Vanilluxe"},
    LUCKY: {"Aerodactyl","Meloetta","Excadrill","Typhlosion","Blastoise","Vanilluxe"},
}


def load_guides(notices=None):
    try:
        source = read_json(ROOT/"guides.json")
    except (OSError, ValueError):
        source = {}
    guides = {}
    for mode, team in TEAMS.items():
        try:
            g = source[mode]
            items = g["items"]
            if not isinstance(items,dict) or set(items) != team:
                raise ValueError("Incorrect team")
            for item in items.values():
                string(item,40)
            for key,host in (("guide","docs.google.com"), ("team","pokepast.es")):
                url = urlsplit(string(g[key]))
                if url.scheme != "https" or url.netloc != host or not url.path.strip("/"):
                    raise ValueError("Invalid guide link")
            stops = checked_stops(g["stops"],mode,team)
            if mode == LUCKY and [s["name"] for s in stops[:2]] != ["Mossdeep","Lavaridge"]:
                raise ValueError("Invalid optional opener")
            if mode==LUCKY and any("after_items" in s for s in stops):
                held=dict(items)
                for stop in stops:
                    held.update(stop.get("before_items",{}))
                    stop["meloetta_item"]=held["Meloetta"]
                    held.update(stop.get("after_items",{}))
            guides[mode] = dict(g, items=dict(items), stops=stops)
        except (ValueError,TypeError,KeyError,IndexError):
            if notices is not None:
                notices.append(f"{mode} unavailable. Restore guides.json.")
    return guides

def meloetta_item(stop):
    """Resolve the item from the destination, even after a jump or OCR skip."""
    if "meloetta_item" in stop:
        return stop["meloetta_item"]
    if stop["region"] == "Kanto" or (stop["region"] == "Hoenn" and stop["name"] != "Sootopolis"):
        return "Choice Scarf"
    return "Choice Specs"

def destination(stops,index,town,mode="Default"):
    """Only the next two distinct cities can advance OCR, regardless of preview count."""
    candidates=upcoming(stops,index,2)
    # Vee's heal lands in the second upcoming city. Only suppress that
    # specific detour while the live guide still puts Cinnabar first.
    if (mode=="Default" and town=="Vermilion" and city(stops[index])=="Fuchsia"
            and [city(stops[i]) for i in candidates]==["Cinnabar","Vermilion"]):
        return index
    for i in candidates:
        if city(stops[i])==town:
            return i
    return index

def normalize(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii","ignore").decode().lower()
    text = text.translate(str.maketrans("01|5","olls"))
    return re.sub("[^a-z]","",text)

_CHANNEL = re.compile(
    r"(?:[\s|:.;~-]+|(?<=city)|(?<=town)|(?<=island)|(?<=stadt)|(?<=inside))"
    r"ch(?:annel)?\.?\s*#?\d{1,2}$",re.I)
_INDOOR = re.compile(r"\s+[i1!|]ns[i1|]de(?:[\s|:.;-]+c(?:h\s?[a-z]?|[a-z])?)?$",re.I)
# Outdoors the location type follows the actual place name, e.g.
# "Goldenrod City CITY · CH 4" or "Lavaridge Town VILLAGE · CH 4".
# The smaller type can touch the name or
# be clipped. Only consume it after a complete location suffix.
_OUTDOOR = re.compile(
    r"\b(city|town|island|stadt)\s*(?:[c<][i1l!|']t[yv]|cit?|town|v[i1l]llage)"
    r"(?:[\s|:.;~-]+ch?)?$",re.I)
# A crop wide enough for Blackthorn can cut through INSIDE in shorter cities.
# The final clipped glyph may be misread. Require an explicit location suffix.
_CLIPPED_INDICATOR = re.compile(
    r"\b(city|town|island|stadt)\s+(?:[i1!|]n|[!|1][a-z]|[i1!|]ns(?:[i1|]d?[a-z]?)?|ch?|v[i1l](?:l|ll|lla|llag)?)$",re.I)


def identify(text, towns):
    """Match the entire location field, never an arbitrary substring of a sentence."""
    if not isinstance(text,str) or not 4<=len(text)<=80:
        return None
    text = unicodedata.normalize("NFKD", text).encode("ascii","ignore").decode()
    text = re.sub(r"\b\d{1,2}:\d\d(?:\s*[ap]m)?\b", " ", text, flags=re.I)
    text = re.sub(r"^\s*(?:(?:channel|ch\.?)\s*\d+|(?:Kanto|Johto|Hoenn|Sinnoh|Unova)\s*[:|-])", "", text, flags=re.I)
    text = text.strip(" []()#-|:.,!?;")
    text = _CHANNEL.sub("",text)
    text = _OUTDOOR.sub(r"\1",text)
    text = _INDOOR.sub("",text)
    text = _CLIPPED_INDICATOR.sub(r"\1",text)
    text = re.sub(r"\s+(?:pokemon\s+)?(?:gym|center|centre|arena|pokecenter|zentrum)$","",text,flags=re.I)
    text = re.sub(r"\s+(?:city|town|island|stadt)$","",text,flags=re.I)
    if not re.fullmatch(r"[a-zA-Z015|]+(?: [a-zA-Z]+)?",text):
        return None
    raw = normalize(text)
    # Tesseract can join the final "rn" into one glyph at larger HUD sizes.
    if raw=="blackthom":
        raw="blackthorn"
    allowed = set(towns)
    names = {city({"name":name}) for name in LEADERS} | allowed
    exact = {name for name in names if raw == normalize(name) or
             raw == normalize(ALIASES.get(name,"").removesuffix(" City"))}
    exact.update(target for alias,target in FIX.items() if raw==normalize(alias))
    if exact:
        return next(iter(exact)) if len(exact)==1 and exact <= allowed else None
    if " " in text or len(raw)<6:
        return None
    ranked = sorted((SequenceMatcher(None,normalize(t),raw).ratio(),t)
                    for t in names if len(normalize(t))>=6)
    if ranked:
        score,best = ranked[-1]
        if best in allowed and score>=.86 and (len(ranked)==1 or score-ranked[-2][0]>.08):
            return best
    return None

class Detector:
    def __init__(self, last=None):
        self.last = last
        self.candidate = None
        self.hits = 0
        self.misses = 0

    def observe(self,town):
        self.misses = 0 if town else self.misses+1
        if not town or town!=self.candidate:
            self.candidate, self.hits = town, 0
        self.hits += 1
        if town and self.hits>=2 and town!=self.last:
            self.last = town
            return town
        return None
