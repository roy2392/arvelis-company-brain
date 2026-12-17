"""Synthetic, single-process ledger. No real payment operations."""
class Ledger:
    def __init__(self):
        self.entries = []

    def refund(self, order, cents, request_id):
        if not order or not request_id or type(cents) is not int or cents <= 0:
            raise ValueError("Invalid refund")
        for prior_order, prior_cents, prior_id, prior_receipt in self.entries:
            if request_id != prior_id:
                continue
            if (order, cents) != (prior_order, prior_cents):
                raise ValueError("Request ID already used with different inputs")
            return prior_receipt
        receipt = f"demo-{len(self.entries) + 1}"
        self.entries.append((order, cents, request_id, receipt))
        return receipt
