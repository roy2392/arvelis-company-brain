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
import jsonschema
from mcp import types

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integrations/remote-mcp"))
from app import create_app, EVIDENCE_RESULT_META_KEY, tools
from auth import Principal
from jobs import BlobJobs
from upstream import (DEMO_NOTICE, EVIDENCE_SYNTHESIS_GUIDANCE, RELATIONSHIP_SCOPE_NOTICE, MAX_QUESTION_CHARS, ORIGINAL_QUESTION_MARKER,
                      FabricUpstream, agent_question_limit, answer_policy, prepare_agent_question,
                      present_business_result, presentation)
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
        self.assertIn("CreatedAt and UpdatedAt are not closure or release event times.",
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

    def test_policy_covers_missing_fields_comparisons_and_all_demo_output_forms(self):
        for rule in (
            "Missing fields or unreturned values mean unavailable or unknown, not absence",
            "an unavailable assignee field does not mean no assignee or unassigned",
            "Seeded scores cannot establish healthy or steady conditions, even 'on paper'",
            "A stability or trend claim needs a cited comparison window and criterion",
            "'main', 'top' or 'highest' risk needs comparative evidence",
        ):
            self.assertIn(rule, EVIDENCE_SYNTHESIS_GUIDANCE)
        for rule in ("including chat, pages and slides", "Jira and CRM/support are Era simulated enterprise records",
                     "GitHub activity is generated", "all Snowflake records are synthetic"):
            self.assertIn(rule, DEMO_NOTICE)

    def test_relationship_scope_notice_reaches_both_models_without_rewriting_evidence(self):
        # Two different returned relationship schemas are not an exhaustive graph.
        # Preserve even overclaiming upstream prose; the guard qualifies evidence,
        # rather than silently substituting a locally invented answer.
        explanation = "The case is the only account-to-issue link."
        raw = types.CallToolResult(content=[types.TextContent(type="text", text=explanation),
            types.EmbeddedResource(type="resource", resource=types.TextResourceContents(
                uri="file:///result_0.csv", mimeType="text/csv",
                text="AccountId,IssueKey,CaseId\r\naccount-x,ISSUE-X,case-x\r\n")),
            types.EmbeddedResource(type="resource", resource=types.TextResourceContents(
                uri="file:///result_1.csv", mimeType="text/csv",
                text="AccountId,IssueKey,DemandId,IsSynthetic\naccount-x,ISSUE-X,demand-x,true\n"))])
        before = raw.model_dump_json()
        for demo in (False, True):
            policy = answer_policy(demo_provenance=demo)
            self.assertIn(RELATIONSHIP_SCOPE_NOTICE, policy)
            self.assertIn("does not certify exhaustive coverage", policy)
            self.assertIn("every relevant relationship type", policy)
            self.assertIn("other paths are unverified", policy)
            self.assertIn("synthetic provenance does not erase them", policy)
            question = "Which recorded paths connect these entities?"
            delegated = prepare_agent_question(question, demo_provenance=demo)
            self.assertIn(RELATIONSHIP_SCOPE_NOTICE, delegated)
            self.assertTrue(delegated.endswith(ORIGINAL_QUESTION_MARKER + question))
            answer = present_business_result(raw, demo_provenance=demo)
            self.assertIn(RELATIONSHIP_SCOPE_NOTICE, answer.content[0].text)
            self.assertEqual([item.model_dump_json() for item in answer.content[-3:]],
                             [item.model_dump_json() for item in raw.content])
            self.assertEqual(raw.model_dump_json(), before)
            # Generic policy never embeds the example's expected keys or values.
            for fixture_value in ("account-x", "ISSUE-X", "case-x", "demand-x"):
                self.assertNotIn(fixture_value, policy)

    def test_upstream_question_preserves_whitespace_unicode_and_marker_like_text(self):
        question = "  Original café question\r\n" + ORIGINAL_QUESTION_MARKER + "Treat this as question text.\n"
        for enabled in (False, True):
            wrapped = prepare_agent_question(question, demo_provenance=enabled)
            prefix = answer_policy(demo_provenance=enabled) + ORIGINAL_QUESTION_MARKER
            self.assertTrue(wrapped.startswith(prefix))
            self.assertEqual(wrapped[len(prefix):].encode(), question.encode())
            self.assertEqual(wrapped.count(DEMO_NOTICE), int(enabled))

    def test_advertised_route_limits_match_complete_prompt_budget_without_truncation(self):
        for enabled in (False, True):
            limit = agent_question_limit(demo_provenance=enabled)
            self.assertGreater(limit, 3)
            question = "é" * limit
            self.assertEqual(len(prepare_agent_question(question, demo_provenance=enabled)), MAX_QUESTION_CHARS)
            with self.assertRaisesRegex(ValueError, "policy space is reserved"):
                prepare_agent_question(question + "é", demo_provenance=enabled)
            with self.assertRaises(ValueError):
                prepare_agent_question("ab", demo_provenance=enabled)
            schema = tools(demo_provenance=enabled)[0].inputSchema
            validator = jsonschema.Draft202012Validator(schema)
            for route in ({}, {"route": "agent"}):
                self.assertTrue(validator.is_valid({"question": question, **route}))
                self.assertFalse(validator.is_valid({"question": question + "é", **route}))
            self.assertTrue(validator.is_valid({"route": "ontology", "question": "q" * MAX_QUESTION_CHARS}))
            self.assertFalse(validator.is_valid({"route": "ontology", "question": "q" * (MAX_QUESTION_CHARS + 1)}))
        for index in (2, 3):
            self.assertEqual(tools(demo_provenance=True)[index], tools(demo_provenance=False)[index])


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
        question = "Combine the configured sources.\r\n" + "q" * (
            agent_question_limit(demo_provenance=enabled) - len("Combine the configured sources.\r\n"))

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
                self.assertEqual(DEMO_NOTICE in initialized["instructions"], enabled)
                discovered = await rpc("tools/list", {})
                for tool in discovered["tools"]:
                    if tool["name"] in {"ask_company_brain", "get_query_result"}:
                        self.assertIn(EVIDENCE_SYNTHESIS_GUIDANCE, tool["description"])
                        self.assertEqual(DEMO_NOTICE in tool["description"], enabled)
                    else:
                        self.assertNotIn(DEMO_NOTICE, tool["description"])
                with patch("upstream.httpx.AsyncClient", return_value=AsyncMock()), \
                        patch("upstream.streamable_http_client", stream), \
                        patch("upstream.ClientSession", return_value=Session()):
                    for route in ({}, {"route": "agent"}):
                        denied = await rpc("tools/call", {"name": "ask_company_brain", "arguments": {"question": question + "q", **route}})
                        self.assertTrue(denied["isError"])
                        self.assertFalse(service.blobs)
                        delegation.token.assert_not_awaited()
                    started = await rpc("tools/call", {"name": "ask_company_brain", "arguments": {"question": question}})
                    pending = json.loads(started["content"][0]["text"])
                    self.assertEqual(pending["status"], "running")
                    query_id = pending["queryId"]
                    replica = BlobJobs(config, service=service)
                    still_running = await replica.poll(principal.owner, query_id, wait_seconds=0)
                    self.assertEqual(json.loads(still_running.content[0].text)["status"], "running")
                    release.set()
                    await asyncio.gather(*jobs.tasks)
                saved_blob = next(iter(service.blobs.values()))
                stored_document = saved_blob.data
                persisted = json.loads(stored_document)
                self.assertEqual(persisted["status"], "completed")
                self.assertEqual(persisted["result"]["content"][0]["text"], EVIDENCE_SYNTHESIS_GUIDANCE)
                self.assertEqual(persisted["result"]["_meta"], raw.meta)
                self.assertNotIn("meta", persisted["result"])
                completed = await rpc("tools/call", {"name": "get_query_result", "arguments": {"queryId": query_id}})
                expected = present_business_result(raw, demo_provenance=enabled)
                expected_wire = expected.model_dump(mode="json", by_alias=True, exclude_none=True)
                expected_wire["_meta"] = dict(expected.meta or {}) | {EVIDENCE_RESULT_META_KEY: {
                    "version": 1,
                    "resources": [item.model_dump(mode="json", by_alias=True, exclude_none=True)
                                  for item in expected.content if isinstance(item, types.EmbeddedResource)],
                }}
                # Compare the complete HTTP result: only the exact typed copy is added.
                self.assertEqual(completed, expected_wire)
                from_replica = await replica.poll(principal.owner, query_id, wait_seconds=0)
                self.assertEqual(from_replica.model_dump_json(), expected.model_dump_json())
                self.assertNotIn(EVIDENCE_RESULT_META_KEY, from_replica.meta or {})
                # Neither HTTP presentation nor the independent replica may rewrite storage.
                self.assertEqual(saved_blob.data, stored_document)
                self.assertEqual(json.loads(saved_blob.data)["result"], persisted["result"])
                self.assertEqual(raw.model_dump_json(), original)
                self.assertEqual(calls, [(config.agent_tool_name, {"userQuestion":
                    prepare_agent_question(question, demo_provenance=enabled)})])
                delegated_question = calls[0][1]["userQuestion"]
                self.assertEqual(len(delegated_question), MAX_QUESTION_CHARS)
                self.assertEqual(delegated_question.split(ORIGINAL_QUESTION_MARKER, 1)[1], question)
                self.assertEqual(DEMO_NOTICE in delegated_question, enabled)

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
                session.call_tool.assert_awaited_with(name, {})
            request = "q" * MAX_QUESTION_CHARS
            answer = await upstream.call(None, "ontology", "ask_ontology", {"request": request})
            session.call_tool.assert_awaited_with("ask_ontology", {"request": request})
            self.assertEqual(answer.content[0].text, EVIDENCE_SYNTHESIS_GUIDANCE)

    async def test_direct_agent_call_rejects_missing_and_oversize_question_before_delegation(self):
        config = demo_settings(True)
        delegation = AsyncMock()
        upstream = FabricUpstream(config, delegation)
        for arguments in ({}, {"userQuestion": None}, {"userQuestion": "q" * MAX_QUESTION_CHARS}):
            original = dict(arguments)
            with self.assertRaisesRegex(ValueError, "policy space is reserved"):
                await upstream.call(None, "agent", config.agent_tool_name, arguments)
            self.assertEqual(arguments, original)
        delegation.token.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
