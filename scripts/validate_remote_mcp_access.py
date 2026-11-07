"""Exercise live MCP owner isolation with existing delegated users only.

Default mode is an offline plan. --execute starts interactive account selection;
tokens, account identifiers, query IDs and answers remain in process memory.
The receipt contains only bounded assertions, timings and controlled error codes.
No identities, grants, Fabric items or application settings are changed.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
from contextlib import asynccontextmanager
import datetime as dt
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import sys
import time
import uuid

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

import validate_remote_mcp as common

QUESTION = "Using the configured data agent, return only the number of Jira issues. Do not list records or identifiers."
NOT_FOUND = {"error": "Query not found or not available to this user."}
ACCESS_CODES = frozenset({
    "invalid_user_identity", "same_user_selected", "owner_result_changed",
    "other_user_result_not_denied", "empty_owner_result", "expiry_wait_exceeds_bound",
    "expired_token_not_denied", "refresh_selected_different_user",
})


class AccessFailure(Exception):
    pass


def fail(code):
    raise AccessFailure(code)


def error_evidence(error):
    pending, codes, unknown = [error], set(), False
    for _ in range(100):
        if not pending:
            break
        item = pending.pop()
        if isinstance(item, BaseExceptionGroup):
            pending.extend(item.exceptions)
        elif isinstance(item, AccessFailure) and item.args and item.args[0] in ACCESS_CODES:
            codes.add(item.args[0])
        else:
            unknown = True
    if len(codes) == 1 and not unknown and not pending:
        return {"error_code": next(iter(codes))}
    return common.failure_evidence(error)


def identity(token, config):
    """Decode only for test preconditions; the server verifies the real signature."""
    common.token_preflight(token, config)
    try:
        segment = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))
        oid = str(uuid.UUID(claims["oid"]))
        return {"tenant": claims["tid"], "object": oid, "expires": float(claims["exp"])}
    except (ValueError, TypeError, KeyError):
        fail("invalid_user_identity")


def offline_plan(config, mode="isolation", max_wait=7200):
    return {
        "mode": "offline-plan", "test": mode, "network_calls": 0, "login_started": False,
        "authentication": "Existing approved native client and backend /.default scope; select_account; memory-only token caches",
        "operations": (["Sign in existing owner A, then a distinct existing same-tenant user B",
                        "Check both real-token identities and authenticated read-only tool discovery",
                        "Complete one small agent query as A; compare A result before and after B polls the same query ID",
                        "Require B to receive only the generic not-found error",
                        "Run B's own small agent query; keep any upstream failure pending private Fabric log review"]
                       if mode == "isolation" else
                       ["Sign in existing owner and initialize MCP with a genuine valid token",
                        "Keep that exact token only in memory until its actual expiry plus clock margin",
                        "Require HTTP 401 for that expired token; sign in same user again and initialize successfully"]),
        "maximum_expiry_wait_seconds": max_wait if mode == "expiry" else None,
        "saved_evidence": "No tokens, object IDs, query IDs, answers, source rows or raw errors",
        "limits": ["Isolation needs distinct user object IDs, not two apps or two workspaces",
                   "Generic upstream_failed is not proof of a Fabric authorization denial",
                   "Offline mocks and edited JWTs do not establish independent live claim rejection"],
    }


async def public_boundary(config):
    async with httpx.AsyncClient(timeout=httpx.Timeout(25, connect=10), follow_redirects=False) as client:
        return await common.public_checks(config, client)


@asynccontextmanager
async def authenticated_session(config, token):
    async with httpx.AsyncClient(headers={"Authorization": "Bearer " + token},
                                timeout=httpx.Timeout(45, connect=15), follow_redirects=False) as client:
        async with streamable_http_client(config["public_url"], http_client=client) as (read, write, _):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=45)) as session:
                yield session


async def discover(session):
    await session.initialize()
    inventory = await session.list_tools()
    if ({tool.name for tool in inventory.tools} != common.EXPECTED_TOOLS
            or any(not tool.annotations or tool.annotations.readOnlyHint is not True
                   or tool.annotations.destructiveHint is not False for tool in inventory.tools)):
        common.failure("unexpected_tool_inventory")


def fingerprint(response):
    common.check_tool_error(response)
    if (common.pending_id(response) is not None
            or not any(block.type == "text" and block.text.strip() for block in response.content)):
        fail("empty_owner_result")
    return hashlib.sha256(json.dumps(response.model_dump(mode="json"), sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


async def agent_query(session, *, timeout=660, sleep=asyncio.sleep, clock=time.monotonic):
    start = clock()
    response = await session.call_tool("ask_company_brain", {"question": QUESTION, "route": "agent"})
    common.check_tool_error(response)
    query_id = common.pending_id(response)
    if query_id is None:
        common.failure("query_did_not_start_as_job")
    polls = 0
    while clock() - start < timeout:
        response = await session.call_tool("get_query_result", {"queryId": query_id})
        polls += 1
        common.check_tool_error(response)
        pending = common.pending_id(response)
        if pending is None:
            fingerprint(response)
            return query_id, response, {"completed": True, "polls": polls,
                                        "elapsed_seconds": round(clock() - start, 2)}
        if pending != query_id:
            common.failure("job_reference_changed")
        await sleep(1)
    common.failure("validation_poll_deadline_exceeded")


async def request_token(config, label, login, progress):
    progress("Sign in as " + label + " using the account selector. Do not paste credentials into this terminal.")
    return await asyncio.to_thread(login, config)


def base_receipt(mode):
    return {"schema_version": 1, "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "test": mode, "status": "incomplete", "raw_data_in_evidence": False,
            "identity_or_permission_changes": False,
            "live_claim_tests_not_covered": ["wrong-audience", "wrong-tenant", "wrong-client", "missing-scope"]}


async def run_isolation(config, *, login=common.interactive_token, session_factory=authenticated_session,
                        public_check=public_boundary, query=agent_query, timeout=660, progress=lambda _: None):
    receipt = base_receipt("distinct-user-owner-isolation-and-downstream-access")
    stage = "public_boundary"
    token_a = token_b = None
    try:
        receipt["public_boundary"] = await public_check(config)
        stage = "owner_login"
        token_a = await request_token(config, "owner A (existing user with Fabric access)", login, progress)
        who_a = identity(token_a, config)
        stage = "secondary_login"
        token_b = await request_token(config, "user B (a DIFFERENT existing same-tenant user)", login, progress)
        who_b = identity(token_b, config)
        if who_a["object"] == who_b["object"]:
            fail("same_user_selected")
        # Each identity preflight requires the configured tenant, audience, client and scope.
        receipt["identity_preconditions"] = {"same_tenant": who_a["tenant"] == who_b["tenant"],
                                             "distinct_object_ids": True, "expected_token_claims": True}
        stage = "authenticated_discovery"
        async with session_factory(config, token_a) as owner, session_factory(config, token_b) as secondary:
            await discover(owner)
            await discover(secondary)
            receipt["backend_admission"] = {"owner": True, "secondary": True, "read_only_tools": 4}
            stage = "owner_agent_query"
            query_id, answer, summary = await query(owner, timeout=timeout)
            expected = fingerprint(answer)
            receipt["owner_query"] = summary
            stage = "owner_positive_before"
            before = await owner.call_tool("get_query_result", {"queryId": query_id})
            if fingerprint(before) != expected:
                fail("owner_result_changed")
            stage = "secondary_known_query_id"
            denied = await secondary.call_tool("get_query_result", {"queryId": query_id})
            denied_shape = denied.model_dump(mode="json", exclude_none=True)
            if (not denied.isError or len(denied.content) != 1 or common.tool_payload(denied) != NOT_FOUND
                    or set(denied_shape) != {"isError", "content"}
                    or set(denied_shape["content"][0]) != {"type", "text"}):
                fail("other_user_result_not_denied")
            stage = "owner_positive_after"
            after = await owner.call_tool("get_query_result", {"queryId": query_id})
            if fingerprint(after) != expected:
                fail("owner_result_changed")
            receipt["owner_isolation"] = {"status": "passed", "owner_result_present_before_and_after": True,
                                          "same_completed_result": True, "secondary_generic_not_found_only": True}
            stage = "secondary_own_agent_query"
            started = dt.datetime.now(dt.timezone.utc).isoformat()
            try:
                _, _, secondary_summary = await query(secondary, timeout=timeout)
                receipt["downstream_access"] = {"status": "not-demonstrated", "outcome": "secondary_query_completed",
                    "query": secondary_summary, "effective_rights_review_required": True,
                    "authorization_denial_proven": False}
            except Exception as error:
                receipt["downstream_access"] = {"status": "pending-private-log-review",
                    "authorization_denial_proven": False, "backend_admission_proven": True,
                    "obo_success_proven": False, "actual_fabric_permission_denial_proven": False,
                    "requires": "Confirm effective lack of Fabric rights, successful OBO and actual Fabric authorization denial; exclude capacity, initialization and transport failures",
                    **error_evidence(error)}
            receipt["downstream_access"]["started_at"] = started
            receipt["downstream_access"]["finished_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
        # This runner cannot see private server diagnostics or effective Fabric grants.
        # Never turn a generic upstream failure into a passed downstream-denial gate.
        receipt["status"] = "needs-review"
    except Exception as error:
        receipt.update(status="failed", failed_stage=stage, **error_evidence(error))
    finally:
        token_a = token_b = None
    return receipt


async def expired_status(config, token):
    request = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-11-25", "capabilities": {},
        "clientInfo": {"name": "Company Brain expiry validation", "version": "1.0"}}}
    async with httpx.AsyncClient(timeout=httpx.Timeout(25, connect=10), follow_redirects=False) as client:
        response = await client.post(config["public_url"], json=request,
            headers={"Authorization": "Bearer " + token, "Accept": "application/json, text/event-stream"})
        return response.status_code


async def run_expiry(config, *, max_wait=7200, login=common.interactive_token,
                     session_factory=authenticated_session, status_request=expired_status,
                     clock=time.time, monotonic=time.monotonic, sleep=asyncio.sleep, progress=lambda _: None):
    receipt = base_receipt("genuine-token-expiry")
    stage = "owner_login"
    token = fresh = None
    try:
        token = await request_token(config, "owner A", login, progress)
        who = identity(token, config)
        stage = "valid_token_positive_control"
        async with session_factory(config, token) as session:
            await discover(session)
        receipt["valid_token_initialized"] = True
        stage = "expiry_wait"
        target = who["expires"] + 35
        remaining = max(0, target - clock())
        if remaining > max_wait:
            fail("expiry_wait_exceeds_bound")
        receipt["planned_wait_seconds"] = round(remaining, 1)
        started = monotonic()
        while clock() < target:
            if monotonic() - started > max_wait:
                fail("expiry_wait_exceeds_bound")
            progress("Expiry check is waiting for the original token to expire; it remains only in memory.")
            await sleep(min(30, max(0, target - clock())))
        stage = "expired_token_denial"
        if await status_request(config, token) != 401:
            fail("expired_token_not_denied")
        receipt["same_original_token_expired_and_denied"] = True
        stage = "fresh_token_positive_control"
        fresh = await request_token(config, "the SAME owner A for a fresh positive control", login, progress)
        refreshed = identity(fresh, config)
        if (refreshed["tenant"], refreshed["object"]) != (who["tenant"], who["object"]):
            fail("refresh_selected_different_user")
        async with session_factory(config, fresh) as session:
            await discover(session)
        receipt.update(status="passed", fresh_same_user_initialized=True)
    except Exception as error:
        receipt.update(status="failed", failed_stage=stage, **error_evidence(error))
    finally:
        token = fresh = None
    return receipt


def receipt_path(path):
    path = path.expanduser().resolve()
    if path.is_relative_to(common.ROOT) and not path.is_relative_to(common.ROOT / ".local"):
        raise ValueError("Live receipts belong outside the repository or under ignored .local/")
    if path.exists():
        raise ValueError("Refusing to overwrite existing evidence")
    return path


def save_receipt(path, receipt):
    path = receipt_path(path)
    common.private_write(path, receipt)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("public-url", "tenant-id", "backend-client-id", "validation-client-id"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--mode", choices=("isolation", "expiry"), default="isolation")
    parser.add_argument("--query-timeout", type=int, default=660)
    parser.add_argument("--expiry-max-wait-seconds", type=int, default=7200)
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args(argv)
    try:
        if not 30 <= args.query_timeout <= 900 or not 1 <= args.expiry_max_wait_seconds <= 7200:
            raise ValueError("Validation wait exceeds supported bounds")
        config = common.configuration(args.public_url, args.tenant_id, args.backend_client_id, args.validation_client_id)
        if args.evidence:
            receipt_path(args.evidence)
        progress = lambda message: print(message, file=sys.stderr, flush=True)
        with common.quiet_libraries():
            if not args.execute:
                receipt = offline_plan(config, args.mode, args.expiry_max_wait_seconds)
            elif args.mode == "expiry":
                receipt = asyncio.run(run_expiry(config, max_wait=args.expiry_max_wait_seconds, progress=progress))
            else:
                receipt = asyncio.run(run_isolation(config, timeout=args.query_timeout, progress=progress))
        if args.evidence:
            save_receipt(args.evidence, receipt)
        print(json.dumps(receipt, indent=2))
        return 1 if receipt.get("status") == "failed" else 2 if receipt.get("status") == "needs-review" else 0
    except Exception:
        print(json.dumps({"status": "failed", "error_code": "access_validation_setup_failed"}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
