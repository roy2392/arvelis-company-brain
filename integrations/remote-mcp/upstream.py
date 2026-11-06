"""Only the configured, read-only Fabric MCP endpoints can be called."""
from __future__ import annotations

import asyncio
from datetime import timedelta
import importlib.util
import json
import logging
from pathlib import Path
import re

import httpx
from mcp import ClientSession, types
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import McpError

from auth import DelegationError

LOG = logging.getLogger("company_brain.upstream")
AUTH_DIAGNOSTIC_BYTES = 8192
AUTH_REASON_PATTERNS = {
    "audience_error_text": r"\b(?:invalid audience|audience validation failed|audience mismatch)\b",
    "issuer_error_text": r"\b(?:invalid issuer|issuer validation failed|issuer mismatch)\b",
    "scope_error_text": r"\b(?:insufficient scopes?|missing required scopes?|required scopes? (?:is|are) missing|scope claim does not contain)\b",
    "consent_error_text": r"\b(?:consent required|consent is required|consent has not been granted|consent_required)\b",
    "expired_token_text": r"\b(?:token has expired|token is expired|token expired)\b",
    "missing_token_text": r"\b(?:missing bearer token|authorization header is missing|no bearer token)\b",
    "unsupported_delegation_text": r"\b(?:on.behalf.of|delegated|obo)\b.{0,40}\b(?:not supported|unsupported)\b",
    "client_application_error_text": r"\b(?:(?:client(?: application)?|application|app) (?:is )?not (?:authorized|allowed|supported)|unsupported client application)\b",
}


def safe_auth_response_details(header, body=b""):
    """Extract fixed labels and standard numeric codes, never diagnostic prose."""
    texts, scope_flags, numeric_codes = [], [], []
    if len(header) <= 4096:
        description = re.search(r'(?:^|[\s,])error_description\s*=\s*"((?:\\.|[^"\\]){0,4096})"', header, re.I)
        if description:
            texts.append(description[1])
        scopes = re.search(r'(?:^|[\s,])scope\s*=\s*"([^"\r\n]{0,2048})"', header, re.I)
        if scopes:
            for scope in scopes[1].split():
                for known in ("Item.Execute.All", "Item.Read.All", "DataAgent.Execute.All", "user_impersonation"):
                    if scope == known or scope in {"https://api.fabric.microsoft.com/" + known,
                                                  "https://analysis.windows.net/powerbi/api/" + known}:
                        scope_flags.append(known)
    if len(body) <= AUTH_DIAGNOSTIC_BYTES:
        try:
            payload = json.loads(body)
            if isinstance(payload, dict):
                for container in (payload, payload.get("error")):
                    if isinstance(container, dict):
                        texts.extend(container[key] for key in ("code", "errorCode", "message", "error_description")
                                     if isinstance(container.get(key), str))
                        codes = container.get("error_codes")
                        if isinstance(codes, list):
                            numeric_codes.extend("AADSTS" + str(code) for code in codes[:8]
                                                 if type(code) is int and 10000 <= code <= 99999999)
        except (ValueError, UnicodeError, RecursionError):
            pass
    text = "\n".join(texts)[:AUTH_DIAGNOSTIC_BYTES + 4096]
    return {"standard_codes": sorted(set(numeric_codes + re.findall(r"\b(?:AADSTS|IDX|IDW)[0-9]{4,8}\b", text)))[:8],
            "reason_categories": sorted(name for name, pattern in AUTH_REASON_PATTERNS.items()
                                        if re.search(pattern, text, re.I)),
            "challenged_scopes": sorted(set(scope_flags))}


async def inspect_auth_response(response, route, *, read_timeout=2):
    """Retain 8 KiB, consuming at most one extra 8 KiB chunk to detect truncation.

    The default two-second deadline bounds this error-only diagnostic read.
    """
    if response.status_code not in (401, 403):
        return
    body, read_state = bytearray(), "not_json"
    if response.headers.get("content-type", "").split(";", 1)[0].strip().lower() == "application/json":
        async def read_error():
            async for chunk in response.aiter_bytes(chunk_size=AUTH_DIAGNOSTIC_BYTES):
                remaining = AUTH_DIAGNOSTIC_BYTES - len(body)
                body.extend(chunk[:remaining])
                if len(chunk) > remaining:
                    return "truncated"
            return "complete"
        try:
            read_state = await asyncio.wait_for(read_error(), timeout=read_timeout)
        except (TimeoutError, httpx.HTTPError, httpx.StreamError):
            read_state = "unavailable"
    details = safe_auth_response_details(response.headers.get("WWW-Authenticate", ""),
                                         bytes(body) if read_state == "complete" else b"")
    LOG.warning("upstream_auth_response route=%s http_status=%s standard_codes=%s reason_categories=%s challenged_scopes=%s body_read_state=%s",
                route if route in {"agent", "ontology"} else "unknown", response.status_code,
                details["standard_codes"], details["reason_categories"], details["challenged_scopes"], read_state)


def safe_auth_challenge(response):
    header = response.headers.get("WWW-Authenticate", "")
    if not header:
        return "absent"
    if len(header) > 4096:
        return "other"
    match = re.search(r'(?:^|[\s,])error\s*=\s*(?:"([^"]{0,128})"|([A-Za-z_]{1,64}))', header, re.I)
    code = next((value for value in match.groups() if value is not None), None) if match else None
    return code if code in {"invalid_request", "invalid_token", "insufficient_scope"} else "other"


def safe_failure_details(error):
    """Only fixed categories and protocol status numbers may enter operational logs."""
    pending, categories, statuses, rpc_codes, auth_errors = [error], set(), set(), set(), set()
    inspected = 0
    while pending and inspected < 100:
        current = pending.pop()
        inspected += 1
        if isinstance(current, BaseExceptionGroup):
            pending.extend(current.exceptions)
        elif isinstance(current, httpx.HTTPStatusError):
            categories.add("http_status")
            status = current.response.status_code
            if type(status) is int and 100 <= status <= 599:
                statuses.add(status)
            auth_errors.add(safe_auth_challenge(current.response))
        elif isinstance(current, (httpx.TimeoutException, TimeoutError)):
            categories.add("timeout")
        elif isinstance(current, httpx.TransportError):
            categories.add("transport")
        elif isinstance(current, DelegationError):
            categories.add("delegation")
        elif isinstance(current, McpError):
            categories.add("mcp_error")
            code = current.error.code
            if type(code) is int and (code in {-32700, -32600, -32601, -32602, -32603}
                                     or -32099 <= code <= -32000):
                rpc_codes.add(code)
        else:
            categories.add("other")
    if pending:
        categories.add("truncated")
    return {"categories": sorted(categories), "http_statuses": sorted(statuses),
            "mcp_error_codes": sorted(rpc_codes), "auth_errors": sorted(auth_errors)}

_path = Path(__file__).resolve().parents[1] / "claude-fabric-mcp/presentation.py"
_spec = importlib.util.spec_from_file_location("company_brain_presentation", _path)
presentation = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(presentation)

DEMO_NOTICE = (
    "Source context: This Arvelis reference environment contains demonstration data. "
    "Jira and CRM/support records come from Era's simulated enterprise snapshots; "
    "GitHub pull requests and commits are generated scenarios. Synthetic code activity "
    "does not establish real work, a merged change, a released fix, or a deployment. "
    "Keep recorded Jira statuses unchanged. Missing release evidence means unknown, not proof that no fix exists."
)


class FabricUpstream:
    def __init__(self, settings, delegation):
        self.settings, self.delegation = settings, delegation
        self.endpoints = {
            "ontology": f"https://api.fabric.microsoft.com/v1/mcp/dataPlane/workspaces/{settings.workspace_id}/items/{settings.ontology_id}/ontologyEndpoint",
            "agent": f"https://api.fabric.microsoft.com/v1/mcp/workspaces/{settings.workspace_id}/dataagents/{settings.agent_id}/agent",
        }

    async def call(self, principal, route, name, arguments):
        allowed = {"ontology": {"ask_ontology", "list_ontology_entities", "list_ontology_rules"},
                   "agent": {self.settings.agent_tool_name}}
        if route not in allowed or name not in allowed[route]:
            raise ValueError("Operation outside configured read-only scope")
        stage = "delegation"
        try:
            delegated = await self.delegation.token(principal, route=route)
            LOG.info("upstream_delegation route=%s status=completed", route)
            stage = "fabric_connect"
            async def inspect_response(response):
                await inspect_auth_response(response, route)
            async with httpx.AsyncClient(
                headers={"Authorization": "Bearer " + delegated,
                         "x-ms-fabric-skill": "fabriciq-ontology-cli"},
                timeout=httpx.Timeout(self.settings.query_timeout, connect=20), follow_redirects=False,
                event_hooks={"response": [inspect_response]},
            ) as client:
                async with streamable_http_client(self.endpoints[route], http_client=client) as (read, write, _):
                    async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=self.settings.query_timeout)) as session:
                        stage = "fabric_initialize"
                        await session.initialize()
                        stage = "fabric_tool"
                        answer = await session.call_tool(name, arguments)
                        stage = "fabric_close"
            LOG.info("upstream_result route=%s is_error=%s", route, bool(answer.isError))
            stage = "presentation"
            if name not in {"list_ontology_entities", "list_ontology_rules"}:
                answer = presentation.present_agent_result(answer, policy_enabled=self.settings.demo_provenance)
                if self.settings.demo_provenance and not answer.isError and answer.content:
                    answer.content.append(types.TextContent(type="text", text=DEMO_NOTICE))
            return answer
        except Exception as error:
            details = safe_failure_details(error)
            LOG.warning("upstream_failed route=%s stage=%s categories=%s http_statuses=%s mcp_error_codes=%s auth_errors=%s",
                        route, stage, details["categories"], details["http_statuses"], details["mcp_error_codes"], details["auth_errors"])
            raise
