from __future__ import annotations
import re
from dataclasses import dataclass

COACH_RE = re.compile(
    r"(coach|mentor|mentorship|program|academy|course|mastermind|consulting|consultant|trainer|training)",
    re.I,
)

NICHES = {
    "REAL ESTATE": re.compile(r"(real\s*estate|wholesale|flipp|multifamily|apartment|rental|bnb|air\s*bnb|land\s*invest)", re.I),
    "CREDIT": re.compile(r"(credit|funding|fico|repair|business\s*credit)", re.I),
    "CPA/TAX": re.compile(r"(\bcpa\b|tax|accounting|bookkeeping|enrolled\s*agent|wealthability)", re.I),
    "MEDICAL": re.compile(r"(aesthetic|med\s*spa|injector|\brn\b|physician|\bmd\b|\bnp\b|plastic|esthetician)", re.I),
    "BUSINESS/WEALTH": re.compile(r"(business|wealth|entrepreneur|offer|agency|scaleyourbusiness|highperformance)", re.I),
}

@dataclass
class Profile:
    username: str
    full_name: str | None = None
    bio: str | None = None
    website: str | None = None
    followers: int | None = None
    email: str | None = None

def is_coach_like(p: Profile) -> bool:
    hay = " ".join([p.username or "", p.full_name or "", p.bio or "", p.website or ""])
    return bool(COACH_RE.search(hay))

def detect_niches(p: Profile) -> list[str]:
    hay = " ".join([p.bio or "", p.website or ""])
    tags = [name for name, rx in NICHES.items() if rx.search(hay)]
    return tags

def score(p: Profile) -> int:
    s = 0
    if is_coach_like(p): s += 2
    if p.website: s += 2
    if p.email: s += 3
    if (p.followers or 0) >= 1000: s += 1
    if detect_niches(p): s += 1
    return s
