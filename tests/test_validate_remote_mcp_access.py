import asyncio
import base64
from contextlib import asynccontextmanager, redirect_stdout
import io
import json
from pathlib import Path
import stat
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from mcp import types

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import validate_remote_mcp_access as access

TENANT = "00000000-0000-0000-0000-000000000001"
BACKEND = "00000000-0000-0000-0000-000000000002"
CLIENT = "00000000-0000-0000-0000-000000000003"
OWNER = "00000000-0000-0000-0000-000000000004"
SECONDARY = "00000000-0000-0000-0000-000000000005"
URL = "https://brain.example.com/mcp"


def config():
    return access.common.configuration(URL, TENANT, BACKEND, CLIENT)


def token(oid=OWNER, changes=None):
    claims = {"tid": TENANT, "oid": oid, "aud": BACKEND, "azp": CLIENT,
              "iss": config()["issuer"], "ver": "2.0", "scp": "tool.execute", "exp": time.time() + 3600}
    claims.update(changes or {})
    return "header." + base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=") + ".signature"


def result(value, error=False, **kwargs):
    return types.CallToolResult(isError=error, content=[types.TextContent(
        type="text", text=value if isinstance(value, str) else json.dumps(value))], **kwargs)


class Session:
    def __init__(self, response):
        self.response = response
        self.calls = []

    async def initialize(self):
        self.calls.append(("initialize", {}))

    async def list_tools(self):
        return SimpleNamespace(tools=[SimpleNamespace(name=name, annotations=SimpleNamespace(
            readOnlyHint=True, destructiveHint=False)) for name in access.common.EXPECTED_TOOLS])

    async def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        return self.response


class AccessTests(unittest.TestCase):
    def test_offline_default_does_not_start_login_or_network(self):
        args = ["--public-url", URL, "--tenant-id", TENANT, "--backend-client-id", BACKEND,
                "--validation-client-id", CLIENT]
        output = io.StringIO()
        with patch.object(access, "run_isolation", side_effect=AssertionError("live")), redirect_stdout(output):
            self.assertEqual(access.main(args), 0)
        plan = json.loads(output.getvalue())
        self.assertEqual(plan["network_calls"], 0)
        self.assertFalse(plan["login_started"])

    def test_identity_requires_real_test_preconditions_and_valid_user_id(self):
        self.assertEqual(access.identity(token(), config())["object"], OWNER)
        for alterations in ({"oid": "invalid"}, {"tid": CLIENT}, {"azp": BACKEND}, {"scp": "other"}):
            with self.subTest(alterations=alterations), self.assertRaises(Exception):
                access.identity(token(changes=alterations), config())

    def test_receipt_is_private_no_overwrite_and_not_saved_in_tracked_tree(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "review.json"
            access.save_receipt(path, {"status": "needs-review"})
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            with self.assertRaises(ValueError):
                access.save_receipt(path, {})
        with self.assertRaises(ValueError):
            access.save_receipt(access.common.ROOT / "evidence/access-review.json", {})

    def test_exception_group_never_serializes_upstream_message(self):
        controlled = ExceptionGroup("PRIVATE", [access.AccessFailure("same_user_selected")])
        self.assertEqual(access.error_evidence(controlled), {"error_code": "same_user_selected"})
        mixed = ExceptionGroup("PRIVATE", [RuntimeError("PRIVATE RAW DATA"), controlled])
        self.assertNotIn("PRIVATE", json.dumps(access.error_evidence(mixed)))


class LiveFlowMockTests(unittest.IsolatedAsyncioTestCase):
    async def run_case(self, *, secondary_oid=SECONDARY, denied=None, secondary_error=True, before=None):
        tokens = [token(), token(secondary_oid)]
        login_tokens = iter(tokens)
        answer = result("PRIVATE BUSINESS ANSWER")
        owner = Session(before or answer)
        secondary = Session(denied if denied is not None else result(access.NOT_FOUND, True))
        @asynccontextmanager
        async def sessions(_, credential):
            yield owner if credential == tokens[0] else secondary
        async def public(_):
            return {"health": True, "unauthenticated_denied": True}
        query_calls = []
        async def query(session, **_):
            query_calls.append(session)
            if session is secondary and secondary_error:
                raise access.common.ValidationFailure("upstream_failed")
            return "a" * 32, answer, {"completed": True, "polls": 1}
        receipt = await access.run_isolation(config(), login=lambda _: next(login_tokens),
            session_factory=sessions, public_check=public, query=query)
        return receipt, owner, secondary, query_calls, tokens

    async def test_distinct_users_and_positive_controls_isolate_owner_but_not_fabric_denial(self):
        receipt, owner, secondary, queries, tokens = await self.run_case()
        self.assertEqual(receipt["owner_isolation"]["status"], "passed")
        self.assertEqual(receipt["status"], "needs-review")
        self.assertEqual(receipt["downstream_access"]["status"], "pending-private-log-review")
        self.assertFalse(receipt["downstream_access"]["authorization_denial_proven"])
        self.assertFalse(receipt["downstream_access"]["obo_success_proven"])
        self.assertEqual(queries, [owner, secondary])
        self.assertEqual([name for name, _ in owner.calls], ["initialize", "get_query_result", "get_query_result"])
        self.assertEqual(secondary.calls[-1], ("get_query_result", {"queryId": "a" * 32}))
        serialized = json.dumps(receipt)
        for private in ["PRIVATE", OWNER, SECONDARY, "a" * 32, *tokens]:
            self.assertNotIn(private, serialized)

    async def test_same_user_second_login_fails_before_queries(self):
        receipt, _, _, queries, _ = await self.run_case(secondary_oid=OWNER)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["error_code"], "same_user_selected")
        self.assertEqual(queries, [])

    async def test_secondary_answer_or_extra_payload_is_never_a_passed_negative(self):
        for denied in (result("LEAKED ANSWER"), result({"error": "Query result expired. Submit a new query."}, True),
                       result(access.NOT_FOUND, True, structuredContent={"private": "LEAK"}),
                       types.CallToolResult(isError=True, content=[types.TextContent(type="text", text=json.dumps(access.NOT_FOUND),
                           annotations=types.Annotations(audience=["user"]))])):
            with self.subTest(denied=denied.isError):
                receipt, *_ = await self.run_case(denied=denied)
                self.assertEqual(receipt["status"], "failed")
                self.assertEqual(receipt["error_code"], "other_user_result_not_denied")
                self.assertNotIn("LEAK", json.dumps(receipt))

    async def test_expired_or_changed_owner_result_invalidates_isolation(self):
        receipt, *_ = await self.run_case(before=result("CHANGED PRIVATE ANSWER"))
        self.assertEqual(receipt["error_code"], "owner_result_changed")
        self.assertNotIn("owner_isolation", receipt)

    async def test_secondary_success_does_not_claim_downstream_denial(self):
        receipt, *_ = await self.run_case(secondary_error=False)
        self.assertEqual(receipt["downstream_access"]["status"], "not-demonstrated")
        self.assertFalse(receipt["downstream_access"]["authorization_denial_proven"])

    async def test_agent_query_tracks_original_job_until_complete(self):
        pending = result({"status": "running", "queryId": "b" * 32, "nextAction": "Poll"})
        values = iter([pending, pending, result("PRIVATE ANSWER")])
        calls = []
        async def call(name, arguments):
            calls.append((name, arguments))
            return next(values)
        query_id, _, summary = await access.agent_query(SimpleNamespace(call_tool=call), sleep=lambda _: asyncio.sleep(0))
        self.assertEqual(query_id, "b" * 32)
        self.assertEqual(summary["polls"], 2)
        self.assertEqual([name for name, _ in calls], ["ask_company_brain", "get_query_result", "get_query_result"])
        self.assertEqual(calls[0][1]["route"], "agent")

    async def run_expiry_case(self, *, max_wait=7200, expired_http=401, refresh_oid=OWNER):
        start = time.time()
        current = [start]
        credentials = [token(changes={"exp": start + 300}), token(refresh_oid, {"exp": start + 4000})]
        logins = iter(credentials)
        observed = []
        session = Session(result("unused"))
        @asynccontextmanager
        async def sessions(_, credential):
            observed.append(("positive", credential))
            yield session
        async def status(_, credential):
            self.assertGreaterEqual(current[0], start + 335)
            observed.append(("expired", credential))
            return expired_http
        async def sleep(seconds):
            self.assertLessEqual(seconds, 30)
            current[0] += seconds
        receipt = await access.run_expiry(config(), max_wait=max_wait, login=lambda _: next(logins),
            session_factory=sessions, status_request=status, clock=lambda: current[0], sleep=sleep)
        return receipt, observed, credentials

    async def test_expiry_uses_same_unmodified_token_then_fresh_same_user_control(self):
        receipt, observed, tokens = await self.run_expiry_case()
        self.assertEqual(receipt["status"], "passed")
        self.assertEqual(observed, [("positive", tokens[0]), ("expired", tokens[0]), ("positive", tokens[1])])
        self.assertNotIn(tokens[0], json.dumps(receipt))

    async def test_expiry_wait_is_bounded_and_401_is_required(self):
        receipt, observed, _ = await self.run_expiry_case(max_wait=100)
        self.assertEqual(receipt["error_code"], "expiry_wait_exceeds_bound")
        self.assertEqual(len(observed), 1)
        receipt, *_ = await self.run_expiry_case(expired_http=500)
        self.assertEqual(receipt["error_code"], "expired_token_not_denied")

    async def test_expiry_refresh_must_be_same_user(self):
        receipt, *_ = await self.run_expiry_case(refresh_oid=SECONDARY)
        self.assertEqual(receipt["error_code"], "refresh_selected_different_user")


if __name__ == "__main__":
    unittest.main()
