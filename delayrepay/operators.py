"""Reference data for GB train operating companies (TOCs) and their
Delay Repay schemes.

Delay Repay is the industry compensation scheme for delayed National Rail
journeys. Each operator runs its own claim portal and sets its own minimum
qualifying delay (most are now 15 minutes; some legacy schemes start at 30,
and c2c pays from as little as 2 minutes).

IMPORTANT: portal URLs and thresholds change over time. Treat the values here
as sensible defaults and confirm against the operator's live site before a
claim is filed. Each record carries a ``verified`` date to make staleness
obvious.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

DATA_VERIFIED = "2026-07"


@dataclass(frozen=True)
class Operator:
    """A GB train operating company and its Delay Repay scheme."""

    key: str
    name: str
    # Minimum qualifying delay in minutes for the first compensation band.
    min_delay: int
    # Public Delay Repay claim portal.
    claim_url: str
    # Common station CRS codes primarily served/branded by this operator.
    crs: List[str] = field(default_factory=list)
    notes: str = ""

    def band_percentages(self) -> str:
        return "25% (from {}m) / 50% (30m) / 100% (60m) / full ticket (120m)".format(
            self.min_delay
        )


# --- The operators -----------------------------------------------------------
# Keyed by a short stable slug. Thresholds reflect each operator's headline
# Delay Repay minimum as publicly advertised.

OPERATORS: Dict[str, Operator] = {
    o.key: o
    for o in [
        Operator(
            "avanti",
            "Avanti West Coast",
            15,
            "https://www.avantiwestcoast.co.uk/help-and-support/delays-and-refunds/delay-repay",
            ["EUS", "BHM", "MAN", "LIV", "PRE", "CRE", "WVH", "GLC", "EDB", "CAR"],
            "West Coast Main Line: London Euston to the West Midlands, North West and Scotland.",
        ),
        Operator(
            "lner",
            "London North Eastern Railway (LNER)",
            30,
            "https://www.lner.co.uk/help-and-support/delays-and-compensation/delay-repay/",
            ["KGX", "PBO", "DON", "YRK", "NCL", "EDB", "LDS", "DAR", "BER"],
            "East Coast Main Line: London King's Cross to Leeds, York, Newcastle and Edinburgh.",
        ),
        Operator(
            "gwr",
            "Great Western Railway (GWR)",
            15,
            "https://www.gwr.com/delayrepay",
            ["PAD", "RDG", "SWI", "BRI", "TAU", "EXD", "PLY", "PENZ", "CDF", "OXF"],
            "London Paddington to the West of England, South Wales and the Cotswolds.",
        ),
        Operator(
            "emr",
            "East Midlands Railway",
            15,
            "https://www.eastmidlandsrailway.co.uk/tickets-and-deals/compensation-your-journey",
            ["STP", "LEI", "NOT", "DBY", "SHF", "LIN", "LUT"],
            "London St Pancras to the East Midlands and Sheffield.",
        ),
        Operator(
            "crosscountry",
            "CrossCountry",
            30,
            "https://www.crosscountrytrains.co.uk/delay-repay",
            ["BHM", "BRI", "NOT", "YRK", "NCL", "MAN", "RDG", "SOT", "EDB", "ABD"],
            "Long-distance cross-country routes (e.g. Aberdeen–Penzance) not via London.",
        ),
        Operator(
            "tpe",
            "TransPennine Express",
            15,
            "https://www.tpexpress.co.uk/help/delay-repay",
            ["MAN", "LDS", "YRK", "NCL", "LIV", "SHF", "HUL", "EDB", "GLC"],
            "Trans-Pennine and North of England / Scotland intercity routes.",
        ),
        Operator(
            "northern",
            "Northern",
            15,
            "https://www.northernrailway.co.uk/tickets/delay-repay",
            ["MAN", "LDS", "SHF", "LIV", "NCL", "YRK", "BFD", "PRE"],
            "Regional services across the North of England.",
        ),
        Operator(
            "scotrail",
            "ScotRail",
            30,
            "https://www.scotrail.co.uk/delay-repay",
            ["GLC", "GLQ", "EDB", "ABD", "INV", "STG", "PTH", "DEE"],
            "Services within Scotland.",
        ),
        Operator(
            "swr",
            "South Western Railway",
            15,
            "https://www.southwesternrailway.com/plan-my-journey/delay-repay",
            ["WAT", "WOK", "BSK", "SOU", "BMH", "SAL", "EXD", "PMH", "PMS"],
            "London Waterloo to the South West, Hampshire and Dorset.",
        ),
        Operator(
            "southeastern",
            "Southeastern",
            15,
            "https://www.southeasternrailway.co.uk/delay-repay",
            ["CHX", "VIC", "CST", "STP", "ASI", "DVP", "CBE", "MAR", "RAM"],
            "London to Kent and East Sussex, including HS1 high-speed services.",
        ),
        Operator(
            "gtr-thameslink",
            "Thameslink",
            15,
            "https://www.thameslinkrailway.com/help-and-support/delays-compensation/delay-repay",
            ["BFR", "STP", "LBG", "GTW", "BTN", "BDM", "LUT", "CBG", "PBO"],
            "Cross-London north–south route (Bedford/Cambridge to Brighton/Gatwick).",
        ),
        Operator(
            "gtr-greatnorthern",
            "Great Northern",
            15,
            "https://www.greatnorthernrail.com/help-and-support/delays-compensation/delay-repay",
            ["KGX", "MOG", "FPK", "STP", "CBG", "KLN", "PBO", "WGC"],
            "London King's Cross/Moorgate to Hertfordshire, Cambridge and King's Lynn.",
        ),
        Operator(
            "gtr-southern",
            "Southern",
            15,
            "https://www.southernrailway.com/help-and-support/delays-and-compensation/delay-repay",
            ["VIC", "LBG", "GTW", "BTN", "ECR", "SUT", "PMS", "SOU"],
            "London Victoria/London Bridge to Surrey, Sussex and the South Coast.",
        ),
        Operator(
            "gatwickexpress",
            "Gatwick Express",
            15,
            "https://www.gatwickexpress.com/help-and-support/delays-and-compensation/delay-repay",
            ["VIC", "GTW"],
            "Non-stop London Victoria to Gatwick Airport (operated by GTR).",
        ),
        Operator(
            "greateranglia",
            "Greater Anglia",
            15,
            "https://www.greateranglia.co.uk/contact-us/delay-repay",
            ["LST", "NRW", "IPS", "CBG", "SOC", "STANsted", "SNF", "CHM", "COL"],
            "London Liverpool Street to East Anglia, plus Stansted Express.",
        ),
        Operator(
            "c2c",
            "c2c",
            2,
            "https://www.c2c-online.co.uk/tickets-and-fares/delay-repay/",
            ["FST", "LBG", "SOV", "SHB", "BEF", "TIL", "GRY"],
            "London Fenchurch Street to south Essex. Pays from 2 minutes' delay.",
        ),
        Operator(
            "chiltern",
            "Chiltern Railways",
            15,
            "https://www.chilternrailways.co.uk/delay-repay",
            ["MYB", "HWY", "BAN", "OXF", "BIR", "WRW", "AYS"],
            "London Marylebone to Oxford, Aylesbury and Birmingham.",
        ),
        Operator(
            "wmr",
            "West Midlands Railway / London Northwestern",
            15,
            "https://www.westmidlandsrailway.co.uk/help/delays-and-compensation/delay-repay",
            ["BHM", "BMO", "EUS", "WVH", "SVB", "RUG", "NMP"],
            "West Midlands regional network and London Euston to Birmingham/Crewe.",
        ),
        Operator(
            "tfw",
            "Transport for Wales",
            15,
            "https://tfw.wales/help-and-contact/delay-repay",
            ["CDF", "SWA", "NWP", "WRX", "HFD", "SHR", "ABD", "BNG"],
            "Services across Wales and the borders.",
        ),
        Operator(
            "merseyrail",
            "Merseyrail",
            15,
            "https://www.merseyrail.org/plan-your-journey/delay-repay.aspx",
            ["LIV", "LVC", "SOP", "CTR", "HTP", "KKB"],
            "Liverpool city region metro network.",
        ),
        Operator(
            "hulltrains",
            "Hull Trains",
            30,
            "https://www.hulltrains.co.uk/customer-service/delay-repay",
            ["HUL", "BRO", "SEL", "DON", "RET", "GRA", "KGX"],
            "Open-access operator, London King's Cross to Hull.",
        ),
        Operator(
            "lumo",
            "Lumo",
            30,
            "https://www.lumo.co.uk/travel-information/delay-repay",
            ["KGX", "NCL", "EDB", "MPT", "STV"],
            "Open-access operator, London King's Cross to Edinburgh.",
        ),
        Operator(
            "grandcentral",
            "Grand Central",
            30,
            "https://www.grandcentralrail.com/plan/delays-and-compensation/",
            ["KGX", "SUN", "HTL", "BFD", "WKF", "DON"],
            "Open-access operator to Sunderland and Bradford.",
        ),
        Operator(
            "elizabeth",
            "Elizabeth line",
            15,
            "https://tfl.gov.uk/fares/refunds-and-replacements/elizabeth-line-delay-refund",
            ["PAD", "LST", "ABW", "RMD", "SHF", "REA", "MDN"],
            "Cross-London Elizabeth line (Reading/Heathrow to Shenfield/Abbey Wood).",
        ),
        Operator(
            "overground",
            "London Overground",
            15,
            "https://tfl.gov.uk/fares/refunds-and-replacements/tfl-rail-and-london-overground-delays",
            ["HHY", "SRA", "RMD", "CLJ", "WBP", "GPO"],
            "TfL orbital and radial services around London.",
        ),
        Operator(
            "heathrowexpress",
            "Heathrow Express",
            15,
            "https://www.heathrowexpress.com/help/service-updates",
            ["PAD", "HXX"],
            "Non-stop London Paddington to Heathrow Airport.",
        ),
        Operator(
            "caledoniansleeper",
            "Caledonian Sleeper",
            30,
            "https://www.sleeper.scot/en/customer-service/delay-repay/",
            ["EUS", "GLC", "EDB", "ABD", "INV", "FTW"],
            "Overnight London to Scotland sleeper services.",
        ),
    ]
}

# Map individual station CRS codes to the operator most likely responsible for
# a delay originating there. Where several operators share a station, this is
# the dominant intercity operator; the route table below refines this.
_STATION_OPERATOR: Dict[str, str] = {}
for op in OPERATORS.values():
    for code in op.crs:
        _STATION_OPERATOR.setdefault(code.upper(), op.key)

# Common intercity flows where the responsible operator is unambiguous, keyed
# by a frozenset of the two CRS endpoints so direction does not matter.
ROUTE_OPERATOR: Dict[frozenset, str] = {
    frozenset({"EUS", "MAN"}): "avanti",
    frozenset({"EUS", "LIV"}): "avanti",
    frozenset({"EUS", "GLC"}): "avanti",
    frozenset({"EUS", "PRE"}): "avanti",
    frozenset({"EUS", "BHM"}): "avanti",
    frozenset({"KGX", "EDB"}): "lner",
    frozenset({"KGX", "NCL"}): "lner",
    frozenset({"KGX", "YRK"}): "lner",
    frozenset({"KGX", "LDS"}): "lner",
    frozenset({"KGX", "HUL"}): "hulltrains",
    frozenset({"PAD", "BRI"}): "gwr",
    frozenset({"PAD", "CDF"}): "gwr",
    frozenset({"PAD", "PLY"}): "gwr",
    frozenset({"PAD", "PENZ"}): "gwr",
    frozenset({"PAD", "OXF"}): "gwr",
    frozenset({"STP", "NOT"}): "emr",
    frozenset({"STP", "SHF"}): "emr",
    frozenset({"STP", "LEI"}): "emr",
    frozenset({"WAT", "SOU"}): "swr",
    frozenset({"WAT", "BMH"}): "swr",
    frozenset({"WAT", "EXD"}): "swr",
    frozenset({"LST", "NRW"}): "greateranglia",
    frozenset({"LST", "IPS"}): "greateranglia",
    frozenset({"VIC", "BTN"}): "gtr-southern",
    frozenset({"VIC", "GTW"}): "gatwickexpress",
    frozenset({"MYB", "BIR"}): "chiltern",
}


# Operator names as they appear in a ticket's ROUTE / "valid on" field, in
# squashed upper-case form (letters only). This is the most reliable operator
# signal when a ticket carries it.
_NAME_HINTS = {
    "avantiwestcoast": "avanti",
    "avanti": "avanti",
    "londonnortheasternrailway": "lner",
    "lner": "lner",
    "greatwesternrailway": "gwr",
    "gwr": "gwr",
    "firstgreatwestern": "gwr",
    "eastmidlandsrailway": "emr",
    "crosscountry": "crosscountry",
    "transpennineexpress": "tpe",
    "firsttranspennineexpress": "tpe",
    "northern": "northern",
    "northernrail": "northern",
    "scotrail": "scotrail",
    "southwesternrailway": "swr",
    "southeastern": "southeastern",
    "thameslink": "gtr-thameslink",
    "greatnorthern": "gtr-greatnorthern",
    "southern": "gtr-southern",
    "gatwickexpress": "gatwickexpress",
    "greateranglia": "greateranglia",
    "c2c": "c2c",
    "chilternrailways": "chiltern",
    "chiltern": "chiltern",
    "westmidlandsrailway": "wmr",
    "westmidlandstrains": "wmr",
    "londonnorthwesternrailway": "wmr",
    "transportforwales": "tfw",
    "transportforwalesrail": "tfw",
    "arrivatrainswales": "tfw",
    "trafnidiaethcymru": "tfw",
    "merseyrail": "merseyrail",
    "hulltrains": "hulltrains",
    "lumo": "lumo",
    "grandcentral": "grandcentral",
    "elizabethline": "elizabeth",
    "londonoverground": "overground",
    "heathrowexpress": "heathrowexpress",
    "caledoniansleeper": "caledoniansleeper",
}


def operator_from_hint(text: str) -> Optional[str]:
    """Map a ticket ROUTE/validity operator string to an operator key."""
    if not text:
        return None
    squashed = "".join(ch for ch in text.lower() if ch.isalpha())
    if squashed in _NAME_HINTS:
        return _NAME_HINTS[squashed]
    # Longest-substring fallback (e.g. "validonavantiwestcoastonly").
    for hint in sorted(_NAME_HINTS, key=len, reverse=True):
        if hint in squashed and len(hint) >= 5:
            return _NAME_HINTS[hint]
    return None


def get_operator(key: str) -> Optional[Operator]:
    return OPERATORS.get(key)


def all_operators() -> List[Operator]:
    return sorted(OPERATORS.values(), key=lambda o: o.name)
