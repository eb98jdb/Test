"""delayrepay — read a UK PDF train ticket and prepare a Delay Repay claim
routed to the correct train operating company.

Public API::

    from delayrepay import analyse_pdf, analyse_text
    analysis = analyse_pdf("ticket.pdf", delay_minutes=42)
    print(analysis.resolution.operator.name)
    print(analysis.claim.summary())
"""

from .claim import Claim, Compensation, Passenger, build_claim, calculate_compensation
from .operators import Operator, all_operators, get_operator
from .pipeline import Analysis, analyse_pdf, analyse_text
from .resolve import Resolution, resolve_operator
from .ticket import Ticket, parse_pdf, parse_text

__version__ = "0.1.0"

__all__ = [
    "analyse_pdf",
    "analyse_text",
    "Analysis",
    "Ticket",
    "parse_pdf",
    "parse_text",
    "Operator",
    "get_operator",
    "all_operators",
    "resolve_operator",
    "Resolution",
    "Claim",
    "Compensation",
    "Passenger",
    "build_claim",
    "calculate_compensation",
]
