"""Entra JWT verification and delegated OBO; inbound tokens never reach Fabric."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import hashlib
import logging
import time
from uuid import UUID

import jwt
import msal

LOG = logging.getLogger("company_brain.auth")
OBO_SCOPES = {
    "agent": ("https://api.fabric.microsoft.com/.default",),
    # Match the ontology endpoint's advertised Fabric API resource while keeping
    # the same two delegated permission names. This adds no permission or consent.
    "ontology": ("https://api.fabric.microsoft.com/Item.Execute.All",
                 "https://api.fabric.microsoft.com/Item.Read.All"),
}


def safe_token_metadata(token, tenant_id, principal_object_id=None):
    """Unverified, allowlisted diagnostics only; never an authorization decision."""
    labels = {"audience": "invalid", "version": "other", "tenant_matches": False,
              "delegated": False, "principal_oid_matches": False,
              "item_execute": False, "item_read": False, "data_agent_execute": False}
    if not isinstance(token, str) or len(token) > 16384:
        return labels
    try:
        claims = jwt.decode(token, options={"verify_signature": False})
        audience = claims.get("aud")
        labels["audience"] = ({"https://api.fabric.microsoft.com": "fabric_api",
                               "https://analysis.windows.net/powerbi/api": "power_bi",
                               "00000009-0000-0000-c000-000000000000": "fabric_resource_id"}
                              .get(audience, "other") if isinstance(audience, str) else "other")
        labels["version"] = claims.get("ver") if claims.get("ver") in ("1.0", "2.0") else "other"
        scope = claims.get("scp")
        scopes = set(scope.split()) if isinstance(scope, str) else set()
        labels.update(tenant_matches=claims.get("tid") == tenant_id,
                      delegated=bool(scopes) and isinstance(claims.get("oid"), str),
                      principal_oid_matches=(isinstance(principal_object_id, str)
                                             and bool(principal_object_id)
                                             and claims.get("oid") == principal_object_id),
                      item_execute="Item.Execute.All" in scopes, item_read="Item.Read.All" in scopes,
                      data_agent_execute="DataAgent.Execute.All" in scopes)
    except (jwt.PyJWTError, ValueError, TypeError):
        pass
    return labels


@dataclass(frozen=True)
class Principal:
    tenant_id: str
    object_id: str
    client_id: str
    token: str = field(repr=False)
    expires_at: int

    @property
    def owner(self):
        return hashlib.sha256(f"{self.tenant_id}:{self.object_id}".encode()).hexdigest()


class EntraVerifier:
    def __init__(self, settings, jwks=None):
        self.settings = settings
        self.jwks = jwks or jwt.PyJWKClient(
            f"https://login.microsoftonline.com/{settings.tenant_id}/discovery/v2.0/keys",
            cache_keys=True, lifespan=300, timeout=10,
        )

    def verify_sync(self, token):
        if not token or len(token) > 16384:
            return None
        try:
            key = self.jwks.get_signing_key_from_jwt(token).key
            claims = jwt.decode(
                token, key, algorithms=["RS256"], audience=self.settings.client_id,
                issuer=self.settings.issuer, leeway=30,
                options={"require": ["exp", "iat", "nbf", "aud", "iss", "tid", "oid", "azp", "scp", "ver"]},
            )
            if (claims["tid"] != self.settings.tenant_id or claims["ver"] != "2.0"
                    or claims["azp"] not in self.settings.allowed_client_ids
                    or self.settings.required_scope not in claims["scp"].split()
                    or claims["exp"] <= time.time()):
                return None
            UUID(claims["oid"])
            return Principal(claims["tid"], claims["oid"], claims["azp"], token, claims["exp"])
        except (jwt.PyJWTError, ValueError, TypeError, KeyError):
            return None

    async def verify(self, token):
        return await asyncio.to_thread(self.verify_sync, token)


class DelegationError(RuntimeError):
    pass


class FabricDelegation:
    def __init__(self, settings, client=None):
        self.tenant_id = settings.tenant_id
        self.client = client or msal.ConfidentialClientApplication(
            client_id=settings.client_id, client_credential=settings.client_secret,
            authority=f"https://login.microsoftonline.com/{settings.tenant_id}",
            enable_pii_log=False, timeout=10,
        )
        self.lock = asyncio.Lock()

    async def token(self, principal, route="agent"):
        if route not in OBO_SCOPES:
            raise ValueError("Unsupported Fabric delegation route")
        # MSAL's memory cache is serialized behind a lock and never persisted.
        async with self.lock:
            request = asyncio.create_task(asyncio.to_thread(
                self.client.acquire_token_on_behalf_of,
                user_assertion=principal.token,
                scopes=list(OBO_SCOPES[route]),
            ))
            try:
                result = await asyncio.shield(request)
            except asyncio.CancelledError:
                # Cancelling to_thread cannot stop requests. Keep exclusive access
                # until its bounded HTTP call exits, then propagate cancellation.
                await request
                raise
        if "access_token" not in result:
            # error_description can carry user identifiers or claims. Do not return it.
            raise DelegationError("Fabric delegated sign-in or consent is required. Reconnect this connector.")
        metadata = safe_token_metadata(result["access_token"], self.tenant_id, principal.object_id)
        LOG.info("obo_token route=%s audience=%s version=%s tenant_matches=%s delegated=%s principal_oid_matches=%s item_execute=%s item_read=%s data_agent_execute=%s",
                 route, metadata["audience"], metadata["version"], metadata["tenant_matches"],
                 metadata["delegated"], metadata["principal_oid_matches"],
                 metadata["item_execute"], metadata["item_read"], metadata["data_agent_execute"])
        return result["access_token"]
