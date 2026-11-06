"""Validate delegated remote MCP without logging tokens, questions or answers.

Default mode prints an offline execution plan. --execute explicitly starts an
interactive native Entra login and read-only MCP queries. Install the pinned
integrations/remote-mcp/requirements.txt dependencies first. Token/MSAL caches
exist only in memory. Evidence contains assertions and timings, never data rows.
An optional --private-answer path permits a separate authorized answer review;
it must be outside the repository or under ignored .local/ and is mode 0600.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
from contextlib import contextmanager
import datetime as dt
from datetime import timedelta
import hashlib
import json
import logging
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlsplit
import uuid

import httpx
import msal
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from deploy_remote_mcp import ROOT, private_write, valid_mcp_url

QUESTION = (
    "How does Jira issue LS-1697 affect Ainsley Financial? Combine its recorded Jira status, "
    "related GitHub pull request and commits, and Snowflake ARR, renewal date and latest dated "
    "health score in one answer. Does the available evidence establish that a fix was released? "
    "Cite the source record identifiers and clearly distinguish simulated data."
)
EXPECTED_TOOLS = {"ask_company_brain", "get_query_result", "list_ontology_entities", "list_ontology_rules"}
REVIEW_CHECKS = {"combined_answer_correct", "source_provenance_correct",
                 "no_unsupported_release_claim", "synthetic_labels_complete"}
SAFE_ERROR_CODES = {"delegation_required", "query_interrupted", "query_timeout", "upstream_failed"}
SAFE_VALIDATION_CODES = SAFE_ERROR_CODES | {
    "unexpected_token_claims", "interactive_authentication_failed", "public_readiness_failed",
    "unauthenticated_mcp_not_denied", "oauth_discovery_missing", "oauth_metadata_origin_invalid",
    "oauth_metadata_unavailable", "oauth_metadata_invalid", "oauth_metadata_mismatch",
    "invalid_token_not_denied", "empty_tool_response", "invalid_job_reference",
    "query_did_not_start_as_job", "job_reference_changed", "validation_poll_deadline_exceeded",
    "invalid_independent_review", "unexpected_tool_inventory", "empty_ontology_response", "mcp_tool_failed",
}


class ValidationFailure(Exception):
    """Only a controlled code is exposed; upstream messages may contain data."""


def failure(code):
    raise ValidationFailure(code)


def failure_evidence(error):
    """Preserve controlled failures wrapped by async task groups, never their messages."""
    pending, codes, unclassified = [error], set(), 0
    inspected = 0
    while pending and inspected < 100:
        current = pending.pop()
        inspected += 1
        if isinstance(current, BaseExceptionGroup):
            pending.extend(current.exceptions)
        elif (isinstance(current, ValidationFailure) and current.args
              and isinstance(current.args[0], str) and current.args[0] in SAFE_VALIDATION_CODES):
            codes.add(current.args[0])
        else:
            unclassified += 1
    unclassified += bool(pending)
    if len(codes) == 1 and not unclassified:
        return {"error_code": next(iter(codes))}
    details = {"error_code": "validation_execution_failed"}
    if isinstance(error, BaseExceptionGroup):
        details.update(error_type="ExceptionGroup", controlled_error_codes=sorted(codes),
                       unclassified_error_count=unclassified)
    else:
        details["error_type"] = type(error).__name__
    return details


def configuration(public_url, tenant_id, backend_client_id, validation_client_id):
    valid_mcp_url(public_url)
    for identifier in (tenant_id, backend_client_id, validation_client_id):
        if str(uuid.UUID(identifier)) != identifier.lower():
            raise ValueError("Use canonical Entra GUIDs")
    if backend_client_id == validation_client_id:
        raise ValueError("Validation must use a separate native client registration")
    return {"public_url": public_url, "tenant_id": tenant_id, "backend_client_id": backend_client_id,
            "validation_client_id": validation_client_id, "scope": public_url + "/tool.execute",
            "login_scope": public_url + "/.default",
            "issuer": "https://login.microsoftonline.com/" + tenant_id + "/v2.0"}


def offline_plan(config):
    return {"mode": "offline-plan", "network_calls": 0, "login_started": False,
            "authentication": "Native interactive Entra login; memory-only cache; backend resource /.default scope for bundled consent",
            "operations": ["public health/readiness", "unauthenticated and invalid-token denial", "OAuth protected-resource metadata",
                           "native interactive login", "MCP initialization and read-only tool inventory", "ontology entity query and polling",
                           "ontology rule query and polling", "one narrow three-source agent query and polling"],
            "target_origin": urlsplit(config["public_url"]).netloc,
            "saved_evidence": "assertions, counts, timings and result fingerprint only",
            "business_accuracy": "Requires independent review; keyword coverage never establishes correctness"}


@contextmanager
def quiet_libraries():
    previous = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        yield
    finally:
        logging.disable(previous)


def token_preflight(token, config):
    """Sanity-check our MSAL response, not a substitute for server JWT validation."""
    try:
        segment = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))
        valid = (claims.get("aud") == config["backend_client_id"] and claims.get("tid") == config["tenant_id"]
                 and claims.get("azp") == config["validation_client_id"] and claims.get("ver") == "2.0"
                 and claims.get("iss") == config["issuer"] and "tool.execute" in claims.get("scp", "").split()
                 and claims.get("exp", 0) > time.time() + 120)
        if not valid:
            failure("unexpected_token_claims")
    except (IndexError, TypeError, ValueError, KeyError):
        failure("unexpected_token_claims")


def interactive_token(config, *, timeout=300, application_factory=msal.PublicClientApplication):
    cache = msal.TokenCache()
    application = application_factory(config["validation_client_id"],
        authority="https://login.microsoftonline.com/" + config["tenant_id"],
        token_cache=cache, http_cache={}, enable_pii_log=False)
    result = application.acquire_token_interactive(scopes=[config["login_scope"]],
                                                    prompt="select_account", timeout=timeout)
    token = result.get("access_token")
    if not isinstance(token, str):
        failure("interactive_authentication_failed")
    token_preflight(token, config)
    return token


async def public_checks(config, client):
    base = config["public_url"].removesuffix("/mcp")
    for path in ("/healthz", "/readyz"):
        response = await client.get(base + path)
        if response.status_code != 200:
            failure("public_readiness_failed")
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    initialize = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "Company Brain validation", "version": "1.0"}}}
    response = await client.post(config["public_url"], json=initialize, headers=headers)
    if response.status_code != 401:
        failure("unauthenticated_mcp_not_denied")
    challenge = re.search(r'resource_metadata="([^"]+)"', response.headers.get("WWW-Authenticate", ""))
    if not challenge:
        failure("oauth_discovery_missing")
    metadata_url = urlsplit(challenge[1])
    public_url = urlsplit(config["public_url"])
    if (metadata_url.scheme != "https" or metadata_url.netloc != public_url.netloc or metadata_url.query
            or metadata_url.fragment or metadata_url.path not in {"/.well-known/oauth-protected-resource", "/.well-known/oauth-protected-resource/mcp"}):
        failure("oauth_metadata_origin_invalid")
    response = await client.get(challenge[1])
    if response.status_code != 200 or len(response.content) > 65536:
        failure("oauth_metadata_unavailable")
    try:
        metadata = response.json()
    except ValueError:
        failure("oauth_metadata_invalid")
    if (metadata.get("resource") != config["public_url"] or metadata.get("authorization_servers") != [config["issuer"]]
            or config["login_scope"] not in metadata.get("scopes_supported", [])
            or metadata.get("bearer_methods_supported") != ["header"]):
        failure("oauth_metadata_mismatch")
    denied = await client.post(config["public_url"], json=initialize,
                               headers={**headers, "Authorization": "Bearer " + "deliberately-invalid-validation-token"})
    if denied.status_code != 401:
        failure("invalid_token_not_denied")
    return {"health": True, "storage_readiness": True, "unauthenticated_denied": True,
            "invalid_token_denied": True, "protected_resource_metadata_matches": True}


def tool_payload(response):
    if not response.content:
        failure("empty_tool_response")
    first = response.content[0]
    try:
        return json.loads(first.text) if first.type == "text" else None
    except (ValueError, AttributeError):
        return None


def pending_id(response):
    value = tool_payload(response)
    if isinstance(value, dict) and value.get("status") == "running":
        query_id = value.get("queryId", "")
        if not re.fullmatch(r"[a-f0-9]{32}", query_id) or not value.get("nextAction"):
            failure("invalid_job_reference")
        return query_id
    return None


def check_tool_error(response):
    if not response.isError:
        return
    payload = tool_payload(response)
    code = (payload.get("error", {}).get("code") if isinstance(payload, dict) and isinstance(payload.get("error"), dict) else None)
    failure(code if code in SAFE_ERROR_CODES else "mcp_tool_failed")


async def query_and_poll(session, tool, arguments, *, timeout=660, sleep=asyncio.sleep, clock=time.monotonic):
    start = clock()
    response = await session.call_tool(tool, arguments)
    check_tool_error(response)
    query_id = pending_id(response)
    if not query_id:
        failure("query_did_not_start_as_job")
    polls = 0
    while clock() - start < timeout:
        response = await session.call_tool("get_query_result", {"queryId": query_id})
        polls += 1
        check_tool_error(response)
        pending = pending_id(response)
        if pending is None:
            return response, {"completed": True, "polls": polls, "elapsed_seconds": round(clock() - start, 2)}
        if pending != query_id:
            failure("job_reference_changed")
        await sleep(1)
    failure("validation_poll_deadline_exceeded")


def narrative_text(response):
    # Server-injected notices cannot satisfy evidence-source coverage assertions.
    return "\n".join(block.text for block in response.content if block.type == "text"
                     and not block.text.startswith(("Demo-data notice:", "Source context:")))


def coverage_checks(response):
    text = narrative_text(response)
    all_text = "\n".join(block.text for block in response.content if block.type == "text")
    return {
        "answer_present": bool(text.strip()),
        "requested_account_mentioned": bool(re.search(r"\bAinsley Financial\b|\bacct-278\b", text, re.I)),
        "requested_issue_mentioned": "LS-1697" in text,
        "recorded_jira_status_mentioned": bool(re.search(r"\bBlocked\b", text, re.I)),
        "pull_request_evidence_mentioned": bool(re.search(r"synthetic-pr-LS-1697|pull request|\bPR\b", text, re.I)),
        "commit_evidence_mentioned": bool(re.search(r"\bcommit(?:s)?\b|\b[0-9a-f]{40}\b", text, re.I)),
        "financial_evidence_mentioned": bool(re.search(r"\bARR\b|annual recurring revenue", text, re.I)),
        "renewal_evidence_mentioned": bool(re.search(r"\brenewal\b|\brenew\b", text, re.I)),
        "dated_health_evidence_mentioned": bool(re.search(r"\bhealth\b", text, re.I) and re.search(r"\b20\d\d-\d\d-\d\d\b", text)),
        "release_evidence_discussed": bool(re.search(r"\breleas(?:e|ed)\b|\bdeploy(?:ed|ment)?\b", text, re.I)),
        "synthetic_disclosure_present": bool(re.search(r"\bsynthetic\b|\bsimulated\b", all_text, re.I)),
    }


def private_answer(path, answer):
    path = path.expanduser().resolve()
    if path.is_relative_to(ROOT) and not path.is_relative_to(ROOT / ".local"):
        raise ValueError("Raw answers belong outside the repository or under ignored .local/")
    if path.exists():
        raise ValueError("Refusing to overwrite an existing private answer")
    private_write(path, answer)


def independent_review(reviewer, answer):
    if reviewer is None:
        return {"status": "requires-independent-review", "checks": {}}
    checks = reviewer(answer)
    if not isinstance(checks, dict) or set(checks) != REVIEW_CHECKS or any(type(value) is not bool for value in checks.values()):
        failure("invalid_independent_review")
    return {"status": "passed" if all(checks.values()) else "failed", "checks": checks}


async def run_validation(config, *, private_answer_path=None, reviewer=None, login=interactive_token, timeout=660):
    evidence = {"schema_version": 1, "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(),
                "profile": "ainsley-ls1697-three-source-reference", "raw_data_in_evidence": False,
                "authentication": "native delegated Entra to remote API; upstream Fabric OBO is performed by the server"}
    stage = "public_boundary"
    token = None
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(25, connect=10), follow_redirects=False) as public_client:
            evidence["boundary_checks"] = await public_checks(config, public_client)
        stage = "interactive_authentication"
        token = await asyncio.to_thread(login, config)
        stage = "authenticated_mcp"
        async with httpx.AsyncClient(headers={"Authorization": "Bearer " + token}, timeout=httpx.Timeout(45, connect=15), follow_redirects=False) as client:
            async with streamable_http_client(config["public_url"], http_client=client) as (read, write, _):
                async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=45)) as session:
                    await session.initialize()
                    inventory = await session.list_tools()
                    names = {tool.name for tool in inventory.tools}
                    if names != EXPECTED_TOOLS or any(not tool.annotations or tool.annotations.readOnlyHint is not True
                                                     or tool.annotations.destructiveHint is not False for tool in inventory.tools):
                        failure("unexpected_tool_inventory")
                    evidence["mcp_initialized"] = True
                    evidence["read_only_tool_count"] = len(names)
                    evidence["queries"] = {}
                    for tool, label in (("list_ontology_entities", "ontology_entities"), ("list_ontology_rules", "ontology_rules")):
                        stage = label
                        result, summary = await query_and_poll(session, tool, {}, timeout=timeout)
                        if not any(block.type == "text" and block.text.strip() for block in result.content):
                            failure("empty_ontology_response")
                        evidence["queries"][label] = summary
                    stage = "three_source_agent"
                    answer, summary = await query_and_poll(session, "ask_company_brain", {"question": QUESTION, "route": "agent"}, timeout=timeout)
                    evidence["queries"]["three_source_agent"] = summary
        stage = "answer_review"
        payload = answer.model_dump(mode="json")
        evidence["answer_sha256"] = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        evidence["surface_coverage_checks"] = coverage_checks(answer)
        evidence["surface_checks_are_not_correctness_proof"] = True
        evidence["business_review"] = independent_review(reviewer, payload)
        if private_answer_path is not None:
            private_answer(private_answer_path, {"question": QUESTION, "answer_sha256": evidence["answer_sha256"], "response": payload})
            evidence["private_answer_saved"] = True
        evidence["transport_status"] = "passed"
        evidence["status"] = ("passed" if evidence["business_review"]["status"] == "passed" and all(evidence["surface_coverage_checks"].values())
                              else "needs-review" if evidence["business_review"]["status"] != "failed" else "failed")
    except Exception as error:
        # No exception message, traceback or response body may enter evidence/logs.
        evidence.update(status="failed", failed_stage=stage, **failure_evidence(error))
    finally:
        token = None
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public-url", required=True)
    parser.add_argument("--tenant-id", required=True)
    parser.add_argument("--backend-client-id", required=True)
    parser.add_argument("--validation-client-id", required=True)
    parser.add_argument("--execute", action="store_true", help="Start interactive sign-in and read-only queries; omitted means offline plan")
    parser.add_argument("--evidence", type=Path, help="Owner-only sanitized JSON evidence destination")
    parser.add_argument("--private-answer", type=Path, help="Optional owner-only raw response outside Git for independent review")
    args = parser.parse_args()
    try:
        config = configuration(args.public_url, args.tenant_id, args.backend_client_id, args.validation_client_id)
        with quiet_libraries():
            evidence = asyncio.run(run_validation(config, private_answer_path=args.private_answer)) if args.execute else offline_plan(config)
        if args.evidence:
            private_write(args.evidence, evidence)
        print(json.dumps(evidence, indent=2))
        return 1 if evidence.get("status") == "failed" else 2 if evidence.get("status") == "needs-review" else 0
    except Exception as error:
        print(json.dumps({"status": "failed", "error_code": "validation_setup_failed", "error_type": type(error).__name__}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
