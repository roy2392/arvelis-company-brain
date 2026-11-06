"""Entra JWT verification and delegated OBO; inbound tokens never reach Fabric."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import hashlib
import time
from uuid import UUID

import jwt
import msal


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
        self.client = client or msal.ConfidentialClientApplication(
            client_id=settings.client_id, client_credential=settings.client_secret,
            authority=f"https://login.microsoftonline.com/{settings.tenant_id}",
            enable_pii_log=False, timeout=10,
        )
        self.lock = asyncio.Lock()

    async def token(self, principal):
        # MSAL's memory cache is serialized behind a lock and never persisted.
        async with self.lock:
            request = asyncio.create_task(asyncio.to_thread(
                self.client.acquire_token_on_behalf_of,
                user_assertion=principal.token,
                scopes=["https://api.fabric.microsoft.com/.default"],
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
        return result["access_token"]
