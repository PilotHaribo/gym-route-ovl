"""Opponent label matching. Only positive, unambiguous guide conditions are actionable."""
from dataclasses import dataclass
import re
from time import monotonic

# Preserve guide text even when the displayed species uses a different spelling.
SPELLING = {"cincinno":"cinccino", "sygilyph":"sigilyph"}


@dataclass(frozen=True)
class Opponent:
    name: str
    level: int | None = None

    def accepts(self, reading):
        return (reading is not None and self.name == reading.name
                and (self.level is None or self.level == reading.level))


@dataclass(frozen=True)
class Rule:
    line: int
    first: Opponent
    second: Opponent | None = None

    def matches(self, readings):
        return any(self.first.accepts(value) and
                   (not self.second or any(j != i and self.second.accepts(other)
                                           for j, other in enumerate(readings)))
                   for i, value in enumerate(readings))


def _species(text):
    match = re.fullmatch(r"(?:Lv\.\s*(\d{1,3}) )?([A-Z][a-z]{2,11})", text)
    if match:
        name = match[2].lower()
        return Opponent(SPELLING.get(name, name), int(match[1]) if match[1] else None)


def followup_rules(lines):
    """Only explicit later opponents. A turn in the move text is not a trigger."""
    for index,line in enumerate(lines[1:],1):
        match = (re.match(r"Vs\. ([A-Z][a-z]+) on turn 2:",line)
                 or re.match(r"Vs\. [A-Z][a-z]+ or turn 2 ([A-Z][a-z]+):",line)
                 or re.match(r"Turn 2 vs\. ([A-Z][a-z]+) — ",line))
        if match and (mon := _species(match[1])):
            yield Rule(index,mon)


def rules_for(lines):
    rules = []
    for index, line in enumerate(lines[1:], 1):
        heading, sep, _ = line.partition(":")
        if not sep:
            continue
        if heading.startswith("Vs. "):
            subject = heading[4:].removesuffix(" lead")
        elif heading == "If rain or Electrode":
            subject = "Electrode"
        elif heading == "If Toxicroak":
            subject = "Toxicroak"
        elif match := re.fullmatch(r"If ([A-Z][a-z]+) (?:appears|leads|on turn 1)", heading):
            subject = match[1]
        else:
            continue
        # A partner is required for every alternative after "with".
        parts = re.split(r" (?:\+|&|AND|with) ", subject)
        if len(parts) == 1:
            for alternative in re.split(r" (?:or|/) ", subject):
                if mon := _species(alternative):
                    rules.append(Rule(index, mon))
        elif len(parts) == 2 and (first := _species(parts[0])):
            for alternative in parts[1].split(" or "):
                if second := _species(alternative):
                    rules.append(Rule(index, first, second))
    return tuple(rules)


@dataclass(frozen=True)
class Solve:
    line: int
    condition: str
    action: str
    opening: tuple[Rule,...] = ()
    turn2: tuple[Rule,...] = ()

    def text(self):
        separator = " —" if self.condition.startswith("Turn 2 vs. ") else ":"
        return (self.condition + separator + " " + self.action).rstrip()


def _opponent(value):
    if isinstance(value,str):
        name,level = value,None
    elif isinstance(value,dict) and set(value)=={"name","level"}:
        name,level = value["name"],value["level"]
        if type(level) is not int or not 1<=level<=100:
            raise ValueError("Invalid opponent level")
    else:
        raise ValueError("Invalid opponent")
    if not isinstance(name,str) or not re.fullmatch("[A-Za-z]{3,12}",name):
        raise ValueError("Invalid opponent name")
    return Opponent(name.lower(),level)


def read_solve(index,entry):
    """Alternatives are separate lists. A pair within a list requires both names."""
    if not index or set(entry)-{"condition","action","opening","turn2"}:
        raise ValueError("Invalid solve fields")
    for key in ("condition","action"):
        text=entry.get(key)
        if not isinstance(text,str) or not text.strip() or "\0" in text or len(text)>999:
            raise ValueError("Invalid solve text")
    groups=entry.get("opening",[])
    if not isinstance(groups,list) or len(groups)>16:
        raise ValueError("Invalid opening alternatives")
    opening=[]
    for pair in groups:
        if not isinstance(pair,list) or len(pair) not in (1,2):
            raise ValueError("Expected one opponent or a pair")
        opening.append(Rule(index,*map(_opponent,pair)))
    later=(Rule(index,_opponent(entry["turn2"])),) if "turn2" in entry else ()
    return Solve(index,entry["condition"],entry["action"],tuple(opening),later)


def import_solves(lines):
    """Adapt published Starry Dance text and older flat guides at the boundary."""
    opening=rules_for(lines)
    later=tuple(followup_rules(lines))
    for i,line in enumerate(lines[1:],1):
        if line.startswith(("Vs. ","If ","Turn 2 vs. ")):
            heading,sep,action=line.partition(" — " if line.startswith("Turn 2 vs. ") else ":")
            if sep:
                yield Solve(i,heading,action.strip(),
                            tuple(r for r in opening if r.line==i),
                            tuple(r for r in later if r.line==i))


def identify(text, names):
    """Match one English battle label, never a sentence or a substring."""
    if not isinstance(text, str) or len(text) > 48:
        return None
    text = text.replace("♂", " ").replace("♀", " ").strip()
    text = re.sub(r"^(?:lv|lvl|level)\.?\s*(\d{1,3})\s+([a-z]+)$",
                  r"\2 Lv. \1", text, flags=re.I)
    match = re.fullmatch(r"([a-z]{3,12})(?:\s*(?:lv|lvl|level)\.?\s*(\d{1,3}))?", text, re.I)
    if not match:
        return None
    name = match[1].lower()
    level = int(match[2]) if match[2] else None
    if level is not None and not 1 <= level <= 100:
        return None
    if name in names:
        return Opponent(name, level)
    # A level-bearing battle label without a relevant condition can close the
    # opening window. Never retain the unrecognized text.
    if level is not None:
        return Opponent("", level)


_LABEL = re.compile(
    r"(?<![a-z0-9])(?:[a-z]{3,12}?\s*(?:lvl?|level)\.?\s*\d{1,3}|"
    r"(?:lvl?|level)\.?\s*\d{1,3}\s+[a-z]{3,12}|[a-z]{3,12})(?![a-z0-9])", re.I)


def extract(text, names):
    """Read one or two HUD labels per line. Keep each level with its own name."""
    found = []
    for line in text[:512].splitlines():
        line = line.replace("♂"," ").replace("♀"," ")
        # Otherwise Farfetch'd is split before the level and the opening
        # opponent vanishes from the evidence for a non-match.
        line = re.sub(r"\bFarfetch['’]d\b","Farfetchd",line,flags=re.I)
        labels = _LABEL.findall(line)
        if not 1 <= len(labels) <= 2:
            continue
        for label in labels:
            mon = identify(label,names)
            if mon is not None:
                found.append(mon)
    return tuple(found)


class LeadScan:
    """Decide the opener once. Only explicit follow-ups can change the solve."""
    def __init__(self, lines, solves=None):
        if solves is None:
            solves=import_solves(lines)
        self.solves={s.line:s for s in solves}
        self.openers = tuple(r for s in self.solves.values() for r in s.opening)
        self.followups = tuple(r for s in self.solves.values() for r in s.turn2)
        self.rules = self.openers + self.followups
        self.names = frozenset(mon.name for rule in self.rules
                               for mon in (rule.first, rule.second) if mon)
        self.watching = False
        self.pending = None
        self.started = None
        self.line = None
        self.locked = False
        self.status = "Scanning leads" if self.rules else "No lead rule"

    def interrupt(self, message):
        self.pending = None
        self.status = message

    def _finish_opening(self, evidence):
        self.pending = None
        matches = {r.line for r in evidence}
        if len(matches)==1:
            self.line = matches.pop()
            rule = evidence[0]
            self.status = "✓ " + " + ".join(mon.name.title() for mon in (rule.first,rule.second) if mon)
        else:
            self.status = "Conflicting leads" if matches else "No lead match"
        # A Toxicroak opener already highlights both Pewter instructions.
        # Sableye and Seismitoad share one line at Driftveil.
        seen = {mon.name for rule in evidence for mon in (rule.first,rule.second) if mon}
        pending = tuple(r for r in self.followups if r.line!=self.line and r.first.name not in seen)
        if not pending:
            self.locked = True
            return
        self.watching = True
        self.followups = pending
        self.names = frozenset(r.first.name for r in pending)
        self.status = self.watch_status = "Watching " + " / ".join(sorted(n.title() for n in self.names))

    def _observe_followup(self, readings):
        hits = [rule for rule in self.followups if rule.matches(readings)]
        if len(hits)!=1:
            self.interrupt(self.watch_status)
            return
        rule = hits[0]
        if self.pending!=rule:
            self.pending = rule
            self.status = "Checking " + rule.first.name.title()
            return
        self.pending = None
        self.line = rule.line
        self.status = "✓ " + rule.first.name.title()
        self.locked = True
        self.watching = False

    def observe(self, readings):
        if self.locked:
            return
        if self.watching:
            self._observe_followup(readings)
            return
        # Bound a noisy opening once a battle label is readable. Travel time
        # before the battle does not count. Never wait indefinitely for a
        # missing partner only to accept a switch several turns later.
        now = monotonic()
        if self.started is not None and now-self.started >= 4:
            self._finish_opening(())
            if self.locked:
                self.status = "Unclear leads"
            return
        if self.started is None and any(readings):
            self.started = now
        # Confirm the relevant condition even if the other label flickers.
        evidence = tuple(r for r in self.openers if r.matches(readings))
        levels = tuple(sorted(mon.level for mon in readings if mon and mon.level))
        if not evidence and not levels and not any(r.matches(readings) for r in self.followups):
            self.interrupt("Scanning leads")
            return
        key = evidence or levels or readings
        if self.pending != key:
            self.pending = key
            self.status = "Checking leads"
            return
        self._finish_opening(evidence)
