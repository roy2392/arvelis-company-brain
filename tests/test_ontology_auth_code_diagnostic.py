"""Offline controls for a default-off, one-use diagnostic sign-in endpoint."""
import asyncio
from contextlib import asynccontextmanager
import json
from pathlib import Path
import re
import sys
import time
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
from urllib.parse import parse_qs, urlencode, urlsplit

from cryptography.hazmat.primitives.asymmetric import rsa
import httpx
import jwt
import msal
from starlette.responses import JSONResponse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integrations/remote-mcp"))
import ontology_auth_code_diagnostic as diagnostic

TENANT = "11111111-1111-4111-8111-111111111111"
BACKEND = "22222222-2222-4222-8222-222222222222"
OPERATOR = "33333333-3333-4333-8333-333333333333"
OTHER = "44444444-4444-4444-8444-444444444444"
ORIGIN = "https://offline.example.test"
OFFLINE_CREDENTIAL = "-".join(("offline", "only", "fixture", "never", "accepted", "by", "Entra"))
OFFLINE_MARKER = "-".join(("private", "offline", "marker"))
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def settings():
    return SimpleNamespace(tenant_id=TENANT, client_id=BACKEND, client_secret=OFFLINE_CREDENTIAL,
        public_url=ORIGIN + "/mcp", workspace_id=TENANT, ontology_id=BACKEND)


def resource_token(**changes):
    now = int(time.time())
    return jwt.encode({"ver": "1.0", "tid": TENANT, "oid": OPERATOR, "appid": BACKEND,
        "aud": "https://api.fabric.microsoft.com", "iss": f"https://sts.windows.net/{TENANT}/",
        "scp": " ".join(sorted(diagnostic.SCOPE_NAMES)), "iat": now, "nbf": now, "exp": now + 300,
        **changes}, OFFLINE_CREDENTIAL, algorithm="HS256")


def identity_token(nonce="offline-nonce", **changes):
    now = int(time.time())
    return jwt.encode({"tid": TENANT, "oid": OPERATOR, "aud": BACKEND,
        "iss": f"https://login.microsoftonline.com/{TENANT}/v2.0", "nonce": nonce,
        "sub": "offline-subject", "iat": now, "nbf": now, "exp": now + 300,
        **changes}, KEY, algorithm="RS256")


class ClaimsTests(unittest.TestCase):
    def test_diagnostic_runtime_module_is_in_explicit_image_context(self):
        root = Path(__file__).resolve().parents[1]
        ignore_lines = (root / ".dockerignore").read_text().splitlines()
        self.assertIn("**", ignore_lines)
        self.assertIn("!integrations/remote-mcp/ontology_auth_code_diagnostic.py", ignore_lines)
        self.assertIn("COPY integrations/remote-mcp/ /app/integrations/remote-mcp/",
                      (root / "integrations/remote-mcp/Dockerfile").read_text())

    def test_resource_token_exact_identity_client_scopes_and_time(self):
        self.assertTrue(diagnostic._resource_token_matches(resource_token(), settings(), OPERATOR))
        for changes in ({"oid": OTHER}, {"tid": OTHER}, {"appid": OTHER}, {"aud": BACKEND},
                        {"iss": "https://untrusted.example.test"}, {"scp": "Item.Read.All"},
                        {"scp": " ".join(diagnostic.SCOPE_NAMES) + " user_impersonation"},
                        {"exp": time.time() - 1}, {"nbf": time.time() + 300}, {"exp": True},
                        {"scp": []}):
            with self.subTest(changes=changes.keys()):
                self.assertFalse(diagnostic._resource_token_matches(resource_token(**changes), settings(), OPERATOR))

    def test_id_token_requires_real_signature_operator_and_nonce(self):
        jwks = Mock()
        jwks.get_signing_key_from_jwt.return_value.key = KEY.public_key()
        window = diagnostic.DiagnosticWindow(OPERATOR, time.time() + 600)
        self.assertTrue(diagnostic._verified_operator(identity_token(), settings(), window, "offline-nonce", jwks))
        for token in (identity_token(oid=OTHER), identity_token(aud=OTHER), identity_token(aud=[BACKEND, OTHER]), identity_token(tid=OTHER),
                      identity_token(nonce="wrong"), identity_token(exp=int(time.time()) - 60),
                      jwt.encode({"oid": OPERATOR}, OFFLINE_CREDENTIAL, algorithm="HS256")):
            self.assertFalse(diagnostic._verified_operator(token, settings(), window, "offline-nonce", jwks))

    def test_window_cannot_be_unbounded(self):
        for expiry in (time.time() - 1, time.time() + 901, float("inf"), True):
            with self.assertRaises(ValueError):
                diagnostic.DiagnosticWindow(OPERATOR, expiry)

    def test_msal_cache_is_memory_only_and_excludes_refresh_scope(self):
        with patch.object(diagnostic.msal, "ConfidentialClientApplication") as factory:
            diagnostic._make_client(settings())
        config = factory.call_args.kwargs
        self.assertIs(type(config["token_cache"]), msal.TokenCache)
        self.assertEqual(config["exclude_scopes"], ["offline_access"])
        self.assertEqual(config["http_cache"], {})
        self.assertFalse(config["enable_pii_log"])
        self.assertEqual(config["timeout"], 5)


class BrowserFlowTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = Mock()
        def begin(**kwargs):
            flow = {"state": "offline-state", "code_verifier": OFFLINE_MARKER,
                    "nonce": "offline-nonce", "redirect_uri": kwargs["redirect_uri"]}
            query = {"client_id": BACKEND, "response_type": "code", "response_mode": "form_post",
                "prompt": kwargs["prompt"], "redirect_uri": kwargs["redirect_uri"], "state": flow["state"],
                "scope": " ".join([*diagnostic.SCOPES, "openid", "profile"]), "nonce": flow["nonce"],
                "code_challenge_method": "S256", "code_challenge": "offline-challenge"}
            flow["auth_uri"] = f"https://login.microsoftonline.com/{TENANT}/oauth2/v2.0/authorize?" + urlencode(query)
            return flow
        self.client.initiate_auth_code_flow.side_effect = begin
        self.client.acquire_token_by_auth_code_flow.side_effect = lambda *a, **k: {
            "access_token": resource_token(), "id_token": identity_token()}
        self.verifier = Mock(return_value=True)
        self.probe = AsyncMock(return_value={"status": "completed", "tool_count": 3})
        self.base_calls = []
        async def base(scope, receive, send):
            self.base_calls.append((scope["path"], scope["method"]))
            await JSONResponse({"status": "base_auth_still_required"}, status_code=401)(scope, receive, send)
        self.window = diagnostic.DiagnosticWindow(OPERATOR, time.time() + 600)
        self.wrapper = diagnostic.OntologyAuthCodeDiagnostic(base, settings(), self.window,
            client_factory=lambda _: self.client, operator_verifier=self.verifier, probe=self.probe)
        self.http = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.wrapper), base_url=ORIGIN)

    async def asyncTearDown(self):
        if self.wrapper._expiry:
            self.wrapper._expiry.cancel()
        await self.http.aclose()

    async def start(self):
        landing = await self.http.get(diagnostic.START)
        self.assertEqual(landing.headers["referrer-policy"], "same-origin")
        self.assertEqual(landing.headers["content-security-policy"],
            "default-src 'none'; form-action 'self' https://login.microsoftonline.com; frame-ancestors 'none'; base-uri 'none'")
        csrf = re.search(r'name="csrf" value="([^"]+)"', landing.text)[1]
        self.assertIn("Secure", landing.headers["set-cookie"])
        self.assertIn("HttpOnly", landing.headers["set-cookie"])
        self.assertIn("SameSite=none", landing.headers["set-cookie"])
        response = await self.http.post(diagnostic.START, data={"csrf": csrf}, headers={"Origin": ORIGIN})
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["referrer-policy"], "no-referrer")
        self.assertEqual(response.headers["content-security-policy"], diagnostic.HEADERS["Content-Security-Policy"])
        query = parse_qs(urlsplit(response.headers["location"]).query)
        self.assertEqual(query["prompt"], ["select_account"])
        self.assertEqual(query["client_id"], [BACKEND])
        self.assertEqual(set(query["scope"][0].split()), set(diagnostic.SCOPES) | {"openid", "profile"})
        return query["state"][0]

    async def callback(self, state, **fields):
        return await self.http.post(diagnostic.CALLBACK,
            data={"state": state, "code": OFFLINE_MARKER, **fields},
            headers={"Origin": "https://login.microsoftonline.com"})

    async def test_happy_path_one_use_no_business_payload_and_original_auth_unchanged(self):
        state = await self.start()
        response = await self.callback(state)
        self.assertEqual(response.json()["status"], "control_finished")
        self.assertFalse(response.json()["production_route_changed"])
        self.assertTrue(response.json()["identity_signature_verified"])
        self.assertNotIn(OFFLINE_MARKER, response.text)
        self.assertIsNone(self.wrapper._flow)
        self.client.acquire_token_by_auth_code_flow.assert_called_once()
        self.probe.assert_awaited_once()
        self.assertEqual((await self.callback(state)).status_code, 400)
        self.assertEqual((await self.http.get(diagnostic.START)).status_code, 409)
        self.assertEqual((await self.http.post("/mcp")).status_code, 401)
        self.assertEqual(self.base_calls, [("/mcp", "POST")])

    async def test_start_needs_same_origin_and_csrf_before_msal(self):
        for origin in (None, "null", "https://attacker.example.test"):
            response = await self.http.post(diagnostic.START, data={"csrf": "unknown"},
                headers={"Origin": origin} if origin else {})
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.headers["referrer-policy"], "no-referrer")
            self.assertEqual(response.headers["content-security-policy"], diagnostic.HEADERS["Content-Security-Policy"])
        self.client.initiate_auth_code_flow.assert_not_called()

    async def test_wrong_state_or_cookie_never_redeems_or_probes(self):
        state = await self.start()
        response = await self.callback("wrong-state")
        self.assertEqual(response.status_code, 400)
        self.http.cookies.clear()
        self.assertEqual((await self.callback(state)).status_code, 400)
        self.client.acquire_token_by_auth_code_flow.assert_not_called()
        self.probe.assert_not_awaited()

    async def test_wrong_signed_operator_never_probes(self):
        state = await self.start()
        self.verifier.return_value = False
        self.assertEqual((await self.callback(state)).status_code, 403)
        self.probe.assert_not_awaited()

    async def test_changed_resource_scope_never_probes(self):
        state = await self.start()
        self.client.acquire_token_by_auth_code_flow.side_effect = lambda *a, **k: {
            "access_token": resource_token(scp="Item.Read.All"), "id_token": identity_token()}
        self.assertEqual((await self.callback(state)).status_code, 403)
        self.probe.assert_not_awaited()

    async def test_window_expiring_during_identity_check_prevents_probe(self):
        state = await self.start()
        def verify(*args):
            self.wrapper.window = SimpleNamespace(operator_id=OPERATOR, expires_at=time.time() - 1)
            return True
        self.wrapper.operator_verifier = verify
        self.assertEqual((await self.callback(state)).json()["status"], "control_expired")
        self.probe.assert_not_awaited()

    async def test_consent_required_is_terminal_without_token_request(self):
        state = await self.start()
        response = await self.callback(state, error="consent_required", error_description=OFFLINE_MARKER)
        self.assertEqual(response.json(), {"status": "authorization_unavailable", "error_code": "consent_required"})
        self.client.acquire_token_by_auth_code_flow.assert_not_called()
        self.probe.assert_not_awaited()
        self.assertIsNone(self.wrapper._flow)
        self.assertEqual((await self.http.get(diagnostic.START)).status_code, 409)

    async def test_interaction_required_remains_terminal_without_automatic_retry(self):
        state = await self.start()
        response = await self.callback(state, error="interaction_required", error_description=OFFLINE_MARKER)
        self.assertEqual(response.json(), {"status": "authorization_unavailable", "error_code": "interaction_required"})
        self.client.acquire_token_by_auth_code_flow.assert_not_called()
        self.probe.assert_not_awaited()
        self.assertIsNone(self.wrapper._flow)
        self.assertEqual((await self.http.get(diagnostic.START)).status_code, 409)

    async def test_provider_cannot_change_account_choice_into_forced_consent(self):
        begin = self.client.initiate_auth_code_flow.side_effect
        self.client.initiate_auth_code_flow.side_effect = lambda **kwargs: begin(**{**kwargs, "prompt": "consent"})
        landing = await self.http.get(diagnostic.START)
        csrf = re.search(r'name="csrf" value="([^"]+)"', landing.text)[1]
        response = await self.http.post(diagnostic.START, data={"csrf": csrf}, headers={"Origin": ORIGIN})
        self.assertEqual(response.json(), {"status": "authorization_configuration_invalid"})
        self.assertNotIn("location", response.headers)
        self.assertIsNone(self.wrapper._flow)
        self.client.acquire_token_by_auth_code_flow.assert_not_called()
        self.probe.assert_not_awaited()

    async def test_expired_state_and_duplicate_fields_never_redeem(self):
        state = await self.start()
        self.wrapper._flow["deadline"] = time.time() - 1
        self.assertEqual((await self.callback(state)).status_code, 400)
        self.client.acquire_token_by_auth_code_flow.assert_not_called()
        duplicate = await self.http.post(diagnostic.CALLBACK, content="state=a&state=b&code=c",
            headers={"Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(duplicate.json()["status"], "control_unavailable")

    async def test_concurrent_replay_only_one_probe_and_oversized_form_rejected(self):
        state = await self.start()
        results = await asyncio.gather(self.callback(state), self.callback(state))
        self.assertEqual(sorted(r.status_code for r in results), [200, 400])
        self.client.acquire_token_by_auth_code_flow.assert_called_once()
        self.probe.assert_awaited_once()
        response = await self.http.post(diagnostic.CALLBACK, content="state=" + "x" * 16384,
            headers={"Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(response.status_code, 503)

    async def test_request_constraints_and_exception_are_sanitized(self):
        state = await self.start()
        self.client.acquire_token_by_auth_code_flow.side_effect = RuntimeError(OFFLINE_MARKER)
        response = await self.callback(state)
        self.assertEqual(response.json(), {"status": "control_unavailable"})
        self.assertNotIn(OFFLINE_MARKER, response.text)
        self.probe.assert_not_awaited()
        self.assertEqual((await self.http.get(diagnostic.START + "?code=unknown")).status_code, 404)
        self.assertEqual((await self.http.get(diagnostic.START, headers={"Host": "other.example.test"})).status_code, 404)

    async def test_forwarded_protocol_requires_explicit_aca_mode_and_exact_header(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.wrapper),
                                     base_url="http://offline.example.test") as plain:
            self.assertEqual((await plain.get(diagnostic.START, headers={"X-Forwarded-Proto": "https"})).status_code, 404)
        aca = settings()
        aca.public_url = "https://offline.example.azurecontainerapps.io/mcp"
        wrapper = diagnostic.OntologyAuthCodeDiagnostic(self.wrapper.app, aca, self.window, trust_aca_ingress=True)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=wrapper),
                                     base_url="http://offline.example.azurecontainerapps.io") as forwarded:
            for value in (None, "http", "https,http"):
                self.assertEqual((await forwarded.get(diagnostic.START,
                    headers={"X-Forwarded-Proto": value} if value else {})).status_code, 404)
            self.assertEqual((await forwarded.get(diagnostic.START, headers={"X-Forwarded-Proto": "https"})).status_code, 200)
        with self.assertRaises(ValueError):
            diagnostic.OntologyAuthCodeDiagnostic(self.wrapper.app, settings(), self.window, trust_aca_ingress=True)

    async def test_real_pinned_msal_uses_auth_code_pkce_and_never_obo_refresh(self):
        requests = []
        nonce = None
        def response(value):
            return SimpleNamespace(status_code=200, text=json.dumps(value), headers={})
        class IdentityHttp:
            def get(self, url, **kwargs):
                self_outer.assertTrue(url.endswith("/.well-known/openid-configuration"))
                return response({"authorization_endpoint": f"https://login.microsoftonline.com/{TENANT}/oauth2/v2.0/authorize",
                    "token_endpoint": f"https://login.microsoftonline.com/{TENANT}/oauth2/v2.0/token",
                    "issuer": f"https://login.microsoftonline.com/{TENANT}/v2.0"})
            def post(self, url, data, **kwargs):
                requests.append({"grant_type": data["grant_type"], "scope": set(data["scope"].split()),
                                 "has_verifier": bool(data.get("code_verifier")), "has_assertion": "assertion" in data})
                return response({"access_token": resource_token(), "id_token": identity_token(nonce=nonce),
                                 "token_type": "Bearer", "expires_in": 300})
        self_outer = self
        real_client = msal.ConfidentialClientApplication(BACKEND, client_credential=OFFLINE_CREDENTIAL,
            authority=f"https://login.microsoftonline.com/{TENANT}", http_client=IdentityHttp(),
            instance_discovery=False, exclude_scopes=["offline_access"], token_cache=msal.TokenCache())
        self.wrapper.client_factory = lambda _: real_client
        state = await self.start()
        nonce = self.wrapper._flow["nonce"]
        jwks = Mock()
        jwks.get_signing_key_from_jwt.return_value.key = KEY.public_key()
        self.wrapper.operator_verifier = lambda *args: diagnostic._verified_operator(*args, jwks=jwks)
        result = await self.callback(state)
        self.assertEqual(result.json()["status"], "control_finished")
        self.assertEqual(requests, [{"grant_type": "authorization_code", "scope": set(diagnostic.SCOPES) | {"openid", "profile"},
                                    "has_verifier": True, "has_assertion": False}])


class ProbeTests(unittest.IsolatedAsyncioTestCase):
    async def test_initialize_401_is_sanitized_and_not_reported_as_a_fix(self):
        client = httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(200, request=request)))
        @asynccontextmanager
        async def transport(*args, **kwargs):
            request = httpx.Request("POST", "https://api.fabric.microsoft.com/private-offline-endpoint")
            response = httpx.Response(401, request=request,
                headers={"WWW-Authenticate": 'Bearer error="invalid_request"'}, text=OFFLINE_MARKER)
            raise httpx.HTTPStatusError(OFFLINE_MARKER, request=request, response=response)
            yield
        with patch.object(diagnostic.httpx, "AsyncClient", return_value=client), \
             patch.object(diagnostic, "streamable_http_client", transport):
            receipt = await diagnostic.probe_ontology(OFFLINE_MARKER, settings())
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["stage"], "fabric_initialize")
        self.assertEqual(receipt["metadata_http_status"], 200)
        self.assertFalse(receipt["initialize_completed"])
        self.assertEqual(receipt["http_statuses"], [401])
        self.assertEqual(receipt["auth_errors"], ["invalid_request"])
        self.assertNotIn(OFFLINE_MARKER, json.dumps(receipt))


class CoreWiringTests(unittest.IsolatedAsyncioTestCase):
    async def test_default_off_and_expired_window_leave_route_unavailable(self):
        from app import create_app
        from test_remote_mcp import settings as core_settings
        for changes in ({}, {"ontology_auth_code_diagnostic_until": int(time.time()) - 10,
                             "diagnostic_operator_id": OPERATOR}):
            app = create_app(core_settings(**changes), verifier=Mock(), jobs=Mock(), upstream=Mock())
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://brain.example.com") as client:
                self.assertEqual((await client.get(diagnostic.START)).status_code, 404)
            self.assertFalse(app.user_middleware)

    async def test_active_window_is_opt_in_and_original_bearer_auth_remains(self):
        from app import create_app
        from test_remote_mcp import settings as core_settings
        verifier = Mock(verify=AsyncMock(return_value=None))
        app = create_app(core_settings(ontology_auth_code_diagnostic_until=int(time.time()) + 300,
            diagnostic_operator_id=OPERATOR), verifier=verifier, jobs=Mock(), upstream=Mock())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://brain.example.com") as client:
            self.assertEqual((await client.get(diagnostic.START)).status_code, 200)
            self.assertEqual((await client.post("/mcp")).status_code, 401)
        verifier.verify.assert_awaited_once_with("")

    async def test_settings_explicit_expiry_operator_and_proxy_constraints(self):
        from test_remote_mcp import settings as core_settings
        self.assertEqual(core_settings().ontology_auth_code_diagnostic_until, 0)
        self.assertFalse(core_settings().ontology_auth_code_trust_aca_ingress)
        for changes in ({"ontology_auth_code_diagnostic_until": True},
                        {"ontology_auth_code_diagnostic_until": int(time.time()) + 901, "diagnostic_operator_id": OPERATOR},
                        {"ontology_auth_code_diagnostic_until": int(time.time()) + 300},
                        {"ontology_auth_code_trust_aca_ingress": "true"},
                        {"ontology_auth_code_trust_aca_ingress": True}):
            with self.assertRaises(ValueError):
                core_settings(**changes)

    async def test_probe_only_metadata_initialize_discovery_with_fixed_target_header(self):
        recorded = []
        def handler(request):
            recorded.append(request)
            return httpx.Response(200, request=request)
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        session = SimpleNamespace(initialize=AsyncMock(), list_tools=AsyncMock(return_value=SimpleNamespace(
            tools=[SimpleNamespace(name=x) for x in ("ask_ontology", "list_ontology_entities", "list_ontology_rules")], nextCursor=None)))
        @asynccontextmanager
        async def transport(endpoint, http_client):
            self.assertTrue(endpoint.endswith("/ontologyEndpoint"))
            self.assertIs(http_client, client)
            yield (None, None, None)
        @asynccontextmanager
        async def session_context(*a, **k):
            yield session
        def factory(**kwargs):
            self.assertFalse(kwargs["follow_redirects"])
            self.assertEqual(kwargs["headers"]["x-ms-fabric-skill"], "fabriciq-ontology-cli")
            client.headers.update(kwargs["headers"])
            return client
        with patch.object(diagnostic.httpx, "AsyncClient", side_effect=factory), \
             patch.object(diagnostic, "streamable_http_client", transport), \
             patch.object(diagnostic, "ClientSession", session_context):
            receipt = await diagnostic.probe_ontology(OFFLINE_MARKER, settings())
        self.assertEqual(receipt["status"], "completed")
        self.assertTrue(receipt["expected_read_tools_present"])
        self.assertEqual(len(recorded), 1)
        self.assertEqual(recorded[0].method, "GET")
        self.assertEqual(recorded[0].headers["x-ms-fabric-skill"], "fabriciq-ontology-cli")
        session.initialize.assert_awaited_once()
        session.list_tools.assert_awaited_once()
        self.assertNotIn(OFFLINE_MARKER, json.dumps(receipt))


if __name__ == "__main__":
    unittest.main()
