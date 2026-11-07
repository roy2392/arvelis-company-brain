"""Remote boundary tests: real JWT verification, ASGI MCP, isolation and failures."""
import asyncio
from contextlib import asynccontextmanager
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from azure.core.exceptions import (ClientAuthenticationError, HttpResponseError, ResourceNotFoundError,
                                   ServiceRequestError, ServiceResponseError)

REMOTE = Path(__file__).resolve().parents[1] / "integrations/remote-mcp"
sys.path.insert(0, str(REMOTE))
from app import create_app
from auth import EntraVerifier, FabricDelegation, Principal, safe_token_metadata
from jobs import BlobJobs, result, transient_storage_error
from settings import Settings
from upstream import FabricUpstream, safe_failure_details, safe_auth_challenge
from mcp.shared.exceptions import McpError
from mcp import types

TENANT = "11111111-1111-4111-8111-111111111111"
BACKEND = "22222222-2222-4222-8222-222222222222"
CLIENT = "33333333-3333-4333-8333-333333333333"
USER = "44444444-4444-4444-8444-444444444444"
OTHER = "55555555-5555-4555-8555-555555555555"


def settings(**overrides):
    secret_marker = "-".join(("test", "only", "not", "a", "credential"))
    values = dict(tenant_id=TENANT, client_id=BACKEND, client_secret=secret_marker,
        allowed_client_ids=frozenset({CLIENT}), public_url="https://brain.example.com/mcp",
        storage_account_url="https://testonly.blob.core.windows.net", storage_container="mcp-jobs",
        workspace_id=TENANT, ontology_id=BACKEND, agent_id=CLIENT, agent_tool_name="DataAgent_Test")
    return Settings(**(values | overrides))


def payload(value):
    return json.loads(value.content[0].text)


class AuthTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.keys = Mock()
        self.keys.get_signing_key_from_jwt.return_value = SimpleNamespace(key=self.private.public_key())
        self.verifier = EntraVerifier(settings(), self.keys)
        now = int(time.time())
        self.claims = {"iss": settings().issuer, "aud": BACKEND, "tid": TENANT, "oid": USER,
                       "azp": CLIENT, "scp": "tool.execute", "ver": "2.0", "iat": now, "nbf": now, "exp": now + 600}

    def encode(self, changes=None):
        return jwt.encode(self.claims | (changes or {}), self.private, algorithm="RS256")

    async def test_valid_delegated_identity_and_no_token_in_repr(self):
        token = self.encode()
        user = await self.verifier.verify(token)
        self.assertEqual(user.object_id, USER)
        self.assertNotIn(token, repr(user))
        self.assertNotIn(settings().client_secret, repr(settings()))

    async def test_rejects_wrong_audience_tenant_issuer_client_scope_version_and_expiry(self):
        for claims in [{"aud": "https://api.fabric.microsoft.com"}, {"tid": OTHER},
                       {"iss": "https://evil.example.com"}, {"azp": OTHER},
                       {"scp": "tool.read"}, {"ver": "1.0"}, {"exp": int(time.time()) - 1},
                       {"oid": "invalid"}]:
            with self.subTest(claims=claims):
                self.assertIsNone(await self.verifier.verify(self.encode(claims)))

    async def test_rejects_invalid_signature_and_app_only_identity(self):
        other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.assertIsNone(await self.verifier.verify(jwt.encode(self.claims, other_key, algorithm="RS256")))
        claims = dict(self.claims)
        claims.pop("scp")
        claims["roles"] = ["tool.execute"]
        self.assertIsNone(await self.verifier.verify(jwt.encode(claims, self.private, algorithm="RS256")))

    async def test_obo_exchanges_incoming_token_for_fabric_audience(self):
        client = Mock()
        token_marker = "-".join(("fabric", "only", "token"))
        client.acquire_token_on_behalf_of.return_value = {"access_token": token_marker}
        principal = Principal(TENANT, USER, CLIENT, "gateway-only-token", int(time.time()) + 600)
        delegated = await FabricDelegation(settings(), client).token(principal)
        self.assertEqual(delegated, "fabric-only-token")
        client.acquire_token_on_behalf_of.assert_called_once_with(
            user_assertion="gateway-only-token", scopes=["https://api.fabric.microsoft.com/.default"])

    async def test_ontology_obo_uses_existing_permissions_on_advertised_fabric_resource(self):
        client = Mock()
        token_marker = "synthetic token for an offline test"
        client.acquire_token_on_behalf_of.return_value = {"access_token": token_marker}
        principal = Principal(TENANT, USER, CLIENT, "gateway-only-token", int(time.time()) + 600)
        delegation = FabricDelegation(settings(), client)
        await delegation.token(principal, route="ontology")
        client.acquire_token_on_behalf_of.assert_called_once_with(
            user_assertion="gateway-only-token", scopes=[
                "https://api.fabric.microsoft.com/Item.Execute.All",
                "https://api.fabric.microsoft.com/Item.Read.All"])
        client.reset_mock()
        with self.assertRaises(ValueError):
            await delegation.token(principal, route="unsupported")
        client.acquire_token_on_behalf_of.assert_not_called()

    def test_token_diagnostics_emit_only_labels_and_existing_scope_flags(self):
        token = self.encode({"aud": "https://PRIVATE.example/audience", "name": "PRIVATE NAME",
                             "email": "PRIVATE EMAIL", "scp": "Item.Read.All PRIVATE_SCOPE",
                             "ver": "PRIVATE VERSION"})
        metadata = safe_token_metadata(token, TENANT)
        self.assertEqual(metadata, {"audience": "other", "version": "other", "tenant_matches": True,
            "delegated": True, "principal_oid_matches": False,
            "item_execute": False, "item_read": True, "data_agent_execute": False})
        self.assertNotIn("PRIVATE", json.dumps(metadata))
        self.assertNotIn(USER, json.dumps(metadata))
        for audience, label in (("https://api.fabric.microsoft.com", "fabric_api"),
                                ("https://analysis.windows.net/powerbi/api", "power_bi"),
                                ("00000009-0000-0000-c000-000000000000", "fabric_resource_id")):
            self.assertEqual(safe_token_metadata(self.encode({"aud": audience}), TENANT)["audience"], label)
        self.assertEqual(safe_token_metadata("PRIVATE MALFORMED TOKEN", TENANT)["audience"], "invalid")

    def test_principal_diagnostic_is_exact_and_never_exports_identifiers(self):
        for expected, actual, matches in ((USER, USER, True), (USER, OTHER, False),
                                          (None, USER, False), ("", "", False), (USER, None, False)):
            metadata = safe_token_metadata(self.encode({"oid": actual}), TENANT, expected)
            self.assertIs(metadata["principal_oid_matches"], matches)
            for identifier in (USER, OTHER, TENANT):
                self.assertNotIn(identifier, json.dumps(metadata))
        self.assertFalse(safe_token_metadata("PRIVATE MALFORMED TOKEN", TENANT, USER)["principal_oid_matches"])

    async def test_obo_token_log_never_contains_token_or_identity(self):
        client = Mock()
        token = self.encode({"aud": "https://api.fabric.microsoft.com", "name": "PRIVATE PERSON",
                             "scp": "Item.Execute.All Item.Read.All PRIVATE_SCOPE"})
        client.acquire_token_on_behalf_of.return_value = {"access_token": token}
        principal = Principal(TENANT, USER, CLIENT, "PRIVATE INBOUND TOKEN", int(time.time()) + 600)
        with self.assertLogs("company_brain.auth", level="INFO") as logs:
            self.assertEqual(await FabricDelegation(settings(), client).token(principal, route="ontology"), token)
        rendered = "\n".join(logs.output)
        self.assertIn("route=ontology audience=fabric_api", rendered)
        self.assertIn("item_execute=True item_read=True", rendered)
        self.assertIn("principal_oid_matches=True", rendered)
        for private_value in ("PRIVATE", token, USER, TENANT):
            self.assertNotIn(private_value, rendered)

    def test_settings_reject_unsafe_endpoints_and_unrestricted_clients(self):
        for values in [{"public_url": "http://brain.example.com/mcp"},
                       {"public_url": "https://brain.example.com/mcp?key=oops"},
                       {"storage_account_url": "https://attacker.example.com"},
                       {"allowed_client_ids": frozenset()}]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                settings(**values)
        self.assertFalse(settings().ontology_metadata_preflight)
        self.assertFalse(settings().ontology_refresh_grant_diagnostic)
        self.assertEqual(settings().diagnostic_operator_id, "")
        self.assertNotIn(USER, repr(settings(diagnostic_operator_id=USER)))
        with self.assertRaises(ValueError):
            settings(ontology_metadata_preflight="false")
        with self.assertRaises(ValueError):
            settings(ontology_refresh_grant_diagnostic="false")
        for operator in ("PRIVATE INVALID ID", USER.replace("-", ""), None):
            with self.subTest(operator=operator), self.assertRaises(ValueError):
                settings(diagnostic_operator_id=operator)

    def test_query_timeout_bounds_fit_container_shutdown_grace(self):
        self.assertEqual(settings().query_timeout, 480)
        self.assertEqual(settings(query_timeout=500).query_timeout, 500)
        for value in (29, 501, 540, 600):
            with self.subTest(value=value), self.assertRaises(ValueError):
                settings(query_timeout=value)
        command = json.loads((REMOTE / "Dockerfile").read_text().split("CMD ", 1)[1])
        uvicorn_grace = int(command[command.index("--timeout-graceful-shutdown") + 1])
        self.assertEqual(uvicorn_grace, 10)
        # Uvicorn drain + app job drain (query_timeout + 30) must leave margin in the 600s ACA grace.
        self.assertLess(uvicorn_grace + 500 + 30, 600)
        self.assertLess(BlobJobs.PERSIST_SECONDS + 5, 30)

    def test_demo_provenance_does_not_follow_customer_identity_overrides(self):
        config = {"tenant_id": TENANT, "workspace_id": TENANT, "agent_id": CLIENT,
                  "snowflake_landing_lakehouse_id": OTHER,
                  "response_provenance": {"profile": "arvelis-synthetic-snowflake-v1", "tenant_id": TENANT,
                      "workspace_id": TENANT, "agent_id": CLIENT, "snowflake_landing_lakehouse_id": OTHER}}
        self.assertTrue(settings(config=config).demo_provenance)
        self.assertFalse(settings(config=config, workspace_id=OTHER).demo_provenance)
        config["snowflake_landing_lakehouse_id"] = None
        config["response_provenance"]["snowflake_landing_lakehouse_id"] = None
        self.assertFalse(settings(config=config).demo_provenance)

    def test_fresh_deployment_inline_config_has_no_dependency_on_demo_file(self):
        config = {"tenant_id": TENANT, "workspace_id": OTHER, "ontology_id": BACKEND,
                  "agent_id": CLIENT, "agent_tool_name": "DataAgent_Client"}
        secret_marker = "-".join(("test", "only"))
        env = {"ARVELIS_CONFIG_JSON": json.dumps(config), "ARVELIS_CONFIG": "/missing/demo.json",
               "ENTRA_CLIENT_ID": BACKEND, "ENTRA_CLIENT_SECRET": secret_marker,
               "MCP_ALLOWED_CLIENT_IDS": CLIENT, "MCP_PUBLIC_URL": "https://brain.example.com/mcp",
               "MCP_STORAGE_ACCOUNT_URL": "https://testonly.blob.core.windows.net"}
        with patch.dict("os.environ", env, clear=True):
            value = Settings.from_env()
        self.assertEqual(value.workspace_id, OTHER)
        self.assertEqual(value.agent_tool_name, "DataAgent_Client")
        self.assertFalse(value.demo_provenance)
        self.assertEqual(value.query_timeout, 480)
        self.assertFalse(value.ontology_metadata_preflight)
        self.assertFalse(value.ontology_refresh_grant_diagnostic)
        with patch.dict("os.environ", env | {"MCP_ONTOLOGY_REFRESH_GRANT_DIAGNOSTIC": "true"}, clear=True):
            self.assertTrue(Settings.from_env().ontology_refresh_grant_diagnostic)
        with patch.dict("os.environ", env | {"MCP_ONTOLOGY_REFRESH_GRANT_DIAGNOSTIC": "false"}, clear=True):
            self.assertFalse(Settings.from_env().ontology_refresh_grant_diagnostic)
        with patch.dict("os.environ", env | {"MCP_ONTOLOGY_REFRESH_GRANT_DIAGNOSTIC": "maybe"}, clear=True):
            with self.assertRaises(ValueError):
                Settings.from_env()
        with patch.dict("os.environ", env | {"MCP_ONTOLOGY_METADATA_PREFLIGHT": "true",
                                              "MCP_DIAGNOSTIC_OPERATOR_ID": USER}, clear=True):
            enabled = Settings.from_env()
            self.assertTrue(enabled.ontology_metadata_preflight)
            self.assertEqual(enabled.diagnostic_operator_id, USER)
        with patch.dict("os.environ", env | {"MCP_ONTOLOGY_METADATA_PREFLIGHT": "false"}, clear=True):
            self.assertFalse(Settings.from_env().ontology_metadata_preflight)
        with patch.dict("os.environ", env | {"MCP_ONTOLOGY_METADATA_PREFLIGHT": "maybe"}, clear=True):
            with self.assertRaises(ValueError):
                Settings.from_env()


def http_error(status):
    error = HttpResponseError(message=f"storage status {status}")
    error.status_code = status
    return error


class MemoryLease:
    def __init__(self, blob):
        self.blob = blob
    async def renew(self):
        service = self.blob.service
        if service is not None:
            service.renews += 1
            if service.renew_failures:
                raise service.renew_failures.pop(0)
        if not self.blob.leased:
            raise RuntimeError("lease lost")
    async def release(self):
        self.blob.leased = False


class MemoryBlob:
    def __init__(self, service=None):
        self.data, self.leased = None, False
        self.service = service
    async def upload_blob(self, body, **kwargs):
        if self.service is not None:
            status = json.loads(body)["status"]
            self.service.uploads.append(status)
            failures = self.service.upload_failures.get(status)
            if failures:
                self.service.upload_failed.set()
                raise failures.pop(0)
        self.data = body
    async def acquire_lease(self, **kwargs):
        self.leased = True
        return MemoryLease(self)
    async def download_blob(self):
        if self.data is None:
            raise ResourceNotFoundError("not found")
        return self
    async def readall(self):
        return self.data.encode()
    async def get_blob_properties(self):
        return SimpleNamespace(lease=SimpleNamespace(state="leased" if self.leased else "available"))


class MemoryBlobService:
    def __init__(self):
        self.blobs = {}
        self.uploads, self.upload_failures, self.upload_failed = [], {}, asyncio.Event()
        self.renews, self.renew_failures = 0, []
    def get_container_client(self, name):
        return self
    def get_blob_client(self, name):
        if name not in self.blobs:
            self.blobs[name] = MemoryBlob(self)
        return self.blobs[name]
    async def get_container_properties(self):
        return {"public_access": None}
    async def close(self):
        pass


class JobTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.service = MemoryBlobService()
        self.jobs = BlobJobs(settings(), service=self.service)
        self.user = Principal(TENANT, USER, CLIENT, "not-stored", int(time.time()) + 600)
        self.other = Principal(TENANT, OTHER, CLIENT, "not-stored", int(time.time()) + 600)
        await self.jobs.open()

    async def asyncTearDown(self):
        await self.jobs.close()

    async def test_pending_then_complete_and_cross_replica_poll(self):
        release = asyncio.Event()
        async def execute():
            await release.wait()
            return result({"answer": "three-source test"})
        started = payload(await self.jobs.start(self.user.owner, execute))
        self.assertEqual(started["status"], "running")
        other_replica = BlobJobs(settings(), service=self.service)
        self.assertEqual(payload(await other_replica.poll(self.user.owner, started["queryId"], wait_seconds=0))["status"], "running")
        release.set()
        await asyncio.gather(*self.jobs.tasks)
        self.assertEqual(payload(await other_replica.poll(self.user.owner, started["queryId"]))["answer"], "three-source test")

    async def test_completed_distinct_owners_leave_no_admission_entries(self):
        async def execute():
            return result({"answer": "retained after counter cleanup"})
        for number in range(40):
            owner = f"{number:064x}"
            started = payload(await self.jobs.start(owner, execute))
            await asyncio.gather(*self.jobs.tasks)
            self.assertEqual(self.jobs.active, 0)
            self.assertEqual(self.jobs.running, {})
            # Removing admission bookkeeping must not remove the saved result.
            self.assertEqual(payload(await self.jobs.poll(owner, started["queryId"]))["answer"],
                             "retained after counter cleanup")

    async def test_overlapping_owner_jobs_keep_live_count_and_reuse_freed_slots(self):
        gates, workers = [], []
        async def add_job():
            gate = asyncio.Event()
            async def execute():
                await gate.wait()
                return result({"answer": "completed"})
            before = set(self.jobs.tasks)
            response = await self.jobs.start(self.user.owner, execute)
            self.assertFalse(response.isError)
            gates.append(gate)
            workers.append((self.jobs.tasks - before).pop())
        for _ in range(4):
            await add_job()
        rejected = AsyncMock()
        self.assertTrue((await self.jobs.start(self.user.owner, rejected)).isError)
        rejected.assert_not_called()
        for gate in gates[:3]:
            gate.set()
        await asyncio.gather(*workers[:3])
        self.assertEqual(self.jobs.running, {self.user.owner: 1})
        self.assertEqual(self.jobs.active, 1)
        for _ in range(3):
            await add_job()
        self.assertEqual(self.jobs.running, {self.user.owner: 4})
        self.assertEqual(self.jobs.active, 4)
        self.assertTrue((await self.jobs.start(self.user.owner, rejected)).isError)
        for gate in gates:
            gate.set()
        await asyncio.gather(*workers)
        self.assertEqual(self.jobs.running, {})
        self.assertEqual(self.jobs.active, 0)
        await add_job()
        self.assertEqual(self.jobs.running, {self.user.owner: 1})
        gates[-1].set()
        await workers[-1]
        self.assertEqual(self.jobs.running, {})
        self.assertEqual(self.jobs.active, 0)

    async def test_planned_shutdown_drains_job_and_stops_admission(self):
        release = asyncio.Event()
        async def execute():
            await release.wait()
            return result({"answer": "completed while draining"})
        started = payload(await self.jobs.start(self.user.owner, execute))
        closing = asyncio.create_task(self.jobs.close(grace_seconds=1))
        await asyncio.sleep(0)
        self.assertFalse(await self.jobs.check_ready())
        self.assertTrue((await self.jobs.start(self.user.owner, execute)).isError)
        release.set()
        await closing
        stored = json.loads(self.jobs.blob(self.user.owner, started["queryId"]).data)
        self.assertEqual(stored["status"], "completed")

    async def test_readiness_detects_storage_failure_and_bounds_public_probe_fanout(self):
        calls = 0
        async def unavailable():
            nonlocal calls
            calls += 1
            await asyncio.sleep(0)
            raise RuntimeError("private storage diagnostic")
        self.service.get_container_properties = unavailable
        self.jobs.readiness_checked = 0
        values = await asyncio.gather(*(self.jobs.check_ready() for _ in range(20)))
        self.assertEqual(values, [False] * 20)
        self.assertEqual(calls, 1)

    async def test_other_user_cannot_read_known_query_id(self):
        async def execute():
            return result({"private": "owner-only response"})
        started = payload(await self.jobs.start(self.user.owner, execute))
        await asyncio.gather(*self.jobs.tasks)
        response = await self.jobs.poll(self.other.owner, started["queryId"])
        self.assertTrue(response.isError)
        self.assertNotIn("owner-only", response.model_dump_json())

    async def test_expired_results_and_lost_worker_are_explicit_failures(self):
        async def execute():
            await asyncio.Event().wait()
        started = payload(await self.jobs.start(self.user.owner, execute))
        blob = self.jobs.blob(self.user.owner, started["queryId"])
        original = json.loads(blob.data)
        blob.data = json.dumps(original | {"createdAt": time.time() - 90})
        blob.leased = False
        self.assertEqual(payload(await self.jobs.poll(self.user.owner, started["queryId"]))["error"]["code"], "query_interrupted")
        blob.data = json.dumps(original | {"expiresAt": time.time() - 1})
        self.assertIn("expired", payload(await self.jobs.poll(self.user.owner, started["queryId"]))["error"])

    async def test_upstream_failure_redacts_exception_and_stores_no_token(self):
        async def execute():
            raise RuntimeError("private-token-secret")
        started = payload(await self.jobs.start(self.user.owner, execute))
        await asyncio.gather(*self.jobs.tasks)
        response = await self.jobs.poll(self.user.owner, started["queryId"])
        self.assertTrue(response.isError)
        self.assertNotIn("private-token-secret", response.model_dump_json())
        self.assertNotIn(self.user.token, " ".join(b.data or "" for b in self.service.blobs.values()))
        self.assertEqual(self.jobs.running, {})
        self.assertEqual(self.jobs.active, 0)

    async def test_capacity_limit_and_path_traversal_rejected(self):
        async def execute():
            await asyncio.Event().wait()
        for _ in range(4):
            await self.jobs.start(self.user.owner, execute)
        self.assertTrue((await self.jobs.start(self.user.owner, execute)).isError)
        self.assertTrue((await self.jobs.poll(self.user.owner, "../../other-user")).isError)

    async def test_concurrent_requests_cannot_bypass_admission_limit(self):
        async def execute():
            await asyncio.Event().wait()
        original = self.jobs.write
        async def delayed_write(*args, **kwargs):
            await asyncio.sleep(0.01)
            return await original(*args, **kwargs)
        self.jobs.write = delayed_write
        responses = await asyncio.gather(*(self.jobs.start(self.user.owner, execute) for _ in range(12)))
        self.assertEqual(sum(not r.isError for r in responses), 4)
        self.assertEqual(self.jobs.active, 4)

    async def test_setup_failure_releases_reserved_slot(self):
        async def fail(*args, **kwargs):
            raise RuntimeError("unavailable")
        self.jobs.write = fail
        with self.assertRaises(RuntimeError):
            await self.jobs.start(self.user.owner, fail)
        self.assertEqual(self.jobs.active, 0)
        self.assertEqual(self.jobs.running, {})

    async def test_lease_setup_failure_releases_owner_without_starting_operation(self):
        execute = AsyncMock()
        with patch.object(MemoryBlob, "acquire_lease", new=AsyncMock(side_effect=http_error(409))):
            with self.assertRaises(HttpResponseError):
                await self.jobs.start(self.user.owner, execute)
        execute.assert_not_called()
        self.assertEqual(self.service.uploads, ["running"])
        self.assertEqual(self.jobs.tasks, set())
        self.assertEqual(self.jobs.running, {})
        self.assertEqual(self.jobs.active, 0)

    async def test_setup_cancellation_releases_owner_reservation(self):
        entered = asyncio.Event()
        async def blocked_write(*args, **kwargs):
            entered.set()
            await asyncio.Event().wait()
        self.jobs.write = blocked_write
        execute = AsyncMock()
        starting = asyncio.create_task(self.jobs.start(self.user.owner, execute))
        await entered.wait()
        self.assertEqual(self.jobs.running, {self.user.owner: 1})
        starting.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await starting
        execute.assert_not_called()
        self.assertEqual(self.jobs.tasks, set())
        self.assertEqual(self.jobs.running, {})
        self.assertEqual(self.jobs.active, 0)

    async def test_operation_timeout_cancels_operation_and_releases_owner(self):
        # Exercise the real asyncio timeout using a short fixture-only deadline.
        self.jobs.settings = SimpleNamespace(ttl_seconds=self.jobs.settings.ttl_seconds,
                                             query_timeout=0.01)
        cancelled = asyncio.Event()
        async def execute():
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()
        started = payload(await self.jobs.start(self.user.owner, execute))
        await asyncio.wait_for(asyncio.gather(*self.jobs.tasks), timeout=1)
        self.assertTrue(cancelled.is_set())
        self.assertEqual(self.stored(started["queryId"])["error"]["code"], "query_timeout")
        self.assertEqual(self.jobs.running, {})
        self.assertEqual(self.jobs.active, 0)

    async def test_running_operation_cancellation_releases_owner(self):
        entered, cancelled = asyncio.Event(), asyncio.Event()
        async def execute():
            entered.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()
        started = payload(await self.jobs.start(self.user.owner, execute))
        await entered.wait()
        workers = list(self.jobs.tasks)
        for task in workers:
            task.cancel()
        await asyncio.gather(*workers)
        self.assertTrue(cancelled.is_set())
        self.assertEqual(self.stored(started["queryId"])["error"]["code"], "query_interrupted")
        self.assertEqual(self.jobs.running, {})
        self.assertEqual(self.jobs.active, 0)

    def stored(self, query_id):
        return json.loads(self.jobs.blob(self.user.owner, query_id).data)

    def test_only_transient_storage_failures_are_retryable(self):
        for exc in (TimeoutError(), ServiceRequestError("reset"), ServiceResponseError("reset"),
                    *(http_error(s) for s in (408, 429, 500, 502, 503, 504))):
            with self.subTest(exc=exc):
                self.assertTrue(transient_storage_error(exc))
        for exc in (http_error(400), http_error(401), http_error(403), http_error(404), http_error(409),
                    http_error(412), ClientAuthenticationError("denied"), ValueError("too large"),
                    RuntimeError("lease lost")):
            with self.subTest(exc=exc):
                self.assertFalse(transient_storage_error(exc))

    async def test_transient_lease_renewal_failure_recovers(self):
        self.jobs.LEASE_RENEW_SECONDS, self.jobs.RETRY_DELAYS = 0.01, (0.01, 0.01)
        self.service.renew_failures = [ServiceRequestError("connection reset")]
        async def execute():
            while self.service.renews < 2:
                await asyncio.sleep(0.005)
            return result({"answer": "survived renewal blip"})
        started = payload(await self.jobs.start(self.user.owner, execute))
        await asyncio.gather(*self.jobs.tasks)
        self.assertEqual(self.stored(started["queryId"])["status"], "completed")
        self.assertEqual(payload(await self.jobs.poll(self.user.owner, started["queryId"]))["answer"],
                         "survived renewal blip")

    async def test_transient_final_write_failure_keeps_successful_result(self):
        self.jobs.RETRY_DELAYS = (0.01, 0.01)
        self.service.upload_failures = {"completed": [http_error(503), TimeoutError()]}
        async def execute():
            return result({"answer": "persisted after retry"})
        started = payload(await self.jobs.start(self.user.owner, execute))
        await asyncio.gather(*self.jobs.tasks)
        self.assertEqual(self.service.uploads, ["running", "completed", "completed", "completed"])
        self.assertEqual(payload(await self.jobs.poll(self.user.owner, started["queryId"]))["answer"],
                         "persisted after retry")
        self.assertEqual(self.jobs.active, 0)
        self.assertEqual(self.jobs.running, {})

    async def test_permanent_final_write_failure_is_not_retried_or_reported_successful(self):
        self.jobs.RETRY_DELAYS = (0.01, 0.01)
        self.service.upload_failures = {"completed": [http_error(412)], "failed": [http_error(412)]}
        async def execute():
            return result({"answer": "must not appear"})
        started = payload(await self.jobs.start(self.user.owner, execute))
        await asyncio.gather(*self.jobs.tasks)
        self.assertEqual(self.service.uploads, ["running", "completed", "failed"])
        self.assertEqual(self.stored(started["queryId"])["status"], "running")
        self.assertFalse(self.jobs.blob(self.user.owner, started["queryId"]).leased)
        self.assertEqual(self.jobs.active, 0)
        self.assertEqual(self.jobs.running, {})

    async def test_cancellation_during_final_write_backoff_is_not_retried(self):
        self.jobs.RETRY_DELAYS = (5, 5)
        self.service.upload_failures = {"completed": [http_error(503)]}
        async def execute():
            return result({"answer": "must not appear"})
        started = payload(await self.jobs.start(self.user.owner, execute))
        await self.service.upload_failed.wait()
        await asyncio.sleep(0.05)  # Let the worker reach its backoff sleep.
        for task in list(self.jobs.tasks):
            task.cancel()
        await asyncio.gather(*self.jobs.tasks, return_exceptions=True)
        self.assertEqual(self.service.uploads, ["running", "completed", "failed"])
        stored = self.stored(started["queryId"])
        self.assertEqual(stored["status"], "failed")
        self.assertEqual(stored["error"]["code"], "query_interrupted")
        self.assertNotIn("result", stored)
        self.assertEqual(self.jobs.active, 0)
        self.assertEqual(self.jobs.running, {})

    async def test_completion_between_blob_read_and_lease_read_is_not_interruption(self):
        import uuid
        query_id = uuid.uuid4().hex
        blob = self.jobs.blob(self.user.owner, query_id)
        base = {"status": "running", "queryId": query_id, "createdAt": time.time() - 90,
                "expiresAt": time.time() + 300}
        blob.data = json.dumps(base)
        async def complete_and_release():
            blob.data = json.dumps(base | {"status": "completed", "result": result({"answer": "finished"}).model_dump(mode="json")})
            return SimpleNamespace(lease=SimpleNamespace(state="available"))
        blob.get_blob_properties = complete_and_release
        self.assertEqual(payload(await self.jobs.poll(self.user.owner, query_id))["answer"], "finished")


class UpstreamDiagnosticsTests(unittest.IsolatedAsyncioTestCase):
    def test_nested_failures_log_only_fixed_categories_and_protocol_codes(self):
        request = httpx.Request("POST", "https://private.example/PRIVATE_PATH?token=PRIVATE_TOKEN")
        response = httpx.Response(403, request=request, text="PRIVATE BODY")
        error = ExceptionGroup("PRIVATE GROUP", [
            httpx.HTTPStatusError("PRIVATE MESSAGE", request=request, response=response),
            ExceptionGroup("PRIVATE INNER", [McpError(types.ErrorData(code=-32602, message="PRIVATE ARGUMENT")),
                                            RuntimeError("PRIVATE RESULT")])])
        details = safe_failure_details(error)
        self.assertEqual(details, {"categories": ["http_status", "mcp_error", "other"],
                                   "http_statuses": [403], "mcp_error_codes": [-32602], "auth_errors": ["absent"]})
        self.assertNotIn("PRIVATE", json.dumps(details))

    def test_auth_challenge_diagnostics_use_strict_error_allowlist(self):
        for value, expected in [('Bearer error="invalid_token", error_description="PRIVATE MESSAGE"', "invalid_token"),
                                ('Bearer error="insufficient_scope", scope="PRIVATE_SCOPE"', "insufficient_scope"),
                                ('Bearer error=invalid_request', "invalid_request"),
                                ('Bearer error="PRIVATE_CODE"', "other"),
                                ('Bearer resource_metadata="https://PRIVATE.example"', "other"),
                                ('', 'absent')]:
            response = httpx.Response(401, headers={"WWW-Authenticate": value})
            self.assertEqual(safe_auth_challenge(response), expected)
            self.assertNotIn("PRIVATE", safe_auth_challenge(response))

    async def test_failure_diagnostic_identifies_stage_without_credentials_or_body(self):
        request = httpx.Request("POST", "https://private.example/PRIVATE_PATH")
        response = httpx.Response(403, request=request, text="PRIVATE BODY")
        failure = ExceptionGroup("PRIVATE GROUP", [
            httpx.HTTPStatusError("PRIVATE TOKEN", request=request, response=response)])
        class Session:
            async def __aenter__(self): return self
            async def __aexit__(self, *_): pass
            async def initialize(self): raise failure
        @asynccontextmanager
        async def stream(*_, **__): yield None, None, None
        upstream = FabricUpstream(settings(), SimpleNamespace(token=AsyncMock(return_value="PRIVATE TOKEN")))
        with patch("upstream.streamable_http_client", stream), patch("upstream.ClientSession", return_value=Session()):
            with self.assertLogs("company_brain.upstream", level="INFO") as logs:
                with self.assertRaises(ExceptionGroup):
                    await upstream.call(None, "ontology", "list_ontology_entities", {})
        upstream.delegation.token.assert_awaited_once_with(None, route="ontology")
        rendered = "\n".join(logs.output)
        self.assertIn("upstream_delegation route=ontology status=completed", rendered)
        self.assertIn("stage=fabric_initialize", rendered)
        self.assertIn("http_statuses=[403]", rendered)
        self.assertNotIn("PRIVATE", rendered)

    async def test_mcp_error_result_is_distinguished_from_transport_success(self):
        class Session:
            async def __aenter__(self): return self
            async def __aexit__(self, *_): pass
            async def initialize(self): pass
            async def call_tool(self, *_): return result("PRIVATE ERROR RESULT", True)
        @asynccontextmanager
        async def stream(*_, **__): yield None, None, None
        upstream = FabricUpstream(settings(), SimpleNamespace(token=AsyncMock(return_value="PRIVATE TOKEN")))
        with patch("upstream.streamable_http_client", stream), patch("upstream.ClientSession", return_value=Session()):
            with self.assertLogs("company_brain.upstream", level="INFO") as logs:
                answer = await upstream.call(None, "ontology", "list_ontology_entities", {})
        self.assertTrue(answer.isError)
        rendered = "\n".join(logs.output)
        self.assertIn("upstream_result route=ontology is_error=True", rendered)
        self.assertNotIn("PRIVATE", rendered)


class TransportTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.jobs = BlobJobs(settings(), service=MemoryBlobService())
        self.principal = Principal(TENANT, USER, CLIENT, "test-bearer", int(time.time()) + 600)
        principal = self.principal
        class Verifier:
            async def verify(self, token):
                return principal if token == "test-bearer" else None
        class Upstream:
            async def call(self, principal, route, name, arguments):
                return result({"answer": "retrieved", "route": route, "operation": name})
        self.app = create_app(settings(), verifier=Verifier(), jobs=self.jobs, upstream=Upstream())
        self.life_started, self.life_stop = asyncio.Event(), asyncio.Event()
        async def lifetime():
            async with self.app.router.lifespan_context(self.app):
                self.life_started.set()
                await self.life_stop.wait()
        self.life_task = asyncio.create_task(lifetime())
        await self.life_started.wait()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="https://brain.example.com")

    async def asyncTearDown(self):
        await self.client.aclose()
        self.life_stop.set()
        await self.life_task

    async def rpc(self, method, params=None, ident=1):
        return await self.client.post("/mcp", json={"jsonrpc": "2.0", "id": ident, "method": method, "params": params or {}},
            headers={"Authorization": "Bearer test-bearer", "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-11-25"})

    async def test_no_auth_challenge_and_public_discovery(self):
        denied = await self.client.post("/mcp", json={})
        self.assertEqual(denied.status_code, 401)
        self.assertIn(settings().metadata_url, denied.headers["www-authenticate"])
        self.assertIn(settings().public_url + "/.default", denied.headers["www-authenticate"])
        metadata = (await self.client.get("/.well-known/oauth-protected-resource/mcp")).json()
        self.assertEqual(metadata["scopes_supported"], [settings().public_url + "/.default"])
        self.assertEqual((await self.client.get("/.well-known/oauth-protected-resource/mcp")).json()["resource"], settings().public_url)
        self.assertEqual((await self.client.get("/readyz")).status_code, 200)

    async def test_actual_stateless_http_initialize_discovery_query_and_poll(self):
        initialized = await self.rpc("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
            "clientInfo": {"name": "boundary-test", "version": "1"}})
        self.assertEqual(initialized.status_code, 200, initialized.text)
        self.assertEqual(initialized.json()["result"]["serverInfo"]["name"], "Company Brain")
        discovered = (await self.rpc("tools/list")).json()["result"]["tools"]
        self.assertEqual({t["name"] for t in discovered}, {"ask_company_brain", "get_query_result", "list_ontology_entities", "list_ontology_rules"})
        started = (await self.rpc("tools/call", {"name": "ask_company_brain", "arguments": {"question": "Ainsley three sources"}})).json()["result"]
        query_id = json.loads(started["content"][0]["text"])["queryId"]
        await asyncio.gather(*self.jobs.tasks)
        answer = (await self.rpc("tools/call", {"name": "get_query_result", "arguments": {"queryId": query_id}})).json()["result"]
        self.assertEqual(json.loads(answer["content"][0]["text"])["answer"], "retrieved")

    async def test_arbitrary_upstream_or_unknown_tool_cannot_be_executed(self):
        response = (await self.rpc("tools/call", {"name": "ask_company_brain", "arguments": {"question": "hello", "route": "https://evil.example.com"}})).json()
        self.assertTrue(response.get("error") or response.get("result", {}).get("isError"))


if __name__ == "__main__":
    unittest.main()
