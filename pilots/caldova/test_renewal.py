import unittest
from renewal import report, read_snapshot


class RenewalTests(unittest.TestCase):
    def setUp(self):
        self.data = read_snapshot()
        self.contracts = self.data["CUSTOMER_CONTRACTS"]
        self.health = self.data["CUSTOMER_HEALTH_DAILY"]

    def test_baseline(self):
        r = report(self.data)
        self.assertEqual((r["count"], r["declining"], r["exposed"], r["total"]), (10, 2, 156000, 726000))
        self.assertEqual([(a["id"], a["active"][0], a["active"][-1], a["arr"])
                          for a in r["rows"] if a["declining"]],
                         [("acct-31",94,52,114000), ("acct-26",86,44,42000)])

    def test_fails_closed(self):
        for scope, days in [("my-emea", 7), ("all", 90), ("my-emea", 90), ("other", 7)]:
            r = report(self.data, scope=scope, days=days)
            self.assertEqual(r["status"], "unavailable")
            self.assertFalse({"rows", "total", "exposed"} & r.keys())

    def test_missing_interior_day(self):
        self.health.remove(next(h for h in self.health if h["HEALTH_ID"] == "demo-health-acct-31-2026-11-01"))
        self.assertNotIn("exposed", report(self.data))

    def test_duplicate_observations(self):
        row = next(h for h in self.health if h["ACCOUNT_ID"] == "acct-31")
        self.health.append(dict(row, ref="duplicate"))
        self.assertEqual(report(self.data)["exposed"], 156000)
        self.health[-1]["ACTIVE_USERS"] = "1"
        with self.assertRaises(ValueError):
            report(self.data)

    def test_multiple_contracts_and_exact_replay(self):
        c = next(c for c in self.contracts if c["ACCOUNT_ID"] == "acct-31")
        self.contracts.extend([c.copy(), dict(c, CONTRACT_ID="second", ARR_USD="1500")])
        r = report(self.data)
        self.assertEqual((r["count"],r["declining"],r["exposed"]), (10,2,157500))

    def test_quarter_boundaries(self):
        c = next(c for c in self.contracts if c["ACCOUNT_ID"] == "acct-31")
        c["RENEWAL_DATE"] = "2027-01-01"
        self.assertEqual(report(self.data)["count"], 10)
        c["RENEWAL_DATE"] = "2027-04-01"
        self.assertEqual(report(self.data)["count"], 9)
        self.assertEqual(report(self.data,"Q2 2027")["count"], 6)

    def test_missing_account(self):
        self.data["customer_accounts"] = []
        with self.assertRaises(ValueError):
            report(self.data)

    def test_equal_endpoints_and_no_signal(self):
        self.data["RETENTION_SIGNALS"] = []
        for h in self.health:
            if h["ACCOUNT_ID"] == "acct-31":
                h["ACTIVE_USERS"] = "40"
        self.assertEqual(report(self.data)["exposed"], 42000)
