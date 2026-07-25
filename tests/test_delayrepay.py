"""Tests for the pure-Python core of delayrepay (no PDF/OCR deps needed).

Run with:  python -m pytest tests/   or   python -m unittest discover tests
"""

import unittest
from datetime import date

from delayrepay import (
    all_operators,
    analyse_text,
    calculate_compensation,
    parse_text,
    resolve_operator,
)
from delayrepay.claim import Passenger
from delayrepay.operators import OPERATORS
from delayrepay.stations import to_crs

SAMPLE = """
National Rail e-ticket
Passenger: A Traveller
Off-Peak Return
London Euston to Manchester Piccadilly
Standard Class
Valid on 12/07/2026
Price £93.40
Ticket Number: ABCD1234
"""


class StationTests(unittest.TestCase):
    def test_crs_code_passthrough(self):
        self.assertEqual(to_crs("EUS"), "EUS")

    def test_name_resolution(self):
        self.assertEqual(to_crs("London Euston"), "EUS")
        self.assertEqual(to_crs("manchester piccadilly"), "MAN")
        self.assertEqual(to_crs("Manchester Piccadilly Station"), "MAN")

    def test_unknown(self):
        self.assertIsNone(to_crs("Nowhere-on-Sea"))


class TicketParsingTests(unittest.TestCase):
    def setUp(self):
        self.t = parse_text(SAMPLE)

    def test_stations(self):
        self.assertEqual(self.t.origin_crs, "EUS")
        self.assertEqual(self.t.destination_crs, "MAN")

    def test_type_and_return(self):
        self.assertEqual(self.t.ticket_type, "Off-Peak Return")
        self.assertTrue(self.t.is_return)

    def test_price(self):
        self.assertEqual(self.t.price, 93.40)

    def test_date(self):
        self.assertEqual(self.t.travel_date, date(2026, 7, 12))

    def test_class(self):
        self.assertEqual(self.t.ticket_class, "Standard")

    def test_ticket_number(self):
        self.assertEqual(self.t.ticket_number, "ABCD1234")

    def test_named_month_date(self):
        t = parse_text("From London Euston to Manchester Piccadilly on 3 August 2026")
        self.assertEqual(t.travel_date, date(2026, 8, 3))

    def test_single_line_noisy_stations(self):
        # Trailing words after the destination must not defeat resolution.
        t = parse_text("London Euston to Manchester Piccadilly Off-Peak Return £93.40")
        self.assertEqual(t.origin_crs, "EUS")
        self.assertEqual(t.destination_crs, "MAN")


class ResolveTests(unittest.TestCase):
    def test_route_match_high_confidence(self):
        t = parse_text(SAMPLE)
        r = resolve_operator(t)
        self.assertEqual(r.operator.key, "avanti")
        self.assertEqual(r.confidence, "high")

    def test_unknown_journey(self):
        t = parse_text("A ticket with no recognisable stations")
        r = resolve_operator(t)
        self.assertIsNone(r.operator)
        self.assertEqual(r.confidence, "none")


class CompensationTests(unittest.TestCase):
    def setUp(self):
        self.t = parse_text(SAMPLE)  # return, £93.40 -> single fare £46.70
        self.avanti = OPERATORS["avanti"]

    def test_below_threshold(self):
        c = calculate_compensation(self.t, self.avanti, 10)
        self.assertFalse(c.eligible)
        self.assertEqual(c.amount, 0.0)

    def test_25_percent_band(self):
        c = calculate_compensation(self.t, self.avanti, 20)
        self.assertEqual(c.percent, 25)
        self.assertAlmostEqual(c.amount, round(46.70 * 0.25, 2))

    def test_50_percent_band(self):
        c = calculate_compensation(self.t, self.avanti, 45)
        self.assertEqual(c.percent, 50)
        self.assertAlmostEqual(c.amount, round(46.70 * 0.50, 2))

    def test_100_percent_single(self):
        c = calculate_compensation(self.t, self.avanti, 75)
        self.assertAlmostEqual(c.amount, 46.70)

    def test_120_full_ticket(self):
        c = calculate_compensation(self.t, self.avanti, 130)
        self.assertAlmostEqual(c.amount, 93.40)

    def test_dr30_operator_threshold(self):
        lner = OPERATORS["lner"]
        self.assertFalse(calculate_compensation(self.t, lner, 20).eligible)
        self.assertTrue(calculate_compensation(self.t, lner, 35).eligible)


class PipelineTests(unittest.TestCase):
    def test_end_to_end(self):
        a = analyse_text(SAMPLE, delay_minutes=42,
                         passenger=Passenger(name="A Traveller", email="a@b.com"))
        self.assertEqual(a.resolution.operator.key, "avanti")
        self.assertTrue(a.claim.compensation["eligible"])
        self.assertIn("Avanti", a.claim.summary())
        self.assertEqual(a.claim.passenger["name"], "A Traveller")

    def test_operator_override(self):
        a = analyse_text(SAMPLE, delay_minutes=42, operator_override="gwr")
        self.assertEqual(a.resolution.operator.key, "gwr")


class DataIntegrityTests(unittest.TestCase):
    def test_every_operator_has_url_and_threshold(self):
        for op in all_operators():
            self.assertTrue(op.claim_url.startswith("https://"), op.key)
            self.assertGreaterEqual(op.min_delay, 1, op.key)


if __name__ == "__main__":
    unittest.main()
