"""Read-only Azure provider preflight for the remote MCP Terraform root.

Uses the existing Azure CLI sign-in, without signing in, changing accounts or
registering providers. Output contains only fixed status labels and the required
namespace/registration-state pairs. This does not establish regional resource
availability, quotas, RBAC, Azure Policy compliance or deployment readiness.
"""
from __future__ import annotations

import argparse
from collections.abc import Callable, Mapping
import json
from pathlib import Path
import subprocess
import uuid


# Covers main.tf, network.tf, monitoring.tf and github_oidc.tf, including
# foundation diagnostics even when optional alerts and GitHub OIDC are disabled.
# Microsoft.Resources (resource groups) and Microsoft.Authorization (RBAC) are
# registered by default, not additional manual registration prerequisites:
# https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/azure-services-resource-providers
REQUIRED_NAMESPACES = (
    "Microsoft.App",
    "Microsoft.ContainerRegistry",
    "Microsoft.Insights",
    "Microsoft.KeyVault",
    "Microsoft.ManagedIdentity",
    "Microsoft.Network",
    "Microsoft.OperationalInsights",
    "Microsoft.Storage",
)
REGISTRATION_STATES = frozenset({
    "Registered", "NotRegistered", "Unregistered", "Registering", "Unregistering",
})


def _canonical_guid(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Use canonical subscription_id and tenant_id GUIDs")
    try:
        canonical = str(uuid.UUID(value))
    except (ValueError, AttributeError):
        raise ValueError("Use canonical subscription_id and tenant_id GUIDs") from None
    if canonical != value.lower():
        raise ValueError("Use canonical subscription_id and tenant_id GUIDs")
    return canonical


def validate_config(config: object) -> tuple[str, str]:
    """Validate only context fields; the deployment helper validates full inputs."""
    if not isinstance(config, Mapping):
        raise ValueError("Configuration must contain subscription_id and tenant_id")
    return _canonical_guid(config.get("subscription_id")), _canonical_guid(config.get("tenant_id"))


def _az_json(args: list[str]) -> object:
    # Never echo command output or errors. Authentication details and arbitrary
    # server messages must not enter this bounded prerequisite report.
    result = subprocess.run(
        ["az", *args, "--only-show-errors", "--output", "json"],
        capture_output=True, text=True, check=False, timeout=30,
    )
    if result.returncode:
        raise RuntimeError("Azure prerequisite read failed")
    return json.loads(result.stdout)


def read_active_account() -> object:
    return _az_json([
        "account", "show", "--query", "{subscription_id:id,tenant_id:tenantId}",
    ])


def read_provider_state(subscription_id: str, namespace: str) -> object:
    subscription_id = _canonical_guid(subscription_id)
    if namespace not in REQUIRED_NAMESPACES:
        raise ValueError("Provider namespace is outside the prerequisite inventory")
    return _az_json([
        "provider", "show", "--namespace", namespace,
        "--subscription", subscription_id, "--query", "registrationState",
    ])


def check_prerequisites(
    config: object,
    provider_state_reader: Callable[[str, str], object] | None = None,
    *,
    account_reader: Callable[[], object] | None = None,
) -> dict:
    """Check context first, then only fixed provider names, with injectable reads.

    A non-Registered state is not a claim that deployment cannot work: Azure
    registers regions separately. It requires operator review because this
    narrow check does not inspect per-region availability. Reader exceptions
    become fixed Unavailable labels; their text is never included in the report.
    """
    subscription_id, tenant_id = validate_config(config)
    provider_state_reader = provider_state_reader or read_provider_state
    account_reader = account_reader or read_active_account
    report = {"status": "review_required", "account_context": "Unavailable", "providers": []}
    try:
        active = account_reader()
        active_subscription, active_tenant = validate_config(active)
    except Exception:
        return report
    if (active_subscription, active_tenant) != (subscription_id, tenant_id):
        report["account_context"] = "Mismatch"
        return report
    report["account_context"] = "Matched"
    for namespace in REQUIRED_NAMESPACES:
        try:
            raw_state = provider_state_reader(subscription_id, namespace)
            state = raw_state if isinstance(raw_state, str) and raw_state in REGISTRATION_STATES else "Unknown"
        except Exception:
            state = "Unavailable"
        report["providers"].append({"namespace": namespace, "state": state})
    if all(provider["state"] == "Registered" for provider in report["providers"]):
        report["status"] = "ready"
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True, help="Reviewed Azure Terraform JSON input file")
    args = parser.parse_args(argv)
    try:
        config = json.loads(args.config.read_text(encoding="utf-8"))
        report = check_prerequisites(config)
    except (OSError, ValueError, RecursionError):
        # Never print supplied JSON, file content, account IDs or exception text.
        report = {"status": "review_required", "account_context": "InvalidConfig", "providers": []}
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "ready" else 1


if __name__ == "__main__":
    raise SystemExit(main())
