"""A refresh-grant investigation must never become an authentication fallback."""
import asyncio
import base64
from contextlib import asynccontextmanager
import json
from pathlib import Path
import sys
import time
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

import httpx
import jwt
import msal
from mcp import types

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integrations/remote-mcp"))
from auth import FabricDelegation, OBO_SCOPES, Principal, RefreshDiagnosticResult
from settings import Settings
from upstream import FabricUpstream

TENANT = "11111111-1111-4111-8111-111111111111"
BACKEND = "22222222-2222-4222-8222-222222222222"
CLIENT = "33333333-3333-4333-8333-333333333333"
USER = "44444444-4444-4444-8444-444444444444"
OTHER = "55555555-5555-4555-8555-555555555555"
PRINCIPAL = Principal(TENANT, USER, CLIENT, "PRIVATE INBOUND TOKEN", int(time.time()) + 600)


def configuration(**overrides):
    return Settings(**(dict(tenant_id=TENANT, client_id=BACKEND, client_secret="PRIVATE TEST SECRET",
        allowed_client_ids=frozenset({CLIENT}), public_url="https://brain.example.com/mcp",
        storage_account_url="https://test.blob.core.windows.net", storage_container="jobs",
        workspace_id=TENANT, ontology_id=BACKEND, agent_id=CLIENT, agent_tool_name="agent_tool",
        ontology_refresh_grant_diagnostic=True) | overrides))


def fixture_token(**changes):
    claims = {"aud": "https://api.fabric.microsoft.com", "ver": "1.0", "tid": TENANT,
              "oid": USER, "appid": BACKEND, "exp": int(time.time()) + 600,
              "scp": "Item.Execute.All Item.Read.All DataAgent.Execute.All"}
    return jwt.encode(claims | changes, "offline-synthetic-fixture-secret-" * 2, algorithm="HS256")


def account(**changes):
    return {"local_account_id": USER, "realm": TENANT, "home_account_id": "PRIVATE HOME ACCOUNT",
            "environment": "login.microsoftonline.com", "username": "PRIVATE USERNAME"} | changes


def cached_refresh(cache, **changes):
    entry = {"client_id": BACKEND, "home_account_id": "PRIVATE HOME ACCOUNT",
             "environment": "login.microsoftonline.com", "secret": "PRIVATE REFRESH TOKEN"} | changes
    cache.modify(msal.TokenCache.CredentialType.REFRESH_TOKEN, entry, entry)


class RefreshGrantAuthTests(unittest.IsolatedAsyncioTestCase):
    def context(self, *, accounts=None, cache=None, response=None):
        client = Mock()
        client.get_accounts.return_value = [account()] if accounts is None else accounts
        client.acquire_token_silent_with_error.return_value = (
            {"access_token": fixture_token()} if response is None else response)
        if cache is None:
            cache = msal.TokenCache()
            cached_refresh(cache)
        return FabricDelegation(configuration(), client, diagnostic_cache=cache), client

    async def test_fresh_contexts_have_distinct_nonpersistent_caches_and_bounded_http(self):
        base = FabricDelegation(configuration(), Mock())
        made = []
        def factory(**kwargs):
            made.append(kwargs)
            return Mock()
        with patch("auth.msal.ConfidentialClientApplication", side_effect=factory):
            first = await base.isolated_ontology_diagnostic()
            second = await base.isolated_ontology_diagnostic()
        self.assertIsNot(first.client, second.client)
        self.assertIsNot(first._diagnostic_cache, second._diagnostic_cache)
        self.assertIsNot(first._diagnostic_cache, base._diagnostic_cache)
        for value in made:
            self.assertIs(type(value["token_cache"]), msal.TokenCache)
            self.assertEqual(value["timeout"], 5)
            self.assertFalse(value["enable_pii_log"])
            self.assertEqual(value["client_id"], BACKEND)
            self.assertEqual(value["authority"], "https://login.microsoftonline.com/" + TENANT)
            self.assertEqual(value["http_cache"], {})
        cached_refresh(first._diagnostic_cache)
        self.assertEqual(list(second._diagnostic_cache.search(msal.TokenCache.CredentialType.REFRESH_TOKEN)), [])

    async def test_real_pinned_msal_uses_obo_then_refresh_grant_with_request_local_cache(self):
        requests = []
        def response(value):
            return SimpleNamespace(status_code=200, text=json.dumps(value), headers={})
        class IdentityHttp:
            def get(self, url, **kwargs):
                if not url.endswith("/.well-known/openid-configuration"):
                    raise AssertionError("Unexpected identity discovery")
                return response({"authorization_endpoint": f"https://login.microsoftonline.com/{TENANT}/oauth2/v2.0/authorize",
                    "token_endpoint": f"https://login.microsoftonline.com/{TENANT}/oauth2/v2.0/token",
                    "issuer": f"https://login.microsoftonline.com/{TENANT}/v2.0"})
            def post(self, url, data, **kwargs):
                requests.append({"grant_type": data["grant_type"], "scope": set(data["scope"].split()),
                                 "has_obo_assertion": "assertion" in data})
                now = int(time.time())
                claims = {"aud": BACKEND, "iss": f"https://login.microsoftonline.com/{TENANT}/v2.0",
                          "iat": now, "nbf": now, "exp": now + 600, "oid": USER, "tid": TENANT,
                          "sub": "PRIVATE SUBJECT", "preferred_username": "PRIVATE USERNAME"}
                return response({"access_token": fixture_token(), "refresh_token": "PRIVATE REFRESH TOKEN",
                    "token_type": "Bearer", "expires_in": 600,
                    "scope": "Item.Read.All Item.Execute.All DataAgent.Execute.All",
                    "id_token": jwt.encode(claims, "offline-synthetic-fixture-secret-" * 2, algorithm="HS256"),
                    "client_info": base64.urlsafe_b64encode(json.dumps({"uid": USER, "utid": TENANT}).encode()).decode().rstrip("=")})
        cache = msal.TokenCache()
        client = msal.ConfidentialClientApplication(BACKEND, client_credential="PRIVATE TEST SECRET",
            authority=f"https://login.microsoftonline.com/{TENANT}", token_cache=cache,
            http_client=IdentityHttp(), instance_discovery=False, enable_pii_log=False)
        context = FabricDelegation(configuration(), client, diagnostic_cache=cache)
        original = await context.token(PRINCIPAL, route="ontology")
        probe = await context.refresh_ontology_diagnostic(PRINCIPAL, original)
        self.assertEqual(probe.reason, "ready")
        self.assertEqual([r["grant_type"] for r in requests],
            ["urn:ietf:params:oauth:grant-type:jwt-bearer", "refresh_token"])
        self.assertEqual([r["has_obo_assertion"] for r in requests], [True, False])
        for request in requests:
            self.assertEqual(request["scope"], set(OBO_SCOPES["ontology"]) | {"openid", "profile", "offline_access"})

    async def test_original_obo_and_one_forced_refresh_keep_same_requested_scopes(self):
        original = fixture_token()
        context, client = self.context()
        client.acquire_token_on_behalf_of.return_value = {"access_token": original}
        self.assertEqual(await context.token(PRINCIPAL, route="ontology"), original)
        probe = await context.refresh_ontology_diagnostic(PRINCIPAL, original)
        self.assertEqual(probe.reason, "ready")
        self.assertTrue(probe.scope_set_matches_original)
        client.acquire_token_on_behalf_of.assert_called_once_with(
            user_assertion=PRINCIPAL.token, scopes=list(OBO_SCOPES["ontology"]))
        client.acquire_token_silent_with_error.assert_called_once_with(
            scopes=list(OBO_SCOPES["ontology"]), account=account(), force_refresh=True)
        for private in (probe.token, "PRIVATE", USER, TENANT):
            self.assertNotIn(private, repr(probe))

    async def test_no_shared_context_or_disabled_flag_can_refresh(self):
        for value in (FabricDelegation(configuration(), Mock()),
                      FabricDelegation(configuration(ontology_refresh_grant_diagnostic=False), Mock(),
                                       diagnostic_cache=msal.TokenCache())):
            result = await value.refresh_ontology_diagnostic(PRINCIPAL, fixture_token())
            self.assertEqual(result.reason, "context_unavailable")
            value.client.acquire_token_silent_with_error.assert_not_called()
        with self.assertRaises(ValueError):
            await value.isolated_ontology_diagnostic()

    async def test_missing_ambiguous_other_user_or_other_tenant_account_aborts(self):
        for accounts in ([], [account(), account()], [account(local_account_id=OTHER)],
                         [account(realm=OTHER)], [account(home_account_id="")], [account(environment="")]):
            with self.subTest(accounts_count=len(accounts)):
                context, client = self.context(accounts=accounts)
                result = await context.refresh_ontology_diagnostic(PRINCIPAL, fixture_token())
                self.assertEqual(result.reason, "account_unavailable")
                client.acquire_token_silent_with_error.assert_not_called()

    async def test_missing_or_unrelated_refresh_token_aborts_without_interaction(self):
        for changes in (None, {"client_id": OTHER}, {"home_account_id": "OTHER"},
                        {"environment": "other.example"}, {"secret": ""}):
            cache = msal.TokenCache()
            if changes is not None:
                cached_refresh(cache, **changes)
            context, client = self.context(cache=cache)
            result = await context.refresh_ontology_diagnostic(PRINCIPAL, fixture_token())
            self.assertEqual(result.reason, "refresh_unavailable")
            client.acquire_token_silent_with_error.assert_not_called()
            client.acquire_token_interactive.assert_not_called()

    async def test_interaction_and_unknown_errors_return_only_fixed_labels(self):
        for error, expected in (("interaction_required", "interaction_required"),
                                ("PRIVATE ERROR", "other"), (None, "other")):
            context, client = self.context(response={"error": error, "error_description": "PRIVATE ERROR BODY"})
            result = await context.refresh_ontology_diagnostic(PRINCIPAL, fixture_token())
            self.assertEqual(result.reason, "refresh_unavailable")
            self.assertEqual(result.error_code, expected)
            self.assertIsNone(result.token)
            self.assertNotIn("PRIVATE", repr(result))
            client.acquire_token_interactive.assert_not_called()
            client.initiate_auth_code_flow.assert_not_called()

    async def test_original_and_refreshed_tokens_require_same_identity_app_and_existing_scopes(self):
        invalid = ({"aud": "https://other.example"}, {"tid": OTHER}, {"oid": OTHER},
                   {"appid": OTHER}, {"ver": "other"}, {"exp": 0},
                   {"scp": "Item.Read.All"}, {"scp": "Item.Read.All Item.Execute.All Item.ReadWrite.All"})
        for change in invalid:
            context, client = self.context()
            result = await context.refresh_ontology_diagnostic(PRINCIPAL, fixture_token(**change))
            self.assertEqual(result.reason, "original_token_precondition_failed")
            client.acquire_token_silent_with_error.assert_not_called()
            context, _ = self.context(response={"access_token": fixture_token(**change)})
            result = await context.refresh_ontology_diagnostic(PRINCIPAL, fixture_token())
            self.assertEqual(result.reason, "refreshed_token_precondition_failed")
            self.assertIsNone(result.token)

    async def test_refresh_cannot_increase_original_scope_set(self):
        context, _ = self.context()
        result = await context.refresh_ontology_diagnostic(PRINCIPAL,
            fixture_token(scp="Item.Read.All Item.Execute.All"))
        self.assertEqual(result.reason, "refreshed_token_precondition_failed")
        context, _ = self.context(response={"access_token": fixture_token(scp="Item.Read.All Item.Execute.All")})
        result = await context.refresh_ontology_diagnostic(PRINCIPAL, fixture_token())
        self.assertEqual(result.reason, "ready")
        self.assertFalse(result.scope_set_matches_original)

    async def test_cancelling_refresh_does_not_wait_for_or_share_the_bounded_worker(self):
        started, release, finished = threading.Event(), threading.Event(), threading.Event()
        context, client = self.context()
        def refresh(**kwargs):
            started.set()
            release.wait(timeout=0.2)
            finished.set()
            return {"access_token": fixture_token()}
        client.acquire_token_silent_with_error.side_effect = refresh
        task = asyncio.create_task(context.refresh_ontology_diagnostic(PRINCIPAL, fixture_token()))
        self.assertTrue(await asyncio.to_thread(started.wait, 0.2))
        task.cancel()
        try:
            with self.assertRaises(asyncio.CancelledError):
                await asyncio.wait_for(task, timeout=0.05)
        finally:
            release.set()
        self.assertTrue(await asyncio.to_thread(finished.wait, 0.2))


def http_failure(status):
    request = httpx.Request("POST", "https://PRIVATE.example/path")
    response = httpx.Response(status, request=request, text="PRIVATE BODY", headers={
        "www-authenticate": 'Bearer error="invalid_request", error_description="PRIVATE ERROR"'})
    return httpx.HTTPStatusError("PRIVATE ERROR", request=request, response=response)


class RefreshInitializeTests(unittest.IsolatedAsyncioTestCase):
    async def run_call(self, *, original_error=None, probe_error=None, enabled=True, route="ontology",
                       tool_error=None, unavailable=False, refresh_side_effect=None):
        settings = configuration(ontology_refresh_grant_diagnostic=enabled)
        isolated = SimpleNamespace(token=AsyncMock(return_value="PRIVATE ORIGINAL TOKEN"),
            refresh_ontology_diagnostic=AsyncMock(return_value=RefreshDiagnosticResult(
                "account_unavailable" if unavailable else "ready",
                None if unavailable else "PRIVATE REFRESHED TOKEN", True), side_effect=refresh_side_effect))
        delegation = SimpleNamespace(token=AsyncMock(return_value="PRIVATE ORIGINAL TOKEN"),
            isolated_ontology_diagnostic=AsyncMock(return_value=isolated))
        instance = FabricUpstream(settings, delegation)
        initialized, tool_calls, headers = [], [], []

        @asynccontextmanager
        async def stream(url, *, http_client):
            self.assertEqual(url, instance.endpoints[route])
            headers.append(http_client.headers["Authorization"])
            self.assertFalse(http_client.follow_redirects)
            yield None, None, None

        class Session:
            async def __aenter__(self): return self
            async def __aexit__(self, *_): pass
            async def initialize(self):
                index = len(initialized)
                initialized.append(index)
                error = original_error if index == 0 else probe_error
                if error:
                    raise error
            async def call_tool(self, name, arguments):
                tool_calls.append(name)
                if tool_error:
                    raise tool_error
                return types.CallToolResult(content=[types.TextContent(type="text", text="PRIVATE ORIGINAL ANSWER")])

        caught, answer = None, None
        with patch("upstream.streamable_http_client", stream), patch("upstream.ClientSession", return_value=Session()):
            with self.assertLogs("company_brain.upstream", level="INFO") as logs:
                try:
                    answer = await instance.call(PRINCIPAL, route,
                        "list_ontology_entities" if route == "ontology" else "agent_tool",
                        {"url": "https://PRIVATE.example/override",
                         **({"userQuestion": "Offline diagnostic control"} if route == "agent" else {})})
                except BaseException as error:
                    caught = error
        rendered = "\n".join(logs.output)
        for private in ("PRIVATE", USER, TENANT, BACKEND):
            self.assertNotIn(private, rendered)
        return SimpleNamespace(error=caught, answer=answer, isolated=isolated, delegation=delegation,
                               initialized=initialized, tool_calls=tool_calls, headers=headers, logs=rendered)

    async def test_auth_initialize_failure_gets_one_probe_and_original_error_is_preserved(self):
        for failure in (http_failure(401), http_failure(403), ExceptionGroup("PRIVATE", [http_failure(401)])):
            run = await self.run_call(original_error=failure)
            self.assertIs(run.error, failure)
            self.assertIsNone(run.answer)
            self.assertEqual(run.initialized, [0, 1])
            self.assertEqual(run.tool_calls, [])
            self.assertEqual(run.headers, ["Bearer PRIVATE ORIGINAL TOKEN", "Bearer PRIVATE REFRESHED TOKEN"])
            run.isolated.token.assert_awaited_once_with(PRINCIPAL, route="ontology")
            run.isolated.refresh_ontology_diagnostic.assert_awaited_once_with(PRINCIPAL, "PRIVATE ORIGINAL TOKEN")
            run.delegation.token.assert_not_awaited()
            self.assertIn("ontology_refresh_initialize status=completed", run.logs)

    async def test_default_off_and_agent_route_do_not_create_diagnostic_context(self):
        for options in ({"enabled": False}, {"route": "agent"}):
            run = await self.run_call(original_error=http_failure(401), **options)
            self.assertEqual(run.initialized, [0])
            run.delegation.isolated_ontology_diagnostic.assert_not_awaited()
            run.isolated.refresh_ontology_diagnostic.assert_not_awaited()
            run.delegation.token.assert_awaited_once_with(PRINCIPAL, route=options.get("route", "ontology"))

    async def test_success_transport_timeout_other_status_and_tool_errors_never_probe(self):
        run = await self.run_call()
        self.assertEqual(run.tool_calls, ["list_ontology_entities"])
        self.assertIn("PRIVATE ORIGINAL ANSWER", run.answer.content[0].text)
        run.isolated.refresh_ontology_diagnostic.assert_not_awaited()
        for failure in (http_failure(500), httpx.ConnectError("PRIVATE"), TimeoutError("PRIVATE")):
            run = await self.run_call(original_error=failure)
            self.assertIs(run.error, failure)
            run.isolated.refresh_ontology_diagnostic.assert_not_awaited()
        failure = http_failure(401)
        run = await self.run_call(tool_error=failure)
        self.assertIs(run.error, failure)
        self.assertEqual(run.tool_calls, ["list_ontology_entities"])
        run.isolated.refresh_ontology_diagnostic.assert_not_awaited()

    async def test_probe_unavailable_or_failed_never_substitutes_original_failure(self):
        failure = http_failure(401)
        for options in ({"unavailable": True}, {"probe_error": http_failure(403)},
                        {"probe_error": RuntimeError("PRIVATE")},
                        {"refresh_side_effect": RuntimeError("PRIVATE")}):
            run = await self.run_call(original_error=failure, **options)
            self.assertIs(run.error, failure)
            self.assertIsNone(run.answer)
            self.assertEqual(run.tool_calls, [])
            self.assertLessEqual(len(run.initialized), 2)

    async def test_whole_refresh_control_deadline_preserves_original_error(self):
        async def slow_refresh(*_):
            await asyncio.sleep(1)
        failure = http_failure(401)
        with patch("upstream.ONTOLOGY_REFRESH_DIAGNOSTIC_SECONDS", 0.001):
            run = await asyncio.wait_for(self.run_call(original_error=failure,
                refresh_side_effect=slow_refresh), timeout=0.5)
        self.assertIs(run.error, failure)
        self.assertEqual(run.initialized, [0])
        self.assertIn("categories=['timeout']", run.logs)

    async def test_cancellation_is_not_swallowed_or_converted_to_an_answer(self):
        cancel = asyncio.CancelledError()
        run = await self.run_call(original_error=http_failure(401), refresh_side_effect=cancel)
        self.assertIs(run.error, cancel)
        self.assertIsNone(run.answer)
        self.assertEqual(run.tool_calls, [])


if __name__ == "__main__":
    unittest.main()
