import asyncio
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from cryptography.hazmat.primitives.asymmetric import rsa
import httpx
import jwt

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import validate_mcp_absent_scope as scope_check
from test_validate_mcp_client_policy import CONFIG, TARGET, TENANT, BACKEND, NATIVE, CLAUDE, state

USER = "00000000-0000-0000-0000-000000000010"
SERVICE_PRINCIPAL = "00000000-0000-0000-0000-000000000011"
# Clearly synthetic values for offline transport tests, never live credentials.
OFFLINE_TOKEN = "-".join(("offline", "token"))
PRIVATE_MARKER = "-".join(("PRIVATE", "offline", "marker"))
ASSIGNMENTS = {
    "backend": {"appId": BACKEND, "accountEnabled": True, "appRoleAssignmentRequired": False, "appRoles": []},
    "claude": {"appId": CLAUDE, "id": SERVICE_PRINCIPAL, "accountEnabled": True},
}


class TokenFixture:
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.jwks = SimpleNamespace(get_signing_key_from_jwt=lambda token: SimpleNamespace(key=cls.key.public_key()))

    def token(self, *, delegated=False, changes=None, missing=()):
        now = int(time.time())
        claims = {"iss": CONFIG["issuer"], "aud": BACKEND, "tid": TENANT,
            "oid": USER if delegated else SERVICE_PRINCIPAL, "azp": NATIVE if delegated else CLAUDE,
            "ver": "2.0", "iat": now, "nbf": now, "exp": now + 3600}
        if delegated:
            claims["scp"] = "tool.execute"
        claims.update(changes or {})
        for field in missing:
            claims.pop(field, None)
        return jwt.encode(claims, self.key, algorithm="RS256")

    def verify(self, token, *, delegated=False):
        return scope_check.verified_claims(token, CONFIG, expected_client=NATIVE if delegated else CLAUDE,
            absent_scope=not delegated, jwks=self.jwks, expected_oid=None if delegated else SERVICE_PRINCIPAL)


class SignedTokenTests(TokenFixture, unittest.TestCase):
    def test_signature_valid_roleless_and_delegated_shapes(self):
        self.assertGreater(self.verify(self.token()), time.time())
        self.assertGreater(self.verify(self.token(delegated=True), delegated=True), time.time())

    def test_all_other_verifier_predicates_are_independent_preconditions(self):
        changes = [{"aud": NATIVE}, {"aud": [BACKEND]}, {"iss": "https://evil.example.com"},
            {"tid": NATIVE}, {"azp": NATIVE}, {"ver": "1.0"}, {"oid": "invalid"}, {"oid": USER},
            {"exp": time.time() - 1}, {"exp": time.time() + 60},
            {"iat": time.time() + 600}, {"nbf": time.time() + 600}]
        for change in changes:
            with self.subTest(change=change), self.assertRaises(scope_check.ScopeCheckFailure):
                self.verify(self.token(changes=change))
        for field in scope_check.REQUIRED_CLAIMS:
            with self.subTest(missing=field), self.assertRaises(scope_check.ScopeCheckFailure):
                self.verify(self.token(missing=(field,)))
        other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        claims = jwt.decode(self.token(), options={"verify_signature": False})
        with self.assertRaises(scope_check.ScopeCheckFailure):
            self.verify(jwt.encode(claims, other, algorithm="RS256"))

    def test_absent_scope_does_not_accept_empty_scope_or_app_roles(self):
        for claims in ({"scp": ""}, {"scp": "tool.execute"}, {"roles": []}, {"roles": ["tool.execute"]}):
            with self.subTest(claims=claims), self.assertRaises(scope_check.ScopeCheckFailure):
                self.verify(self.token(changes=claims))
        for claims in ({"scp": "tool.read"}, {"scp": []}):
            with self.subTest(delegated=claims), self.assertRaises(scope_check.ScopeCheckFailure):
                self.verify(self.token(delegated=True, changes=claims), delegated=True)

    def test_existing_assignment_policy_and_confidential_principal_must_match(self):
        self.assertEqual(scope_check.check_assignments(ASSIGNMENTS, CONFIG, CLAUDE), SERVICE_PRINCIPAL)
        for section, field, value in (("backend", "appRoleAssignmentRequired", True),
                ("backend", "appRoles", [{}]), ("backend", "accountEnabled", False),
                ("backend", "appId", NATIVE), ("claude", "appId", NATIVE),
                ("claude", "accountEnabled", False), ("claude", "id", "invalid")):
            changed = copy.deepcopy(ASSIGNMENTS)
            changed[section][field] = value
            with self.subTest(field=field), self.assertRaises(scope_check.ScopeCheckFailure):
                scope_check.check_assignments(changed, CONFIG, CLAUDE)


class RequestTests(unittest.IsolatedAsyncioTestCase):
    async def test_one_exact_tenant_token_request_and_no_redirect(self):
        calls = []
        def respond(request):
            calls.append(request)
            self.assertEqual(str(request.url), f"https://login.microsoftonline.com/{TENANT}/oauth2/v2.0/token")
            from urllib.parse import parse_qs
            self.assertEqual(parse_qs(request.content.decode()), {
                "client_id": [CLAUDE], "client_secret": ["offline-secret"],
                "grant_type": ["client_credentials"], "scope": [CONFIG["login_scope"]]})
            return httpx.Response(200, json={"access_token": OFFLINE_TOKEN, "token_type": "Bearer"})
        result = await scope_check.acquire_roleless(CONFIG, CLAUDE, "offline-secret", transport=httpx.MockTransport(respond))
        self.assertEqual(result, OFFLINE_TOKEN)
        self.assertEqual(len(calls), 1)
        calls.clear()
        def redirect(request):
            calls.append(request)
            return httpx.Response(302, headers={"Location": "https://evil.example.com"})
        with self.assertRaises(scope_check.ScopeCheckFailure):
            await scope_check.acquire_roleless(CONFIG, CLAUDE, "offline-secret", transport=httpx.MockTransport(redirect))
        self.assertEqual(len(calls), 1)

    async def test_token_errors_never_expose_response_or_secret(self):
        for status, payload in ((400, {"error_description": "PRIVATE secret token"}),
                (200, {"access_token": PRIVATE_MARKER, "refresh_token": PRIVATE_MARKER, "token_type": "Bearer"}),
                (200, {"access_token": PRIVATE_MARKER, "token_type": "unexpected"})):
            with self.subTest(status=status), self.assertRaises(scope_check.ScopeCheckFailure) as caught:
                await scope_check.acquire_roleless(CONFIG, CLAUDE, "PRIVATE secret", transport=httpx.MockTransport(
                    lambda request: httpx.Response(status, json=payload)))
            self.assertNotIn("PRIVATE", str(caught.exception))

    async def test_rejection_requires_exact_safe_401_without_redirects(self):
        metadata = CONFIG["public_url"].removesuffix("/mcp") + "/.well-known/oauth-protected-resource/mcp"
        headers = {"WWW-Authenticate": f'Bearer resource_metadata="{metadata}", scope="{CONFIG["login_scope"]}"',
                   "Cache-Control": "no-store"}
        good = {"error": "unauthorized"}
        def respond(request):
            self.assertEqual(request.headers["Authorization"], "Bearer offline-token")
            self.assertEqual(json.loads(request.content)["method"], "initialize")
            return httpx.Response(401, headers=headers, json=good)
        await scope_check.negative_probe(CONFIG, "offline-token", transport=httpx.MockTransport(respond))
        for code, body, changed_headers in ((403, good, headers), (200, good, headers),
                (401, {**good, "data": "PRIVATE"}, headers), (401, good, {}),
                (302, {}, {"Location": "https://evil.example.com"})):
            calls = []
            def invalid(request):
                calls.append(request)
                return httpx.Response(code, headers=changed_headers, json=body)
            with self.subTest(code=code), self.assertRaises(scope_check.ScopeCheckFailure):
                await scope_check.negative_probe(CONFIG, "offline-token", transport=httpx.MockTransport(invalid))
            self.assertEqual(len(calls), 1)


class WorkflowTests(TokenFixture, unittest.IsolatedAsyncioTestCase):
    async def run_case(self, *, positive=None, negative=None, read_cloud=None, assignment_reader=None,
                       credential_loader=None):
        self.loader = credential_loader or Mock(return_value="PRIVATE-existing-secret")
        self.acquire = AsyncMock(return_value=self.token())
        self.positive = positive or AsyncMock()
        self.negative = negative or AsyncMock()
        return await scope_check.run_check(CONFIG, TARGET, self.token(delegated=True), self.loader,
            read_cloud=read_cloud or Mock(return_value=state()),
            assignment_reader=assignment_reader or Mock(return_value=copy.deepcopy(ASSIGNMENTS)),
            acquire=self.acquire, positive=self.positive, negative=self.negative, jwks=self.jwks)

    async def test_live_positive_control_precedes_any_credential_read_or_request(self):
        result = await self.run_case(positive=AsyncMock(side_effect=RuntimeError("PRIVATE failure")))
        self.assertFalse(result["passed"])
        self.assertEqual(result["token_acquisition_attempts"], 0)
        self.loader.assert_not_called()
        self.acquire.assert_not_called()
        self.assertNotIn("PRIVATE", json.dumps(result))

    async def test_non_string_controlled_error_is_sanitized_without_escape(self):
        result = await self.run_case(negative=AsyncMock(side_effect=scope_check.ScopeCheckFailure([PRIVATE_MARKER])))
        self.assertFalse(result["passed"])
        self.assertEqual(result["error_code"], "validation_failed")
        self.assertNotIn(PRIVATE_MARKER, json.dumps(result))

    async def test_loader_timeout_prevents_token_acquisition_even_if_worker_finishes_later(self):
        started, release, finished = threading.Event(), threading.Event(), threading.Event()
        def delayed_loader():
            started.set()
            release.wait(2)
            finished.set()
            return PRIVATE_MARKER
        loader = Mock(side_effect=delayed_loader)
        try:
            with patch.object(scope_check, "CREDENTIAL_READ_TIMEOUT_SECONDS", 0.02):
                result = await asyncio.wait_for(self.run_case(credential_loader=loader), timeout=1)
            self.assertTrue(started.is_set())
            self.assertFalse(result["passed"])
            self.assertEqual(result["error_code"], "workflow_timeout")
            self.assertEqual(result["token_acquisition_attempts"], 0)
            self.acquire.assert_not_awaited()
            self.negative.assert_not_awaited()
        finally:
            release.set()
            await asyncio.to_thread(finished.wait, 1)
        self.acquire.assert_not_awaited()

    async def test_success_requires_both_controls_and_retains_only_sanitized_evidence(self):
        result = await self.run_case()
        self.assertTrue(result["passed"])
        self.assertEqual(result["token_acquisition_attempts"], 1)
        self.assertEqual(self.positive.await_count, 2)
        self.loader.assert_called_once()
        self.acquire.assert_awaited_once()
        self.negative.assert_awaited_once()
        for sensitive in ("PRIVATE", self.token(), USER, SERVICE_PRINCIPAL):
            self.assertNotIn(sensitive, json.dumps(result))

    async def test_failed_after_control_or_drift_never_passes(self):
        result = await self.run_case(positive=AsyncMock(side_effect=[None, RuntimeError("PRIVATE failure")]))
        self.assertFalse(result["passed"])
        changed = state()
        changed["app"]["properties"]["latestReadyRevisionName"] = "test-app--different"
        result = await self.run_case(read_cloud=Mock(side_effect=[state(), changed]))
        self.assertFalse(result["passed"])
        changed_assignment = copy.deepcopy(ASSIGNMENTS)
        changed_assignment["backend"]["appRoleAssignmentRequired"] = True
        result = await self.run_case(assignment_reader=Mock(side_effect=[ASSIGNMENTS, changed_assignment]))
        self.assertFalse(result["passed"])

    async def test_wrong_config_or_assignment_stops_before_secret_access(self):
        loader = Mock()
        with patch("socket.socket.connect", side_effect=AssertionError("Network forbidden")):
            result = await scope_check.run_check(CONFIG | {"login_scope": "https://graph.microsoft.com/.default"},
                TARGET, self.token(delegated=True), loader)
        self.assertFalse(result["passed"])
        loader.assert_not_called()
        changed = copy.deepcopy(ASSIGNMENTS)
        changed["backend"]["appRoleAssignmentRequired"] = True
        result = await self.run_case(assignment_reader=Mock(return_value=changed))
        self.assertFalse(result["passed"])
        self.loader.assert_not_called()


class OfflineAndFileTests(unittest.TestCase):
    def test_default_plan_does_not_read_credentials_or_access_network(self):
        with patch("socket.socket.connect", side_effect=AssertionError("Network forbidden")), \
                patch.object(scope_check, "read_existing_credential", side_effect=AssertionError("Read forbidden")):
            plan = scope_check.offline_plan(CONFIG, CLAUDE)
        self.assertEqual(plan["network_calls"], 0)
        self.assertEqual(plan["credential_reads"], 0)
        self.assertEqual(plan["token_requests"], 0)

    @unittest.skipUnless(os.name == "posix", "Private handoff reads require POSIX ownership checks")
    def test_existing_credential_reader_refuses_symlinks_and_shared_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "existing"
            path.write_text("offline-secret")
            path.chmod(0o600)
            self.assertEqual(scope_check.read_existing_credential(path), "offline-secret")
            link = Path(directory) / "link"
            link.symlink_to(path)
            with self.assertRaises(scope_check.ScopeCheckFailure):
                scope_check.read_existing_credential(link)
            path.chmod(0o644)
            with self.assertRaises(scope_check.ScopeCheckFailure):
                scope_check.read_existing_credential(path)
            self.assertEqual(path.read_text(), "offline-secret")


if __name__ == "__main__":
    unittest.main()
