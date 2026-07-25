"""High-level orchestration: PDF/text in, prepared Delay Repay claim out."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from .claim import Claim, Passenger, build_claim
from .delaycheck import DelayResult, check_legs
from .operators import OPERATORS, Operator
from .resolve import Resolution, resolve_operator
from .ticket import NoTextLayer, Ticket, parse_pdf, parse_text


@dataclass
class Analysis:
    ticket: Ticket
    resolution: Resolution
    claim: Optional[Claim] = None
    # Per-leg delay verification (empty if not checked).
    delay_checks: List[DelayResult] = field(default_factory=list)
    verified_delay: Optional[int] = None  # worst verified arrival delay, minutes
    delay_verified: bool = False

    @property
    def any_cancelled(self) -> bool:
        return any(dc.cancelled for dc in self.delay_checks)

    @property
    def legs_with_checks(self):
        return list(zip(self.ticket.legs, self.delay_checks))


def analyse_text(
    text: str,
    delay_minutes: Optional[int] = 0,
    passenger: Optional[Passenger] = None,
    operator_override: Optional[str] = None,
    check_delay: bool = False,
    delay_provider=None,
) -> Analysis:
    ticket = parse_text(text)
    return _finish(ticket, delay_minutes, passenger, operator_override,
                   check_delay, delay_provider)


def analyse_pdf(
    path: str,
    delay_minutes: Optional[int] = 0,
    passenger: Optional[Passenger] = None,
    operator_override: Optional[str] = None,
    allow_ocr: bool = True,
    check_delay: bool = False,
    delay_provider=None,
) -> Analysis:
    try:
        ticket = parse_pdf(path)
    except NoTextLayer:
        if not allow_ocr:
            raise
        from .ocr import ocr_pdf

        ticket = parse_text(ocr_pdf(path))
        ticket.warnings.append("Read via OCR (no text layer) — double-check every field.")
    return _finish(ticket, delay_minutes, passenger, operator_override,
                   check_delay, delay_provider)


def _finish(
    ticket: Ticket,
    delay_minutes: Optional[int],
    passenger: Optional[Passenger],
    operator_override: Optional[str],
    check_delay: bool,
    delay_provider,
) -> Analysis:
    # 1. Verify the delay against real running data, if asked.
    delay_checks: List[DelayResult] = []
    verified_delay: Optional[int] = None
    delay_verified = False
    if check_delay:
        delay_checks = check_legs(ticket, delay_provider)
        verified = [dc.delay_minutes for dc in delay_checks
                    if dc.checked and dc.delay_minutes is not None]
        if any(dc.cancelled for dc in delay_checks):
            delay_verified = True
            # Cancellation: use a large delay so full compensation is estimated.
            verified_delay = max(verified + [120])
        elif verified:
            delay_verified = True
            verified_delay = max(verified)

    # A verified delay overrides any hand-entered figure.
    effective_delay = verified_delay if delay_verified else (delay_minutes or 0)

    # 2. Resolve the operator.
    if operator_override and operator_override in OPERATORS:
        op: Optional[Operator] = OPERATORS[operator_override]
        resolution = Resolution(op, "high", f"Operator set manually to {op.name}.", [])
    else:
        resolution = resolve_operator(ticket)
        op = resolution.operator

    # 3. Build the claim only when the delay clears the operator's threshold.
    claim = None
    if op is not None:
        claim = build_claim(ticket, op, effective_delay, passenger)
        if check_delay and not delay_verified:
            claim.warnings.insert(
                0, "Delay NOT verified from running data — the amount uses the "
                   "delay you entered. Configure RTT_USERNAME/RTT_PASSWORD to "
                   "auto-check.")
        elif delay_verified:
            src = next((dc.detail for dc in delay_checks if dc.checked), "")
            claim.warnings.insert(0, f"Delay verified: {effective_delay} min. {src}")

    return Analysis(
        ticket=ticket,
        resolution=resolution,
        claim=claim,
        delay_checks=delay_checks,
        verified_delay=verified_delay,
        delay_verified=delay_verified,
    )
