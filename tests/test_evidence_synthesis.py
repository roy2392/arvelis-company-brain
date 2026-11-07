"""Evidence guidance survives the actual upstream, job and MCP polling boundaries.

These are deterministic response-contract checks, not a test of an LLM's future
wording. No cloud, Fabric or model calls are made.
"""
import asyncio
from contextlib import asynccontextmanager
import json
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from mcp import types

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integrations/remote-mcp"))
from app import create_app
from auth import Principal
from jobs import BlobJobs
from upstream import DEMO_NOTICE, EVIDENCE_SYNTHESIS_GUIDANCE, FabricUpstream, present_business_result, presentation
from test_remote_mcp import CLIENT, OTHER, TENANT, USER, MemoryBlobService, settings


def demo_settings(enabled):
    config = {"tenant_id": TENANT, "workspace_id": TENANT, "agent_id": CLIENT,
              "snowflake_landing_lakehouse_id": OTHER}
    if enabled:
        config["response_provenance"] = {"profile": "arvelis-synthetic-snowflake-v1", **config}
    return settings(config=config)


def business_result():
    return types.CallToolResult(content=[
        types.TextContent(type="text", text="Issue DEMO-42 is Blocked. Fix and release status unknown.\r\n"
                          "Case ticket-7 is Closed. ARR 60,000 USD; dated evidence only. Café.\n",
                          _meta={"origin": "retained"}),
        types.EmbeddedResource(type="resource", resource=types.TextResourceContents(
            uri="file:///result_0.csv", mimeType="text/csv",
            text="issue,status,filename\r\nDEMO-42,Blocked,result_0.json\r\n"),
            _meta={"source": "retained"}),
    ], structuredContent={"status": "Blocked", "release": None, "filename": "result_0.json"},
        _meta={"evidence": "retained"})


class EvidenceSynthesisTests(unittest.TestCase):
    def test_adds_leading_guidance_without_rewriting_original_evidence(self):
        raw = business_result()
        original = raw.model_dump_json()
        answer = present_business_result(raw, demo_provenance=True)
        self.assertEqual(answer.content[0].text, EVIDENCE_SYNTHESIS_GUIDANCE)
        self.assertIn("Keep timestamp field meanings: CreatedAt and UpdatedAt are not closure or release event times.",
                      answer.content[0].text)
        self.assertEqual(answer.content[1].text, DEMO_NOTICE)
        self.assertEqual(answer.content[2].text, presentation.SYNTHETIC_DATA_NOTICE)
        self.assertEqual([v.model_dump_json() for v in answer.content[3:]],
                         [v.model_dump_json() for v in raw.content])
        self.assertEqual(answer.structuredContent, raw.structuredContent)
        self.assertEqual(answer.meta, raw.meta)
        self.assertEqual(raw.model_dump_json(), original)
        # The copy, including nested source metadata, must remain independent.
        answer.structuredContent["status"] = "changed by test"
        answer.content[-1].resource.text = "changed by test"
        self.assertEqual(raw.model_dump_json(), original)

    def test_structured_only_business_result_gets_guidance(self):
        raw = types.CallToolResult(content=[], structuredContent={"release": None, "rows": []})
        for enabled in (False, True):
            answer = present_business_result(raw, demo_provenance=enabled)
            self.assertEqual(answer.content[0].text, EVIDENCE_SYNTHESIS_GUIDANCE)
            self.assertEqual(answer.structuredContent, raw.structuredContent)
            self.assertEqual(raw.content, [])

    def test_repeated_presentation_is_idempotent_for_each_profile(self):
        for enabled in (False, True):
            once = present_business_result(business_result(), demo_provenance=enabled)
            twice = present_business_result(once, demo_provenance=enabled)
            self.assertEqual(twice.model_dump_json(), once.model_dump_json())
            self.assertEqual(sum(item.type == "text" and item.text == EVIDENCE_SYNTHESIS_GUIDANCE
                                 for item in twice.content), 1)

    def test_errors_and_empty_results_remain_byte_equivalent(self):
        error = business_result()
        error.isError = True
        for raw in (error, types.CallToolResult(content=[]),
                    types.CallToolResult(content=[], structuredContent={}),
                    types.CallToolResult(content=[types.TextContent(type="text", text=" \r\n\t")])):
            for enabled in (False, True):
                self.assertEqual(present_business_result(raw, demo_provenance=enabled).model_dump_json(),
                                 raw.model_dump_json())

    def test_demo_off_keeps_generic_caution_without_asserting_demo_sources(self):
        answer = present_business_result(business_result(), demo_provenance=False)
        self.assertEqual(answer.content[0].text, EVIDENCE_SYNTHESIS_GUIDANCE)
        text = "\n".join(item.text for item in answer.content if item.type == "text")
        for assertion in (DEMO_NOTICE, presentation.SYNTHETIC_DATA_NOTICE, "Era's", "Arvelis reference"):
            self.assertNotIn(assertion, text)
        self.assertEqual(answer.content[1:], business_result().content)

    def test_existing_proven_filename_repair_still_applies_without_demo(self):
        raw = business_result()
        raw.content[0].text = "See `result_0.json`."
        answer = present_business_result(raw, demo_provenance=False)
        self.assertEqual(answer.content[1].text, "See `result_0.csv`.")
        self.assertEqual(answer.content[2], raw.content[1])
        self.assertEqual(answer.structuredContent, raw.structuredContent)
        self.assertEqual(raw.content[0].text, "See `result_0.json`.")


class EvidenceSynthesisTransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_upstream_to_persisted_cross_replica_poll_and_discovery(self):
        for enabled in (False, True):
            with self.subTest(demo_provenance=enabled):
                await self.check_transport(enabled)

    async def check_transport(self, enabled):
        config = demo_settings(enabled)
        self.assertIs(config.demo_provenance, enabled)
        raw = business_result()
        original = raw.model_dump_json()
        release = asyncio.Event()
        calls = []

        @asynccontextmanager
        async def stream(*args, **kwargs):
            yield None, None, None

        class Session:
            async def __aenter__(self): return self
            async def __aexit__(self, *_): pass
            async def initialize(self): pass
            async def call_tool(self, name, arguments):
                calls.append((name, arguments))
                await release.wait()
                return raw

        service = MemoryBlobService()
        jobs = BlobJobs(config, service=service)
        principal = Principal(TENANT, USER, CLIENT, "offline test token", int(time.time()) + 600)
        verifier = AsyncMock()
        verifier.verify.return_value = principal
        delegation = AsyncMock()
        delegation.token.return_value = "offline delegated token"
        upstream = FabricUpstream(config, delegation)
        app = create_app(config, verifier=verifier, jobs=jobs, upstream=upstream)
        # Instantiate the ASGI client before replacing only the outbound client.
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://brain.example.com") as client:
            async def rpc(method, params):
                response = await client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
                    headers={"Authorization": "Bearer offline test token", "Accept": "application/json, text/event-stream",
                             "MCP-Protocol-Version": "2025-11-25"})
                self.assertEqual(response.status_code, 200, response.text)
                body = response.json()
                self.assertNotIn("error", body)
                return body["result"]

            async with app.router.lifespan_context(app):
                initialized = await rpc("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                    "clientInfo": {"name": "evidence-test", "version": "1"}})
                self.assertIn(EVIDENCE_SYNTHESIS_GUIDANCE, initialized["instructions"])
                discovered = await rpc("tools/list", {})
                for tool in discovered["tools"]:
                    if tool["name"] in {"ask_company_brain", "get_query_result"}:
                        self.assertIn(EVIDENCE_SYNTHESIS_GUIDANCE, tool["description"])
                    self.assertNotIn("Era's", tool["description"])
                with patch("upstream.httpx.AsyncClient", return_value=AsyncMock()), \
                        patch("upstream.streamable_http_client", stream), \
                        patch("upstream.ClientSession", return_value=Session()):
                    started = await rpc("tools/call", {"name": "ask_company_brain", "arguments": {"question": "Combine the configured sources"}})
                    pending = json.loads(started["content"][0]["text"])
                    self.assertEqual(pending["status"], "running")
                    query_id = pending["queryId"]
                    replica = BlobJobs(config, service=service)
                    still_running = await replica.poll(principal.owner, query_id, wait_seconds=0)
                    self.assertEqual(json.loads(still_running.content[0].text)["status"], "running")
                    release.set()
                    await asyncio.gather(*jobs.tasks)
                persisted = json.loads(next(iter(service.blobs.values())).data)
                self.assertEqual(persisted["status"], "completed")
                self.assertEqual(persisted["result"]["content"][0]["text"], EVIDENCE_SYNTHESIS_GUIDANCE)
                self.assertEqual(persisted["result"]["_meta"], raw.meta)
                self.assertNotIn("meta", persisted["result"])
                completed = await rpc("tools/call", {"name": "get_query_result", "arguments": {"queryId": query_id}})
                saved = types.CallToolResult.model_validate(completed)
                expected = present_business_result(raw, demo_provenance=enabled)
                self.assertEqual(saved.model_dump_json(), expected.model_dump_json())
                from_replica = await replica.poll(principal.owner, query_id, wait_seconds=0)
                self.assertEqual(from_replica.model_dump_json(), expected.model_dump_json())
                self.assertEqual(raw.model_dump_json(), original)
                self.assertEqual(calls, [(config.agent_tool_name, {"userQuestion": "Combine the configured sources"})])

    async def test_old_persisted_result_remains_readable_without_rewriting_it(self):
        service = MemoryBlobService()
        jobs = BlobJobs(demo_settings(False), service=service)
        principal = Principal(TENANT, USER, CLIENT, "offline test token", int(time.time()) + 600)
        query_id = "a" * 32
        raw = business_result()
        blob = jobs.blob(principal.owner, query_id)
        blob.data = json.dumps({"status": "completed", "queryId": query_id,
            "createdAt": time.time(), "expiresAt": time.time() + 600,
            "result": raw.model_dump(mode="json")})
        original_document = blob.data
        loaded = await jobs.poll(principal.owner, query_id, wait_seconds=0)
        self.assertFalse(loaded.isError)
        self.assertEqual(loaded.content[0].text, raw.content[0].text)
        self.assertEqual(loaded.structuredContent, raw.structuredContent)
        self.assertEqual(loaded.model_extra["meta"], raw.meta)
        self.assertEqual(blob.data, original_document)

    async def test_ontology_metadata_unchanged_but_ontology_business_answer_wrapped(self):
        config = demo_settings(True)
        raw = business_result()
        delegation = AsyncMock()
        delegation.token.return_value = "offline delegated token"
        upstream = FabricUpstream(config, delegation)

        @asynccontextmanager
        async def stream(*args, **kwargs):
            yield None, None, None

        session = AsyncMock()
        session.__aenter__.return_value = session
        session.call_tool.return_value = raw
        with patch("upstream.httpx.AsyncClient", return_value=AsyncMock()), \
                patch("upstream.streamable_http_client", stream), \
                patch("upstream.ClientSession", return_value=session):
            for name in ("list_ontology_entities", "list_ontology_rules"):
                answer = await upstream.call(None, "ontology", name, {})
                self.assertEqual(answer.model_dump_json(), raw.model_dump_json())
            answer = await upstream.call(None, "ontology", "ask_ontology", {"request": "Explain the recorded links"})
            self.assertEqual(answer.content[0].text, EVIDENCE_SYNTHESIS_GUIDANCE)


if __name__ == "__main__":
    unittest.main()
