"""Validate the preserved normalized snapshot, not a current live source."""
import json
from pathlib import Path
import unittest
from deltalake import DeltaTable

ROOT = Path(__file__).resolve().parents[1]


class EngineeringSnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((ROOT / "data/engineering/manifest.json").read_text())
        cls.tables = {
            name: DeltaTable(str(ROOT / "data/engineering" / name)).to_pyarrow_table().to_pylist()
            for name in cls.manifest["tables"]
        }

    def test_all_tables_match_manifest(self):
        self.assertEqual(len(self.tables), 11)
        for name, rows in self.tables.items():
            self.assertEqual(len(rows), self.manifest["tables"][name]["rows"], name)
        self.assertEqual(len(self.tables["jira_issues"]), 17973)

    def test_support_case_links_are_exact_and_resolve(self):
        issues = {row["IssueKey"] for row in self.tables["jira_issues"]}
        cases = {row["CaseId"]: row for row in self.tables["support_cases"]}
        accounts = {row["AccountId"] for row in self.tables["customer_accounts"]}
        links = self.tables["case_issues"]
        self.assertEqual(len(links), 888)
        for row in links:
            case = cases[row["CaseId"]]
            self.assertIn(row["IssueKey"], issues)
            self.assertEqual(case["JiraIssueKey"], row["IssueKey"])
            self.assertIn(case["AccountId"], accounts)

    def test_generated_github_records_are_labeled_and_joinable(self):
        issues = {row["IssueKey"] for row in self.tables["jira_issues"]}
        repositories = {row["RepositoryId"] for row in self.tables["repositories"]}
        prs = {row["PullRequestId"] for row in self.tables["pull_requests"]}
        for name in ["repositories", "pull_requests", "commits"]:
            for row in self.tables[name]:
                self.assertIs(row["IsSynthetic"], True)
                self.assertEqual(row["SourceSystem"], "SyntheticGitHubFromEraJira")
                self.assertIn(row["RepositoryId"], repositories)
                if "JiraIssueKey" in row:
                    self.assertIn(row["JiraIssueKey"], issues)
                if name == "commits":
                    self.assertIn(row["PullRequestId"], prs)


if __name__ == "__main__":
    unittest.main()
