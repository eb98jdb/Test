"""Command-line interface.

    python -m delayrepay.cli ticket.pdf --delay 42 \
        --name "A Traveller" --email me@example.com --json claim.json
"""

from __future__ import annotations

import argparse
import json
import sys

from .claim import Passenger
from .operators import all_operators
from .pipeline import analyse_pdf, analyse_text


def _print_operators() -> None:
    print("Known operators (--operator KEY):\n")
    for op in all_operators():
        print(f"  {op.key:<20} {op.name}  (from {op.min_delay}m)")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="delayrepay",
        description="Read a UK PDF train ticket and prepare a Delay Repay claim.",
    )
    p.add_argument("ticket", nargs="?", help="path to a PDF e-ticket (or a .txt for testing)")
    p.add_argument("--delay", type=int, default=0,
                   help="delay in minutes (used only if --check is off or unavailable)")
    p.add_argument("--check", action="store_true",
                   help="verify the actual delay from Realtime Trains "
                        "(needs RTT_USERNAME / RTT_PASSWORD)")
    p.add_argument("--operator", help="force a specific operator key (see --list-operators)")
    p.add_argument("--name", default="", help="passenger name")
    p.add_argument("--email", default="", help="passenger email")
    p.add_argument("--postcode", default="", help="passenger postcode")
    p.add_argument("--json", help="write the full claim as JSON to this path")
    p.add_argument("--list-operators", action="store_true", help="list known operators and exit")
    args = p.parse_args(argv)

    if args.list_operators:
        _print_operators()
        return 0

    if not args.ticket:
        p.error("a ticket file is required (or use --list-operators)")

    passenger = Passenger(name=args.name, email=args.email, postcode=args.postcode)

    if args.ticket.lower().endswith(".txt"):
        with open(args.ticket, encoding="utf-8") as fh:
            analysis = analyse_text(fh.read(), args.delay, passenger, args.operator,
                                    check_delay=args.check)
    else:
        analysis = analyse_pdf(args.ticket, args.delay, passenger, args.operator,
                               check_delay=args.check)

    t = analysis.ticket
    print("Ticket read")
    print("-" * 40)
    print(f"  Journey:  {t.origin_name or t.origin_crs} -> "
          f"{t.destination_name or t.destination_crs}")
    print(f"  Type:     {t.ticket_type or 'unknown'} ({t.ticket_class or 'Standard'})")
    print(f"  Price:    £{t.price:.2f}" if t.price else "  Price:    unknown")
    print(f"  Date:     {t.travel_date or 'unknown'}")
    if t.warnings:
        print("  Warnings:")
        for w in t.warnings:
            print(f"    - {w}")

    r = analysis.resolution
    print("\nOperator")
    print("-" * 40)
    if r.operator:
        print(f"  {r.operator.name}  [confidence: {r.confidence}]")
        print(f"  {r.reason}")
        print(f"  Claim portal: {r.operator.claim_url}")
        if r.alternatives:
            alts = ", ".join(a.name for a in r.alternatives)
            print(f"  Alternatives: {alts}")
    else:
        print(f"  {r.reason}")

    if args.check:
        print("\nDelay verification")
        print("-" * 40)
        if not analysis.delay_checks:
            print("  No legs to check.")
        for leg, dc in zip(t.legs, analysis.delay_checks):
            tag = (f"{dc.delay_minutes} min late" if dc.checked and dc.delay_minutes is not None
                   else ("CANCELLED" if dc.cancelled else "unverified"))
            when = (leg.travel_date or t.travel_date)
            print(f"  {leg.origin_name} -> {leg.destination_name} "
                  f"({leg.depart_time or '??:??'} {when or ''}): {tag}")
            print(f"     {dc.detail}")
        if analysis.delay_verified:
            print(f"  => Using verified delay of {analysis.verified_delay} min.")
        else:
            print("  => Could not verify; falling back to --delay "
                  f"({args.delay} min). Set RTT_USERNAME / RTT_PASSWORD to enable.")

    if len(t.legs) > 1 or t.passengers > 1:
        from .claim import per_leg_estimates

        leg_delays = ([dc.delay_minutes for dc in analysis.delay_checks]
                      if analysis.delay_checks else None)
        print("\nPer-leg breakdown  ({} passenger(s))".format(t.passengers))
        print("-" * 40)
        for row in per_leg_estimates(t, args.delay, leg_delays):
            fare = f"£{row['adult_fare']:.2f}" if row["adult_fare"] else "?"
            payout = f"£{row['amount']:.2f}" if row["eligible"] else "not eligible"
            print(f"  {row['origin']} -> {row['destination']}  ({row['delay_minutes']}m late)")
            print(f"     operator: {row['operator']}  | adult fare {fare} "
                  f"| est. {payout} ({row['band']})")
            if row["claim_url"]:
                print(f"     claim at: {row['claim_url']}")
        print("  Note: claim from the operator of the train that was actually "
              "delayed;\n  each passenger claims for their own ticket.")

    if analysis.claim:
        print("\nPrepared claim (primary leg)")
        print("-" * 40)
        print(analysis.claim.summary())
        if args.json:
            with open(args.json, "w", encoding="utf-8") as fh:
                json.dump(analysis.claim.to_dict(), fh, indent=2)
            print(f"\nFull claim written to {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
