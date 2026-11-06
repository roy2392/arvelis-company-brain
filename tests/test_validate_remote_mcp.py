import asyncio
import base64
from contextlib import asynccontextmanager
import json
from pathlib import Path
import stat
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import httpx
from mcp import types

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import validate_remote_mcp as validate

TENANT = "00000000-0000-0000-0000-000000000001"
BACKEND = "00000000-0000-0000-0000-000000000002"
CLIENT = "00000000-0000-0000-0000-000000000003"
URL = "https://brain.example.com/mcp"


def config():
    return validate.configuration(URL, TENANT, BACKEND, CLIENT)


def token(changes=None):
    claims = {"tid": TENANT, "aud": BACKEND, "azp": CLIENT, "iss": config()["issuer"],
              "ver": "2.0", "scp": "tool.execute", "exp": time.time() + 3600}
    claims.update(changes or {})
    return "header." + base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=") + ".signature"


def result(value, error=False):
    return types.CallToolResult(isError=error, content=[types.TextContent(type="text", text=value if isinstance(value, str) else json.dumps(value))])


def running(query_id="a" * 32):
    return result({"status": "running", "queryId": query_id, "nextAction": "Poll"})


def handler(request, *, resource=URL, issuer=None, unauth_status=401, metadata_url=None):
    if request.url.path in ("/healthz", "/readyz"):
        return httpx.Response(200, json={"status": "ok"})
    if request.method == "POST":
        return httpx.Response(unauth_status, headers={"WWW-Authenticate": 'Bearer resource_metadata="' + (metadata_url or "https://brain.example.com/.well-known/oauth-protected-resource/mcp") + '"'}, json={"error": "private message not evidence"})
    return httpx.Response(200, json={"resource": resource, "authorization_servers": [issuer or config()["issuer"]],
        "scopes_supported": [URL + "/.default"], "bearer_methods_supported": ["header"]})


class ValidatorTests(unittest.TestCase):
    def test_offline_plan_contains_no_login_or_data(self):
        plan = validate.offline_plan(config())
        self.assertFalse(plan["login_started"])
        self.assertEqual(plan["network_calls"], 0)
        self.assertNotIn("Ainsley", json.dumps(plan))

    def test_native_client_must_differ_from_backend(self):
        with self.assertRaises(ValueError):
            validate.configuration(URL, TENANT, BACKEND, BACKEND)

    def test_token_preflight_rejects_wrong_audience_scope_client_and_tenant(self):
        validate.token_preflight(token(), config())
        for claims in ({"aud": "https://api.fabric.microsoft.com"}, {"scp": "wrong"}, {"azp": BACKEND},
                       {"tid": CLIENT}, {"exp": 0}, {"ver": "1.0"}):
            with self.subTest(claims=claims), self.assertRaises(validate.ValidationFailure):
                validate.token_preflight(token(claims), config())

    def test_interactive_auth_uses_memory_cache_and_bundled_resource_scope(self):
        application = Mock()
        expected_token = token()
        application.acquire_token_interactive.return_value = {"access_token": expected_token}
        factory = Mock(return_value=application)
        obtained = validate.interactive_token(config(), application_factory=factory)
        self.assertEqual(obtained, expected_token)
        application.acquire_token_interactive.assert_called_once_with(scopes=[URL + "/.default"], prompt="select_account", timeout=300)
        arguments = factory.call_args.kwargs
        self.assertIsInstance(arguments["token_cache"], validate.msal.TokenCache)
        self.assertEqual(arguments["http_cache"], {})
        self.assertFalse(arguments["enable_pii_log"])

    def test_auth_failure_never_exposes_identity_provider_description(self):
        application = Mock()
        application.acquire_token_interactive.return_value = {"error": "access_denied", "error_description": "SECRET PRIVATE USER DATA"}
        with self.assertRaises(validate.ValidationFailure) as error:
            validate.interactive_token(config(), application_factory=Mock(return_value=application))
        self.assertNotIn("SECRET", str(error.exception))

    def test_injected_notices_do_not_count_as_three_source_coverage(self):
        response = types.CallToolResult(content=[types.TextContent(type="text", text="Source context: Jira GitHub Snowflake ARR commit PR health synthetic"),
            types.TextContent(type="text", text="Demo-data notice: All Snowflake data is synthetic")])
        checks = validate.coverage_checks(response)
        self.assertFalse(checks["answer_present"])
        self.assertFalse(checks["financial_evidence_mentioned"])
        self.assertTrue(checks["synthetic_disclosure_present"])

    def test_business_review_never_passes_based_on_surface_coverage(self):
        self.assertEqual(validate.independent_review(None, {}), {"status": "requires-independent-review", "checks": {}})
        self.assertEqual(validate.independent_review(lambda _: {name: True for name in validate.REVIEW_CHECKS}, {})["status"], "passed")
        with self.assertRaises(validate.ValidationFailure):
            validate.independent_review(lambda _: {"raw_answer": "private data"}, {})

    def test_nested_task_group_preserves_only_controlled_failure_code(self):
        error = ExceptionGroup("PRIVATE GROUP", [ExceptionGroup("PRIVATE INNER", [
            validate.ValidationFailure("delegation_required")])])
        self.assertEqual(validate.failure_evidence(error), {"error_code": "delegation_required"})

    def test_mixed_task_group_keeps_unknown_errors_redacted(self):
        error = ExceptionGroup("PRIVATE GROUP", [validate.ValidationFailure("upstream_failed"),
            RuntimeError("PRIVATE TOKEN"), validate.ValidationFailure("PRIVATE UNKNOWN CODE")])
        evidence = validate.failure_evidence(error)
        self.assertEqual(evidence["error_code"], "validation_execution_failed")
        self.assertEqual(evidence["controlled_error_codes"], ["upstream_failed"])
        self.assertEqual(evidence["unclassified_error_count"], 2)
        self.assertNotIn("PRIVATE", json.dumps(evidence))

    def test_private_answer_is_owner_only_and_refuses_git_locations(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "answer.json"
            validate.private_answer(path, {"response": "private business result"})
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            with self.assertRaises(ValueError):
                validate.private_answer(path, {})
        with self.assertRaises(ValueError):
            validate.private_answer(validate.ROOT / "evidence/raw-answer.json", {})


class AsyncValidatorTests(unittest.IsolatedAsyncioTestCase):
    async def test_public_checks_validate_denial_metadata_and_invalid_token(self):
        seen = []
        def mock(request):
            seen.append(request)
            return handler(request)
        async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as client:
            checks = await validate.public_checks(config(), client)
        self.assertTrue(all(checks.values()))
        self.assertEqual(len([request for request in seen if request.method == "POST"]), 2)

    async def test_public_checks_reject_wrong_tenant_resource_or_cross_origin_metadata(self):
        for alteration in ({"issuer": "https://login.microsoftonline.com/another/v2.0"},
                           {"resource": "https://brain.example.com"}, {"unauth_status": 200},
                           {"metadata_url": "https://attacker.example.com/metadata"}):
            with self.subTest(alteration=alteration):
                async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: handler(request, **alteration))) as client:
                    with self.assertRaises(validate.ValidationFailure):
                        await validate.public_checks(config(), client)

    async def test_async_polling_uses_one_query_and_preserves_job_identity(self):
        session = SimpleNamespace()
        responses = iter([running(), running(), result("PRIVATE ANSWER")])
        calls = []
        async def call(name, args):
            calls.append((name, args))
            return next(responses)
        session.call_tool = call
        answer, evidence = await validate.query_and_poll(session, "ask_company_brain", {"question": "private"}, sleep=lambda _: asyncio.sleep(0))
        self.assertEqual(answer.content[0].text, "PRIVATE ANSWER")
        self.assertEqual(evidence["polls"], 2)
        self.assertEqual([name for name, _ in calls], ["ask_company_brain", "get_query_result", "get_query_result"])
        self.assertNotIn("PRIVATE", json.dumps(evidence))

    async def test_polling_rejects_job_switch_and_redacts_upstream_error(self):
        for final in (running("b" * 32), result({"error": {"code": "unexpected-private-code", "message": "PRIVATE SECRET"}}, True)):
            values = iter([running(), final])
            async def call(*_):
                return next(values)
            with self.assertRaises(validate.ValidationFailure) as error:
                await validate.query_and_poll(SimpleNamespace(call_tool=call), "ask_company_brain", {})
            self.assertNotIn("PRIVATE", str(error.exception))
            self.assertNotIn("unexpected-private-code", str(error.exception))

    async def test_polling_has_an_overall_deadline(self):
        async def call(*_):
            return running()
        ticks = iter([0, 1000])
        with self.assertRaises(validate.ValidationFailure) as error:
            await validate.query_and_poll(SimpleNamespace(call_tool=call), "ask_company_brain", {}, timeout=30, clock=lambda: next(ticks))
        self.assertEqual(str(error.exception), "validation_poll_deadline_exceeded")

    async def test_failed_execution_contains_no_raw_exception_token_or_result(self):
        async def boundary(*_):
            raise RuntimeError("PRIVATE TOKEN AND RESULT")
        with patch.object(validate, "public_checks", side_effect=boundary):
            evidence = await validate.run_validation(config())
        self.assertEqual(evidence["status"], "failed")
        self.assertNotIn("PRIVATE", json.dumps(evidence))

    async def test_execution_reports_controlled_failure_inside_task_group(self):
        async def boundary(*_):
            raise ExceptionGroup("PRIVATE TRANSPORT", [validate.ValidationFailure("upstream_failed")])
        with patch.object(validate, "public_checks", side_effect=boundary):
            evidence = await validate.run_validation(config())
        self.assertEqual(evidence["status"], "failed")
        self.assertEqual(evidence["error_code"], "upstream_failed")
        self.assertNotIn("PRIVATE", json.dumps(evidence))

    async def test_successful_transport_still_requires_review_and_saves_raw_data_only_privately(self):
        private_text = ("Ainsley Financial, acct-278: LS-1697 is Blocked. GitHub pull request synthetic-pr-LS-1697 "
                        "and its commits are synthetic. Snowflake ARR, renewal and health dated 2026-11-04 are shown. "
                        "Release evidence remains unknown. PRIVATE_CUSTOMER_VALUE")
        answers = iter([running(), result("ontology entities"), running(), result("ontology rules"), running(), result(private_text)])
        class Session:
            async def __aenter__(self):
                return self
            async def __aexit__(self, *_):
                pass
            async def initialize(self):
                return None
            async def list_tools(self):
                return SimpleNamespace(tools=[SimpleNamespace(name=name, annotations=SimpleNamespace(readOnlyHint=True, destructiveHint=False)) for name in validate.EXPECTED_TOOLS])
            async def call_tool(self, *_):
                return next(answers)
        @asynccontextmanager
        async def stream(*_, **__):
            yield None, None, None
        async def boundary(*_):
            return {"all_boundary_checks": True}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private-answer.json"
            with patch.object(validate, "public_checks", side_effect=boundary), patch.object(validate, "streamable_http_client", stream), patch.object(validate, "ClientSession", return_value=Session()):
                evidence = await validate.run_validation(config(), private_answer_path=path, login=lambda _: "SECRET_TOKEN")
            self.assertEqual(evidence["transport_status"], "passed")
            self.assertEqual(evidence["status"], "needs-review")
            self.assertNotIn("SECRET_TOKEN", json.dumps(evidence))
            self.assertNotIn("PRIVATE_CUSTOMER_VALUE", json.dumps(evidence))
            self.assertIn("PRIVATE_CUSTOMER_VALUE", path.read_text())
            self.assertNotIn("SECRET_TOKEN", path.read_text())


if __name__ == "__main__":
    unittest.main()
