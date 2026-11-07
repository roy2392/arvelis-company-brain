"""Bounded authentication-error diagnostics must never become a data log."""
import asyncio
from contextlib import asynccontextmanager
import json
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integrations/remote-mcp"))
from upstream import AUTH_DIAGNOSTIC_BYTES, FabricUpstream, inspect_auth_response, safe_auth_response_details
from mcp import types


def empty_details():
    return {"standard_codes": [], "service_error_codes": [], "request_ids": [], "reason_categories": [],
            "topic_mentions": [], "known_scope_mentions": [], "challenged_scopes": []}


class AuthDiagnosticTests(unittest.TestCase):
    def test_codes_and_fixed_reasons_survive_private_surrounding_text(self):
        header = ('Bearer error="invalid_request", error_description="IDX10214: Audience validation failed. '
                  'PRIVATE USER PRIVATE TOKEN", scope="https://analysis.windows.net/powerbi/api/Item.Read.All PRIVATE_SCOPE"')
        body = json.dumps({"error": {"code": "PRIVATE_CODE", "message":
            "AADSTS65001: Consent is required for PRIVATE USER. https://PRIVATE.example/path"},
            "private": "PRIVATE DATA"}).encode()
        details = safe_auth_response_details(header, body)
        self.assertEqual(details, empty_details() | {"standard_codes": ["AADSTS65001", "IDX10214"],
            "reason_categories": ["audience_error_text", "consent_error_text"],
            "topic_mentions": ["audience"],
            "challenged_scopes": ["Item.Read.All"]})
        self.assertNotIn("PRIVATE", json.dumps(details))

    def test_unknown_claims_headers_and_body_fields_are_never_emitted(self):
        details = safe_auth_response_details(
            'Bearer error="PRIVATE_ERROR", claims="PRIVATE_CLAIMS", resource_metadata="https://PRIVATE.example"',
            json.dumps({"records": ["PRIVATE DATA"], "error": {"code": "PRIVATE_CODE", "message": "PRIVATE BODY"}}).encode())
        self.assertEqual(details, empty_details())

    def test_standard_aad_numeric_codes_are_bounded_and_typed(self):
        details = safe_auth_response_details("", json.dumps({"error_codes": [65001, True, "PRIVATE", 123456789012345]}).encode())
        self.assertEqual(details["standard_codes"], ["AADSTS65001"])

    def test_oversized_or_malformed_diagnostics_are_ignored(self):
        for body in (b'{"error":', b'\xff', b'x' * (AUTH_DIAGNOSTIC_BYTES + 1), b'[' * 2000 + b']' * 2000):
            self.assertEqual(safe_auth_response_details('x' * 4097, body),
                             empty_details())

    def test_stable_fabric_codes_and_request_id_exclude_unknown_resource_data(self):
        request_id = "12345678-1234-4234-9234-123456789abc"
        body = {"requestId": request_id, "errorCode": "PRIVATE_CODE", "message": "PRIVATE MESSAGE",
                "moreDetails": [{"errorCode": "InsufficientScopes", "message": "PRIVATE DETAIL"},
                                {"errorCode": "InsufficientPrivileges", "relatedResource": {"resourceId": "PRIVATE RESOURCE"}}],
                "relatedResource": {"resourceId": "PRIVATE RESOURCE"}}
        details = safe_auth_response_details("", json.dumps(body).encode())
        self.assertEqual(details["service_error_codes"], ["InsufficientPrivileges", "InsufficientScopes"])
        self.assertEqual(details["request_ids"], [request_id])
        self.assertNotIn("PRIVATE", json.dumps(details))
        for code in ("TokenExpired", "invalid_request", "invalid_token", "insufficient_scope"):
            self.assertEqual(safe_auth_response_details("", json.dumps({"error": code}).encode())["service_error_codes"], [code])

    def test_request_ids_must_be_canonical_uuids_in_the_expected_field(self):
        good = "12345678-1234-4234-9234-123456789abc"
        for invalid in (None, "PRIVATE REQUEST ID", good.replace("-", ""), "{" + good + "}", 123):
            details = safe_auth_response_details("", json.dumps({"requestId": invalid, "oid": good}).encode(),
                                                 request_id_header=invalid)
            self.assertEqual(details["request_ids"], [])
        self.assertEqual(safe_auth_response_details("", request_id_header=good.upper())["request_ids"], [good])

    def test_topic_and_scope_mentions_are_not_treated_as_required_permissions(self):
        message = ("The audience, issuer, scope, permission, client application and delegation are discussed. "
                   "user_impersonation is not required. Item.Read.All is mentioned. PRIVATE NAME")
        details = safe_auth_response_details('Bearer error_description="' + message + '"')
        self.assertEqual(details["topic_mentions"], ["application", "audience", "client", "delegation", "issuer", "permission", "scope"])
        self.assertEqual(details["known_scope_mentions"], ["Item.Read.All", "user_impersonation"])
        self.assertEqual(details["reason_categories"], [])
        self.assertEqual(details["challenged_scopes"], [])
        self.assertNotIn("PRIVATE", json.dumps(details))

    def test_more_details_scan_is_bounded_and_does_not_follow_related_resource(self):
        body = {"moreDetails": [{"errorCode": "PRIVATE_CODE"}] * 8 + [{"errorCode": "InsufficientScopes"}],
                "relatedResource": {"errorCode": "TokenExpired", "requestId": "12345678-1234-4234-9234-123456789abc"}}
        self.assertEqual(safe_auth_response_details("", json.dumps(body).encode()), empty_details())

    def test_generic_mentions_do_not_claim_a_failure_reason(self):
        details = safe_auth_response_details('Bearer error_description="audience issuer scope consent token PRIVATE"')
        self.assertEqual(details["reason_categories"], [])

    def test_exact_client_authorization_phrases_get_fixed_category(self):
        for phrase in ("The client application is not authorized.", "This app is not supported.",
                       "Unsupported client application."):
            details = safe_auth_response_details('Bearer error_description="' + phrase + ' PRIVATE NAME"')
            self.assertEqual(details["reason_categories"], ["client_application_error_text"])
            self.assertNotIn("PRIVATE", json.dumps(details))
        details = safe_auth_response_details('Bearer error_description="The client application PRIVATE has permissions."')
        self.assertEqual(details["reason_categories"], [])


class AuthResponseHookTests(unittest.IsolatedAsyncioTestCase):
    async def test_hook_keeps_http_failure_and_only_logs_redacted_details(self):
        class Body(httpx.AsyncByteStream):
            async def __aiter__(self):
                yield b'{"error":{"message":"IDX10223: Token has expired for PRIVATE USER"}}'
        async def handler(request):
            return httpx.Response(401, request=request, headers={"content-type": "application/json"}, stream=Body())
        async def hook(response):
            await inspect_auth_response(response, "ontology")
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler), event_hooks={"response": [hook]}) as client:
            with self.assertLogs("company_brain.upstream", level="WARNING") as logs:
                with self.assertRaises(httpx.HTTPStatusError) as error:
                    async with client.stream("POST", "https://PRIVATE.example/PRIVATE_PATH") as response:
                        response.raise_for_status()
        self.assertEqual(error.exception.response.status_code, 401)
        rendered = "\n".join(logs.output)
        self.assertIn("IDX10223", rendered)
        self.assertIn("expired_token_text", rendered)
        self.assertNotIn("PRIVATE", rendered)

    async def test_successful_business_response_is_not_read(self):
        class Body(httpx.AsyncByteStream):
            async def __aiter__(self):
                raise AssertionError("Successful business response must not be inspected")
                yield b""
        response = httpx.Response(200, stream=Body())
        await inspect_auth_response(response, "agent")
        self.assertFalse(response.is_stream_consumed)

    async def test_oversized_error_is_bounded_and_partial_json_is_not_analyzed(self):
        reads = []
        class Body(httpx.AsyncByteStream):
            async def __aiter__(self):
                for index in range(5):
                    reads.append(index)
                    yield b"x" * AUTH_DIAGNOSTIC_BYTES
        response = httpx.Response(401, headers={"content-type": "application/json"}, stream=Body())
        with self.assertLogs("company_brain.upstream", level="WARNING") as logs:
            await inspect_auth_response(response, "ontology")
        self.assertEqual(reads, [0, 1])
        self.assertIn("body_read_state=truncated", "\n".join(logs.output))

    async def test_error_body_timeout_does_not_hide_http_status(self):
        class Body(httpx.AsyncByteStream):
            async def __aiter__(self):
                await asyncio.sleep(1)
                yield b"PRIVATE DATA"
        response = httpx.Response(401, headers={"content-type": "application/json"}, stream=Body())
        with self.assertLogs("company_brain.upstream", level="WARNING") as logs:
            await inspect_auth_response(response, "ontology", read_timeout=0.001)
        rendered = "\n".join(logs.output)
        self.assertIn("http_status=401", rendered)
        self.assertIn("body_read_state=unavailable", rendered)
        self.assertNotIn("PRIVATE", rendered)


class OntologyMetadataPreflightTests(unittest.IsolatedAsyncioTestCase):
    async def run_control(self, *, enabled=True, route="ontology", status=200, failure=None, delay=0,
                          operator="", principal=None):
        workspace = "11111111-1111-4111-8111-111111111111"
        ontology = "22222222-2222-4222-8222-222222222222"
        settings = SimpleNamespace(workspace_id=workspace, ontology_id=ontology,
            agent_id="33333333-3333-4333-8333-333333333333", agent_tool_name="agent_tool",
            query_timeout=30, ontology_metadata_preflight=enabled, diagnostic_operator_id=operator,
            ontology_refresh_grant_diagnostic=False, demo_provenance=False)
        delegation = SimpleNamespace(token=AsyncMock(return_value="PRIVATE DELEGATED TOKEN"))
        instance = FabricUpstream(settings, delegation)
        events, requests, clients = [], [], []

        class UnreadBody(httpx.AsyncByteStream):
            async def __aiter__(self):
                raise AssertionError("PRIVATE BODY must never be read")
                yield b""

        async def handler(request):
            events.append("metadata")
            requests.append(request)
            if delay:
                await asyncio.sleep(delay)
            if failure:
                raise failure
            return httpx.Response(status, request=request, stream=UnreadBody(), headers={
                "content-type": "application/json", "location": "https://PRIVATE.example/redirect",
                "www-authenticate": 'Bearer error="invalid_request", claims="PRIVATE CLAIMS"',
            })

        original_client = httpx.AsyncClient
        def client_factory(*args, **kwargs):
            client = original_client(*args, transport=httpx.MockTransport(handler), **kwargs)
            clients.append(client)
            return client

        @asynccontextmanager
        async def stream(url, *, http_client):
            self.assertIs(http_client, clients[0])
            self.assertEqual(http_client.headers["Authorization"], "Bearer PRIVATE DELEGATED TOKEN")
            self.assertEqual(url, instance.endpoints[route])
            yield None, None, None

        class Session:
            async def __aenter__(self): return self
            async def __aexit__(self, *_): pass
            async def initialize(self): events.append("initialize")
            async def call_tool(self, *_):
                events.append("tool")
                return types.CallToolResult(content=[], isError=False)

        name = "list_ontology_entities" if route == "ontology" else "agent_tool"
        with patch("upstream.httpx.AsyncClient", client_factory), \
                patch("upstream.streamable_http_client", stream), \
                patch("upstream.ClientSession", return_value=Session()):
            with self.assertLogs("company_brain.upstream", level="INFO") as logs:
                answer = await instance.call(principal, route, name,
                    {"url": "https://PRIVATE.example/override",
                     **({"userQuestion": "Offline diagnostic control"} if route == "agent" else {})})
        delegation.token.assert_awaited_once_with(principal, route=route)
        self.assertFalse(answer.isError)
        if requests:
            self.assertEqual(len(requests), 1)
            request = requests[0]
            self.assertEqual(request.method, "GET")
            self.assertEqual(str(request.url),
                f"https://api.fabric.microsoft.com/v1/workspaces/{workspace}/ontologies/{ontology}")
            self.assertEqual(request.headers["Authorization"], "Bearer PRIVATE DELEGATED TOKEN")
        rendered = "\n".join(logs.output)
        self.assertNotIn("PRIVATE", rendered)
        self.assertNotIn(workspace, rendered)
        self.assertNotIn(ontology, rendered)
        if operator:
            self.assertNotIn(operator, rendered)
        self.assertNotIn("upstream_auth_response", rendered)
        return events, rendered

    async def test_reuses_client_and_token_fixed_url_and_never_reads_success_body(self):
        events, logs = await self.run_control()
        self.assertEqual(events, ["metadata", "initialize", "tool"])
        self.assertIn("ontology_metadata_preflight http_status=200 categories=[]", logs)

    async def test_default_off_and_agent_route_make_no_metadata_request(self):
        for options in ({"enabled": False}, {"route": "agent"}):
            with self.subTest(options=options):
                events, logs = await self.run_control(**options)
                self.assertEqual(events, ["initialize", "tool"])
                self.assertNotIn("ontology_metadata_preflight", logs)
                self.assertNotIn("ontology_metadata_identity", logs)

    async def test_operator_comparison_logs_only_booleans_and_does_not_gate_mcp(self):
        operator = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        for actual, expected in ((operator, True), (operator.upper(), True), ("55555555-5555-4555-8555-555555555555", False), (None, False)):
            principal = SimpleNamespace(object_id=actual) if actual else None
            events, logs = await self.run_control(operator=operator, principal=principal)
            self.assertEqual(events, ["metadata", "initialize", "tool"])
            self.assertIn(f"configured_operator_present=True caller_matches_configured_operator={expected}", logs)
            if actual:
                self.assertNotIn(actual, logs)
        _, logs = await self.run_control(principal=SimpleNamespace(object_id=operator))
        self.assertIn("configured_operator_present=False caller_matches_configured_operator=False", logs)
        _, logs = await self.run_control(operator=operator.upper(), principal=SimpleNamespace(object_id=operator))
        self.assertIn("configured_operator_present=True caller_matches_configured_operator=True", logs)

    async def test_http_failures_and_redirects_never_gate_mcp_or_read_body(self):
        for status in (401, 403, 500, 302):
            with self.subTest(status=status):
                events, logs = await self.run_control(status=status)
                self.assertEqual(events, ["metadata", "initialize", "tool"])
                self.assertIn(f"http_status={status} categories=['http_status']", logs)

    async def test_transport_and_unexpected_failures_never_gate_mcp(self):
        for error, category in ((httpx.ConnectError("PRIVATE ERROR"), "transport"),
                                (RuntimeError("PRIVATE ERROR"), "other")):
            with self.subTest(category=category):
                events, logs = await self.run_control(failure=error)
                self.assertEqual(events, ["metadata", "initialize", "tool"])
                self.assertIn(f"http_status=None categories=['{category}']", logs)

    async def test_whole_preflight_is_time_bounded_and_mcp_still_runs(self):
        with patch("upstream.ONTOLOGY_METADATA_PREFLIGHT_SECONDS", 0.001):
            events, logs = await asyncio.wait_for(self.run_control(delay=1), timeout=0.5)
        self.assertEqual(events, ["metadata", "initialize", "tool"])
        self.assertIn("http_status=None categories=['timeout']", logs)


if __name__ == "__main__":
    unittest.main()
