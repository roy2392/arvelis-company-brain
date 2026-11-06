"""Only the configured, read-only Fabric MCP endpoints can be called."""
from __future__ import annotations

from datetime import timedelta
import importlib.util
import logging
from pathlib import Path
import re

import httpx
from mcp import ClientSession, types
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import McpError

from auth import DelegationError

LOG = logging.getLogger("company_brain.upstream")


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
            async with httpx.AsyncClient(
                headers={"Authorization": "Bearer " + delegated,
                         "x-ms-fabric-skill": "fabriciq-ontology-cli"},
                timeout=httpx.Timeout(self.settings.query_timeout, connect=20), follow_redirects=False,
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
