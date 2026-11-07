"""Authenticated, stateless Streamable HTTP front end for Company Brain.

Authentication is delegated Entra OAuth. Job results are private and owner-bound.
No Azure CLI, shell tool, arbitrary URL, or credential-bearing argument is exposed.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from contextvars import ContextVar
import logging
from pathlib import Path
import time
from urllib.parse import urlsplit

from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.lowlevel.helper_types import ReadResourceContents
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route, Mount

from auth import EntraVerifier, FabricDelegation
from jobs import BlobJobs, result
from settings import Settings
from upstream import MAX_QUESTION_CHARS, FabricUpstream, agent_question_limit, answer_policy, safe_failure_details

VERSION = "2.0.0"
PRINCIPAL = ContextVar("company_brain_principal", default=None)
EVIDENCE_UI_URI = "ui://company-brain/evidence.html"
EVIDENCE_UI_MIME = "text/html;profile=mcp-app"
EVIDENCE_RESULT_META_KEY = "company-brain/evidence-v1"
EVIDENCE_UI_PATH = Path(__file__).resolve().parent / "ui" / "evidence.html"
EVIDENCE_UI_META = {"ui": {
    "csp": {"connectDomains": [], "resourceDomains": [], "frameDomains": [], "baseUriDomains": []},
    "permissions": {}, "prefersBorder": True,
}}


def with_evidence_resources(raw: types.CallToolResult) -> types.CallToolResult:
    """Copy typed attachments for Apps hosts that flatten the content array.

    The response-only envelope keeps exact source blocks, not inferred fields.
    Original content, metadata, structured data and the stored job stay intact.
    """
    if raw.isError or EVIDENCE_RESULT_META_KEY in (raw.meta or {}):
        return raw
    resources = [item.model_dump(mode="json", by_alias=True, exclude_none=True)
                 for item in raw.content if isinstance(item, types.EmbeddedResource)]
    if not resources:
        return raw
    metadata = dict(raw.meta or {})
    metadata[EVIDENCE_RESULT_META_KEY] = {"version": 1, "resources": resources}
    return raw.model_copy(update={"meta": metadata})


class AuthenticatedMCP:
    def __init__(self, app, settings, verifier):
        self.app, self.settings, self.verifier = app, settings, verifier

    async def __call__(self, scope, receive, send):
        request = Request(scope, receive=receive)
        # Do not accept query-string credentials, cookies, or caller-supplied identity headers.
        header = request.headers.get("authorization", "")
        token = header[7:] if header.lower().startswith("bearer ") else ""
        principal = await self.verifier.verify(token)
        if principal is None:
            response = JSONResponse({"error": "unauthorized"}, status_code=401, headers={
                "WWW-Authenticate": f'Bearer resource_metadata="{self.settings.metadata_url}", scope="{self.settings.public_url}/.default"',
                "Cache-Control": "no-store",
            })
            await response(scope, receive, send)
            return
        context = PRINCIPAL.set(principal)
        try:
            await self.app(scope, receive, send)
        finally:
            PRINCIPAL.reset(context)


def tools(*, demo_provenance=False):
    read_only = types.ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
    policy = answer_policy(demo_provenance=demo_provenance)
    agent_limit = agent_question_limit(demo_provenance=demo_provenance)
    return [
        types.Tool(
            name="ask_company_brain",
            description=("Ask a business question combining the configured Jira, GitHub, Snowflake, and customer/support data. "
                         "Uses the signed-in user's Fabric access. Starts a cloud query and returns queryId quickly. "
                         "Call get_query_result until completed; never fabricate an answer from a pending or failed query. "
                         "Use route agent for cross-source business questions, ontology for relationship exploration. "
                         f"Agent-route questions allow at most {agent_limit} characters; ontology allows {MAX_QUESTION_CHARS}. "
                         + policy),
            inputSchema={"type": "object", "properties": {
                "question": {"type": "string", "minLength": 3, "maxLength": MAX_QUESTION_CHARS},
                "route": {"type": "string", "enum": ["agent", "ontology"], "default": "agent"},
            }, "required": ["question"], "additionalProperties": False,
                "allOf": [{"if": {"properties": {"route": {"const": "ontology"}}, "required": ["route"]},
                           "then": {}, "else": {"properties": {"question": {"maxLength": agent_limit}}}}]},
            annotations=read_only,
        ),
        types.Tool(
            name="get_query_result",
            description=("Retrieve a cloud query owned by the signed-in user. A running result is not an answer. "
                         "Call again with the same ID until completed. An interrupted/expired query is an explicit failure; "
                         "submit it again only when a new query is wanted. "
                         "Answer directly in the conversation using the returned text and original source attachments. "
                         "Preserve their exact field names and values. No interactive view or generated HTML artifact "
                         "is required; create a separate artifact only when the user requests one. " + policy),
            inputSchema={"type": "object", "properties": {"queryId": {
                "type": "string", "pattern": "^[a-f0-9]{32}$"}}, "required": ["queryId"], "additionalProperties": False},
            annotations=read_only,
        ),
        types.Tool(name="list_ontology_entities", description="Start a query listing the configured ontology entities. Retrieve its queryId with get_query_result.",
                   inputSchema={"type": "object", "properties": {"entityName": {"type": "string", "minLength": 1, "maxLength": 512, "pattern": "\\S"}},
                                "additionalProperties": False}, annotations=read_only),
        types.Tool(name="list_ontology_rules", description="Start a query listing the configured ontology evidence rules. Retrieve its queryId with get_query_result.",
                   inputSchema={"type": "object", "properties": {"entityNames": {"type": "array", "minItems": 1, "maxItems": 100,
                       "items": {"type": "string", "minLength": 1, "maxLength": 512}}}, "additionalProperties": False}, annotations=read_only),
    ]


def create_app(settings=None, *, verifier=None, jobs=None, upstream=None):
    logger = logging.getLogger("company_brain")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(name)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    # The MCP client SDK logs raw exception messages in transport task groups.
    # Our upstream wrapper emits bounded, redacted diagnostics instead.
    client_logger = logging.getLogger("mcp.client")
    client_logger.handlers = [logging.NullHandler()]
    client_logger.propagate = False
    settings = settings or Settings.from_env()
    verifier = verifier or EntraVerifier(settings)
    jobs = jobs or BlobJobs(settings)
    upstream = upstream or FabricUpstream(settings, FabricDelegation(settings))
    server = Server("Company Brain", version=VERSION,
                    instructions=("Read-only access to configured Fabric business data. Long queries run as cloud jobs. "
                                  "Always retrieve query results before answering. "
                                  + answer_policy(demo_provenance=settings.demo_provenance)))

    @server.list_tools()
    async def list_tools():
        return tools(demo_provenance=settings.demo_provenance)

    # MCP Apps uses standard resources and tool metadata, supported by mcp 1.30.
    # https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx
    # This optional resource is deliberately not bound to polling tools: iframe
    # startup must not gate pending or completed results. Ordinary tool content
    # remains the primary response. No query results go into this static resource.
    @server.list_resources()
    async def list_resources():
        return [types.Resource(uri=EVIDENCE_UI_URI, name="Company Brain source evidence",
                               description="Display original query results and source field labels.",
                               mimeType=EVIDENCE_UI_MIME, _meta=EVIDENCE_UI_META)]

    @server.read_resource()
    async def read_resource(uri):
        if str(uri) != EVIDENCE_UI_URI:
            raise ValueError("Unknown resource")
        try:
            html = EVIDENCE_UI_PATH.read_text(encoding="utf-8")
        except OSError:
            raise ValueError("Evidence view is unavailable") from None
        # Only a deployment profile flag is substituted, never principal or query data.
        html = html.replace("__COMPANY_BRAIN_DEMO_PROFILE__", "true" if settings.demo_provenance else "false")
        return [ReadResourceContents(content=html, mime_type=EVIDENCE_UI_MIME, meta=EVIDENCE_UI_META)]

    @server.call_tool()
    async def call_tool(name, arguments):
        principal = PRINCIPAL.get()
        if principal is None:
            return result({"error": "Authentication required"}, True)
        try:
            if name == "get_query_result":
                return with_evidence_resources(await jobs.poll(principal.owner, arguments["queryId"]))
            if name == "ask_company_brain":
                route = arguments.get("route", "agent")
                if route == "agent" and len(arguments["question"]) > agent_question_limit(demo_provenance=settings.demo_provenance):
                    return result({"error": "Question exceeds the agent-route limit shown in tool discovery; shorten it and retry."}, True)
                upstream_name = settings.agent_tool_name if route == "agent" else "ask_ontology"
                params = {"userQuestion" if route == "agent" else "request": arguments["question"]}
            elif name in {"list_ontology_entities", "list_ontology_rules"}:
                route, upstream_name, params = "ontology", name, arguments
            else:
                return result({"error": "Tool outside the read-only scope"}, True)
            return await jobs.start(principal.owner, lambda: upstream.call(principal, route, upstream_name, params))
        except Exception as error:
            # Log neither exceptions nor tool arguments: both may contain sensitive data.
            details = safe_failure_details(error)
            logging.getLogger("company_brain").warning("tool_failed operation=%s categories=%s http_statuses=%s",
                name if name in {t.name for t in tools()} else "unknown",
                details["categories"], details["http_statuses"])
            return result({"error": "The query service could not complete the operation. Retry later."}, True)

    host = urlsplit(settings.public_url).netloc
    manager = StreamableHTTPSessionManager(server, stateless=True, json_response=True,
        security_settings=TransportSecuritySettings(allowed_hosts=[host],
            allowed_origins=[settings.public_url.removesuffix("/mcp"), "https://claude.ai"]),
        max_request_body_size=65536)

    @asynccontextmanager
    async def lifespan(app):
        await jobs.open()
        try:
            async with manager.run():
                yield
        finally:
            await jobs.close(grace_seconds=settings.query_timeout + 30)

    async def health(request):
        return JSONResponse({"status": "ok", "version": VERSION})

    async def ready(request):
        available = await jobs.check_ready()
        return JSONResponse({"status": "ready" if available else "not_ready"}, status_code=200 if available else 503)

    async def metadata(request):
        return JSONResponse({"resource": settings.public_url, "authorization_servers": [settings.issuer],
                             "scopes_supported": [settings.public_url + "/.default"], "bearer_methods_supported": ["header"],
                             "resource_name": "Company Brain"}, headers={"Cache-Control": "public, max-age=300"})

    # Mount at / preserves the exact /mcp URL (no slash redirect and no dropped Authorization).
    secured = AuthenticatedMCP(manager.handle_request, settings, verifier)

    async def mcp_only(scope, receive, send):
        if scope["path"] != "/mcp":
            await JSONResponse({"error": "not_found"}, status_code=404)(scope, receive, send)
            return
        await secured(scope, receive, send)

    app = Starlette(routes=[Route("/healthz", health), Route("/readyz", ready),
        Route("/.well-known/oauth-protected-resource/mcp", metadata),
        Route("/.well-known/oauth-protected-resource", metadata), Mount("/", app=mcp_only)], lifespan=lifespan)
    app.state.jobs, app.state.server = jobs, server
    if settings.ontology_auth_code_diagnostic_until > time.time():
        # Temporary same-app control only; ordinary MCP auth and tools stay intact.
        from ontology_auth_code_diagnostic import DiagnosticWindow, OntologyAuthCodeDiagnostic
        app.add_middleware(OntologyAuthCodeDiagnostic, settings=settings,
            window=DiagnosticWindow(settings.diagnostic_operator_id, settings.ontology_auth_code_diagnostic_until),
            trust_aca_ingress=settings.ontology_auth_code_trust_aca_ingress)
    return app
