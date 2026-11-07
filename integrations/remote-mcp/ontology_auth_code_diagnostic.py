"""Opt-in, one-attempt same-app authorization-code control; never an auth fallback.

Disabled by default. A reviewed deployment must register the exact Web
callback, select one worker/replica, and set an absolute expiry before wrapping
the existing app. A restart loses the flow and fails closed. No token, code, PKCE
verifier, or MSAL cache is written, returned to the browser, or logged. Python
cannot guarantee memory zeroization; cancellation cannot kill an already-running
MSAL worker, whose HTTP requests have their own timeout.
The fixed interactive account chooser requests only the existing permissions;
the operator must stop if Entra presents new consent or administrator approval.

Official contracts:
https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-auth-code-flow
https://learn.microsoft.com/en-us/entra/msal/python/getting-started/acquiring-tokens
https://msal-python.readthedocs.io/en/latest/index.html
https://learn.microsoft.com/en-us/azure/container-apps/sticky-sessions
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import timedelta
import hashlib
import hmac
import secrets
import time
from urllib.parse import parse_qs, parse_qsl, urlsplit
from uuid import UUID

import httpx
import jwt
import msal
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse

from upstream import safe_failure_details

PREFIX = "/diagnostics/ontology-auth-code"
START = PREFIX + "/start"
CALLBACK = PREFIX + "/callback"
COOKIE = "__Host-company-brain-auth-control"
SCOPE_NAMES = frozenset({"Item.Execute.All", "Item.Read.All", "DataAgent.Execute.All"})
SCOPES = tuple("https://api.fabric.microsoft.com/" + x for x in sorted(SCOPE_NAMES))
HEADERS = {"Cache-Control": "no-store", "Pragma": "no-cache",
           "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff",
           "Content-Security-Policy": "default-src 'none'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"}
SAFE_ERRORS = frozenset({"interaction_required", "login_required", "consent_required",
                        "access_denied", "invalid_request", "invalid_grant", "invalid_client",
                        "invalid_scope", "unauthorized_client", "temporarily_unavailable", "server_error"})


@dataclass(frozen=True)
class DiagnosticWindow:
    operator_id: str = field(repr=False)
    expires_at: float

    def __post_init__(self):
        UUID(self.operator_id)
        if type(self.expires_at) not in {int, float} or not time.time() < self.expires_at <= time.time() + 900:
            raise ValueError("Diagnostic window must expire within fifteen minutes")


def _error(value):
    return value if isinstance(value, str) and value in SAFE_ERRORS else "other"


def _resource_token_matches(token, settings, operator_id):
    """Unverified resource-token sanity only; Fabric performs authorization."""
    if not isinstance(token, str) or len(token) > 16384:
        return False
    try:
        claims = jwt.decode(token, options={"verify_signature": False})
        version = claims.get("ver")
        issuer = (f"https://sts.windows.net/{settings.tenant_id}/" if version == "1.0"
                  else f"https://login.microsoftonline.com/{settings.tenant_id}/v2.0")
        now = time.time()
        return (version in {"1.0", "2.0"}
                and claims.get("aud") == "https://api.fabric.microsoft.com"
                and claims.get("iss") == issuer and claims.get("tid") == settings.tenant_id
                and claims.get("oid") == operator_id
                and claims.get("appid" if version == "1.0" else "azp") == settings.client_id
                and isinstance(claims.get("scp"), str) and set(claims["scp"].split()) == SCOPE_NAMES
                and all(type(claims.get(k)) in {int, float} for k in ("exp", "iat", "nbf"))
                and claims["exp"] > now + 30 and claims["iat"] <= now + 30 and claims["nbf"] <= now + 30)
    except (jwt.PyJWTError, TypeError, ValueError):
        return False


def _verified_operator(id_token, settings, window, expected_nonce, jwks=None):
    if not isinstance(id_token, str) or len(id_token) > 16384:
        return False
    try:
        jwks = jwks or jwt.PyJWKClient(
            f"https://login.microsoftonline.com/{settings.tenant_id}/discovery/v2.0/keys", timeout=5)
        key = jwks.get_signing_key_from_jwt(id_token).key
        claims = jwt.decode(id_token, key, algorithms=["RS256"], audience=settings.client_id,
            issuer=f"https://login.microsoftonline.com/{settings.tenant_id}/v2.0", leeway=30,
            options={"require": ["exp", "iat", "nbf", "iss", "aud", "tid", "oid", "nonce", "sub"]})
        return (claims["aud"] == settings.client_id and claims["tid"] == settings.tenant_id and claims["oid"] == window.operator_id
                and claims["exp"] > time.time() and isinstance(claims["nonce"], str)
                and hmac.compare_digest(claims["nonce"], expected_nonce))
    except (jwt.PyJWTError, TypeError, ValueError, KeyError):
        return False


def _make_client(settings):
    return msal.ConfidentialClientApplication(
        client_id=settings.client_id, client_credential=settings.client_secret,
        authority=f"https://login.microsoftonline.com/{settings.tenant_id}",
        token_cache=msal.TokenCache(), http_cache={}, exclude_scopes=["offline_access"],
        enable_pii_log=False, timeout=5)


async def probe_ontology(token, settings):
    """Metadata and MCP discovery only; no ontology/business tool invocation."""
    base = f"https://api.fabric.microsoft.com/v1/workspaces/{settings.workspace_id}"
    endpoint = ("https://api.fabric.microsoft.com/v1/mcp/dataPlane/workspaces/"
                f"{settings.workspace_id}/items/{settings.ontology_id}/ontologyEndpoint")
    receipt = {"status": "failed", "stage": "metadata", "metadata_http_status": None,
               "initialize_completed": False, "discovery_completed": False}
    try:
        async with asyncio.timeout(30):
            async with httpx.AsyncClient(headers={"Authorization": "Bearer " + token,
                    "x-ms-fabric-skill": "fabriciq-ontology-cli"},
                    timeout=httpx.Timeout(5), follow_redirects=False) as client:
                async with client.stream("GET", f"{base}/ontologies/{settings.ontology_id}") as response:
                    receipt["metadata_http_status"] = response.status_code
                    response.raise_for_status()
                receipt["stage"] = "fabric_initialize"
                async with streamable_http_client(endpoint, http_client=client) as (read, write, _):
                    async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=10)) as session:
                        await session.initialize()
                        receipt["initialize_completed"] = True
                        receipt["stage"] = "fabric_discovery"
                        listing = await session.list_tools()
                        names = {tool.name for tool in listing.tools}
                        receipt.update(discovery_completed=True, tool_count=len(listing.tools),
                            expected_read_tools_present={"ask_ontology", "list_ontology_entities",
                                                         "list_ontology_rules"} <= names,
                            listing_has_more=bool(listing.nextCursor), status="completed")
    except Exception as error:
        receipt["status"] = "failed"
        receipt.update(safe_failure_details(error))
    return receipt


class OntologyAuthCodeDiagnostic:
    """Wrap an ASGI app without altering its MCP tools, auth, or lifespan.

    One start attempt per instance/window is the rate limit. The public landing
    page has no identity data. Only its same-origin CSRF-bound form starts Entra
    SSO, and only the signed configured operator can reach the Fabric probe.
    Unauthorized starts can consume this diagnostic slot: that is a fail-closed
    availability limitation, not permission to retry or bypass authentication.
    """
    def __init__(self, app, settings, window, *, trust_aca_ingress=False, client_factory=_make_client,
                 operator_verifier=_verified_operator, probe=probe_ontology):
        self.app, self.settings, self.window = app, settings, window
        self.origin = settings.public_url.removesuffix("/mcp")
        self.callback_uri = self.origin + CALLBACK
        if (type(trust_aca_ingress) is not bool or (trust_aca_ingress
                and not urlsplit(self.origin).hostname.endswith(".azurecontainerapps.io"))):
            raise ValueError("Trusted proxy must be the explicitly configured ACA ingress")
        self.trust_aca_ingress = trust_aca_ingress
        self.client_factory, self.operator_verifier, self.probe = client_factory, operator_verifier, probe
        self._flow = None
        self._attempted = False
        self._lock = asyncio.Lock()
        self._expiry = None

    async def _expire(self, deadline):
        await asyncio.sleep(max(0, deadline - time.time()))
        self._flow = None

    @staticmethod
    async def _form(request):
        if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/x-www-form-urlencoded":
            raise ValueError("Invalid form")
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 16384:
                raise ValueError("Invalid form")
        pairs = parse_qsl(body.decode("utf-8", errors="strict"), keep_blank_values=True,
                          strict_parsing=True, max_num_fields=8)
        if len(dict(pairs)) != len(pairs):
            raise ValueError("Invalid form")
        return dict(pairs)

    def _response(self, status, http_status=200, **receipt):
        response = JSONResponse({"status": status, **receipt}, status_code=http_status, headers=HEADERS)
        response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="none")
        return response

    async def _start(self, request):
        if request.method == "GET":
            if self._attempted:
                return self._response("attempt_already_used", 409)
            csrf = secrets.token_urlsafe(32)
            # Non-CORS form POSTs under no-referrer carry Origin:null (Fetch
            # append-a-request-Origin-header). Preserve our same-origin check
            # while still withholding the Referer on cross-origin navigation.
            # Edge also applies form-action to the POST's subsequent 303. Allow
            # only our separately validated Entra destination, not arbitrary
            # redirects; all scripts/resources remain forbidden.
            landing_headers = {**HEADERS, "Referrer-Policy": "same-origin",
                "Content-Security-Policy": HEADERS["Content-Security-Policy"].replace(
                    "form-action 'self';", "form-action 'self' https://login.microsoftonline.com;")}
            response = HTMLResponse('<!doctype html><title>Ontology sign-in control</title>'
                '<p>Run one read-only sign-in control with the existing operator session.</p>'
                '<p>Choose the existing operator account. Stop if asked to approve new permissions.</p>'
                f'<form method="post" action="{START}"><input type="hidden" name="csrf" value="{csrf}">'
                '<button type="submit">Run sign-in control</button></form>', headers=landing_headers)
            response.set_cookie(COOKIE, csrf, max_age=600, secure=True, httponly=True, samesite="none", path="/")
            return response
        if request.method != "POST" or request.headers.get("origin") != self.origin:
            return self._response("invalid_request", 400)
        form = await self._form(request)
        cookie = request.cookies.get(COOKIE, "")
        if set(form) != {"csrf"} or not 32 <= len(cookie) <= 128 or not hmac.compare_digest(cookie, form["csrf"]):
            return self._response("invalid_request", 400)
        async with self._lock:
            if self._attempted:
                return self._response("attempt_already_used", 409)
            self._attempted = True
        client = await asyncio.to_thread(self.client_factory, self.settings)
        if time.time() >= self.window.expires_at:
            return self._response("diagnostic_unavailable", 404)
        flow = client.initiate_auth_code_flow(scopes=list(SCOPES), redirect_uri=self.callback_uri,
                                             prompt="select_account", response_mode="form_post")
        parsed = urlsplit(flow.get("auth_uri", ""))
        query = parse_qs(parsed.query)
        expected = f"/{self.settings.tenant_id}/oauth2/v2.0/authorize"
        if (parsed.scheme != "https" or parsed.netloc != "login.microsoftonline.com" or parsed.path != expected
                or query.get("response_mode") != ["form_post"] or query.get("prompt") != ["select_account"]
                or query.get("response_type") != ["code"] or query.get("client_id") != [self.settings.client_id]
                or query.get("redirect_uri") != [self.callback_uri] or query.get("state") != [flow.get("state")]
                or query.get("code_challenge_method") != ["S256"] or len(query.get("nonce", [])) != 1
                or set(query.get("scope", [""])[0].split()) != set(SCOPES) | {"openid", "profile"}):
            return self._response("authorization_configuration_invalid", 503)
        deadline = min(time.time() + 600, self.window.expires_at)
        self._flow = {"client": client, "flow": flow, "deadline": deadline,
                      "cookie_hash": hashlib.sha256(cookie.encode()).digest(), "nonce": query["nonce"][0]}
        self._expiry = asyncio.create_task(self._expire(deadline))
        return RedirectResponse(flow["auth_uri"], status_code=303, headers=HEADERS)

    async def _callback(self, request):
        if request.method != "POST" or request.headers.get("origin") not in {None, "https://login.microsoftonline.com"}:
            return self._response("invalid_callback", 400)
        form = await self._form(request)
        cookie = request.cookies.get(COOKIE, "")
        async with self._lock:
            current = self._flow
            if (current is None or current["deadline"] <= time.time()
                    or not hmac.compare_digest(hashlib.sha256(cookie.encode()).digest(), current["cookie_hash"])
                    or not hmac.compare_digest(form.get("state", ""), current["flow"]["state"])):
                return self._response("invalid_callback", 400)
            self._flow = None  # Consume before token exchange; concurrent replay cannot proceed.
        if self._expiry:
            self._expiry.cancel()
        result = None
        try:
            if "error" in form:
                return self._response("authorization_unavailable", error_code=_error(form["error"]))
            if not form.get("code") or set(form) - {"code", "state", "session_state"}:
                return self._response("invalid_callback", 400)
            result = await asyncio.to_thread(current["client"].acquire_token_by_auth_code_flow,
                                            current["flow"], form, scopes=list(SCOPES))
            if time.time() >= min(current["deadline"], self.window.expires_at):
                return self._response("control_expired", 408)
            if not isinstance(result, dict) or "access_token" not in result:
                return self._response("token_unavailable", error_code=_error(result.get("error") if isinstance(result, dict) else None))
            verified = await asyncio.to_thread(self.operator_verifier, result.get("id_token"), self.settings,
                                               self.window, current["nonce"])
            if not verified or not _resource_token_matches(result["access_token"], self.settings, self.window.operator_id):
                return self._response("identity_or_token_precondition_failed", 403)
            remaining = min(current["deadline"], self.window.expires_at) - time.time()
            if remaining <= 0:
                return self._response("control_expired", 408)
            async with asyncio.timeout(remaining):
                receipt = await self.probe(result["access_token"], self.settings)
            return self._response("control_finished", control=receipt,
                identity_signature_verified=True, same_operator_client_audience_scopes=True,
                resource_claims_signature_verified_locally=False, production_route_changed=False)
        finally:
            if isinstance(result, dict):
                result.clear()
            current.clear()
            form.clear()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("path") not in {START, CALLBACK}:
            await self.app(scope, receive, send)
            return
        request = Request(scope, receive=receive)
        # ACA overwrites client-supplied X-Forwarded-Proto. Trust this exact field
        # only under the reviewed ACA-only deployment switch; never trust Host
        # rewrites, arbitrary proxies, or comma-separated forwarded values.
        # https://learn.microsoft.com/en-us/azure/container-apps/ingress-overview#http-headers
        secure_transport = (request.headers.get("x-forwarded-proto") == "https"
                            if self.trust_aca_ingress else request.url.scheme == "https")
        if (time.time() >= self.window.expires_at or not secure_transport
                or request.headers.get("host") != urlsplit(self.origin).netloc or request.url.query):
            self._flow = None
            response = self._response("diagnostic_unavailable", 404)
        else:
            try:
                async with asyncio.timeout(65):
                    response = await (self._start(request) if scope["path"] == START else self._callback(request))
            except Exception:
                # MSAL exceptions can include codes, nonces, or ID-token claims.
                # Never stringify them or let framework exception logging see them.
                self._flow = None
                response = self._response("control_unavailable", 503)
        await response(scope, receive, send)
