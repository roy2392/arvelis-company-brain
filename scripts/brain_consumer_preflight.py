"""Read-only readiness check for the governed backbone-to-ontology migration.

This never replaces existing engineering tables, enables mirroring, or changes
OneLake roles. KQL security is not inherited by a physical OneLake export.
"""
from __future__ import annotations
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path

from brain_event_state import inspect, validate_config
from fabric_source_shortcuts import completed, private_write, request
from table_locations import table_locations


def wildcard_read_roles(roles):
    found = []
    for role in roles.get("value", []):
        for rule in role.get("decisionRules", []):
            permissions = {x["attributeName"]: x["attributeValueIncludedIn"] for x in rule.get("permission", [])}
            if rule.get("effect") == "Permit" and "Read" in permissions.get("Action", []) and "*" in permissions.get("Path", []):
                found.append(role["name"])
    return sorted(set(found))


def read_definition_summary(api, config, item):
    result = completed(api, request(api, "POST", f'/workspaces/{config["workspace_id"]}/items/{item}/getDefinition', {}))
    parts = {p["path"]: base64.b64decode(p["payload"]) for p in result["definition"]["parts"]}
    return {"part_count": len(parts), "sha256_by_part": {p: hashlib.sha256(v).hexdigest() for p, v in parts.items()},
            "backbone_bindings": [p for p, v in parts.items() if b"BrainEvents" in v or b"BrainEntity" in v]}


def preflight(api, config):
    state = inspect(api, config)
    roles = request(api, "GET", f'/workspaces/{config["workspace_id"]}/items/{config["engineering_lakehouse"]["id"]}/dataAccessRoles')[2]
    return {
        "workspace_id": config["workspace_id"], "status": "blocked", "mutations": [],
        "kql_rls_enabled": bool((state["row_level_security"] or {}).get("IsEnabled")),
        "raw_mirroring_enabled": state["mirroring_enabled"],
        "wildcard_read_roles": wildcard_read_roles(roles),
        "existing_table_contract": table_locations(config),
        "ontology": read_definition_summary(api, config, config["ontology_id"]),
        "data_agent": read_definition_summary(api, config, config["agent_id"]),
        "required_before_cutover": [
            "Approved source-to-Entra ACL mappings and two distinct consumer sign-ins",
            "A separately secured snapshot destination; KQL RLS cannot protect exported OneLake files",
            "Full source hydration and exact per-table schema projections preserving keys and relationships",
            "Fresh same-workspace Snowflake/Fabric comparison required by evaluate_company_brain_e2e.py",
            "Allow/deny/revocation tests through OneLake, ontology, and published Data Agent before switching bindings",
            "Reconciliation refresh, lag/duplicate/deletion checks, and reviewed rollback after parallel validation",
        ],
        "end_user_access_verified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    config = validate_config(json.loads(args.config.read_text()))
    os.environ["ARVELIS_CONFIG"] = str(args.config.resolve())
    import fabric_api as api
    result = preflight(api, config)
    private_write(args.output, result)
    print(json.dumps({"status": result["status"], "output": str(args.output), "mutations": [], "wildcard_read_roles": result["wildcard_read_roles"]}))


if __name__ == "__main__":
    main()
