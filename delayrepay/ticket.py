"""Parse UK train tickets into a structured :class:`Ticket`.

The primary input is a PDF e-ticket (the kind emailed by retailers such as
Trainline, TrainSplit or a TOC's own website). These usually carry a text
layer with the journey details plus an Aztec 2D barcode. We extract the text
layer first; if the PDF is a flat scan with no text, the caller can fall back
to OCR (see :mod:`delayrepay.ocr`).

The parser is deliberately tolerant: real tickets vary a lot in layout, so we
use a set of independent regex heuristics and take the best signal for each
field. Anything we cannot read is left as ``None`` for the user to confirm.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import List, Optional

from . import stations

# Common UK rail ticket type names (National Rail fare products).
_TICKET_TYPES = [
    "Anytime Day Return",
    "Anytime Day Single",
    "Anytime Return",
    "Anytime Single",
    "Off-Peak Day Return",
    "Off-Peak Day Single",
    "Off-Peak Return",
    "Off-Peak Single",
    "Super Off-Peak Day Return",
    "Super Off-Peak Return",
    "Super Off-Peak Single",
    "Advance Single",
    "Advance",
    "Day Travelcard",
    "Travelcard",
]

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}


@dataclass
class Ticket:
    """Structured representation of a rail ticket."""

    origin_crs: Optional[str] = None
    destination_crs: Optional[str] = None
    origin_name: Optional[str] = None
    destination_name: Optional[str] = None
    ticket_type: Optional[str] = None
    ticket_class: Optional[str] = None  # "Standard" / "First"
    price: Optional[float] = None  # in GBP
    is_return: Optional[bool] = None
    travel_date: Optional[date] = None
    passenger_name: Optional[str] = None
    ticket_number: Optional[str] = None  # RSP/booking reference
    route_restriction: Optional[str] = None
    raw_text: str = ""
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["travel_date"] = self.travel_date.isoformat() if self.travel_date else None
        return d

    def missing_fields(self) -> List[str]:
        required = {
            "origin": self.origin_crs,
            "destination": self.destination_crs,
            "price": self.price,
            "travel_date": self.travel_date,
        }
        return [k for k, v in required.items() if not v]


# --- Field extractors --------------------------------------------------------

def _find_price(text: str) -> Optional[float]:
    # Prefer a value explicitly labelled as the fare/price/total. The currency
    # marker is optional because PDF extraction renders "£" inconsistently
    # (sometimes as "GBP", sometimes as a stray glyph, sometimes dropped).
    labelled = re.findall(
        r"(?:price|fare|total|cost|amount)[^0-9£]{0,12}(?:£|GBP)?\s?(\d{1,4}\.\d{2})",
        text,
        re.IGNORECASE,
    )
    if labelled:
        return max(float(x) for x in labelled)
    # Any pounds-and-pence figure carrying a currency marker.
    generic = re.findall(r"(?:£|GBP)\s?(\d{1,4}\.\d{2})", text, re.IGNORECASE)
    if generic:
        # The fare is usually the largest such figure on a ticket.
        return max(float(x) for x in generic)
    return None


def _find_ticket_type(text: str) -> Optional[str]:
    low = text.lower()
    for t in _TICKET_TYPES:  # ordered specific -> generic
        if t.lower() in low:
            return t
    return None


def _find_class(text: str) -> Optional[str]:
    if re.search(r"\bfirst\s+class\b", text, re.IGNORECASE):
        return "First"
    if re.search(r"\bstandard\s+class\b|\bstandard\b", text, re.IGNORECASE):
        return "Standard"
    return None


def _find_date(text: str) -> Optional[date]:
    # dd/mm/yyyy or dd-mm-yyyy
    m = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b", text)
    if m:
        d, mo, y = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if y < 100:
            y += 2000
        try:
            return date(y, mo, d)
        except ValueError:
            pass
    # "12 Jul 2026" / "12 July 2026"
    m = re.search(r"\b(\d{1,2})\s+([A-Za-z]{3,9})\s+(\d{4})\b", text)
    if m:
        mo = _MONTHS.get(m.group(2)[:3].lower())
        if mo:
            try:
                return date(int(m.group(3)), mo, int(m.group(1)))
            except ValueError:
                pass
    return None


def _find_ticket_number(text: str) -> Optional[str]:
    m = re.search(
        r"(?:ticket\s*(?:no|number|ref)|booking\s*ref\w*|reference)"
        r"[:\s#\-\.]{0,6}([A-Z0-9]{6,12})",
        text,
        re.IGNORECASE,
    )
    return m.group(1) if m else None


def _find_passenger(text: str) -> Optional[str]:
    m = re.search(
        r"(?:passenger|name|traveller)\s*[:\-]?\s*"
        r"([A-Z][A-Za-z'\-]+(?:\s+[A-Z][A-Za-z'\-]+){0,3})",
        text,
    )
    return m.group(1).strip() if m else None


def _resolve_phrase(phrase: str):
    """Resolve a possibly-noisy phrase to (crs, matched_name).

    Tries the whole phrase, then progressively drops leading words and trailing
    words so that "Manchester Piccadilly Off-Peak Return" still resolves to MAN.
    """
    words = phrase.split()
    # Longest sub-phrases first (prefer a full station name over a fragment).
    for length in range(len(words), 0, -1):
        for start in range(0, len(words) - length + 1):
            sub = " ".join(words[start : start + length])
            crs = stations.to_crs(sub)
            if crs:
                return crs, sub
    return None, None


def _find_stations(text: str):
    """Return (origin_crs, dest_crs, origin_name, dest_name).

    Tries, in order: an explicit "A to B" phrase, a "From:/To:" pair, then
    any two resolvable station names in reading order.
    """
    # 1. "London Euston to Manchester Piccadilly"
    for m in re.finditer(
        r"([A-Z][A-Za-z'&\.\- ]{2,40}?)\s+to\s+([A-Z][A-Za-z'&\.\- ]{2,40})",
        text,
    ):
        o, o_name = _resolve_phrase(m.group(1))
        d, d_name = _resolve_phrase(m.group(2))
        if o and d and o != d:
            return o, d, o_name, d_name

    # 2. "From: X ... To: Y"
    fo = re.search(r"from\s*[:\-]?\s*([A-Za-z'&\.\- ]{2,40})", text, re.IGNORECASE)
    to = re.search(r"\bto\s*[:\-]?\s*([A-Za-z'&\.\- ]{2,40})", text, re.IGNORECASE)
    if fo and to:
        o, o_name = _resolve_phrase(fo.group(1))
        d, d_name = _resolve_phrase(to.group(1))
        if o and d and o != d:
            return o, d, o_name, d_name

    # 3. First two distinct resolvable station names anywhere in the text.
    found = []
    for token in re.findall(r"[A-Z][A-Za-z'&\.\- ]{2,40}", text):
        crs = stations.to_crs(token)
        if crs and crs not in [c for c, _ in found]:
            found.append((crs, token.strip()))
        if len(found) == 2:
            break
    if len(found) == 2:
        return found[0][0], found[1][0], found[0][1], found[1][1]

    return None, None, None, None


# --- Top level ---------------------------------------------------------------

def parse_text(text: str) -> Ticket:
    """Parse the text content of a ticket into a :class:`Ticket`."""
    t = Ticket(raw_text=text)

    o_crs, d_crs, o_name, d_name = _find_stations(text)
    t.origin_crs, t.destination_crs = o_crs, d_crs
    t.origin_name = stations.crs_name(o_crs) if o_crs else o_name
    t.destination_name = stations.crs_name(d_crs) if d_crs else d_name

    t.ticket_type = _find_ticket_type(text)
    if t.ticket_type:
        t.is_return = "return" in t.ticket_type.lower()
    elif re.search(r"\breturn\b", text, re.IGNORECASE):
        t.is_return = True
    elif re.search(r"\bsingle\b", text, re.IGNORECASE):
        t.is_return = False

    t.ticket_class = _find_class(text)
    t.price = _find_price(text)
    t.travel_date = _find_date(text)
    t.passenger_name = _find_passenger(text)
    t.ticket_number = _find_ticket_number(text)

    for miss in t.missing_fields():
        t.warnings.append(f"Could not read {miss} from the ticket; please confirm it.")
    return t


def parse_pdf(path: str) -> Ticket:
    """Parse a PDF e-ticket. Extracts the text layer; if the PDF has no
    embedded text it raises :class:`NoTextLayer` so the caller can fall back
    to OCR."""
    from .ocr import extract_pdf_text  # local import: keeps core dependency-free

    text = extract_pdf_text(path)
    if not text or len(text.strip()) < 10:
        raise NoTextLayer(
            "This PDF has no readable text layer (it is likely a scan/photo). "
            "Run OCR with delayrepay.ocr.ocr_pdf() and pass the result to "
            "parse_text()."
        )
    return parse_text(text)


class NoTextLayer(Exception):
    """Raised when a PDF contains no extractable text (needs OCR)."""
