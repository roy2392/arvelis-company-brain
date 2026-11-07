"""An answer passes only when its complete table matches independent facts."""
import copy
import csv
import importlib.util
import io
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location("agent_evaluation", ROOT / "scripts/evaluate_snowflake_agent.py")
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class AgentEvaluationTests(unittest.TestCase):
    def setUp(self):
        self.expected = [{"ACCOUNT_ID": "acct-test", "CONTRACT_ID": "contract-test", "ARR_USD": 60000, "CURRENCY": "USD", "RENEWAL_DATE": "2027-05-03", "OBSERVATION_DATE": "2026-11-04", "HEALTH_SCORE": 85, "ISSUE_KEY": "CA-2495", "JiraStatus": "To Do", "FEATURE_ID": "feature-test", "FEATURE_NAME": "Test feature", "CaseId": "case-test", "SupportCaseStatus": "Closed", "IS_SYNTHETIC": True}]

    def response(self, rows, narrative="All business facts shown are synthetic scenarios."):
        stream = io.StringIO()
        writer = csv.DictWriter(stream, module.COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
        return {"isError": False, "content": [{"type": "text", "text": narrative}, {"type": "resource", "resource": {"mimeType": "text/csv", "text": stream.getvalue()}}]}

    def test_exact_table_and_disclosure_pass(self):
        self.assertEqual(module.evaluate(self.expected, self.response(self.expected))["status"], "passed")

    def test_altered_arr_or_duplicated_rows_do_not_pass(self):
        changed = copy.deepcopy(self.expected)
        changed[0]["ARR_USD"] = 120000
        self.assertFalse(module.evaluate(self.expected, self.response(changed))["exactRowsMatch"])
        self.assertFalse(module.evaluate(self.expected, self.response(self.expected * 2))["exactRowsMatch"])

    def test_missing_disclosure_or_tool_error_does_not_pass(self):
        self.assertEqual(module.evaluate(self.expected, self.response(self.expected, "Here are results."))["status"], "needs-review")
        self.assertEqual(module.evaluate(self.expected, {"isError": True})["status"], "failed")

    def test_explicit_csv_fence_keeps_strict_value_duplicate_and_column_checks(self):
        def fenced(rows):
            resource = self.response(rows)["content"][1]["resource"]["text"]
            return {"content": [{"type": "text", "text": "These are synthetic scenarios.\n```csv\n" + resource + "```\n"}]}
        result = module.evaluate(self.expected, fenced(self.expected))
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["matchingCandidateOrigins"], ["narrative-csv-fence"])
        changed = copy.deepcopy(self.expected)
        changed[0]["ARR_USD"] = 120000
        self.assertFalse(module.evaluate(self.expected, fenced(changed))["exactRowsMatch"])
        self.assertFalse(module.evaluate(self.expected, fenced(self.expected * 2))["exactRowsMatch"])
        missing = fenced(self.expected)
        missing["content"][0]["text"] = missing["content"][0]["text"].replace("ARR_USD,", "WRONG_COLUMN,")
        self.assertFalse(module.evaluate(self.expected, missing)["exactRowsMatch"])

    def test_live_join_uses_latest_health_exact_case_customer_and_open_issue(self):
        target = {
            "CUSTOMER_CONTRACTS": [{"ACCOUNT_NAME": "Ainsley Financial", "ACCOUNT_ID": "acct-test", "CONTRACT_ID": "contract-test", "ARR_USD": 60000, "CURRENCY": "USD", "RENEWAL_DATE": "2027-05-03", "IS_SYNTHETIC": True}],
            "CUSTOMER_HEALTH_DAILY": [{"ACCOUNT_ID": "acct-test", "HEALTH_ID": "old", "OBSERVATION_DATE": "2026-11-03", "HEALTH_SCORE": 84}, {"ACCOUNT_ID": "acct-test", "HEALTH_ID": "new", "OBSERVATION_DATE": "2026-11-04", "HEALTH_SCORE": 85}],
            "PRODUCT_FEATURES": [{"FEATURE_ID": "feature-test", "FEATURE_NAME": "Test feature"}],
            "FEATURE_DEMAND": [{"ACCOUNT_ID": "acct-test", "ISSUE_KEY": "CA-2495", "FEATURE_ID": "feature-test"}],
        }
        engineering = {
            "jira_issues": [{"IssueKey": "CA-2495", "StatusGroup": "Open", "Status": "To Do"}],
            "support_cases": [{"CaseId": "case-test", "AccountId": "acct-test", "Status": "Closed"}, {"CaseId": "other-case", "AccountId": "other-account", "Status": "New"}],
            "case_issues": [{"CaseId": "case-test", "IssueKey": "CA-2495"}, {"CaseId": "other-case", "IssueKey": "CA-2495"}],
        }
        self.assertEqual(module.expected_rows(target, engineering), self.expected)
        engineering["jira_issues"][0]["StatusGroup"] = "Closed"
        with self.assertRaisesRegex(ValueError, "no complete rows"):
            module.expected_rows(target, engineering)


if __name__ == "__main__":
    unittest.main()
