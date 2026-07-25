"""Work out which train operating company (TOC) a Delay Repay claim should go
to, from a parsed :class:`~delayrepay.ticket.Ticket`.

Delay Repay is owed by the operator that ran the *delayed* train, which for a
direct journey is the operator of the service between origin and destination.
We resolve this in priority order:

1. an exact route match (unambiguous intercity flows);
2. the dominant operator at the origin station;
3. the dominant operator at the destination station.

The result is a best guess plus a ranked list of alternatives, because a
station can be served by several operators. The UI should let the user
confirm or override the choice before filing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from .operators import OPERATORS, ROUTE_OPERATOR, _STATION_OPERATOR, Operator
from .ticket import Ticket


@dataclass
class Resolution:
    operator: Optional[Operator]
    confidence: str  # "high" | "medium" | "low" | "none"
    reason: str
    alternatives: List[Operator]


def resolve_operator(ticket: Ticket) -> Resolution:
    o, d = ticket.origin_crs, ticket.destination_crs

    if o and d:
        key = ROUTE_OPERATOR.get(frozenset({o, d}))
        if key:
            return Resolution(
                OPERATORS[key],
                "high",
                f"Matched the {ticket.origin_name} – {ticket.destination_name} "
                f"route to {OPERATORS[key].name}.",
                _alternatives(o, d, exclude=key),
            )

    origin_key = _STATION_OPERATOR.get((o or "").upper())
    dest_key = _STATION_OPERATOR.get((d or "").upper())

    if origin_key:
        return Resolution(
            OPERATORS[origin_key],
            "medium",
            f"{OPERATORS[origin_key].name} is the primary operator at "
            f"{ticket.origin_name or o}. Confirm this matches the train you took.",
            _alternatives(o, d, exclude=origin_key),
        )
    if dest_key:
        return Resolution(
            OPERATORS[dest_key],
            "low",
            f"Guessed from the destination station ({ticket.destination_name or d}).",
            _alternatives(o, d, exclude=dest_key),
        )

    return Resolution(
        None,
        "none",
        "Could not identify the operator automatically. Please choose the "
        "company whose train was delayed.",
        [],
    )


def _alternatives(o: Optional[str], d: Optional[str], exclude: str) -> List[Operator]:
    keys = []
    for code in (o, d):
        k = _STATION_OPERATOR.get((code or "").upper())
        if k and k != exclude and k not in keys:
            keys.append(k)
    return [OPERATORS[k] for k in keys]
