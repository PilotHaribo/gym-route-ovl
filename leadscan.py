"""Opponent label matching. Only positive, unambiguous guide conditions are actionable."""
from dataclasses import dataclass
import re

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


class LeadScan:
    """Hold the first confirmed solve so replacements cannot change the opening."""
    def __init__(self, lines, slots):
        rules = rules_for(lines)
        self.rules = tuple(r for r in rules if slots >= (2 if r.second else 1))
        self.names = frozenset(mon.name for rule in self.rules
                               for mon in (rule.first, rule.second) if mon)
        self.pending = None
        self.line = None
        self.locked = False
        self.status = "Scanning leads" if self.rules else ("Select both names" if rules else "No lead rule")

    def interrupt(self, message):
        self.pending = None
        self.status = message

    def observe(self, readings):
        if self.locked:
            return
        matches = {r.line for r in self.rules if r.matches(readings)}
        if not matches and not (readings and all(mon and mon.level for mon in readings)):
            self.interrupt("Scanning leads")
            return
        if self.pending != readings:
            self.pending = readings
            self.status = "Checking leads"
            return
        self.locked = True
        if len(matches) != 1:
            self.status = "Conflicting leads" if matches else "No lead match"
            return
        self.line = matches.pop()
        rule = next(r for r in self.rules if r.line == self.line and r.matches(readings))
        self.status = "✓ " + " + ".join(mon.name.title() for mon in (rule.first,rule.second) if mon)
