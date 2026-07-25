"""Curated lookup between GB station names and CRS (three-letter) codes.

This is a pragmatic subset covering the busiest stations and the ones that
disambiguate an operator. Names are normalised (lower-case, punctuation
stripped) so that OCR/PDF variants like "London Euston", "Euston" or
"LONDON EUSTON" all resolve.
"""

from __future__ import annotations

import re
from typing import Dict, Optional

# CRS code -> canonical display name.
CRS_NAME: Dict[str, str] = {
    "EUS": "London Euston",
    "KGX": "London King's Cross",
    "STP": "London St Pancras International",
    "PAD": "London Paddington",
    "WAT": "London Waterloo",
    "VIC": "London Victoria",
    "LST": "London Liverpool Street",
    "LBG": "London Bridge",
    "CHX": "London Charing Cross",
    "MYB": "London Marylebone",
    "FST": "London Fenchurch Street",
    "CST": "London Cannon Street",
    "MOG": "Moorgate",
    "BFR": "London Blackfriars",
    "MAN": "Manchester Piccadilly",
    "LIV": "Liverpool Lime Street",
    "LVC": "Liverpool Central",
    "BHM": "Birmingham New Street",
    "BMO": "Birmingham Moor Street",
    "LDS": "Leeds",
    "SHF": "Sheffield",
    "NOT": "Nottingham",
    "DBY": "Derby",
    "LEI": "Leicester",
    "YRK": "York",
    "NCL": "Newcastle",
    "DAR": "Darlington",
    "DON": "Doncaster",
    "PBO": "Peterborough",
    "EDB": "Edinburgh Waverley",
    "GLC": "Glasgow Central",
    "GLQ": "Glasgow Queen Street",
    "ABD": "Aberdeen",
    "INV": "Inverness",
    "STG": "Stirling",
    "PTH": "Perth",
    "DEE": "Dundee",
    "BRI": "Bristol Temple Meads",
    "BPW": "Bristol Parkway",
    "CDF": "Cardiff Central",
    "SWA": "Swansea",
    "NWP": "Newport (South Wales)",
    "PLY": "Plymouth",
    "PENZ": "Penzance",
    "EXD": "Exeter St Davids",
    "TAU": "Taunton",
    "RDG": "Reading",
    "OXF": "Oxford",
    "SWI": "Swindon",
    "SOU": "Southampton Central",
    "BMH": "Bournemouth",
    "PMS": "Portsmouth & Southsea",
    "SAL": "Salisbury",
    "WOK": "Woking",
    "BSK": "Basingstoke",
    "NRW": "Norwich",
    "IPS": "Ipswich",
    "CBG": "Cambridge",
    "COL": "Colchester",
    "CHM": "Chelmsford",
    "KLN": "King's Lynn",
    "GTW": "Gatwick Airport",
    "BTN": "Brighton",
    "SUT": "Sutton (Surrey)",
    "ECR": "East Croydon",
    "LUT": "Luton",
    "BDM": "Bedford",
    "STV": "Stevenage",
    "WGC": "Welwyn Garden City",
    "FPK": "Finsbury Park",
    "HUL": "Hull",
    "BFD": "Bradford Interchange",
    "PRE": "Preston",
    "CRE": "Crewe",
    "WVH": "Wolverhampton",
    "RUG": "Rugby",
    "CAR": "Carlisle",
    "DVP": "Dover Priory",
    "ASI": "Ashford International",
    "CBE": "Canterbury East",
    "MAR": "Margate",
    "RAM": "Ramsgate",
    "HXX": "Heathrow Airport T2/T3",
    "SRA": "Stratford (London)",
    "CLJ": "Clapham Junction",
    "RMD": "Richmond (London)",
    "SOC": "Southend Central",
    "SOV": "Southend Victoria",
    "TIL": "Tilbury Town",
    "WRX": "Wrexham General",
    "HFD": "Hereford",
    "SHR": "Shrewsbury",
    "BAN": "Banbury",
    "BIR": "Birmingham (any)",
    "AYS": "Aylesbury",
    "SUN": "Sunderland",
    "WKF": "Wakefield Westgate",
    "RET": "Retford",
    "GRA": "Grantham",
    "SEL": "Selby",
    "BRO": "Brough",
    "MPT": "Morpeth",
    "SNF": "Stansted Airport",
}


def _norm(name: str) -> str:
    name = name.lower().strip()
    name = re.sub(r"\bstation\b", "", name)
    name = re.sub(r"[^a-z0-9]+", " ", name)
    return re.sub(r"\s+", " ", name).strip()


# Build name -> CRS, including a few common aliases/abbreviations.
_NAME_CRS: Dict[str, str] = {}
for _crs, _name in CRS_NAME.items():
    _NAME_CRS[_norm(_name)] = _crs

_ALIASES = {
    "euston": "EUS",
    "london euston": "EUS",
    "kings cross": "KGX",
    "london kings cross": "KGX",
    "st pancras": "STP",
    "st pancras international": "STP",
    "paddington": "PAD",
    "waterloo": "WAT",
    "victoria": "VIC",
    "liverpool street": "LST",
    "manchester": "MAN",
    "manchester piccadilly": "MAN",
    "liverpool": "LIV",
    "liverpool lime street": "LIV",
    "birmingham new street": "BHM",
    "birmingham": "BHM",
    "leeds": "LDS",
    "york": "YRK",
    "newcastle": "NCL",
    "edinburgh": "EDB",
    "edinburgh waverley": "EDB",
    "glasgow": "GLC",
    "glasgow central": "GLC",
    "bristol temple meads": "BRI",
    "bristol": "BRI",
    "cardiff": "CDF",
    "cardiff central": "CDF",
    "reading": "RDG",
    "oxford": "OXF",
    "brighton": "BTN",
    "gatwick": "GTW",
    "gatwick airport": "GTW",
    "cambridge": "CBG",
    "norwich": "NRW",
    "nottingham": "NOT",
    "sheffield": "SHF",
    "exeter": "EXD",
    "exeter st davids": "EXD",
    "plymouth": "PLY",
    "penzance": "PENZ",
    "southampton": "SOU",
    "southampton central": "SOU",
    "bournemouth": "BMH",
}
_NAME_CRS.update({_norm(k): v for k, v in _ALIASES.items()})


def to_crs(text: str) -> Optional[str]:
    """Resolve a station name (or CRS code) to a CRS code, or None."""
    if not text:
        return None
    t = text.strip().upper()
    if len(t) == 3 and t in CRS_NAME:
        return t
    return _NAME_CRS.get(_norm(text))


def crs_name(crs: str) -> str:
    return CRS_NAME.get((crs or "").upper(), crs)
