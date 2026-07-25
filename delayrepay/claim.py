"""Delay Repay compensation calculation and claim assembly."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Optional

from .operators import Operator
from .ticket import Ticket


@dataclass
class Compensation:
    eligible: bool
    band: str  # human-readable band label
    percent: int  # percent of the single fare (or of the whole ticket at 120m+)
    amount: float  # estimated GBP payout
    basis: str  # explanation of the figure


def _single_fare(ticket: Ticket) -> Optional[float]:
    if ticket.price is None:
        return None
    # A return is two singles; Delay Repay bands below 120 minutes are a
    # percentage of the single fare for the delayed leg.
    return ticket.price / 2 if ticket.is_return else ticket.price


def calculate_compensation(
    ticket: Ticket, operator: Operator, delay_minutes: int
) -> Compensation:
    """Estimate a Delay Repay payout.

    Uses the National Rail standard bands, gated by the operator's minimum
    qualifying delay. Amounts are estimates — the operator's portal is
    authoritative, and some schemes (e.g. c2c) use finer bands.
    """
    single = _single_fare(ticket)
    price = ticket.price

    if delay_minutes < operator.min_delay:
        return Compensation(
            False,
            f"Below {operator.name}'s {operator.min_delay}-minute threshold",
            0,
            0.0,
            f"{operator.name} pays Delay Repay from {operator.min_delay} minutes; "
            f"a {delay_minutes}-minute delay does not qualify.",
        )

    if delay_minutes < 30:
        percent, factor, label = 25, 0.25, "15–29 minutes"
    elif delay_minutes < 60:
        percent, factor, label = 50, 0.50, "30–59 minutes"
    elif delay_minutes < 120:
        percent, factor, label = 100, 1.00, "60–119 minutes"
    else:
        # 120+ minutes: 100% of the total ticket price.
        amount = round(price, 2) if price is not None else 0.0
        return Compensation(
            True,
            "120+ minutes",
            100,
            amount,
            "Delays of two hours or more are compensated at 100% of the total "
            "ticket price.",
        )

    if single is None:
        amount = 0.0
        basis = "Enter the ticket price to estimate the payout."
    else:
        amount = round(single * factor, 2)
        kind = "single fare" if not ticket.is_return else "single (half the return) fare"
        basis = f"{percent}% of the {kind} (£{single:.2f}) for a {label} delay."

    return Compensation(True, label, percent, amount, basis)


def per_leg_estimates(ticket: Ticket, delay_minutes: int, leg_delays=None) -> list:
    """Estimate compensation for each leg of a (possibly split) journey.

    For a booking made of several tickets you claim separately for whichever
    train was actually delayed, so we show every leg with its operator and the
    payout an adult fare would attract. If ``leg_delays`` (one value per leg,
    e.g. from verified running data) is given, each leg uses its own delay;
    otherwise every leg uses ``delay_minutes``.
    """
    from .operators import OPERATORS, ROUTE_OPERATOR, _STATION_OPERATOR

    out = []
    for i, leg in enumerate(ticket.legs):
        this_delay = delay_minutes
        if leg_delays and i < len(leg_delays) and leg_delays[i] is not None:
            this_delay = leg_delays[i]
        op = None
        if leg.operator_key and leg.operator_key in OPERATORS:
            op = OPERATORS[leg.operator_key]
        else:
            key = ROUTE_OPERATOR.get(frozenset({leg.origin_crs, leg.destination_crs})) \
                or _STATION_OPERATOR.get((leg.origin_crs or "").upper())
            op = OPERATORS.get(key) if key else None

        row = {
            "origin": leg.origin_name,
            "destination": leg.destination_name,
            "operator": op.name if op else "unknown — please confirm",
            "claim_url": op.claim_url if op else None,
            "adult_fare": leg.price_each,
            "passengers": leg.passengers,
            "delay_minutes": this_delay,
            "eligible": False,
            "amount": 0.0,
            "band": "n/a",
        }
        if op and leg.price_each is not None:
            # Advance/split tickets are singles: fare is the single fare.
            faux = Ticket(price=leg.price_each, is_return=False)
            comp = calculate_compensation(faux, op, this_delay)
            row.update(eligible=comp.eligible, amount=comp.amount, band=comp.band)
        out.append(row)
    return out


@dataclass
class Passenger:
    name: str = ""
    email: str = ""
    postcode: str = ""
    payment_method: str = ""  # e.g. "Bank transfer", "Original card"


@dataclass
class Claim:
    """A fully-assembled Delay Repay claim, ready for the operator's portal."""

    operator_name: str
    operator_claim_url: str
    origin: str
    destination: str
    travel_date: Optional[str]
    ticket_type: Optional[str]
    ticket_class: Optional[str]
    ticket_price: Optional[float]
    ticket_number: Optional[str]
    scheduled: str = ""  # scheduled arrival, if known
    delay_minutes: int = 0
    compensation: Optional[dict] = None
    passenger: Optional[dict] = None
    disclaimer: str = (
        "This claim was prepared automatically. Review every field before "
        "submitting on the operator's portal — the operator makes the final "
        "eligibility and payment decision."
    )
    warnings: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    def summary(self) -> str:
        """A copy-paste friendly summary for the portal's free-text fields."""
        comp = self.compensation or {}
        lines = [
            "UK Delay Repay claim",
            "=" * 40,
            f"Operator:      {self.operator_name}",
            f"Journey:       {self.origin} -> {self.destination}",
            f"Date:          {self.travel_date or 'TBC'}",
            f"Ticket:        {self.ticket_type or 'TBC'} "
            f"({self.ticket_class or 'Standard'})",
            f"Ticket price:  £{self.ticket_price:.2f}" if self.ticket_price else
            "Ticket price:  TBC",
            f"Ticket/Ref:    {self.ticket_number or 'TBC'}",
            f"Delay:         {self.delay_minutes} minutes",
            f"Est. payout:   £{comp.get('amount', 0):.2f} ({comp.get('band', 'n/a')})",
            "",
            f"Submit at:     {self.operator_claim_url}",
        ]
        return "\n".join(lines)


def build_claim(
    ticket: Ticket,
    operator: Operator,
    delay_minutes: int,
    passenger: Optional[Passenger] = None,
    scheduled: str = "",
) -> Claim:
    comp = calculate_compensation(ticket, operator, delay_minutes)
    warnings = list(ticket.warnings)
    if not comp.eligible:
        warnings.append(comp.basis)

    return Claim(
        operator_name=operator.name,
        operator_claim_url=operator.claim_url,
        origin=ticket.origin_name or ticket.origin_crs or "",
        destination=ticket.destination_name or ticket.destination_crs or "",
        travel_date=ticket.travel_date.isoformat() if ticket.travel_date else None,
        ticket_type=ticket.ticket_type,
        ticket_class=ticket.ticket_class,
        ticket_price=ticket.price,
        ticket_number=ticket.ticket_number,
        scheduled=scheduled,
        delay_minutes=delay_minutes,
        compensation=asdict(comp),
        passenger=asdict(passenger) if passenger else None,
        warnings=warnings,
    )
