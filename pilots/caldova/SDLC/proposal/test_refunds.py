import unittest
from refunds import Ledger


class RefundTests(unittest.TestCase):
    def test_distinct_partial_refunds(self):
        ledger = Ledger()
        first = ledger.refund("order-42", 500, "request-a")
        second = ledger.refund("order-42", 500, "request-b")
        self.assertNotEqual(first, second)

    def test_invalid_amount(self):
        with self.assertRaises(ValueError):
            Ledger().refund("order-42", 0, "request-a")

    def test_lost_response_retries_once(self):
        ledger = Ledger()
        first = ledger.refund("order-42", 500, "request-a")
        retry = ledger.refund("order-42", 500, "request-a")
        self.assertEqual(first, retry)
        self.assertEqual(len(ledger.entries), 1)

    def test_id_conflict_is_rejected(self):
        ledger = Ledger()
        ledger.refund("order-42", 500, "request-a")
        with self.assertRaises(ValueError):
            ledger.refund("order-42", 900, "request-a")
        self.assertEqual(len(ledger.entries), 1)
