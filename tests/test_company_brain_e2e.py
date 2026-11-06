"""Ordinary prompts must not pass on correct but uncombined component results."""
import copy
import csv
import datetime as dt
import importlib.util
import io
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location("ordinary_e2e", ROOT / "scripts/evaluate_company_brain_e2e.py")
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class OrdinaryQuestionEvaluationTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {"ACCOUNT_ID": "acct-example", "CONTRACT_ID": "contract-example", "ARR_USD": "60000", "CURRENCY": "USD",
             "RENEWAL_DATE": "2027-05-03", "OBSERVATION_DATE": "2026-11-04", "HEALTH_SCORE": "85",
             "ISSUE_KEY": "CA-2495", "JiraStatus": "To Do", "FEATURE_ID": "feature-kyc", "FEATURE_NAME": "KYC and identity checks",
             "CaseId": "ticket-8446", "SupportCaseStatus": "Closed", "IS_SYNTHETIC": True},
            {"ACCOUNT_ID": "acct-example", "CONTRACT_ID": "contract-example", "ARR_USD": "60000", "CURRENCY": "USD",
             "RENEWAL_DATE": "2027-05-03", "OBSERVATION_DATE": "2026-11-04", "HEALTH_SCORE": "85",
             "ISSUE_KEY": "LS-1697", "JiraStatus": "Blocked", "FEATURE_ID": "feature-merchant", "FEATURE_NAME": "Merchant experience",
             "CaseId": "ticket-8502", "SupportCaseStatus": "Closed", "IS_SYNTHETIC": True},
        ]

    def resource(self, rows, columns=None):
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=columns or module.COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        return {"type": "resource", "resource": {"mimeType": "text/csv", "text": output.getvalue()}}

    def response(self, rows=None, narrative="The contract, health and feature facts are synthetic demo scenarios."):
        return {"content": [{"type": "text", "text": narrative}, self.resource(self.rows if rows is None else rows)], "isError": False}

    def test_complete_combined_table_passes(self):
        result = module.evaluate_response(self.rows, self.response())
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["completeCombinedTables"], 1)

    def test_separate_correct_components_do_not_count_as_combined_answer(self):
        response = {"content": [
            {"type": "text", "text": "Here are two source datasets. The Snowflake facts are synthetic."},
            self.resource(self.rows, ["ACCOUNT_ID", "CONTRACT_ID", "ARR_USD", "CURRENCY", "RENEWAL_DATE", "OBSERVATION_DATE", "HEALTH_SCORE", "ISSUE_KEY", "FEATURE_ID", "FEATURE_NAME", "IS_SYNTHETIC"]),
            self.resource(self.rows, ["ACCOUNT_ID", "ISSUE_KEY", "JiraStatus", "CaseId", "SupportCaseStatus"]),
        ]}
        result = module.evaluate_response(self.rows, response)
        self.assertEqual(result["status"], "needs-review")
        self.assertEqual(result["completeCombinedTables"], 0)

    def test_wrong_values_cross_customer_case_and_duplicates_fail(self):
        variants = []
        for column, value in [("ARR_USD", "120000"), ("HEALTH_SCORE", "84"), ("OBSERVATION_DATE", "2026-11-03"),
                              ("ACCOUNT_ID", "another-customer"), ("CaseId", "unrelated-case"), ("FEATURE_NAME", "Other feature")]:
            changed = copy.deepcopy(self.rows)
            changed[0][column] = value
            variants.append(changed)
        variants.extend([self.rows[:1], self.rows + self.rows[:1]])
        for changed in variants:
            with self.subTest(rows=changed):
                self.assertFalse(module.evaluate_response(self.rows, self.response(changed))["exactRowsMatch"])

    def test_matching_table_does_not_hide_a_conflicting_combined_table(self):
        response = self.response()
        wrong = copy.deepcopy(self.rows)
        wrong[0]["ARR_USD"] = "99999"
        response["content"].append(self.resource(wrong))
        result = module.evaluate_response(self.rows, response)
        self.assertEqual(result["status"], "needs-review")
        self.assertTrue(result["conflictingCombinedTables"])

    def test_join_refusal_and_negated_synthetic_claim_do_not_pass(self):
        for text in ["I could not produce a combined table. The source facts are synthetic.",
                     "I cannot safely join these sources. They are synthetic.",
                     "These contract values are not synthetic.",
                     "These are non-synthetic contracts."]:
            with self.subTest(text=text):
                self.assertEqual(module.evaluate_response(self.rows, self.response(narrative=text))["status"], "needs-review")
        self.assertEqual(module.evaluate_response(self.rows, {"isError": True})["status"], "failed")

    def test_full_markdown_and_json_combined_answers_are_supported(self):
        markdown = "| " + " | ".join(module.COLUMNS) + " |\n| " + " | ".join(["---"] * len(module.COLUMNS)) + " |\n"
        markdown += "\n".join("| " + " | ".join(str(row[c]) for c in module.COLUMNS) + " |" for row in self.rows)
        for text in [markdown, "```json\n" + json.dumps(self.rows) + "\n```"]:
            result = module.evaluate_response(self.rows, {"content": [{"type": "text", "text": "Facts are synthetic.\n" + text}]})
            self.assertEqual(result["status"], "passed")

    def human_case(self):
        narrative = ("Ainsley Financial: synthetic ARR $60,000 USD; renewal 2027-05-03; latest health 85 on 2026-11-04.\n"
                     "| Jira issue | Feature | Jira status | Case | Case status |\n"
                     "| --- | --- | --- | --- | --- |\n"
                     "| CA-2495 | KYC and identity checks | To Do | ticket-8446 | Closed |\n"
                     "| LS-1697 | Merchant experience | Blocked | ticket-8502 | Closed |\n")
        return {"expected": self.rows, "agentResponse": {"content": [{"type": "text", "text": narrative}]}}

    def review(self):
        return {"reviewer": "Independent test reviewer", "summary": "Read the combined customer summary and both linked issue/case rows.",
                "checks": {name: {"passed": True, "evidence": "Verified in the combined narrative and issue table."} for name in module.REVIEW_CHECKS},
                "observedRows": [{column: row[column] for column in module.BUSINESS_COLUMNS} for row in self.rows]}

    def test_ordinary_human_table_requires_explicit_transcription_review(self):
        case = self.human_case()
        self.assertEqual(module.evaluate_response(case["expected"], case["agentResponse"])["status"], "needs-review")
        reviewed = module.review_business_answer(case, self.review())
        self.assertEqual(reviewed["status"], "passed-manual-review")
        self.assertTrue(reviewed["exactBusinessRowsMatch"])

    def test_manual_review_rejects_uncombined_response_and_inaccurate_transcription(self):
        case = self.human_case()
        for column, value in [("ARR_USD", "120000"), ("OBSERVATION_DATE", "2026-11-03"), ("SupportCaseStatus", "Working")]:
            review = self.review()
            review["observedRows"][0][column] = value
            with self.subTest(column=column), self.assertRaises(ValueError):
                module.review_business_answer(case, review)
        review = self.review()
        review["observedRows"].append(review["observedRows"][0])
        with self.assertRaises(ValueError):
            module.review_business_answer(case, review)
        review = self.review()
        review["checks"]["accountScopeConfirmed"]["passed"] = False
        with self.assertRaises(ValueError):
            module.review_business_answer(case, review)
        case["agentResponse"] = self.response(narrative="Correct separate components; the facts are synthetic.")
        with self.assertRaises(ValueError):
            module.review_business_answer(case, self.review())

    def test_review_cannot_override_verifier_status_or_method(self):
        review = self.review()
        review.update(status="passed", method="automatic", exactBusinessRowsMatch=False)
        result = module.review_business_answer(self.human_case(), review)
        self.assertEqual(result["status"], "passed-manual-review")
        self.assertEqual(result["method"], "independent-transcription-and-narrative-review")
        self.assertTrue(result["exactBusinessRowsMatch"])

    def case_sources(self):
        target = {"CUSTOMER_CONTRACTS": [], "CUSTOMER_HEALTH_DAILY": [], "PRODUCT_FEATURES": [], "FEATURE_DEMAND": []}
        engineering = {"jira_issues": [], "support_cases": [], "case_issues": []}
        for index, (name, status) in enumerate([("Ainsley Financial", "Closed"), ("Aardvark Customer", "Closed"), ("Different Customer", "Working")]):
            aid, issue, feature, case = (f"acct-{index}", f"EX-{index}", f"feature-{index}", f"case-{index}")
            target["CUSTOMER_CONTRACTS"].append({"ACCOUNT_NAME": name, "ACCOUNT_ID": aid, "CONTRACT_ID": f"contract-{index}", "ARR_USD": 10000 + index, "CURRENCY": "USD", "RENEWAL_DATE": "2027-01-01", "IS_SYNTHETIC": True})
            target["CUSTOMER_HEALTH_DAILY"].append({"ACCOUNT_ID": aid, "HEALTH_ID": f"health-{index}", "OBSERVATION_DATE": "2026-11-04", "HEALTH_SCORE": 85})
            target["PRODUCT_FEATURES"].append({"FEATURE_ID": feature, "FEATURE_NAME": f"Feature {index}"})
            target["FEATURE_DEMAND"].append({"ACCOUNT_ID": aid, "ISSUE_KEY": issue, "FEATURE_ID": feature})
            engineering["jira_issues"].append({"IssueKey": issue, "StatusGroup": "Open", "Status": "To Do"})
            engineering["support_cases"].append({"CaseId": case, "AccountId": aid, "Status": status})
            engineering["case_issues"].append({"CaseId": case, "IssueKey": issue})
        return target, engineering

    def test_cases_choose_different_status_customer_without_prompt_hints(self):
        target, engineering = self.case_sources()
        cases = module.ordinary_cases(target, engineering)
        self.assertEqual(cases[-1]["accountName"], "Different Customer")
        for case in cases:
            for forbidden in ["ACCOUNT_ID", "FEATURE_ID", "ISSUE_KEY", "CSV", "join", "reconcile", "10000", "85", "2026-11-04", "acct-"]:
                self.assertNotIn(forbidden, case["question"])

    def test_second_customer_skips_only_genuine_no_open_rows(self):
        target, engineering = self.case_sources()
        engineering["jira_issues"][1]["StatusGroup"] = "Closed"
        cases = module.ordinary_cases(target, engineering)
        self.assertEqual(cases[-1]["accountName"], "Different Customer")

    def test_second_customer_missing_health_is_not_hidden_by_selecting_another(self):
        target, engineering = self.case_sources()
        target["CUSTOMER_HEALTH_DAILY"] = [row for row in target["CUSTOMER_HEALTH_DAILY"] if row["ACCOUNT_ID"] != "acct-1"]
        with self.assertRaisesRegex(ValueError, "No independently observed health record"):
            module.ordinary_cases(target, engineering)

    def test_latest_health_uses_date_then_id_not_highest_score(self):
        target, engineering = self.case_sources()
        target["CUSTOMER_HEALTH_DAILY"] += [
            {"ACCOUNT_ID": "acct-0", "HEALTH_ID": "zzz-tie", "OBSERVATION_DATE": dt.date(2026, 11, 4), "HEALTH_SCORE": 79},
            {"ACCOUNT_ID": "acct-0", "HEALTH_ID": "zzzz-older", "OBSERVATION_DATE": "2026-11-03", "HEALTH_SCORE": 99},
        ]
        cases = module.ordinary_cases(target, engineering)
        self.assertEqual(cases[0]["expected"][0]["HEALTH_SCORE"], "79")
        self.assertEqual(cases[0]["expected"][0]["OBSERVATION_DATE"], "2026-11-04")


if __name__ == "__main__":
    unittest.main()
