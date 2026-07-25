"""High-level orchestration: PDF/text in, prepared Delay Repay claim out."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .claim import Claim, Passenger, build_claim
from .operators import OPERATORS, Operator
from .resolve import Resolution, resolve_operator
from .ticket import NoTextLayer, Ticket, parse_pdf, parse_text


@dataclass
class Analysis:
    ticket: Ticket
    resolution: Resolution
    claim: Optional[Claim] = None


def analyse_text(
    text: str,
    delay_minutes: int = 0,
    passenger: Optional[Passenger] = None,
    operator_override: Optional[str] = None,
) -> Analysis:
    ticket = parse_text(text)
    return _finish(ticket, delay_minutes, passenger, operator_override)


def analyse_pdf(
    path: str,
    delay_minutes: int = 0,
    passenger: Optional[Passenger] = None,
    operator_override: Optional[str] = None,
    allow_ocr: bool = True,
) -> Analysis:
    try:
        ticket = parse_pdf(path)
    except NoTextLayer:
        if not allow_ocr:
            raise
        from .ocr import ocr_pdf

        ticket = parse_text(ocr_pdf(path))
        ticket.warnings.append("Read via OCR (no text layer) — double-check every field.")
    return _finish(ticket, delay_minutes, passenger, operator_override)


def _finish(
    ticket: Ticket,
    delay_minutes: int,
    passenger: Optional[Passenger],
    operator_override: Optional[str],
) -> Analysis:
    if operator_override and operator_override in OPERATORS:
        op: Optional[Operator] = OPERATORS[operator_override]
        resolution = Resolution(
            op, "high", f"Operator set manually to {op.name}.", []
        )
    else:
        resolution = resolve_operator(ticket)
        op = resolution.operator

    claim = None
    if op is not None:
        claim = build_claim(ticket, op, delay_minutes, passenger)
    return Analysis(ticket=ticket, resolution=resolution, claim=claim)
