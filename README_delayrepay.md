# UK Train Delay Repay Assistant

Read a UK **PDF train ticket**, work out **which train operating company** you
should claim from, estimate the **Delay Repay** compensation you're owed, and
prepare a ready-to-submit claim pointed at the correct operator's portal.

> **What it does and doesn't do.** It reads your ticket, identifies the
> responsible operator, calculates the likely payout and pre-fills a claim.
> It stops short of silently pressing *submit* on a train company's website:
> that step needs your account login and your confirmation, so the app hands
> you the correct portal link and a copy‑paste summary to finish in one click.
> The operator always makes the final eligibility and payment decision.

## How it works

```
PDF e-ticket ──► extract text ──► parse journey ──► identify operator ──► estimate payout ──► prepared claim
   (pypdf)        (text layer)     (regex heuristics)   (route/station map)   (Delay Repay bands)   (+ portal link)
       └─ no text layer? ─► OCR fallback (tesseract) ─┘
```

| Module | Responsibility |
|--------|----------------|
| `delayrepay/ocr.py` | PDF text extraction, OCR fallback, barcode decode (optional deps) |
| `delayrepay/ticket.py` | Parse ticket text into a structured `Ticket` |
| `delayrepay/stations.py` | Station name ⇆ CRS-code lookup |
| `delayrepay/operators.py` | GB operators, Delay Repay thresholds and portal URLs |
| `delayrepay/resolve.py` | Pick the responsible operator (route → origin → destination) |
| `delayrepay/claim.py` | Delay Repay banding and claim assembly |
| `delayrepay/pipeline.py` | End-to-end orchestration |
| `delayrepay/app.py` | Flask web UI + JSON API |
| `delayrepay/cli.py` | Command-line interface |

## Install

```bash
pip install -r requirements.txt        # Flask + pypdf (core)
```

OCR of scanned/photographed PDFs and barcode decoding are optional — uncomment
those lines in `requirements.txt` and install the system binaries
(`poppler`, `tesseract`, `zbar`).

## Use it

### Web app
```bash
python -m delayrepay.app       # open http://127.0.0.1:5000
```
Upload the PDF ticket (or paste its text), enter how many minutes late you
arrived, review the detected journey and operator, then click through to the
right portal with a pre-filled summary.

### Command line
```bash
python -m delayrepay.cli ticket.pdf --delay 42 \
    --name "Jordan Smith" --email jordan@example.com --json claim.json

python -m delayrepay.cli --list-operators
```

### As a library
```python
from delayrepay import analyse_pdf
a = analyse_pdf("ticket.pdf", delay_minutes=42)
print(a.resolution.operator.name)   # e.g. "Avanti West Coast"
print(a.claim.summary())
```

## Verifying the delay (don't just trust a typed-in number)

A claim must state the real arrival delay. The app can **check whether the
train was actually late** from historical running data instead of relying on a
hand-typed figure. It reads each leg's date and scheduled departure from the
ticket, looks the service up, and reports the arrival delay (or a cancellation).

```bash
export RTT_USERNAME=... RTT_PASSWORD=...      # free keys from https://api.rtt.io/
python -m delayrepay.cli ticket.pdf --check   # verifies, then claims only if eligible
```

- Provider: **Realtime Trains** (`delaycheck.RealtimeTrainsProvider`). The
  interface (`DelayProvider`) is pluggable — a National Rail HSP provider can be
  dropped in the same way.
- A **verified** delay overrides any `--delay` you pass; each leg is checked with
  its own date/time, so only the leg that was actually delayed enough produces
  an eligible claim. A **cancellation** is treated as full compensation.
- No keys configured → the app says *unverified* and falls back to the entered
  number rather than guessing. The parsing is unit-tested offline against
  recorded API responses.

## Delay Repay bands used

Estimates follow the National Rail standard scale, gated by each operator's
minimum qualifying delay:

| Delay | Compensation |
|-------|--------------|
| below operator threshold (usually 15 min) | not eligible |
| 15–29 min | 25% of the single fare |
| 30–59 min | 50% of the single fare |
| 60–119 min | 100% of the single fare |
| 120 min+ | 100% of the total ticket price |

For a return, the "single fare" is half the ticket price. Some schemes differ
(e.g. **c2c** pays from 2 minutes) — amounts are estimates and the operator's
portal is authoritative.

## Multi-leg & multi-passenger bookings

Real bookings are often **split tickets** (several Advance Singles for one
journey) and **group bookings** (several passengers). The parser reads the
CRS-code pair (`EUS - STA`) and `ROUTE` operator printed on each ticket block,
groups repeated blocks into legs with a fare per passenger, and produces a
**per-leg breakdown**: each leg, its operator, the adult fare and the estimated
payout. Delay Repay is claimed **per delayed train** and **per passenger**, so
this breakdown mirrors how you actually claim — you don't file one claim for a
whole split-ticket round trip.

## Accuracy & limitations

- Portal URLs and thresholds in `operators.py` are indicative (verified
  `2026-07`) and can change — always confirm on the operator's live site.
- Operator resolution assumes a direct journey; for multi-operator journeys you
  claim from the operator whose train was actually delayed — override it in the
  UI/CLI if the auto-detected one is wrong.
- Parsing is heuristic; unread fields are flagged for you to confirm.

## Tests

```bash
python -m unittest discover -s tests      # no external deps required
```
