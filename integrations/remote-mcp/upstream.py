"""Only the configured, read-only Fabric MCP endpoints can be called."""
from __future__ import annotations

from datetime import timedelta
import importlib.util
from pathlib import Path

import httpx
from mcp import ClientSession, types
from mcp.client.streamable_http import streamable_http_client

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
        delegated = await self.delegation.token(principal)
        async with httpx.AsyncClient(
            headers={"Authorization": "Bearer " + delegated,
                     "x-ms-fabric-skill": "fabriciq-ontology-cli"},
            timeout=httpx.Timeout(self.settings.query_timeout, connect=20), follow_redirects=False,
        ) as client:
            async with streamable_http_client(self.endpoints[route], http_client=client) as (read, write, _):
                async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=self.settings.query_timeout)) as session:
                    await session.initialize()
                    answer = await session.call_tool(name, arguments)
        if name not in {"list_ontology_entities", "list_ontology_rules"}:
            answer = presentation.present_agent_result(answer, policy_enabled=self.settings.demo_provenance)
            if self.settings.demo_provenance and not answer.isError and answer.content:
                answer.content.append(types.TextContent(type="text", text=DEMO_NOTICE))
        return answer
