"""Validate the committed synthetic scenario without cloud access."""
import csv
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/snowflake"
KEYS = {
    "CUSTOMER_CONTRACTS": "CONTRACT_ID", "CUSTOMER_HEALTH_DAILY": "HEALTH_ID",
    "RETENTION_SIGNALS": "SIGNAL_ID", "PRODUCT_FEATURES": "FEATURE_ID",
    "ISSUE_FEATURE_LINKS": "LINK_ID", "FEATURE_DEMAND": "DEMAND_ID",
}


class DemoDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((DATA / "manifest.json").read_text())
        cls.tables = {}
        for name in KEYS:
            with (DATA / f"{name}.csv").open(newline="") as source:
                cls.tables[name] = list(csv.DictReader(source))

    def test_counts_checksums_and_unique_keys(self):
        self.assertEqual(sum(map(len, self.tables.values())), 287)
        for name, rows in self.tables.items():
            with self.subTest(table=name):
                self.assertEqual(len(rows), self.manifest["rows"][name])
                keys = [row[KEYS[name]] for row in rows]
                self.assertTrue(all(keys))
                self.assertEqual(len(keys), len(set(keys)))
                digest = hashlib.sha256((DATA / f"{name}.csv").read_bytes()).hexdigest()
                self.assertEqual(digest, self.manifest["files"][f"{name}.csv"])

    def test_every_record_discloses_synthetic_provenance(self):
        for name, rows in self.tables.items():
            for row in rows:
                with self.subTest(table=name, record=row[KEYS[name]]):
                    self.assertEqual(row["IS_SYNTHETIC"].lower(), "true")
                    self.assertEqual(row["SCENARIO_ID"], self.manifest["scenarioId"])
                    self.assertTrue(row["SNAPSHOT_AT"])

    def test_customer_feature_and_jira_relationships_resolve(self):
        accounts = {row["ACCOUNT_ID"] for row in self.tables["CUSTOMER_CONTRACTS"]}
        features = {row["FEATURE_ID"] for row in self.tables["PRODUCT_FEATURES"]}
        source = json.loads((ROOT / "evidence/2026-11-01/product-priorities-independent-verification.json").read_text())
        source_accounts = {row["AccountId"] for row in source["detail"]}
        source_issues = {row["IssueKey"] for row in source["detail"]}
        self.assertEqual(accounts, source_accounts)
        for rows in self.tables.values():
            for row in rows:
                if "ACCOUNT_ID" in row:
                    self.assertIn(row["ACCOUNT_ID"], accounts)
                if "FEATURE_ID" in row:
                    self.assertIn(row["FEATURE_ID"], features)
                if "ISSUE_KEY" in row:
                    self.assertIn(row["ISSUE_KEY"], source_issues)

    def test_jira_definition_has_no_secret_default_and_preserves_pagination(self):
        definition = json.loads((ROOT / "fabric/pipelines/jira_pipeline.json").read_text())
        parameter = definition["properties"]["parameters"]["EraAccessToken"]
        self.assertEqual(parameter["type"], "SecureString")
        self.assertNotIn("defaultValue", parameter)
        activity = definition["properties"]["activities"][0]
        self.assertTrue(activity["policy"]["secureInput"])
        self.assertTrue(activity["policy"]["secureOutput"])
        self.assertNotEqual(activity.get("state"), "Inactive")
        source = activity["typeProperties"]["source"]
        self.assertEqual(source["paginationRules"]["QueryParameters.{offset}"], "RANGE:0::100")
        self.assertEqual(source["paginationRules"]["EndCondition:$.issues"], "Empty")
        self.assertEqual(activity["typeProperties"]["translator"]["collectionReference"], "$['issues']")


if __name__ == "__main__":
    unittest.main()
