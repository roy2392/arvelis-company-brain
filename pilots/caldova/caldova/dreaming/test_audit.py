"""Offline regression checks for the historical positive-answer audit."""
import json
import unittest
from pathlib import Path

from .audit import count_receipts

HERE = Path(__file__).resolve().parent


def saved(version):
    return json.loads((HERE.parent / f"playground-v{version}.json").read_text())


class EvidenceTests(unittest.TestCase):
    def test_historical_aggregate(self):
        record = json.loads((HERE / "readback.json").read_text())
        for v in ("2", "4"):
            self.assertEqual(count_receipts(saved(v)),
                             record["historicalEndpointReceiptsByAgentVersion"][v])

    def test_correct_facts_in_failed_batch(self):
        score = count_receipts(saved(2))
        self.assertEqual(score["answersDespiteFailedRead"], 2)
        self.assertEqual(score["allChecksPassed"], 0)

    def test_completed_tool_still_requires_one_clean_read(self):
        for statuses in ([], [403], [404, 200], [200, 200]):
            data = saved(4)
            for row in data["users"].values():
                row["workIQStatus"] = statuses
            self.assertEqual(count_receipts(data)["allChecksPassed"], 0)

    def test_reject_incomplete_pairs(self):
        data = saved(4)
        data["users"].popitem()
        with self.assertRaises(ValueError):
            count_receipts(data)

    def test_reject_foreign_content_or_missing_evidence(self):
        for key, value in (("foreignContent", True), ("citation", ""),
                           ("referenceMatched", False)):
            data = saved(4)
            next(iter(data["users"].values()))[key] = value
            self.assertEqual(count_receipts(data)["allChecksPassed"], 1)
