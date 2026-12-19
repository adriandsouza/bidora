"""Dependency-free tests; also collected by pytest."""

import unittest
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.auctions.rules import extended_deadline, minimum_bid, validate_open
from app.core.exceptions import Conflict


class AuctionRulesTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 19, tzinfo=UTC)

    def test_first_bid_equals_start(self):
        self.assertEqual(minimum_bid(Decimal("100"), None, Decimal("10")), Decimal("100"))

    def test_subsequent_increment(self):
        self.assertEqual(minimum_bid(Decimal("100"), Decimal("110"), Decimal("10")), Decimal("120"))

    def test_exact_boundary_extends(self):
        end = self.now + timedelta(seconds=120)
        self.assertEqual(extended_deadline(end, self.now), end + timedelta(seconds=120))

    def test_inside_boundary_extends(self):
        end = self.now + timedelta(seconds=1)
        self.assertEqual(extended_deadline(end, self.now), end + timedelta(seconds=120))

    def test_outside_boundary_unchanged(self):
        end = self.now + timedelta(seconds=120, microseconds=1)
        self.assertEqual(extended_deadline(end, self.now), end)

    def test_expired_does_not_extend(self):
        self.assertEqual(extended_deadline(self.now, self.now), self.now)

    def test_deadline_is_exclusive(self):
        with self.assertRaises(Conflict):
            validate_open("OPEN", self.now - timedelta(days=1), self.now, self.now)

    def test_start_is_inclusive(self):
        validate_open("OPEN", self.now, self.now + timedelta(days=1), self.now)

    def test_future_start_rejected(self):
        with self.assertRaises(Conflict):
            validate_open(
                "OPEN", self.now + timedelta(seconds=1), self.now + timedelta(days=1), self.now
            )

    def test_terminal_states_rejected(self):
        for status in ("SOLD", "NO_SALE"):
            with self.subTest(status=status), self.assertRaises(Conflict):
                validate_open(status, self.now, self.now + timedelta(days=1), self.now)


if __name__ == "__main__":
    unittest.main()
