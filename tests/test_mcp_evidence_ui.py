"""Offline HTTP contract checks for the passive MCP source-evidence view."""
import asyncio
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

import httpx
from mcp import types

REMOTE = Path(__file__).resolve().parents[1] / "integrations/remote-mcp"
sys.path.insert(0, str(REMOTE))
from app import create_app, EVIDENCE_RESULT_META_KEY, EVIDENCE_UI_MIME, EVIDENCE_UI_URI, with_evidence_resources
from jobs import result
from settings import Settings

TENANT = "11111111-1111-4111-8111-111111111111"
BACKEND = "22222222-2222-4222-8222-222222222222"
CLIENT = "33333333-3333-4333-8333-333333333333"
LANDING = "44444444-4444-4444-8444-444444444444"
QUERY = "a" * 32
OFFLINE_CREDENTIAL = "-".join(("offline", "fixture", "not", "a", "credential"))
PROFILE_TOKEN = "__COMPANY_BRAIN_DEMO_PROFILE__"
STATIC_HTML = ('<!doctype html><html><head><meta name="company-brain-demo-profile" '
               'content="' + PROFILE_TOKEN + '"></head><body>Source evidence</body></html>')


def configuration(*, demo=False):
    config = {"tenant_id": TENANT, "workspace_id": TENANT, "agent_id": CLIENT,
              "snowflake_landing_lakehouse_id": LANDING}
    if demo:
        config["response_provenance"] = config | {"profile": "arvelis-synthetic-snowflake-v1"}
    return Settings(tenant_id=TENANT, client_id=BACKEND,
        client_secret=OFFLINE_CREDENTIAL,
        allowed_client_ids=frozenset({CLIENT}), public_url="https://brain.example.com/mcp",
        storage_account_url="https://testonly.blob.core.windows.net", storage_container="mcp-jobs",
        workspace_id=TENANT, ontology_id=BACKEND, agent_id=CLIENT,
        agent_tool_name="DataAgent_Test", config=config)


class EvidenceUIContractTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temporary = TemporaryDirectory()
        self.asset = Path(self.temporary.name) / "evidence.html"
        self.asset.write_text(STATIC_HTML, encoding="utf-8")
        self.asset_reader = Mock(wraps=self.asset)
        self.asset_patch = patch("app.EVIDENCE_UI_PATH", self.asset_reader)
        self.asset_patch.start()
        self.config = configuration()
        self.principal = SimpleNamespace(owner="owner-only-offline-marker")
        self.bearer = "-".join(("offline", "http", "fixture"))
        self.verifier = SimpleNamespace(verify=AsyncMock(side_effect=lambda value:
            self.principal if value == self.bearer else None))
        self.jobs = SimpleNamespace(open=AsyncMock(), close=AsyncMock(),
            poll=AsyncMock(return_value=result({"status": "running", "queryId": QUERY})),
            start=AsyncMock(), check_ready=AsyncMock(return_value=True))
        self.upstream = SimpleNamespace(call=AsyncMock())
        self.app = create_app(self.config, verifier=self.verifier, jobs=self.jobs, upstream=self.upstream)
        self.started, self.stop = asyncio.Event(), asyncio.Event()

        async def lifetime():
            async with self.app.router.lifespan_context(self.app):
                self.started.set()
                await self.stop.wait()

        self.life_task = asyncio.create_task(lifetime())
        await self.started.wait()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),
                                       base_url="https://brain.example.com")

    async def asyncTearDown(self):
        await self.client.aclose()
        self.stop.set()
        await self.life_task
        self.asset_patch.stop()
        self.temporary.cleanup()

    async def rpc(self, method, params=None, *, authenticated=True):
        headers = {"Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-11-25"}
        if authenticated:
            headers["Authorization"] = "Bearer " + self.bearer
        return await self.client.post("/mcp", json={"jsonrpc": "2.0", "id": 1,
            "method": method, "params": params or {}}, headers=headers)

    async def read_view(self):
        response = await self.rpc("resources/read", {"uri": EVIDENCE_UI_URI})
        self.assertEqual(response.status_code, 200)
        return response.json()["result"]["contents"][0]

    async def test_four_tools_do_not_automatically_require_an_interactive_view(self):
        discovered = (await self.rpc("tools/list")).json()["result"]["tools"]
        self.assertEqual({tool["name"] for tool in discovered}, {
            "ask_company_brain", "get_query_result", "list_ontology_entities", "list_ontology_rules"})
        for tool in discovered:
            self.assertNotIn("meta", tool)
            self.assertNotIn("_meta", tool)
        poll = next(tool for tool in discovered if tool["name"] == "get_query_result")
        self.assertIn("Answer directly in the conversation", poll["description"])
        self.assertIn("create a separate artifact only when the user requests one", poll["description"])
        self.asset_reader.read_text.assert_not_called()

    async def test_initialization_advertises_resources_with_and_without_app_support(self):
        for capabilities in ({}, {"extensions": {"io.modelcontextprotocol/ui": {
                "mimeTypes": [EVIDENCE_UI_MIME]}}}):
            with self.subTest(capabilities=capabilities):
                response = await self.rpc("initialize", {"protocolVersion": "2025-11-25",
                    "capabilities": capabilities, "clientInfo": {"name": "offline-test", "version": "1"}})
                self.assertIn("resources", response.json()["result"]["capabilities"])

    async def test_static_resource_discovery_and_sandbox_metadata(self):
        resources = (await self.rpc("resources/list")).json()["result"]["resources"]
        self.assertEqual(len(resources), 1)
        self.assertEqual(resources[0]["uri"], EVIDENCE_UI_URI)
        self.assertEqual(resources[0]["mimeType"], EVIDENCE_UI_MIME)
        value = await self.read_view()
        self.assertEqual(value["uri"], EVIDENCE_UI_URI)
        self.assertEqual(value["mimeType"], EVIDENCE_UI_MIME)
        self.assertEqual(value["_meta"], {"ui": {
            "csp": {"connectDomains": [], "resourceDomains": [], "frameDomains": [], "baseUriDomains": []},
            "permissions": {}, "prefersBorder": True}})
        self.assertEqual(resources[0]["_meta"], value["_meta"])
        self.assertNotIn("meta", value)
        self.assertEqual(value["text"], STATIC_HTML.replace(PROFILE_TOKEN, "false"))
        self.jobs.poll.assert_not_called()
        self.jobs.start.assert_not_called()
        self.upstream.call.assert_not_called()

    async def test_resource_requires_same_bearer_authentication_before_file_read(self):
        for method, params in (("resources/list", {}), ("resources/read", {"uri": EVIDENCE_UI_URI})):
            with self.subTest(method=method):
                response = await self.rpc(method, params, authenticated=False)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json(), {"error": "unauthorized"})
                self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.asset_reader.read_text.assert_not_called()

    async def test_unknown_uris_cannot_choose_file_paths(self):
        for uri in ("ui://company-brain/other.html", "ui://company-brain/../settings.py",
                    "ui://company-brain/evidence.html?queryId=" + QUERY,
                    "ui://company-brain/evidence.html#other", "file:///etc/passwd"):
            with self.subTest(uri=uri):
                response = await self.rpc("resources/read", {"uri": uri})
                self.assertEqual(response.json()["error"]["message"], "Unknown resource")
        self.asset_reader.read_text.assert_not_called()

    async def test_missing_asset_error_does_not_disclose_filesystem_path(self):
        self.asset.unlink()
        response = await self.rpc("resources/read", {"uri": EVIDENCE_UI_URI})
        self.assertEqual(response.json()["error"]["message"], "Evidence view is unavailable")
        self.assertNotIn(str(self.asset), response.text)

    async def test_profile_flag_only_uses_deployment_settings_and_no_identity_or_results(self):
        self.jobs.poll.return_value = result({"answer": "PRIVATE BUSINESS MARKER", "demo": True})
        for demo in (False, True):
            self.config.config.clear()
            self.config.config.update(configuration(demo=demo).config)
            with self.subTest(demo=demo):
                value = await self.read_view()
                self.assertEqual(value["text"], STATIC_HTML.replace(PROFILE_TOKEN, str(demo).lower()))
                for private in (self.bearer, self.principal.owner, self.config.client_secret,
                                TENANT, BACKEND, CLIENT, QUERY, "PRIVATE BUSINESS MARKER"):
                    self.assertNotIn(private, value["text"])

    async def test_owner_bound_result_retains_text_structured_data_metadata_and_resources(self):
        original = types.CallToolResult(content=[
            types.TextContent(type="text", text="Original UpdatedAt field evidence; no inferred closure."),
            types.EmbeddedResource(type="resource", resource=types.TextResourceContents(
                uri="resource://offline/source.csv", mimeType="text/csv",
                text="Status,UpdatedAt\nOpen,2026-10-30T00:00:00Z\n",
                _meta={"sourceField": "UpdatedAt"}), _meta={"block": "preserved"})],
            structuredContent={"Status": "Open", "UpdatedAt": "2026-10-30T00:00:00Z"},
            _meta={"original": {"mustRemain": True}}, isError=False)
        self.jobs.poll.return_value = original
        before = original.model_dump(mode="json", by_alias=True, exclude_none=True)
        response = await self.rpc("tools/call", {"name": "get_query_result", "arguments": {"queryId": QUERY}})
        wire = response.json()["result"]
        envelope = wire["_meta"].pop(EVIDENCE_RESULT_META_KEY)
        self.assertEqual(envelope, {"version": 1, "resources": [before["content"][1]]})
        self.assertEqual(wire, before)
        self.assertEqual(original.model_dump(mode="json", by_alias=True, exclude_none=True), before)
        self.jobs.poll.assert_awaited_once_with(self.principal.owner, QUERY)
        self.jobs.start.assert_not_called()
        self.upstream.call.assert_not_called()

    async def test_plain_polling_survives_unavailable_optional_ui_asset(self):
        # A missing HTML asset must not break either the polling state or source evidence.
        self.asset.unlink()
        completed = types.CallToolResult(content=[
            types.TextContent(type="text", text="Returned explanation; relationship coverage unverified."),
            types.EmbeddedResource(type="resource", resource=types.TextResourceContents(
                uri="file:///result_0.csv", mimeType="text/csv",
                text='UpdatedAt,UpdatedAt,,Label\r\n001,002,,"<script>literal</script>"\r\n'))],
            structuredContent={"status": "Closed", "UpdatedAt": "001"},
            _meta={"source": "retained"})
        for original in (result({"status": "running", "queryId": QUERY,
                                 "nextAction": "Call get_query_result"}), completed,
                         result({"error": "query_timeout"}, True)):
            with self.subTest(is_error=original.isError):
                before = original.model_dump(mode="json", by_alias=True, exclude_none=True)
                self.jobs.poll.return_value = original
                response = await self.rpc("tools/call", {
                    "name": "get_query_result", "arguments": {"queryId": QUERY}})
                wire = response.json()["result"]
                self.assertEqual(wire["content"], before["content"])
                self.assertEqual(wire.get("structuredContent"), before.get("structuredContent"))
                self.assertEqual(wire["isError"], before["isError"])
                self.assertNotIn("ui", wire.get("_meta", {}))
                self.assertEqual(original.model_dump(mode="json", by_alias=True, exclude_none=True), before)
        self.asset_reader.read_text.assert_not_called()
        self.upstream.call.assert_not_called()
        self.jobs.start.assert_not_called()

    async def test_pending_and_failed_results_keep_meaningful_text_fallback(self):
        for status, error in (("pending", False), ("running", False), ("failed", True)):
            original = result({"status": status, "queryId": QUERY}, error)
            self.jobs.poll.return_value = original
            response = await self.rpc("tools/call", {"name": "get_query_result", "arguments": {"queryId": QUERY}})
            wire_result = response.json()["result"]
            self.assertEqual(wire_result, original.model_dump(by_alias=True, exclude_none=True))
            self.assertEqual(json.loads(wire_result["content"][0]["text"])["status"], status)
        self.assertEqual(self.jobs.poll.await_count, 3)
        self.jobs.start.assert_not_called()


class EvidenceResourceEnvelopeTests(unittest.TestCase):
    def test_multiple_resources_keep_order_mime_duplicate_headers_and_metadata(self):
        blocks = [types.EmbeddedResource(type="resource", resource=types.TextResourceContents(
            uri="resource://offline/source.csv", mimeType=mime, text=text,
            _meta={"source": {"index": index}}), _meta={"block": index})
            for index, (mime, text) in enumerate((
                ("text/csv", "UpdatedAt,UpdatedAt,,Status\n001,002,,Open\n"),
                ("text/csv; charset=utf-8", "UpdatedAt,UpdatedAt\n003,004\n"),
                ("text/plain", "Literal non-CSV attachment")))]
        original = types.CallToolResult(content=[types.TextContent(type="text", text="Original explanation"), *blocks],
            structuredContent={"original": "structured"}, _meta={"upstream": {"original": True}})
        before = original.model_dump(mode="json", by_alias=True, exclude_none=True)
        presented = with_evidence_resources(original)
        envelope = presented.meta[EVIDENCE_RESULT_META_KEY]
        self.assertEqual(envelope, {"version": 1, "resources": before["content"][1:]})
        self.assertEqual(presented.content, original.content)
        self.assertEqual(presented.structuredContent, original.structuredContent)
        self.assertEqual(presented.meta["upstream"], original.meta["upstream"])
        self.assertEqual(original.model_dump(mode="json", by_alias=True, exclude_none=True), before)
        # The added serializable blocks are copies, not references into persisted content.
        envelope["resources"][0]["resource"]["text"] = "changed only in response copy"
        self.assertEqual(original.model_dump(mode="json", by_alias=True, exclude_none=True), before)

    def test_errors_pending_and_resource_links_get_no_envelope(self):
        resource = types.EmbeddedResource(type="resource", resource=types.TextResourceContents(
            uri="resource://offline/source.csv", mimeType="text/csv", text="UpdatedAt\n001"))
        values = [
            result({"status": "running", "queryId": QUERY, "nextAction": "Call get_query_result"}),
            types.CallToolResult(content=[resource], isError=True),
            types.CallToolResult(content=[types.ResourceLink(type="resource_link", name="source.csv",
                uri="resource://offline/source.csv", mimeType="text/csv")]),
            types.CallToolResult(content=[], structuredContent={"records": []}),
        ]
        for original in values:
            with self.subTest(original_type=type(original.content[0]).__name__ if original.content else "empty"):
                self.assertIs(with_evidence_resources(original), original)
                self.assertNotIn(EVIDENCE_RESULT_META_KEY, original.meta or {})

    def test_reserved_key_collision_never_overwrites_existing_metadata(self):
        for prior in (None, "upstream value", {"version": 1, "resources": []}):
            original = types.CallToolResult(content=[types.EmbeddedResource(type="resource",
                resource=types.TextResourceContents(uri="resource://offline/source.csv", mimeType="text/csv",
                                                   text="UpdatedAt\n001"))],
                _meta={EVIDENCE_RESULT_META_KEY: prior, "other": {"unchanged": True}})
            before = original.model_dump(mode="json", by_alias=True, exclude_none=True)
            self.assertIs(with_evidence_resources(original), original)
            self.assertEqual(original.model_dump(mode="json", by_alias=True, exclude_none=True), before)

    def test_missing_metadata_gets_only_typed_resource_envelope(self):
        original = types.CallToolResult(content=[types.EmbeddedResource(type="resource",
            resource=types.BlobResourceContents(uri="resource://offline/source.bin",
                                               mimeType="application/octet-stream", blob="MDAx"))])
        before = original.model_dump(mode="json", by_alias=True, exclude_none=True)
        presented = with_evidence_resources(original)
        self.assertEqual(presented.meta, {EVIDENCE_RESULT_META_KEY: {"version": 1, "resources": before["content"]}})
        self.assertIsNone(original.meta)
        self.assertEqual(presented.content, original.content)


if __name__ == "__main__":
    unittest.main()
