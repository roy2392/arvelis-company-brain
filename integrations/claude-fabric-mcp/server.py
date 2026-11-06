"""Scoped stdio bridge to Microsoft's authenticated, read-only Fabric MCPs.

Claude Desktop starts this process. Azure CLI credentials stay on this Mac;
short-lived Fabric tokens are held in memory and sent only to api.fabric.microsoft.com.
"""
import asyncio
import json
import logging
import os
import sys
import time
import uuid
import shutil
import importlib.util
from pathlib import Path
from contextlib import asynccontextmanager
from datetime import timedelta

import httpx
from mcp import ClientSession, types
from mcp.client.streamable_http import streamable_http_client
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

ROOT = Path(__file__).resolve().parents[2]
_presentation_spec = importlib.util.spec_from_file_location(
    "arvelis_response_presentation", Path(__file__).with_name("presentation.py")
)
presentation = importlib.util.module_from_spec(_presentation_spec)
_presentation_spec.loader.exec_module(presentation)
CONFIG = json.loads(Path(os.environ.get("ARVELIS_CONFIG", ROOT / "config/demo.json")).read_text())
TENANT = os.environ.get("FABRIC_TENANT_ID", CONFIG["tenant_id"])
WORKSPACE = os.environ.get("FABRIC_WORKSPACE_ID", CONFIG["workspace_id"])
ONTOLOGY = os.environ.get("FABRIC_ONTOLOGY_ID", CONFIG["ontology_id"])
AGENT = os.environ.get("FABRIC_AGENT_ID", CONFIG["agent_id"])
ENDPOINTS = {
    "ontology": f"https://api.fabric.microsoft.com/v1/mcp/dataPlane/workspaces/{WORKSPACE}/items/{ONTOLOGY}/ontologyEndpoint",
    "agent": f"https://api.fabric.microsoft.com/v1/mcp/workspaces/{WORKSPACE}/dataagents/{AGENT}/agent",
}
# Discovered from these actual Microsoft endpoints, not guessed tool contracts.
ALLOWED_TOOLS = {
    "ontology": {"ask_ontology", "list_ontology_rules", "list_ontology_entities"},
    "agent": {os.environ.get("FABRIC_AGENT_TOOL_NAME", CONFIG["agent_tool_name"])},
}


def demo_provenance_enabled():
    """A demo notice must never follow identity overrides to an unrelated source."""
    profile = CONFIG.get("response_provenance", {})
    return profile == {
        "profile": "arvelis-synthetic-snowflake-v1",
        "tenant_id": TENANT,
        "workspace_id": WORKSPACE,
        "agent_id": AGENT,
        "snowflake_landing_lakehouse_id": CONFIG.get("snowflake_landing_lakehouse_id"),
    } and all(CONFIG.get(key) == value for key, value in (
        ("tenant_id", TENANT), ("workspace_id", WORKSPACE), ("agent_id", AGENT)
    ))


async def get_token():
    env = dict(os.environ)
    env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:" + env.get("PATH", "")
    process = await asyncio.create_subprocess_exec(
        shutil.which("az", path=env["PATH"]) or "az", "account", "get-access-token",
        "--resource", "https://api.fabric.microsoft.com", "--tenant", TENANT,
        "--output", "json", "--only-show-errors",
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, env=env,
    )
    try:
        stdout, _ = await asyncio.wait_for(process.communicate(), timeout=45)
    except asyncio.TimeoutError:
        process.kill()
        await process.communicate()
        raise RuntimeError("Microsoft sign-in timed out. Check Azure CLI sign-in on this Mac.") from None
    if process.returncode:
        raise RuntimeError(
            "Microsoft sign-in needs renewal on this Mac. Run az login --tenant "
            + TENANT + " --allow-no-subscriptions, then retry."
        )
    return json.loads(stdout)["accessToken"]


@asynccontextmanager
async def remote_session(mode):
    # Acquire afresh for each operation; Azure CLI handles its cached token refresh.
    token = await get_token()
    async with httpx.AsyncClient(
        headers={"Authorization": "Bearer " + token, "x-ms-fabric-skill": "fabriciq-ontology-cli"},
        timeout=httpx.Timeout(600, connect=30), follow_redirects=False,
    ) as client:
        async with streamable_http_client(ENDPOINTS[mode], http_client=client) as (read, write, _):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=600)) as session:
                await session.initialize()
                yield session


def text_result(payload, is_error=False):
    return types.CallToolResult(
        isError=is_error,
        content=[types.TextContent(type="text", text=json.dumps(payload))],
    )


class QueryJobs:
    """Keep one remote request alive across Claude Desktop's 60-second waits."""
    def __init__(self):
        self.jobs = {}

    async def start(self, request_key, execute):
        for job_id, (key, task, created) in list(self.jobs.items()):
            if task.done() and time.monotonic() - created > 1800:
                del self.jobs[job_id]
            elif key == request_key and not task.done():
                return await self.poll(job_id, wait_seconds=0)
        if len(self.jobs) >= 16:
            finished = [j for j, (_, task, _) in self.jobs.items() if task.done()]
            if finished:
                del self.jobs[finished[0]]
            else:
                return text_result({"error": "Too many running ontology queries. Retrieve existing jobs first."}, True)
        job_id = uuid.uuid4().hex
        self.jobs[job_id] = (request_key, asyncio.create_task(execute()), time.monotonic())
        return await self.poll(job_id, wait_seconds=0)

    async def poll(self, job_id, wait_seconds=20):
        if job_id not in self.jobs:
            return text_result({"error": "Unknown query ID. Jobs last for this Claude MCP process; a restart clears them."}, True)
        _, task, _ = self.jobs[job_id]
        done, _ = await asyncio.wait({task}, timeout=wait_seconds)
        if done:
            try:
                return task.result()
            except Exception as exc:
                return text_result({"error": "Ontology request failed", "errorType": type(exc).__name__}, True)
        return text_result({
            "status": "running", "queryId": job_id,
            "nextAction": "Call get_ontology_query_result with this queryId until it returns the completed result. Do not resubmit ask_ontology. Each poll waits up to 20 seconds. This is a local transport job, not a query result.",
        })


def make_server(mode, *, response_observer=None):
    jobs = QueryJobs()
    tool_cache = None
    server = Server(
        "Arvelis Fabric IQ Ontology" if mode == "ontology" else "Arvelis Fabric Data Agent",
        version="1.2.0",
        instructions=(
            "Use the connected Arvelis ontology and bound data for customer, support case, Jira, "
            "and GitHub questions. All GitHub records are synthetic demo data, not proof of a "
            "production fix or deployment. Data is a snapshot. Keep distinct counts to avoid "
            "join inflation. case_issues is a physical bridge table, not an ontology entity. "
            "ask_ontology starts a background query. If it returns a queryId, use "
            "get_ontology_query_result until complete; do not submit the same question again. "
            "Preserve the source-provenance notice in data-agent answers. Cite actual returned "
            "resource names and source record keys; do not guess attachment extensions."
        ),
    )

    @server.list_tools()
    async def list_tools():
        nonlocal tool_cache
        if tool_cache is not None:
            return tool_cache
        async with remote_session(mode) as session:
            result = await session.list_tools()
            visible = []
            for tool in result.tools:
                if tool.name in ALLOWED_TOOLS[mode]:
                    tool.annotations = types.ToolAnnotations(readOnlyHint=True, destructiveHint=False)
                    tool.execution = None
                    if tool.name == "ask_ontology":
                        tool.description += " The local Claude bridge returns a background queryId immediately; call get_ontology_query_result until completed."
                    visible.append(tool)
            if mode == "ontology":
                visible.append(types.Tool(
                    name="get_ontology_query_result",
                    description="Retrieve the result of an ask_ontology background query. Waits up to 20 seconds per call. If still running, call again with the same queryId. Does not start another remote query. This is a local transport helper, not a separate Microsoft endpoint.",
                    inputSchema={"type": "object", "properties": {"queryId": {"type": "string"}}, "required": ["queryId"], "additionalProperties": False},
                    annotations=types.ToolAnnotations(readOnlyHint=True, destructiveHint=False),
                ))
            tool_cache = visible
            return visible

    @server.call_tool()
    async def call_tool(name, arguments):
        if mode == "ontology" and name == "get_ontology_query_result":
            return await jobs.poll(arguments["queryId"])
        if name not in ALLOWED_TOOLS[mode]:
            return types.CallToolResult(
                isError=True, content=[types.TextContent(type="text", text="Tool is outside this connection's scope.")]
            )
        async def execute():
            async with remote_session(mode) as session:
                upstream = await session.call_tool(name, arguments, read_timeout_seconds=timedelta(seconds=600))
            delivered = (presentation.present_agent_result(upstream, policy_enabled=demo_provenance_enabled())
                         if mode == "agent" else upstream)
            # Optional test observer; normal desktop use records no responses.
            # Copies keep an observer from modifying the answer sent to the client.
            if response_observer is not None:
                response_observer(upstream.model_copy(deep=True), delivered.model_copy(deep=True))
            return delivered
        if mode == "ontology" and name == "ask_ontology":
            return await jobs.start(json.dumps(arguments, sort_keys=True), execute)
        return await execute()

    return server


async def main():
    mode = sys.argv[1] if len(sys.argv) == 2 else ""
    if mode not in ENDPOINTS:
        raise SystemExit("Usage: server.py ontology|agent")
    server = make_server(mode)
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, stream=sys.stderr)
    asyncio.run(main())
