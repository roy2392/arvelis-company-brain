"""Synthetic, single-process ledger. No real payment operations."""
class Ledger:
    def __init__(self):
        self.entries = []

    def refund(self, order, cents, request_id):
        if not order or not request_id or type(cents) is not int or cents <= 0:
            raise ValueError("Invalid refund")
        receipt = f"demo-{len(self.entries) + 1}"
        self.entries.append((order, cents, request_id, receipt))
        return receipt
