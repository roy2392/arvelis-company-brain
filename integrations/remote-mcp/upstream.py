"""Only the configured, read-only Fabric MCP endpoints can be called."""
from __future__ import annotations

import asyncio
from datetime import timedelta
import importlib.util
import json
import logging
from pathlib import Path
import re
from uuid import UUID

import httpx
from mcp import ClientSession, types
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import McpError

from auth import DelegationError

LOG = logging.getLogger("company_brain.upstream")
AUTH_DIAGNOSTIC_BYTES = 8192
ONTOLOGY_METADATA_PREFLIGHT_SECONDS = 5
ONTOLOGY_REFRESH_DIAGNOSTIC_SECONDS = 20
_METADATA_PREFLIGHT_EXTENSION = "company_brain_ontology_metadata_preflight"
AUTH_SERVICE_ERROR_CODES = frozenset({"TokenExpired", "InsufficientScopes", "InsufficientPrivileges",
                                    "invalid_request", "invalid_token", "insufficient_scope"})
AUTH_KNOWN_SCOPES = ("Item.Execute.All", "Item.Read.All", "DataAgent.Execute.All", "user_impersonation")
AUTH_TOPIC_PATTERNS = {
    "audience": r"\baudiences?\b", "issuer": r"\bissuers?\b", "scope": r"\b(?:scopes?|scoped)\b",
    "permission": r"\bpermissions?\b", "client": r"\bclients?\b",
    "application": r"\b(?:applications?|apps?)\b", "delegation": r"\b(?:delegation|delegated|obo|on.behalf.of)\b",
}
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


def safe_request_id(value):
    if not isinstance(value, str) or len(value) != 36:
        return None
    try:
        parsed = str(UUID(value))
        return parsed if parsed == value.lower() else None
    except ValueError:
        return None


def safe_auth_response_details(header, body=b"", *, request_id_header=None):
    """Extract fixed labels and standard numeric codes, never diagnostic prose."""
    texts, prose, scope_flags, numeric_codes, service_codes, request_ids = [], [], [], [], set(), set()
    request_id = safe_request_id(request_id_header)
    if request_id:
        request_ids.add(request_id)
    if len(header) <= 4096:
        description = re.search(r'(?:^|[\s,])error_description\s*=\s*"((?:\\.|[^"\\]){0,4096})"', header, re.I)
        if description:
            texts.append(description[1])
            prose.append(description[1])
        scopes = re.search(r'(?:^|[\s,])scope\s*=\s*"([^"\r\n]{0,2048})"', header, re.I)
        if scopes:
            for scope in scopes[1].split():
                for known in AUTH_KNOWN_SCOPES:
                    if scope == known or scope in {"https://api.fabric.microsoft.com/" + known,
                                                  "https://analysis.windows.net/powerbi/api/" + known}:
                        scope_flags.append(known)
    if len(body) <= AUTH_DIAGNOSTIC_BYTES:
        try:
            payload = json.loads(body)
            if isinstance(payload, dict):
                containers = [payload, payload.get("error")]
                for parent in tuple(containers):
                    if isinstance(parent, dict) and isinstance(parent.get("moreDetails"), list):
                        containers.extend(parent["moreDetails"][:8])
                for container in containers:
                    if isinstance(container, dict):
                        texts.extend(container[key] for key in ("code", "errorCode", "message", "error_description")
                                     if isinstance(container.get(key), str))
                        prose.extend(container[key] for key in ("message", "error_description")
                                     if isinstance(container.get(key), str))
                        for key in ("errorCode", "code", "error"):
                            code = container.get(key)
                            if isinstance(code, str) and code in AUTH_SERVICE_ERROR_CODES:
                                service_codes.add(code)
                        # Correlation IDs are accepted only from the documented requestId field.
                        if container is payload or container is payload.get("error"):
                            request_id = safe_request_id(container.get("requestId"))
                            if request_id:
                                request_ids.add(request_id)
                        codes = container.get("error_codes")
                        if isinstance(codes, list):
                            numeric_codes.extend("AADSTS" + str(code) for code in codes[:8]
                                                 if type(code) is int and 10000 <= code <= 99999999)
        except (ValueError, UnicodeError, RecursionError):
            pass
    text = "\n".join(texts)[:AUTH_DIAGNOSTIC_BYTES + 4096]
    prose_text = "\n".join(prose)[:AUTH_DIAGNOSTIC_BYTES + 4096]
    return {"standard_codes": sorted(set(numeric_codes + re.findall(r"\b(?:AADSTS|IDX|IDW)[0-9]{4,8}\b", text)))[:8],
            "service_error_codes": sorted(service_codes), "request_ids": sorted(request_ids)[:3],
            "reason_categories": sorted(name for name, pattern in AUTH_REASON_PATTERNS.items()
                                        if re.search(pattern, text, re.I)),
            # Mentions are clues for investigation, never requirements or diagnoses.
            "topic_mentions": sorted(name for name, pattern in AUTH_TOPIC_PATTERNS.items()
                                     if re.search(pattern, prose_text, re.I)),
            "known_scope_mentions": sorted(scope for scope in AUTH_KNOWN_SCOPES
                if re.search(r"(?<![A-Za-z0-9_])" + re.escape(scope) + r"(?![A-Za-z0-9_])", prose_text, re.I)),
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
                                         bytes(body) if read_state == "complete" else b"",
                                         request_id_header=response.headers.get("requestId"))
    LOG.warning("upstream_auth_response route=%s http_status=%s standard_codes=%s service_error_codes=%s request_ids=%s reason_categories=%s topic_mentions=%s known_scope_mentions=%s challenged_scopes=%s body_read_state=%s",
                route if route in {"agent", "ontology"} else "unknown", response.status_code,
                details["standard_codes"], details["service_error_codes"], details["request_ids"],
                details["reason_categories"], details["topic_mentions"], details["known_scope_mentions"],
                details["challenged_scopes"], read_state)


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


async def inspect_ontology_metadata(client, url):
    """Same-token read control; discard all response bodies and never gate MCP."""
    status = None
    details = {"categories": [], "auth_errors": []}
    try:
        async with asyncio.timeout(ONTOLOGY_METADATA_PREFLIGHT_SECONDS):
            async with client.stream(
                "GET", url, follow_redirects=False,
                timeout=httpx.Timeout(ONTOLOGY_METADATA_PREFLIGHT_SECONDS),
                extensions={_METADATA_PREFLIGHT_EXTENSION: True},
            ) as response:
                status = response.status_code
                response.raise_for_status()
    except Exception as error:
        details = safe_failure_details(error)
    LOG.info("ontology_metadata_preflight http_status=%s categories=%s auth_errors=%s",
             status, details["categories"], details["auth_errors"])

_path = Path(__file__).resolve().parents[1] / "claude-fabric-mcp/presentation.py"
_spec = importlib.util.spec_from_file_location("company_brain_presentation", _path)
presentation = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(presentation)

RELATIONSHIP_SCOPE_NOTICE = (
    "Relationship coverage: This result does not certify exhaustive coverage of relationship types. "
    "A returned support/case path is one observed path, not proof it is the only account-to-issue link. "
    "Use 'only', 'sole', 'exclusive' or an overall relationship count only when returned evidence explicitly "
    "establishes complete coverage of every relevant relationship type for the same entities and time scope. "
    "Otherwise state the observed relationship type and that other paths are unverified. "
    "Keep synthetic feature-demand or planning links as separate recorded relationship types; "
    "their synthetic provenance does not erase them or turn them into real customer demand."
)

EVIDENCE_SYNTHESIS_GUIDANCE = (
    "Evidence interpretation: Keep dates, field meanings, exact statuses, identifiers, ISO currency codes "
    "and source-specific provenance in every output. Missing fields or unreturned values mean unavailable "
    "or unknown, not absence: an unavailable assignee field does not mean no assignee or unassigned. "
    "CreatedAt and UpdatedAt are not closure or release event times. Keep uncertainty in openings and "
    "conclusions: missing fix/release evidence means unknown, not 'not fixed' or 'not released'. "
    "A Closed case proves neither defect resolution nor no current impact. Do not infer current health, "
    "impact or future risk from old snapshots or synthetic data. Seeded scores cannot establish healthy "
    "or steady conditions, even 'on paper'. A stability or trend claim needs a cited comparison window "
    "and criterion; 'main', 'top' or 'highest' risk needs comparative evidence. Synthetic activity does "
    "not establish real engineering work or deployment. Preserve recorded links, qualify counts by relationship "
    "type, and distinguish synthetic planning links. Date/symptom conflicts are caveats, not proof a "
    "link is wrong. Scope each scenario label to its source. " + RELATIONSHIP_SCOPE_NOTICE
)

DEMO_NOTICE = (
    "Demo provenance: In every answer form, including chat, pages and slides, explicitly say Jira and "
    "CRM/support are Era simulated enterprise records, GitHub activity is generated, and all Snowflake "
    "records are synthetic. Calling Jira/CRM merely dated snapshots is insufficient. Preserve dates "
    "and keep the Snowflake scenario label confined to Snowflake."
)

# Keep the complete delegated prompt within the service's existing question
# budget. This is a local bound, not a claim about an undocumented Fabric limit.
MAX_QUESTION_CHARS = 10000
ORIGINAL_QUESTION_MARKER = "\n\nOriginal user question (verbatim, from the next marker to end of message):\n---BEGIN ORIGINAL USER QUESTION---\n"


def answer_policy(*, demo_provenance: bool) -> str:
    return EVIDENCE_SYNTHESIS_GUIDANCE + ("\n" + DEMO_NOTICE if demo_provenance else "")


def agent_question_limit(*, demo_provenance: bool) -> int:
    return MAX_QUESTION_CHARS - len(answer_policy(demo_provenance=demo_provenance) + ORIGINAL_QUESTION_MARKER)


def prepare_agent_question(question: str, *, demo_provenance: bool) -> str:
    """Prefix policy once at the agent boundary; leave the user's text intact."""
    limit = agent_question_limit(demo_provenance=demo_provenance)
    if not isinstance(question, str) or not 3 <= len(question) <= limit:
        raise ValueError(f"Agent question must contain 3 to {limit} characters; policy space is reserved.")
    return answer_policy(demo_provenance=demo_provenance) + ORIGINAL_QUESTION_MARKER + question


def present_business_result(raw: types.CallToolResult, *, demo_provenance: bool) -> types.CallToolResult:
    """Keep synthesis guidance ahead of evidence before the job saves its result.

    This adds context, not a rewritten answer or a guarantee about client-model
    behavior. Existing resource-backed filename repair remains independent of
    the demo profile; only that profile may assert the demo's source provenance.
    """
    presented = presentation.present_agent_result(raw, policy_enabled=demo_provenance)
    if presented.isError or not (presented.structuredContent or any(
            item.type != "text" or item.text.strip() for item in presented.content)):
        return presented
    notices = [EVIDENCE_SYNTHESIS_GUIDANCE]
    if demo_provenance:
        notices.append(DEMO_NOTICE)
    for notice in reversed(notices):
        if not any(item.type == "text" and item.text == notice for item in presented.content):
            presented.content.insert(0, types.TextContent(type="text", text=notice))
    return presented


class FabricUpstream:
    def __init__(self, settings, delegation):
        self.settings, self.delegation = settings, delegation
        self.endpoints = {
            "ontology": f"https://api.fabric.microsoft.com/v1/mcp/dataPlane/workspaces/{settings.workspace_id}/items/{settings.ontology_id}/ontologyEndpoint",
            "agent": f"https://api.fabric.microsoft.com/v1/mcp/workspaces/{settings.workspace_id}/dataagents/{settings.agent_id}/agent",
        }
        self.ontology_metadata_url = (
            f"https://api.fabric.microsoft.com/v1/workspaces/{settings.workspace_id}/ontologies/{settings.ontology_id}"
        )

    async def _refresh_initialize_diagnostic(self, principal, delegation, original_token):
        """Observe one refreshed-token initialize; never return it as an answer."""
        try:
            async with asyncio.timeout(ONTOLOGY_REFRESH_DIAGNOSTIC_SECONDS):
                probe = await delegation.refresh_ontology_diagnostic(principal, original_token)
                LOG.info("ontology_refresh_grant reason=%s scopes_equal=%s error_code=%s",
                         probe.reason, probe.scope_set_matches_original, probe.error_code)
                if probe.token is None:
                    return
                async with httpx.AsyncClient(
                    headers={"Authorization": "Bearer " + probe.token,
                             "x-ms-fabric-skill": "fabriciq-ontology-cli"},
                    timeout=httpx.Timeout(5), follow_redirects=False,
                ) as client:
                    async with streamable_http_client(self.endpoints["ontology"], http_client=client) as (read, write, _):
                        async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=10)) as session:
                            await session.initialize()
                LOG.info("ontology_refresh_initialize status=completed")
        except Exception as error:
            details = safe_failure_details(error)
            LOG.info("ontology_refresh_initialize status=unavailable categories=%s http_statuses=%s auth_errors=%s",
                     details["categories"], details["http_statuses"], details["auth_errors"])

    async def call(self, principal, route, name, arguments):
        allowed = {"ontology": {"ask_ontology", "list_ontology_entities", "list_ontology_rules"},
                   "agent": {self.settings.agent_tool_name}}
        if route not in allowed or name not in allowed[route]:
            raise ValueError("Operation outside configured read-only scope")
        if route == "agent":
            arguments = dict(arguments)
            arguments["userQuestion"] = prepare_agent_question(
                arguments.get("userQuestion"), demo_provenance=self.settings.demo_provenance)
        stage = "delegation"
        diagnostic_delegation = None
        try:
            if route == "ontology" and self.settings.ontology_refresh_grant_diagnostic:
                diagnostic_delegation = await self.delegation.isolated_ontology_diagnostic()
            delegated = await (diagnostic_delegation or self.delegation).token(principal, route=route)
            LOG.info("upstream_delegation route=%s status=completed", route)
            stage = "fabric_connect"
            async def inspect_response(response):
                if not response.request.extensions.get(_METADATA_PREFLIGHT_EXTENSION):
                    await inspect_auth_response(response, route)
            async with httpx.AsyncClient(
                headers={"Authorization": "Bearer " + delegated,
                         "x-ms-fabric-skill": "fabriciq-ontology-cli"},
                timeout=httpx.Timeout(self.settings.query_timeout, connect=20), follow_redirects=False,
                event_hooks={"response": [inspect_response]},
            ) as client:
                if route == "ontology" and self.settings.ontology_metadata_preflight:
                    operator = self.settings.diagnostic_operator_id
                    LOG.info("ontology_metadata_identity configured_operator_present=%s caller_matches_configured_operator=%s",
                             bool(operator), bool(operator) and principal is not None
                             and principal.object_id.lower() == operator.lower())
                    await inspect_ontology_metadata(client, self.ontology_metadata_url)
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
                answer = present_business_result(answer, demo_provenance=self.settings.demo_provenance)
            return answer
        except Exception as error:
            details = safe_failure_details(error)
            LOG.warning("upstream_failed route=%s stage=%s categories=%s http_statuses=%s mcp_error_codes=%s auth_errors=%s",
                        route, stage, details["categories"], details["http_statuses"], details["mcp_error_codes"], details["auth_errors"])
            if (diagnostic_delegation is not None and stage == "fabric_initialize"
                    and details["categories"] == ["http_status"] and details["http_statuses"]
                    and set(details["http_statuses"]) <= {401, 403}):
                await self._refresh_initialize_diagnostic(principal, diagnostic_delegation, delegated)
            raise
