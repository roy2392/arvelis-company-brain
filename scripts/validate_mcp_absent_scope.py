"""Prepare or run a genuine app-only / absent-scp rejection check.

The command-line entry point is offline only. An operator coordinates the live
``run_check`` function with a fresh delegated token and an existing credential
loader. The loader is never invoked before a signed delegated token passes a
live positive control. No grants, registrations, policies or credentials are
created or changed. Tokens and the existing credential stay in process memory.

This checks absence of scp, not a delegated token with a different scp value.
https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-client-creds-grant-flow
https://learn.microsoft.com/en-us/entra/identity-platform/access-token-claims-reference
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import os
from pathlib import Path
import stat
import time
from uuid import UUID

import httpx
import jwt

import validate_mcp_client_policy as policy
import validate_remote_mcp as common


REQUIRED_CLAIMS = ("exp", "iat", "nbf", "aud", "iss", "tid", "oid", "azp", "ver")
CREDENTIAL_READ_TIMEOUT_SECONDS = 10
SAFE_CODES = frozenset({
    "invalid_target", "invalid_signed_token", "unexpected_token_claims", "unexpected_scope_shape",
    "insufficient_token_lifetime", "assignment_precondition_failed", "unsafe_existing_credential",
    "token_request_failed", "token_response_invalid", "app_only_not_rejected", "unexpected_rejection",
    "cloud_state_changed", "workflow_timeout", "validation_failed",
})


class ScopeCheckFailure(Exception):
    """Only fixed error codes may leave this helper."""


def fail(code):
    raise ScopeCheckFailure(code)


def check_config(config):
    try:
        expected = common.configuration(config["public_url"], config["tenant_id"],
            config["backend_client_id"], config["validation_client_id"])
        if config != expected:
            fail("invalid_target")
    except (KeyError, TypeError, ValueError, AttributeError):
        fail("invalid_target")


def read_existing_credential(path):
    """Read the specified existing owner-only handoff; never export or replace it."""
    descriptor = None
    try:
        if os.name != "posix":
            fail("unsafe_existing_credential")
        descriptor = os.open(Path(path).expanduser(), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        info = os.fstat(descriptor)
        if (not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600
                or info.st_uid != os.getuid() or not 0 < info.st_size <= 4096):
            fail("unsafe_existing_credential")
        with os.fdopen(descriptor, "r", encoding="utf-8") as source:
            descriptor = None
            value = source.read(4097)
        if not value or len(value) > 4096 or any(char.isspace() for char in value) or "\x00" in value:
            fail("unsafe_existing_credential")
        return value
    except ScopeCheckFailure:
        raise
    except (OSError, ValueError, UnicodeError):
        fail("unsafe_existing_credential")
    finally:
        if descriptor is not None:
            os.close(descriptor)


def read_assignments(config, claude_client_id):
    """Read only existing service-principal metadata; no credential retrieval."""
    base = "https://graph.microsoft.com/v1.0/servicePrincipals(appId='{}')?$select="
    backend = policy.cli_json(["rest", "--method", "GET", "--url",
        base.format(config["backend_client_id"]) + "id,appId,accountEnabled,appRoleAssignmentRequired,appRoles"])
    claude = policy.cli_json(["rest", "--method", "GET", "--url",
        base.format(claude_client_id) + "id,appId,accountEnabled"])
    return {"backend": backend, "claude": claude}


def check_assignments(value, config, claude_client_id):
    try:
        backend, claude = value["backend"], value["claude"]
        if (backend["appId"] != config["backend_client_id"] or backend["accountEnabled"] is not True
                or backend["appRoleAssignmentRequired"] is not False or backend["appRoles"] != []
                or claude["appId"] != claude_client_id or claude["accountEnabled"] is not True
                or str(UUID(claude["id"])) != claude["id"]):
            fail("assignment_precondition_failed")
        return claude["id"]
    except (KeyError, TypeError, ValueError, AttributeError):
        fail("assignment_precondition_failed")


def verified_claims(token, config, *, expected_client, absent_scope, jwks, expected_oid=None,
                    minimum_lifetime=120):
    """Verify every runtime predicate, exempting only absent scp for that case.

    Returned data is deliberately limited to an expiry timestamp. Claims and
    the token are never returned in receipts. Presence of roles is disallowed
    for this narrow roleless test, even though the service ignores that claim.
    """
    if not isinstance(token, str) or not token or len(token) > 16384:
        fail("invalid_signed_token")
    try:
        key = jwks.get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=["RS256"], audience=config["backend_client_id"],
            issuer=config["issuer"], leeway=30,
            options={"require": list(REQUIRED_CLAIMS) + ([] if absent_scope else ["scp"])})
        if (claims["aud"] != config["backend_client_id"] or claims["tid"] != config["tenant_id"]
                or claims["ver"] != "2.0" or claims["azp"] != expected_client
                or not isinstance(claims["oid"], str)):
            fail("unexpected_token_claims")
        UUID(claims["oid"])
        if expected_oid is not None and claims["oid"] != expected_oid:
            fail("unexpected_token_claims")
        if absent_scope:
            if "scp" in claims or "roles" in claims:
                fail("unexpected_scope_shape")
        elif not isinstance(claims["scp"], str) or "tool.execute" not in claims["scp"].split():
            fail("unexpected_scope_shape")
        if type(claims["exp"]) not in (int, float) or claims["exp"] <= time.time() + minimum_lifetime:
            fail("insufficient_token_lifetime")
        return claims["exp"]
    except ScopeCheckFailure:
        raise
    except (jwt.PyJWTError, ValueError, TypeError, KeyError, AttributeError):
        fail("invalid_signed_token")


async def acquire_roleless(config, claude_client_id, credential, *, transport=None):
    """One client-credentials request to the same tenant; no redirects/cache."""
    result = response = None
    try:
        check_config(config)
        async with httpx.AsyncClient(timeout=httpx.Timeout(25, connect=10), follow_redirects=False,
                                     transport=transport) as client:
            response = await client.post(
                "https://login.microsoftonline.com/" + config["tenant_id"] + "/oauth2/v2.0/token",
                data={"client_id": claude_client_id, "client_secret": credential,
                      "grant_type": "client_credentials", "scope": config["login_scope"]})
        if response.status_code != 200 or len(response.content) > 131072:
            fail("token_request_failed")
        result = response.json()
        if (not isinstance(result, dict) or not isinstance(result.get("access_token"), str)
                or not 0 < len(result["access_token"]) <= 16384
                or str(result.get("token_type", "")).lower() != "bearer"
                or "refresh_token" in result):
            fail("token_response_invalid")
        return result["access_token"]
    except ScopeCheckFailure:
        raise
    except (httpx.HTTPError, ValueError, TypeError):
        fail("token_request_failed")
    finally:
        if isinstance(result, dict):
            result.clear()
        result = response = credential = None


async def negative_probe(config, token, *, transport=None):
    """Only initialize; authentication must stop the request before MCP/OBO."""
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json",
               "Authorization": "Bearer " + token}
    body = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-11-25", "capabilities": {},
        "clientInfo": {"name": "Company Brain absent-scope validation", "version": "1.0"}}}
    async with httpx.AsyncClient(timeout=httpx.Timeout(25, connect=10), follow_redirects=False,
                                 transport=transport) as client:
        response = await client.post(config["public_url"], json=body, headers=headers)
    if response.status_code != 401:
        fail("app_only_not_rejected")
    metadata = config["public_url"].removesuffix("/mcp") + "/.well-known/oauth-protected-resource/mcp"
    expected = f'Bearer resource_metadata="{metadata}", scope="{config["login_scope"]}"'
    if (len(response.content) > 1024 or response.headers.get("WWW-Authenticate") != expected
            or response.headers.get("Cache-Control") != "no-store"):
        fail("unexpected_rejection")
    try:
        if response.json() != {"error": "unauthorized"}:
            fail("unexpected_rejection")
    except ValueError:
        fail("unexpected_rejection")


async def run_check(config, target, delegated_token, credential_loader, *,
                    read_cloud=policy.read_cloud_state, assignment_reader=read_assignments,
                    acquire=acquire_roleless, positive=policy.positive_probe, negative=negative_probe,
                    jwks=None):
    """Run only when the operator supplies a fresh authorized delegated token.

    The credential loader is intentionally lazy and runs in a bounded worker.
    No secret is read and no app token is requested before the first live
    positive control. Cancellation stops orchestration/acquisition, but cannot
    forcibly terminate an already-running loader thread; its result is unused.
    All returned evidence is allowlisted. Use private_create/private_path from
    the existing validation helpers to save it without overwriting evidence.
    """
    receipt = {"mode": "genuine-app-only-absent-scp", "passed": False,
        "started_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "test_scope": "Absent scp/app-only rejection; delegated wrong-scope membership is not tested",
        "token_acquisition_attempts": 0, "assertions": {}}
    app_token = credential = None
    try:
        check_config(config)
        policy.validate_boundary(config, target, "client")
        if not callable(credential_loader):
            fail("invalid_target")
        jwks = jwks or jwt.PyJWKClient(
            f'https://login.microsoftonline.com/{config["tenant_id"]}/discovery/v2.0/keys',
            cache_keys=True, lifespan=300, timeout=10)
        async with asyncio.timeout(240):
            cloud = await asyncio.to_thread(read_cloud, target)
            baseline = policy.inspect_state(cloud, config, target, target["baseline_revision"])
            assignments = await asyncio.to_thread(assignment_reader, config, target["claude"])
            expected_oid = check_assignments(assignments, config, target["claude"])
            receipt["assertions"]["existing_roleless_issuance_preconditions"] = True
            await asyncio.to_thread(verified_claims, delegated_token, config,
                expected_client=config["validation_client_id"], absent_scope=False, jwks=jwks,
                minimum_lifetime=300)
            await positive(config, delegated_token)
            receipt["assertions"]["delegated_positive_before"] = True
            credential = await asyncio.wait_for(asyncio.to_thread(credential_loader),
                timeout=CREDENTIAL_READ_TIMEOUT_SECONDS)
            if not isinstance(credential, str) or not credential or len(credential) > 4096:
                fail("unsafe_existing_credential")
            receipt["token_acquisition_attempts"] = 1
            app_token = await acquire(config, target["claude"], credential)
            credential = None
            await asyncio.to_thread(verified_claims, app_token, config,
                expected_client=target["claude"], expected_oid=expected_oid,
                absent_scope=True, jwks=jwks)
            receipt["assertions"]["app_only_signature_and_other_predicates_valid"] = True
            receipt["assertions"]["scp_and_roles_absent"] = True
            await negative(config, app_token)
            receipt["assertions"]["app_only_exact_401"] = True
            await asyncio.to_thread(verified_claims, delegated_token, config,
                expected_client=config["validation_client_id"], absent_scope=False, jwks=jwks)
            await positive(config, delegated_token)
            receipt["assertions"]["delegated_positive_after"] = True
            after = await asyncio.to_thread(read_cloud, target)
            policy.inspect_state(after, config, target, target["baseline_revision"], baseline, "restore")
            after_assignments = await asyncio.to_thread(assignment_reader, config, target["claude"])
            check_assignments(after_assignments, config, target["claude"])
            if assignments != after_assignments:
                fail("cloud_state_changed")
            receipt["assertions"]["serving_configuration_and_assignments_unchanged"] = True
            receipt["serving_revision"] = target["baseline_revision"]
            receipt["configuration_sha256"] = baseline["normalized_sha256"]
            receipt["passed"] = True
    except TimeoutError:
        receipt["error_code"] = "workflow_timeout"
    except Exception as error:
        receipt["error_code"] = (error.args[0] if isinstance(error, ScopeCheckFailure) and error.args
            and isinstance(error.args[0], str) and error.args[0] in SAFE_CODES else "validation_failed")
    finally:
        credential = app_token = delegated_token = None
        receipt["finished_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    return receipt


def offline_plan(config, claude_client_id):
    check_config(config)
    if (str(UUID(claude_client_id)) != claude_client_id
            or len({claude_client_id, config["backend_client_id"], config["validation_client_id"]}) != 3):
        fail("invalid_target")
    return {"mode": "offline-plan", "network_calls": 0, "credential_reads": 0,
        "token_requests": 0, "requires_operator_coordinated_fresh_delegated_token": True,
        "operations": ["read existing assignments and serving configuration", "signed delegated positive control",
            "read existing credential in memory", "one roleless token request", "signed token preconditions",
            "exact absent-scp 401", "repeat delegated positive control", "verify unchanged configuration"],
        "scope_limit": "Absent scp/app-only rejection, not delegated wrong-scope membership"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("public-url", "tenant-id", "backend-client-id", "validation-client-id", "claude-client-id"):
        parser.add_argument("--" + option, required=True)
    args = parser.parse_args(argv)
    config = common.configuration(args.public_url, args.tenant_id, args.backend_client_id, args.validation_client_id)
    print(json.dumps(offline_plan(config, args.claude_client_id), indent=2))


if __name__ == "__main__":
    main()
