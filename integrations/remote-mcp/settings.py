"""Explicit, fail-closed settings for the hosted Company Brain resource server."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import time
from urllib.parse import urlsplit
from uuid import UUID


@dataclass(frozen=True)
class Settings:
    tenant_id: str
    client_id: str
    client_secret: str = field(repr=False)
    allowed_client_ids: frozenset[str]
    public_url: str
    storage_account_url: str
    storage_container: str
    workspace_id: str
    ontology_id: str
    agent_id: str
    agent_tool_name: str
    required_scope: str = "tool.execute"
    ttl_seconds: int = 3600
    # Uvicorn drain (10s) + job drain (query_timeout + 30s) must fit the 600s ACA grace.
    query_timeout: int = 480
    ontology_metadata_preflight: bool = False
    ontology_refresh_grant_diagnostic: bool = False
    diagnostic_operator_id: str = field(default="", repr=False)
    ontology_auth_code_diagnostic_until: int = 0
    ontology_auth_code_trust_aca_ingress: bool = False
    config: dict = field(default_factory=dict, repr=False)

    def __post_init__(self):
        for value in (self.tenant_id, self.client_id, self.workspace_id,
                      self.ontology_id, self.agent_id, *self.allowed_client_ids):
            UUID(value)
        if not self.allowed_client_ids or not self.client_secret:
            raise ValueError("A confidential backend and approved OAuth clients are required")
        endpoint = urlsplit(self.public_url)
        if (endpoint.scheme != "https" or endpoint.path != "/mcp" or not endpoint.hostname
                or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment):
            raise ValueError("MCP_PUBLIC_URL must be the canonical HTTPS /mcp endpoint")
        storage = urlsplit(self.storage_account_url)
        if (storage.scheme != "https" or not (storage.hostname or "").endswith(".blob.core.windows.net")
                or storage.path not in ("", "/") or storage.query or storage.fragment
                or storage.username or storage.password):
            raise ValueError("A standard Azure Blob endpoint without credentials is required")
        if self.required_scope != "tool.execute" or not 600 <= self.ttl_seconds <= 86400:
            raise ValueError("Invalid scope or result retention")
        if not 30 <= self.query_timeout <= 500:
            raise ValueError("Query timeout must be bounded")
        if type(self.ontology_metadata_preflight) is not bool:
            raise ValueError("Ontology metadata preflight must be explicitly enabled or disabled")
        if type(self.ontology_refresh_grant_diagnostic) is not bool:
            raise ValueError("Ontology refresh diagnostic must be explicitly enabled or disabled")
        if not isinstance(self.diagnostic_operator_id, str):
            raise ValueError("Diagnostic operator must be a UUID or empty")
        if self.diagnostic_operator_id and str(UUID(self.diagnostic_operator_id)) != self.diagnostic_operator_id.lower():
            raise ValueError("Diagnostic operator must be a canonical UUID")
        if (type(self.ontology_auth_code_diagnostic_until) is not int
                or not 0 <= self.ontology_auth_code_diagnostic_until <= time.time() + 900):
            raise ValueError("Auth-code diagnostic expiry must be zero or an absolute Unix time within fifteen minutes")
        if self.ontology_auth_code_diagnostic_until and not self.diagnostic_operator_id:
            raise ValueError("Auth-code diagnostic requires the established operator")
        if type(self.ontology_auth_code_trust_aca_ingress) is not bool:
            raise ValueError("Trusted ACA ingress must be explicitly enabled or disabled")
        if (self.ontology_auth_code_trust_aca_ingress
                and not endpoint.hostname.endswith(".azurecontainerapps.io")):
            raise ValueError("Trusted ACA ingress requires the configured Container Apps hostname")

    @property
    def issuer(self):
        return f"https://login.microsoftonline.com/{self.tenant_id}/v2.0"

    @property
    def scope(self):
        return self.public_url + "/" + self.required_scope

    @property
    def metadata_url(self):
        return self.public_url.removesuffix("/mcp") + "/.well-known/oauth-protected-resource/mcp"

    @property
    def demo_provenance(self):
        landing = self.config.get("snowflake_landing_lakehouse_id")
        try:
            UUID(landing)
        except (ValueError, TypeError, AttributeError):
            return False
        expected = {
            "profile": "arvelis-synthetic-snowflake-v1", "tenant_id": self.tenant_id,
            "workspace_id": self.workspace_id, "agent_id": self.agent_id,
            "snowflake_landing_lakehouse_id": landing,
        }
        return (self.config.get("response_provenance") == expected
                and all(self.config.get(k) == v for k, v in
                        (("tenant_id", self.tenant_id), ("workspace_id", self.workspace_id),
                         ("agent_id", self.agent_id))))

    @classmethod
    def from_env(cls):
        root = Path(__file__).resolve().parents[2]
        inline = os.environ.get("ARVELIS_CONFIG_JSON")
        config = json.loads(inline if inline is not None else
                            Path(os.environ.get("ARVELIS_CONFIG", root / "config/demo.json")).read_text())
        if not isinstance(config, dict):
            raise ValueError("The runtime configuration must be a JSON object")
        def get(name, key):
            return os.environ.get(name) or config[key]
        preflight = os.environ.get("MCP_ONTOLOGY_METADATA_PREFLIGHT", "false").strip().lower()
        if preflight not in {"true", "false"}:
            raise ValueError("MCP_ONTOLOGY_METADATA_PREFLIGHT must be true or false")
        refresh_diagnostic = os.environ.get("MCP_ONTOLOGY_REFRESH_GRANT_DIAGNOSTIC", "false").strip().lower()
        if refresh_diagnostic not in {"true", "false"}:
            raise ValueError("MCP_ONTOLOGY_REFRESH_GRANT_DIAGNOSTIC must be true or false")
        auth_code_proxy = os.environ.get("MCP_ONTOLOGY_AUTH_CODE_TRUST_ACA_INGRESS", "false").strip().lower()
        if auth_code_proxy not in {"true", "false"}:
            raise ValueError("MCP_ONTOLOGY_AUTH_CODE_TRUST_ACA_INGRESS must be true or false")
        return cls(
            tenant_id=get("FABRIC_TENANT_ID", "tenant_id"),
            client_id=os.environ["ENTRA_CLIENT_ID"], client_secret=os.environ["ENTRA_CLIENT_SECRET"],
            allowed_client_ids=frozenset(x.strip() for x in os.environ["MCP_ALLOWED_CLIENT_IDS"].split(",") if x.strip()),
            public_url=os.environ["MCP_PUBLIC_URL"].rstrip("/"),
            storage_account_url=os.environ["MCP_STORAGE_ACCOUNT_URL"],
            storage_container=os.environ.get("MCP_STORAGE_CONTAINER", "mcp-jobs"),
            workspace_id=get("FABRIC_WORKSPACE_ID", "workspace_id"),
            ontology_id=get("FABRIC_ONTOLOGY_ID", "ontology_id"),
            agent_id=get("FABRIC_AGENT_ID", "agent_id"),
            agent_tool_name=get("FABRIC_AGENT_TOOL_NAME", "agent_tool_name"),
            required_scope=os.environ.get("MCP_REQUIRED_SCOPE", "tool.execute"),
            ttl_seconds=int(os.environ.get("MCP_QUERY_TTL_SECONDS", "3600")),
            query_timeout=int(os.environ.get("MCP_QUERY_TIMEOUT_SECONDS", "480")), config=config,
            ontology_metadata_preflight=preflight == "true",
            ontology_refresh_grant_diagnostic=refresh_diagnostic == "true",
            diagnostic_operator_id=os.environ.get("MCP_DIAGNOSTIC_OPERATOR_ID", ""),
            ontology_auth_code_diagnostic_until=int(os.environ.get("MCP_ONTOLOGY_AUTH_CODE_DIAGNOSTIC_UNTIL", "0")),
            ontology_auth_code_trust_aca_ingress=auth_code_proxy == "true",
        )
