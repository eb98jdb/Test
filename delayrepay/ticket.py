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
from .operators import operator_from_hint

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
class Leg:
    """One train in a journey (a through/split ticket may have several)."""

    origin_crs: Optional[str] = None
    destination_crs: Optional[str] = None
    operator_key: Optional[str] = None  # resolved from the ROUTE field, if any
    operator_hint: Optional[str] = None  # raw ROUTE text
    fares: List[float] = field(default_factory=list)  # one entry per passenger
    depart_time: Optional[str] = None  # scheduled departure "HH:MM"
    travel_date: Optional[date] = None  # this leg's date (legs can differ)

    @property
    def passengers(self) -> int:
        return max(len(self.fares), 1)

    @property
    def origin_name(self) -> str:
        return stations.crs_name(self.origin_crs) if self.origin_crs else "?"

    @property
    def destination_name(self) -> str:
        return stations.crs_name(self.destination_crs) if self.destination_crs else "?"

    @property
    def price_each(self) -> Optional[float]:
        # Representative adult fare (the highest fare on the leg).
        return max(self.fares) if self.fares else None

    @property
    def total(self) -> Optional[float]:
        return round(sum(self.fares), 2) if self.fares else None


@dataclass
class Ticket:
    """Structured representation of a rail ticket."""

    origin_crs: Optional[str] = None
    destination_crs: Optional[str] = None
    origin_name: Optional[str] = None
    destination_name: Optional[str] = None
    ticket_type: Optional[str] = None
    ticket_class: Optional[str] = None  # "Standard" / "First"
    price: Optional[float] = None  # in GBP (single passenger, single leg)
    is_return: Optional[bool] = None
    travel_date: Optional[date] = None
    passenger_name: Optional[str] = None
    ticket_number: Optional[str] = None  # RSP/booking reference
    route_restriction: Optional[str] = None
    legs: List[Leg] = field(default_factory=list)
    passengers: int = 1
    raw_text: str = ""
    warnings: List[str] = field(default_factory=list)

    @property
    def is_multi_leg(self) -> bool:
        return len(self.legs) > 1

    def to_dict(self) -> dict:
        d = asdict(self)
        d["travel_date"] = self.travel_date.isoformat() if self.travel_date else None
        d["is_multi_leg"] = self.is_multi_leg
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


# CRS-code pair as printed on many e-tickets, e.g. "EUS - STA".
_CRS_PAIR = re.compile(r"\b([A-Z]{3})\s*[-–—]\s*([A-Z]{3})\b")


def _blocks(text: str) -> List[str]:
    """Split a multi-ticket PDF into per-ticket blocks where possible."""
    if "Powered by TCPDF" in text:
        parts = [b for b in text.split("Powered by TCPDF") if b.strip()]
        if len(parts) > 1:
            return parts
    # Otherwise split on each printed CRS-pair header so multi-leg single-file
    # tickets still separate.
    starts = [m.start() for m in _CRS_PAIR.finditer(text)]
    if len(starts) > 1:
        starts.append(len(text))
        return [text[starts[i]:starts[i + 1]] for i in range(len(starts) - 1)]
    return [text]


def parse_legs(text: str) -> List[Leg]:
    """Extract the distinct journey legs (in order) from ticket text.

    Reads the explicit CRS-code pair and ``ROUTE`` operator printed on each
    ticket block, and groups repeated blocks (one per passenger) into a single
    leg with a fare per passenger.
    """
    legs: List[Leg] = []
    index = {}  # (o, d) -> Leg
    for block in _blocks(text):
        m = _CRS_PAIR.search(block)
        if not m:
            continue
        o, d = m.group(1), m.group(2)
        if o not in stations.CRS_NAME or d not in stations.CRS_NAME or o == d:
            continue
        route_m = re.search(
            r"ROUTE\s*\n?\s*([A-Za-z][A-Za-z0-9 &'\-]{2,40})", block
        )
        hint = route_m.group(1).strip() if route_m else None
        price_m = re.search(
            r"Price[^0-9£]*(?:£|GBP)?\s?(\d{1,4}\.\d{2})", block, re.IGNORECASE
        )
        time_m = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", block)
        depart = f"{int(time_m.group(1)):02d}:{time_m.group(2)}" if time_m else None
        leg_date = _find_date(block)
        key = (o, d)
        leg = index.get(key)
        if leg is None:
            leg = Leg(origin_crs=o, destination_crs=d, operator_hint=hint,
                      depart_time=depart, travel_date=leg_date)
            leg.operator_key = operator_from_hint(hint) if hint else None
            index[key] = leg
            legs.append(leg)
        if not leg.operator_key and hint:
            leg.operator_key = operator_from_hint(hint)
        if leg.depart_time is None and depart:
            leg.depart_time = depart
        if leg.travel_date is None and leg_date:
            leg.travel_date = leg_date
        if price_m:
            leg.fares.append(float(price_m.group(1)))
    return legs


# --- Top level ---------------------------------------------------------------

def parse_text(text: str) -> Ticket:
    """Parse the text content of a ticket into a :class:`Ticket`."""
    t = Ticket(raw_text=text)
    t.legs = parse_legs(text)

    if t.legs:
        # Journey endpoints span the first and last legs; the per-leg fares
        # and operators are held on each Leg for per-leg claiming.
        t.origin_crs = t.legs[0].origin_crs
        t.destination_crs = t.legs[-1].destination_crs
        t.origin_name = t.legs[0].origin_name
        t.destination_name = t.legs[-1].destination_name
        t.passengers = max(leg.passengers for leg in t.legs)
        # Basis for the headline compensation estimate: the first leg's adult
        # fare (Delay Repay is claimed per delayed leg, from that leg's fare).
        t.price = t.legs[0].price_each
    else:
        o_crs, d_crs, o_name, d_name = _find_stations(text)
        t.origin_crs, t.destination_crs = o_crs, d_crs
        t.origin_name = stations.crs_name(o_crs) if o_crs else o_name
        t.destination_name = stations.crs_name(d_crs) if d_crs else d_name
        t.price = _find_price(text)

    t.ticket_type = _find_ticket_type(text)
    if t.ticket_type:
        t.is_return = "return" in t.ticket_type.lower()
    elif re.search(r"\breturn\b", text, re.IGNORECASE):
        t.is_return = True
    elif re.search(r"\bsingle\b", text, re.IGNORECASE):
        t.is_return = False

    t.ticket_class = _find_class(text)
    if t.price is None:
        t.price = _find_price(text)
    t.travel_date = _find_date(text)
    t.passenger_name = _find_passenger(text)
    t.ticket_number = _find_ticket_number(text)

    if t.is_multi_leg:
        legdesc = " + ".join(
            f"{leg.origin_name}→{leg.destination_name}" for leg in t.legs
        )
        t.warnings.append(
            f"This booking has {len(t.legs)} legs ({legdesc}). Delay Repay is "
            "claimed separately for each delayed train, from that leg's "
            "operator — see the per-leg breakdown."
        )
    if t.passengers > 1:
        t.warnings.append(
            f"This booking covers {t.passengers} passengers. Each passenger "
            "normally submits their own claim for their own ticket."
        )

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
