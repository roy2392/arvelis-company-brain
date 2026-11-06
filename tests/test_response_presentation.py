"""Resource-backed presentation repairs must not rewrite evidence or business data."""
import copy
import importlib.util
import json
from pathlib import Path
import unittest

from mcp import types

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("arvelis_presentation", ROOT / "integrations/claude-fabric-mcp/presentation.py")
presentation = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(presentation)


def resource(uri="file:///result_0.csv", mime="text/csv", text="ACCOUNT_ID,ARR_USD\r\nacct-test,60000\r\n"):
    return types.EmbeddedResource(type="resource", resource=types.TextResourceContents(uri=uri, mimeType=mime, text=text))


def response(text, resources=None, **kwargs):
    return types.CallToolResult(content=[types.TextContent(type="text", text=text), *(resources if resources is not None else [resource()])], **kwargs)


def presented_text(raw, enabled=False):
    return "\n".join(item.text for item in presentation.present_agent_result(raw, policy_enabled=enabled).content if item.type == "text")


class ResponsePresentationTests(unittest.TestCase):
    def test_inline_bare_relative_and_file_link_references_follow_actual_csv(self):
        original = response('See `result_0.json`, result_0.json. [result_0.json](result_0.json), [download](<file:///result_0.json> "title"), and [local](./result_0.json).')
        text = presented_text(original)
        self.assertEqual(text, 'See `result_0.csv`, result_0.csv. [result_0.csv](result_0.csv), [download](<file:///result_0.csv> "title"), and [local](./result_0.csv).')

    def test_notice_is_exact_complete_idempotent_and_profile_gated(self):
        raw = response("Correct business answer.")
        output = presentation.present_agent_result(raw, policy_enabled=True)
        self.assertEqual(output.content[0].text, presentation.SYNTHETIC_DATA_NOTICE)
        self.assertIn("the product feature catalog", output.content[0].text)
        self.assertIn("customer feature-demand records", output.content[0].text)
        self.assertEqual(output, presentation.present_agent_result(output, policy_enabled=True))
        self.assertNotIn(presentation.SYNTHETIC_DATA_NOTICE, presented_text(raw, enabled=False))
        self.assertEqual(presented_text(response("result_0.json"), enabled=False), "result_0.csv")

    def test_error_and_empty_results_receive_no_success_presentation(self):
        for raw in (response("result_0.json", isError=True), types.CallToolResult(content=[]), response("  ", [])):
            self.assertEqual(raw, presentation.present_agent_result(raw, policy_enabled=True))

    def test_resources_metadata_structured_content_and_business_values_are_preserved(self):
        raw = response("ARR: 60,000 USD; feature: KYC; case ticket-1 Closed. Source `result_0.json`.",
                       structuredContent={"filename": "result_0.json", "ARR_USD": 60000}, _meta={"trace": "original"})
        raw.content[0].meta = {"textMetadata": "unchanged"}
        raw.content[1].meta = {"resourceMetadata": "unchanged"}
        baseline = copy.deepcopy(raw.model_dump(mode="json"))
        output = presentation.present_agent_result(raw, policy_enabled=True)
        self.assertEqual(raw.model_dump(mode="json"), baseline)
        self.assertEqual(output.meta, raw.meta)
        self.assertEqual(output.structuredContent, raw.structuredContent)
        self.assertEqual(output.content[1].meta, raw.content[0].meta)
        self.assertEqual(output.content[2], raw.content[1])
        self.assertEqual(output.content[1].text, raw.content[0].text.replace("`result_0.json`", "`result_0.csv`"))

    def test_fenced_indented_executable_inline_and_json_data_are_opaque(self):
        text = 'Source `result_0.json`.\n```python\nprint("result_0.json")\n```\n~~~json\n{"file":"result_0.json"}\n~~~\n    result_0.json\nCode `open("result_0.json")`; filename ``result_0.json``.\n'
        expected = text.replace('Source `result_0.json`', 'Source `result_0.csv`').replace('filename ``result_0.json``', 'filename ``result_0.csv``')
        self.assertEqual(presented_text(response(text)), expected)
        data = '{"file":"result_0.json","ARR_USD":60000}'
        self.assertEqual(presented_text(response(data)), data)
        unmatched = 'Source result_0.json\n````\nresult_0.json\n```\nresult_0.json'
        self.assertEqual(presented_text(response(unmatched)), unmatched.replace('Source result_0.json', 'Source result_0.csv'))

    def test_external_urls_markdown_links_paths_and_longer_names_are_preserved(self):
        text = ('https://example.test/result_0.json?download=result_0.json '
                '[result_0.json](https://example.test/result_0.json) '
                '[result_0.json](https://example.test/a(b)/result_0.json "title") '
                '[result_0.json](../result_0.json) '
                '/tmp/result_0.json C:\\temp\\result_0.json ../result_0.json '
                'result_0.json.exe prefix-result_0.json result_0.json_suffix '
                'result_0.json?query=value')
        # A bare query-bearing path is also not an exact artifact reference.
        self.assertEqual(presented_text(response(text)), text)

    def test_plain_csv_and_tsv_data_cells_are_opaque(self):
        tables = (
            "name,file\nfoo,result_0.json\n",
            "name\tfile\r\nfoo\tresult_0.json\r\n",
            '"name","file"\r\n"foo, bar","result_0.json"\r\n',
            'name,file\n"foo\nbar",result_0.json\n',
            "\ufeffname,file\r\nfoo,result_0.json\r\nbar,result_0.json\r\n",
        )
        for table in tables:
            with self.subTest(table=table):
                self.assertEqual(presented_text(response(table)), table)
                output = presentation.present_agent_result(response(table), policy_enabled=True)
                self.assertEqual(output.content[1].text, table)

    def test_commas_and_inconsistent_rows_do_not_turn_narrative_into_data(self):
        examples = (
            "For Ainsley, use result_0.json.\nThe figures are synthetic, not production facts.\n",
            "name,file\nThe source is result_0.json.\n",
            "See result_0.json, with the source detail.\n",
        )
        for text in examples:
            with self.subTest(text=text):
                self.assertEqual(presented_text(response(text)), text.replace("result_0.json", "result_0.csv"))

    def test_unknown_and_real_json_references_are_not_rewritten(self):
        self.assertEqual(presented_text(response("result_9.json; schema.json; result_0.json", [])), "result_9.json; schema.json; result_0.json")
        raw = response("result_0.json", [resource(), resource("file:///result_0.json", "application/json", '{"x":1}')])
        self.assertEqual(presented_text(raw), "result_0.json")

    def test_duplicate_stems_conflicting_payloads_or_obscure_uris_are_ambiguous(self):
        variants = [
            [resource(), resource("file:///other/result_0.csv")],
            [resource(), resource(text="different payload")],
            [resource(), resource("https://example.test/result_0.csv")],
            [resource("file:///result_0.csv?token=example")],
            [resource("file:///result_0.csv#fragment")],
            [resource("file://host/result_0.csv")],
            [resource("file:///%72esult_0.csv")],
            [resource(), resource("file:///%72esult_0.csv")],
            [resource(mime="application/json")],
            [resource(), resource("file:///result_0.parquet", "application/octet-stream")],
        ]
        for resources in variants:
            with self.subTest(resources=resources):
                self.assertEqual(presented_text(response("result_0.json", resources)), "result_0.json")

    def test_identical_duplicates_and_matching_resource_link_are_unambiguous(self):
        link = types.ResourceLink(type="resource_link", name="result_0.csv", uri="file:///result_0.csv", mimeType="text/csv")
        raw = response("result_0.json", [resource(), resource(), link])
        self.assertEqual(presented_text(raw), "result_0.csv")

    def test_historical_live_responses_fix_references_without_altering_sources(self):
        evidence = json.loads((ROOT / "evidence/2026-11-06/join-repair-e2e/ordinary-questions-final.json").read_text())
        for case in evidence["cases"]:
            with self.subTest(case=case["caseId"]):
                raw = types.CallToolResult.model_validate(case["agentResponse"])
                output = presentation.present_agent_result(raw, policy_enabled=True)
                self.assertEqual([c for c in output.content if c.type != "text"], [c for c in raw.content if c.type != "text"])
                self.assertNotRegex("\n".join(c.text for c in output.content if c.type == "text"), r"result_\d+\.json")
                self.assertEqual(output.content[0].text, presentation.SYNTHETIC_DATA_NOTICE)
                for item in raw.content:
                    if item.type == "resource":
                        self.assertIn(str(item.resource.uri).rsplit("/", 1)[-1], "\n".join(c.text for c in output.content if c.type == "text"))


if __name__ == "__main__":
    unittest.main()
