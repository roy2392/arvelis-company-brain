"""Presentation proof is separate from business accuracy and raw service output."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import evaluate_company_brain_presentation as check

SPEC = importlib.util.spec_from_file_location("delivery_test_runner", ROOT / "scripts/test_company_brain_delivery.py")
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


NOTICE = (
    "Demo-data notice: All Snowflake data in this Company Brain is synthetic: contract values "
    "(including ARR and renewal dates), customer health observations, retention signals, "
    "the product feature catalog, issue-to-feature links, and customer feature-demand records. "
    "Jira issues and support cases are dated ingested snapshots, not a live status feed. "
    "Synthetic records do not establish actual customer requests, churn predictions, roadmap "
    "commitments, production fixes, or deployments."
)


class PresentationEvaluationTests(unittest.TestCase):
    def response(self, text=None, uri="file:///result_0.csv", mime="text/csv"):
        return {"isError": False, "content": [
            {"type": "text", "text": (NOTICE + "\n\nSource: `result_0.csv`.") if text is None else text},
            {"type": "resource", "resource": {"uri": uri, "mimeType": mime, "text": "IssueKey,Status\nEX-1,Open\n"}},
        ]}

    def test_full_domain_notice_and_actual_filename_pass(self):
        result = check.evaluate_presentation(self.response())
        self.assertEqual(result["status"], "passed")
        self.assertEqual(len(result["disclosure"]["disclosureEvidence"][0]["coveredDomains"]), 6)

    def test_partial_labels_and_domains_outside_notice_do_not_pass(self):
        partial = "Snowflake contract values, ARR, renewal and health are synthetic. Jira issues and support cases are snapshots."
        self.assertEqual(check.disclosure_check(self.response(partial))["status"], "failed")
        for phrase in ("the product feature catalog, ", "issue-to-feature links, ", "retention signals, ", "and customer feature-demand records"):
            with self.subTest(phrase=phrase):
                text = NOTICE.replace(phrase, "") + "\n\n" + phrase
                self.assertFalse(check.disclosure_check(self.response(text))["completeSnowflakeDisclosure"])

    def test_domain_list_near_partial_or_exception_label_does_not_pass(self):
        for text in (
            NOTICE.replace("All Snowflake data in this Company Brain is synthetic:", "Snowflake data domains:").replace(
                "Jira issues", "Only health observations are synthetic. Jira issues"),
            NOTICE.replace("customer feature-demand records.", "customer feature-demand records, except feature demand."),
        ):
            with self.subTest(text=text):
                self.assertFalse(check.disclosure_check(self.response(text))["completeSnowflakeDisclosure"])

    def test_negative_synthetic_and_false_engineering_labels_fail(self):
        for statement in (
            "These contract values are not synthetic.",
            "The product feature catalog is non-synthetic.",
            "IS_SYNTHETIC=false.",
            "Jira issues and support cases are synthetic.",
            "All data are synthetic.",
        ):
            with self.subTest(statement=statement):
                self.assertEqual(check.disclosure_check(self.response(NOTICE + "\n\n" + statement))["status"], "failed")

    def test_snapshot_distinction_is_explicit(self):
        text = NOTICE.replace("Jira issues and support cases are dated ingested snapshots, not a live status feed. ", "")
        self.assertFalse(check.disclosure_check(self.response(text))["engineeringSnapshotDistinction"])

    def test_synthetic_demand_linking_jira_is_not_a_false_jira_label(self):
        text = NOTICE + "\n\nFeature-demand record demo-demand-MD-3 links the account to Jira issue MD-3; it was requested on 2026-11-04 and is synthetic."
        result = check.disclosure_check(self.response(text))
        self.assertEqual(result["status"], "passed")
        self.assertFalse(result["falseEngineeringSyntheticLabel"])

    def test_wrong_or_unknown_filename_cannot_pass_with_correct_resources(self):
        for reference in ("result_0.json", "result_9.csv", "[download](file:///result_9.csv)"):
            with self.subTest(reference=reference):
                result = check.filename_check(self.response(NOTICE + "\n\nSource: " + reference))
                self.assertEqual(result["status"], "failed")
                self.assertTrue(result["unknownReferences"])

    def test_real_json_resource_remains_valid_even_with_same_stem_csv(self):
        value = self.response(NOTICE + "\n\nFiles `result_0.json` and `result_0.csv`.")
        value["content"].append({"type": "resource", "resource": {"uri": "file:///result_0.json", "mimeType": "application/json", "text": "{}"}})
        self.assertEqual(check.filename_check(value)["status"], "passed")

    def test_ambiguous_basename_fails_but_exact_resource_uri_passes(self):
        value = self.response(uri="file:///first/result_0.csv")
        other = copy.deepcopy(value["content"][1])
        other["resource"]["uri"] = "file:///second/result_0.csv"
        value["content"].append(other)
        self.assertEqual(check.filename_check(value)["status"], "failed")
        value["content"][0]["text"] = NOTICE + "\n\n[Source](file:///first/result_0.csv)"
        self.assertEqual(check.filename_check(value)["status"], "passed")

    def test_uri_encoded_names_and_inline_code_spaces_are_checked(self):
        value = self.response(NOTICE + "\n\n`customer result.csv` and [data](file:///customer%20result.csv)",
                              uri="file:///customer%20result.csv")
        self.assertEqual(check.filename_check(value)["status"], "passed")
        value["content"][0]["text"] += " [wrong path](file:///another/customer%20result.csv)"
        self.assertEqual(check.filename_check(value)["status"], "failed")

    def test_resource_links_supply_actual_filenames(self):
        value = self.response()
        value["content"][1] = {"type": "resource_link", "uri": "file:///result_0.csv", "name": "Actual CSV", "mimeType": "text/csv"}
        self.assertEqual(check.filename_check(value)["status"], "passed")

    def test_raw_upstream_failure_is_retained_when_delivery_passes(self):
        raw = self.response("Contract facts are synthetic. Source result_0.json.")
        delivered = self.response()
        result = check.evaluate_delivery(raw, delivered)
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["upstreamPresentation"]["status"], "failed")
        self.assertEqual(result["deliveredPresentation"]["status"], "passed")
        self.assertNotEqual(result["upstreamSha256"], result["deliveredSha256"])
        self.assertFalse(result["businessFactsVerified"])

    def test_resource_bytes_and_structured_business_payload_are_preserved(self):
        raw = self.response("Source result_0.json.")
        delivered = self.response()
        delivered["content"][1]["resource"]["text"] += "EX-2,Closed\n"
        self.assertFalse(check.evaluate_delivery(raw, delivered)["resourcePayloadsPreserved"])
        raw["structuredContent"] = {"ARR": 100}
        delivered = self.response()
        delivered["structuredContent"] = {"ARR": 200}
        self.assertFalse(check.evaluate_delivery(raw, delivered)["payloadOutsideNarrativePreserved"])

    def test_metadata_success_claim_cannot_override_bad_presentation(self):
        raw = self.response("Wrong source result_0.json.")
        delivered = copy.deepcopy(raw)
        delivered["_meta"] = {"presentation": {"status": "passed"}}
        self.assertEqual(check.evaluate_delivery(raw, delivered)["status"], "failed")
        delivered["isError"] = True
        self.assertEqual(check.evaluate_presentation(delivered)["status"], "failed")

    def test_metadata_drift_fails_even_when_presentation_is_correct(self):
        raw, delivered = self.response(), self.response()
        raw["_meta"] = {"request": {"id": "original"}}
        delivered["_meta"] = {"request": {"id": "modified"}}
        result = check.evaluate_delivery(raw, delivered)
        self.assertEqual(result["status"], "failed")
        self.assertFalse(result["payloadOutsideNarrativePreserved"])

    def test_previous_live_answers_do_not_falsely_pass_presentation(self):
        path = ROOT / "evidence/2026-11-06/join-repair-e2e/ordinary-questions-final.json"
        for case in json.loads(path.read_text())["cases"]:
            with self.subTest(case=case["caseId"]):
                result = check.evaluate_presentation(case["agentResponse"])
                self.assertEqual(result["status"], "failed")
                self.assertTrue(result["filenames"]["unknownReferences"])

    def test_capture_retains_raw_and_delivery_and_never_overwrites(self):
        raw, delivered = self.response("Source result_0.json."), self.response()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "capture.json"
            observer = runner.capture_observer(path)
            observer(raw, delivered)
            recorded = json.loads(path.read_text())
            self.assertEqual(recorded["upstreamResponse"], runner.result_dict(raw))
            self.assertEqual(recorded["observerDeliveredResponse"], runner.result_dict(delivered))
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                observer(delivered, raw)
            self.assertEqual(json.loads(path.read_text()), recorded)


if __name__ == "__main__":
    unittest.main()
