"""Explicit semantic-table locations; no cloud calls or credentials.

The single layout retains the engineering Lakehouse and exposes Snowflake via
six internal table shortcuts. Raw RTI shortcuts are deliberately not semantic
tables and are never included in this manifest.
"""
from __future__ import annotations

import uuid
ENGINEERING_TABLES = (
    "projects", "jira_issues", "epics", "releases", "issue_releases",
    "repositories", "pull_requests", "commits", "customer_accounts",
    "support_cases", "case_issues",
)
SNOWFLAKE_TABLES = (
    "CUSTOMER_CONTRACTS", "CUSTOMER_HEALTH_DAILY", "RETENTION_SIGNALS",
    "PRODUCT_FEATURES", "ISSUE_FEATURE_LINKS", "FEATURE_DEMAND",
)
RTI_TABLES = ("JiraIssues", "GitHubRepositories", "GitHubPullRequests", "GitHubCommits")


def lakehouse_layout(config):
    layout = config.get("lakehouse_layout", "dual")
    if layout not in {"dual", "single"}:
        raise ValueError("lakehouse_layout must be dual or single")
    return layout


def _id(value):
    try:
        parsed = uuid.UUID(value)
    except (TypeError, ValueError, AttributeError):
        raise ValueError("Table locations require explicit workspace and item UUIDs") from None
    if parsed.int == 0:
        raise ValueError("Table locations cannot use an empty UUID")
    return str(parsed)


def table_locations(config):
    """Return the exact 17-table contract, validating any saved manifest.

    A saved ``table_locations`` object is evidence of the resolved mapping, not
    an override: stale IDs, arbitrary tables or schema changes are rejected.
    """
    engineering = _id(config["engineering_lakehouse"]["id"])
    landing = _id(config.get("snowflake_landing_lakehouse_id", engineering))
    if lakehouse_layout(config) == "dual" and landing == engineering:
        raise ValueError("Dual layout requires distinct Lakehouse identities")
    result = {table: _resolve(config, table) for table in ENGINEERING_TABLES + SNOWFLAKE_TABLES}
    saved = config.get("table_locations")
    if saved is not None and saved != result:
        raise ValueError("Saved table locations differ from the configured deployment")
    return result


def _resolve(config, table):
    if table not in ENGINEERING_TABLES + SNOWFLAKE_TABLES:
        raise ValueError("Unknown semantic table: " + str(table)) from None
    layout = lakehouse_layout(config)
    system = "engineering" if table in ENGINEERING_TABLES else "snowflake"
    workspace = _id(config["workspace_id"])
    if system == "engineering" or layout == "single":
        item = _id(config["engineering_lakehouse"]["id"])
        if layout == "single" and _id(config.get("snowflake_landing_lakehouse_id", item)) != item:
            raise ValueError("Single layout has a stale Snowflake destination binding")
        alias = config.get("snowflake_landing_lakehouse")
        if layout == "single" and alias is not None and _id(alias.get("id")) != item:
            raise ValueError("Single layout has stale Snowflake Lakehouse metadata")
    else:
        item = _id(config["snowflake_landing_lakehouse_id"])
    if layout == "single":
        schema = "dbo" if system == "engineering" else "snowflake"
    else:
        schema = config.get("engineering_destination_schema") if system == "engineering" else config.get("snowflake_destination_schema", "dbo")
        if schema not in {None, "dbo"} or (system == "snowflake" and schema is None):
            raise ValueError("Unsupported dual-layout source schema")
    return {"source_system": system, "workspace_id": workspace, "item_id": item,
            "schema": schema, "table": table,
            "storage_mode": "internal_shortcut" if layout == "single" and system == "snowflake" else "managed_delta"}


def resolve_table_location(config, table, source_system=None):
    """Resolve one table; legacy single-source readers need only their own ID."""
    location = _resolve(config, table)
    if source_system is not None and location["source_system"] != source_system:
        raise ValueError("Semantic table belongs to a different source system")
    if "table_locations" in config and config["table_locations"].get(table) != location:
        raise ValueError("Saved table location differs from the configured deployment")
    return location
