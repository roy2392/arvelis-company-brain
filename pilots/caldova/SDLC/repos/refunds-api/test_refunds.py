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
