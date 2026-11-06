"""Exercise job behavior locally; no Microsoft or Claude calls are made."""
import asyncio
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("arvelis_bridge", ROOT / "integrations/claude-fabric-mcp/server.py")
bridge = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bridge)


def payload(result):
    return json.loads(result.content[0].text)


class BridgeProvenanceTests(unittest.TestCase):
    def test_notice_is_bound_to_the_explicit_demo_target(self):
        self.assertTrue(bridge.demo_provenance_enabled())
        for variable in ("TENANT", "WORKSPACE", "AGENT"):
            with self.subTest(variable=variable), patch.object(bridge, variable, "different-target"):
                self.assertFalse(bridge.demo_provenance_enabled())

    def test_missing_or_different_source_profile_does_not_label_data_synthetic(self):
        config = dict(bridge.CONFIG)
        config.pop("response_provenance")
        with patch.object(bridge, "CONFIG", config):
            self.assertFalse(bridge.demo_provenance_enabled())
        config = dict(bridge.CONFIG, snowflake_landing_lakehouse_id="different-landing")
        with patch.object(bridge, "CONFIG", config):
            self.assertFalse(bridge.demo_provenance_enabled())


class BridgeJobTests(unittest.IsolatedAsyncioTestCase):
    async def test_repeated_question_reuses_running_job_and_returns_result(self):
        jobs = bridge.QueryJobs()
        release = asyncio.Event()
        calls = 0
        async def execute():
            nonlocal calls
            calls += 1
            await release.wait()
            return bridge.text_result({"answer": "verified test result"})
        first = payload(await jobs.start("same query", execute))
        second = payload(await jobs.start("same query", execute))
        self.assertEqual(first["queryId"], second["queryId"])
        release.set()
        result = await jobs.poll(first["queryId"], wait_seconds=1)
        self.assertEqual(payload(result)["answer"], "verified test result")
        self.assertEqual(calls, 1)

    async def test_failure_returns_error_type_without_exception_details(self):
        jobs = bridge.QueryJobs()
        async def fail():
            raise RuntimeError("sensitive detail must not escape")
        first = await jobs.start("failure", fail)
        if payload(first).get("status") == "running":
            first = await jobs.poll(payload(first)["queryId"], wait_seconds=1)
        self.assertTrue(first.isError)
        self.assertEqual(payload(first)["errorType"], "RuntimeError")
        self.assertNotIn("sensitive detail", first.model_dump_json())

    async def test_unknown_job_is_an_explicit_error(self):
        result = await bridge.QueryJobs().poll("missing", wait_seconds=0)
        self.assertTrue(result.isError)
        self.assertIn("Unknown query ID", payload(result)["error"])


if __name__ == "__main__":
    unittest.main()
