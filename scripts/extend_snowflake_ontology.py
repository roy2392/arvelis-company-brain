"""Prepare and deploy an evidence-gated Generation 2 Snowflake ontology extension.

Preparation writes a separate definition tree. Existing engineering artifacts are
never edited. Deploy rechecks the live base definition and source-copy evidence.
"""
from __future__ import annotations

import argparse
import base64
import copy
import csv
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import time
from urllib.parse import urlencode
import uuid
from table_locations import lakehouse_layout, resolve_table_location, table_locations

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://api.fabric.microsoft.com/v1"
NAMESPACE = uuid.UUID("c4c11c74-682a-450b-aede-97d63961ee34")
ENTITIES = {
    "CustomerContract": ("CUSTOMER_CONTRACTS", "CONTRACT_ID", "An explicitly synthetic contract and renewal scenario. ARR_USD is illustrative annual recurring revenue in USD; not an observed contract."),
    "CustomerHealthObservation": ("CUSTOMER_HEALTH_DAILY", "HEALTH_ID", "A daily synthetic health observation. HEALTH_SCORE is an authored illustrative score, not a validated churn prediction. Use the latest OBSERVATION_DATE per account."),
    "RetentionSignal": ("RETENTION_SIGNALS", "SIGNAL_ID", "An authored synthetic retention scenario. DEMO_RISK_TIER is not a measured risk prediction; IS_EXPLICIT_NONRENEWAL distinguishes an explicit scenario statement from assumed cancellation intent."),
    "ProductFeature": ("PRODUCT_FEATURES", "FEATURE_ID", "A synthetic product-planning feature, separate from Jira Epic. Effort estimates and status are illustrative planning assumptions."),
    "IssueFeatureLink": ("ISSUE_FEATURE_LINKS", "LINK_ID", "An explicitly synthetic scenario mapping from a Jira issue identifier to a product feature. It is not an observed Jira Epic relationship."),
    "FeatureDemand": ("FEATURE_DEMAND", "DEMAND_ID", "A synthetic customer feature request linked to exact account, issue and feature identifiers. This is scenario evidence, not a measured customer commitment."),
}
RELATIONSHIPS = [
    ("ContractForCustomer", "CustomerContract", "ACCOUNT_ID", "CustomerAccount", "AccountId", True),
    ("HealthForCustomer", "CustomerHealthObservation", "ACCOUNT_ID", "CustomerAccount", "AccountId", True),
    ("RetentionForCustomer", "RetentionSignal", "ACCOUNT_ID", "CustomerAccount", "AccountId", True),
    ("FeatureLinkForIssue", "IssueFeatureLink", "ISSUE_KEY", "JiraIssue", "IssueKey", True),
    ("FeatureLinkForFeature", "IssueFeatureLink", "FEATURE_ID", "ProductFeature", "FEATURE_ID", True),
    ("DemandForCustomer", "FeatureDemand", "ACCOUNT_ID", "CustomerAccount", "AccountId", True),
    ("DemandForFeature", "FeatureDemand", "FEATURE_ID", "ProductFeature", "FEATURE_ID", True),
    ("DemandForIssue", "FeatureDemand", "ISSUE_KEY", "JiraIssue", "IssueKey", False),
]
RULES = {
    "SyntheticSnowflake": "All six Snowflake entity types contain authored synthetic scenarios with IS_SYNTHETIC=true. Always disclose this. Contracts, ARR, health scores, renewal signals, feature effort and issue-feature mappings are not observed customer facts or validated predictions.",
    "RenewalEvidence": "Use explicit RENEWAL_DATE and the question's as-of date for renewal windows. Use latest OBSERVATION_DATE per ACCOUNT_ID for health. A DEMO_RISK_TIER or declining seeded score does not establish churn probability. Do not infer nonrenewal unless IS_EXPLICIT_NONRENEWAL is true, and still label the scenario synthetic.",
    "FeaturePlanningEvidence": "ProductFeature and IssueFeatureLink are synthetic planning scenarios, not Jira Epics or observed roadmap commitments. Join only exact FEATURE_ID, ISSUE_KEY and ACCOUNT_ID values. Aggregate distinct customers and issues before joining daily health observations, PRs or commits; never multiply ARR across issue or health rows.",
}
AGENT_INSTRUCTIONS = (
    "Snowflake extension: CUSTOMER_CONTRACTS, CUSTOMER_HEALTH_DAILY, RETENTION_SIGNALS, "
    "PRODUCT_FEATURES, ISSUE_FEATURE_LINKS and FEATURE_DEMAND in ArvelisSnowflakeLanding are "
    "explicitly synthetic scenarios. Join ACCOUNT_ID to customer_accounts.AccountId and "
    "ISSUE_KEY to jira_issues.IssueKey; join feature tables on FEATURE_ID. ProductFeature is "
    "not Jira Epic. Use latest OBSERVATION_DATE per account; use RENEWAL_DATE relative to an "
    "explicit as-of date. Count distinct customers/issues and never sum ARR after expanding "
    "health/issue/PR rows. A seeded health score or DEMO_RISK_TIER is not a churn probability. "
    "Cite record keys and SNAPSHOT_AT. Clearly separate open Jira work from open support cases."
)


def uid(label):
    return str(uuid.uuid5(NAMESPACE, "snowflake-v1:" + label))


def read_parts(directory):
    # Fabric definitions can use CRLF; universal-newline decoding changes the
    # reviewed hash and would lose the byte-identical captured baseline.
    return {p.relative_to(directory).as_posix(): p.read_bytes().decode("utf-8") for p in Path(directory).rglob("*") if p.is_file()}


def encode_parts(parts):
    return {"definition": {"parts": [{"path": p, "payload": base64.b64encode(t.encode()).decode(), "payloadType": "InlineBase64"} for p, t in sorted(parts.items())]}}


def decode_parts(document):
    return {part["path"]: base64.b64decode(part["payload"], validate=True).decode() for part in document["definition"]["parts"]}


def digest(parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def sql_schema(sql):
    result = {}
    for table, body in re.findall(r"CREATE TABLE IF NOT EXISTS (\w+) \(\n(.*?)\n\);", sql, re.S):
        columns = []
        for line in body.splitlines():
            match = re.fullmatch(r"\s*(\w+) (VARCHAR|BOOLEAN|NUMBER\(\d+,\d+\)|DATE|TIMESTAMP_NTZ),?\s*", line)
            if match:
                name, kind = match.groups()
                typ = "decimal" if kind.startswith("NUMBER") else {"VARCHAR": "string", "BOOLEAN": "boolean", "DATE": "dateTime", "TIMESTAMP_NTZ": "dateTime"}[kind]
                columns.append((name, typ))
        if columns:
            result[table] = columns
    if set(result) != {v[0] for v in ENTITIES.values()}:
        raise ValueError("Source DDL must describe exactly the six expected Snowflake tables")
    return result


def physical_type(value):
    value = value.lower().split("(")[0].split("[")[0].strip()
    if value in {"varchar", "nvarchar", "char", "nchar", "string", "large_string", "utf8"}: return "string"
    if value in {"bit", "bool", "boolean"}: return "boolean"
    if value in {"bigint", "int", "smallint", "tinyint", "long", "int64", "int32", "int16", "int8"}: return "int64"
    if value in {"decimal", "decimal128", "decimal256", "numeric", "number", "money"}: return "decimal"
    if value in {"float", "real", "double"}: return "double"
    if value in {"date", "date32", "date64", "datetime", "datetime2", "smalldatetime", "datetimeoffset", "timestamp", "timestamp_ntz"}: return "dateTime"
    raise ValueError("Unsupported live column type: " + value)


def effective_schema(source, verification=None):
    if not verification or not verification.get("targetSchemas"):
        return source
    result = {}
    for table, columns in source.items():
        live = verification["targetSchemas"].get(table, {})
        if isinstance(live, list):
            live = {c["columnName"]: c["dataType"] for c in live}
        if set(live) != {c for c, _ in columns}:
            raise ValueError("Live column names differ from source contract: " + table)
        result[table] = [(column, physical_type(live[column])) for column, _ in columns]
    shared_types = {}
    for columns in result.values():
        for column, kind in columns:
            if column in shared_types and shared_types[column] != kind:
                raise ValueError("Conflicting physical types for shared ontology property: " + column)
            shared_types[column] = kind
    return result


def validate_gate(report, config, now=None):
    """Reject local fixtures, incomplete comparisons, wrong targets and stale proof."""
    now = now or dt.datetime.now(dt.timezone.utc)
    required = ["sourceTargetMatch", "referencesVerified", "featureReferencesVerified", "physicalSchemasVerified"]
    if report.get("status") != "passed" or any(report.get(k) is not True for k in required):
        raise ValueError("Live source, destination, physical schema and relationship verification must pass")
    verified = dt.datetime.fromisoformat(report["verifiedAt"].replace("Z", "+00:00"))
    if verified.tzinfo is None or not dt.timedelta(0) <= now - verified <= dt.timedelta(hours=24):
        raise ValueError("Live verification must be no more than 24 hours old")
    provenance = report.get("provenance", {})
    source, destination, refs = (provenance.get(k, {}) for k in ("source", "destination", "references"))
    if source.get("kind") != "Snowflake" or destination.get("kind") != "Fabric" or refs.get("kind") != "Fabric":
        raise ValueError("Proof must come from authenticated Snowflake and Fabric queries")
    if source.get("database") != config["snowflake_database"] or source.get("schema") != config["snowflake_schema"]:
        raise ValueError("Verification refers to another Snowflake source")
    target = resolve_table_location(config, "CUSTOMER_CONTRACTS", "snowflake")
    engineering = resolve_table_location(config, "customer_accounts", "engineering")
    if destination.get("workspaceId") != target["workspace_id"] or destination.get("lakehouseId") != target["item_id"] or destination.get("schema") != target["schema"]:
        raise ValueError("Verification refers to another Fabric destination")
    if refs.get("lakehouseId") != engineering["item_id"]:
        raise ValueError("Customer/Jira references must be checked against the live engineering lakehouse")
    if lakehouse_layout(config) == "single" and refs.get("schema") != engineering["schema"]:
        raise ValueError("Single-lakehouse reference proof must identify the engineering schema")
    expected = json.loads((ROOT / "config/contracts/snowflake-row-counts.json").read_text())["rows"]
    if set(report.get("tables", {})) != set(expected) or report.get("totalRows") != sum(expected.values()):
        raise ValueError("Verification does not cover all six expected tables")
    for table, count in expected.items():
        check = report["tables"][table]
        if check.get("rowCount") != count or check.get("syntheticRows") != count or check.get("primaryKeysUnique") is not True or check.get("allRowsSynthetic") is not True:
            raise ValueError("Unverified rows, keys or synthetic flags: " + table)
        if not re.fullmatch(r"[a-f0-9]{64}", check.get("sha256", "")):
            raise ValueError("Missing compared content digest: " + table)
    if set(report.get("targetSchemas", {})) != set(expected):
        raise ValueError("Live target column schemas are required before deployment")
    return True


def enrich_ontology(base, config, landing, schema, verified_at):
    """Preserve every base part; append stable named TMDL objects exactly once."""
    require_legacy_layout(config)
    parts = copy.deepcopy(base)
    if "entities/CustomerAccount.tmdl" not in parts or "entities/JiraIssue.tmdl" not in parts:
        raise ValueError("The base ontology must contain CustomerAccount and JiraIssue")
    if landing["id"] != config["snowflake_landing_lakehouse_id"]:
        raise ValueError("Landing item does not match configured destination")
    endpoint = landing["properties"]["sqlEndpointProperties"]
    tables = {name: value[0] for name, value in ENTITIES.items()}
    tables.update(CustomerAccount="customer_accounts", JiraIssue="jira_issues")
    def append_part(path, block, marker):
        if marker in parts.get(path, ""):
            raise ValueError("Extension already present; do not overwrite an existing entity or relationship")
        parts[path] = parts.get(path, "").rstrip() + "\n\n" + block.rstrip() + "\n"
    expression = f'expression SnowflakeDirectLakeSource = let Source = AzureStorage.DataLake("https://onelake.dfs.fabric.microsoft.com/{config["workspace_id"]}/{landing["id"]}", [HierarchicalNavigation=true]) in Source\n\tlineageTag: {uid("source")}\n'
    append_part("expressions.tmdl", expression, "expression SnowflakeDirectLakeSource")
    model_refs = []
    for entity, (table, key, description) in ENTITIES.items():
        if f"entities/{entity}.tmdl" in parts or f"tables/{table}.tmdl" in parts:
            raise ValueError("Extension entity/table already exists: " + entity)
        columns = schema[table]
        if dict(columns).get(key) != "string":
            raise ValueError("Scenario entity key must remain string: " + key)
        text = f"table {table}\n\tlineageTag: {uid(table)}\n"
        entity_text = f"/// {description}\nentity {entity}\n\tlineageTag: {uid(entity)}\n\tbackingTable: {table}\n\tkeyProperty: {key}\n"
        for column, kind in columns:
            text += f"\n\tcolumn {column}\n\t\tdataType: {kind}\n\t\tlineageTag: {uid(table+'.'+column)}\n\t\tsourceColumn: {column}\n"
            entity_text += f"\n\tproperty {column}\n\t\tdataType: {kind}\n\t\tlineageTag: {uid(entity+'.'+column)}\n\n\t\tbackingConfiguration\n\t\t\tvalueColumn: {table}.{column}\n"
        text += f"\n\tpartition {table} = entity\n\t\tmode: directLake\n\t\tsource\n\t\t\tentityName: {table}\n\t\t\tschemaName: dbo\n\t\t\texpressionSource: SnowflakeDirectLakeSource\n"
        annotations = {"ONT_WorkspaceId": config["workspace_id"], "ONT_ItemId": landing["id"], "ONT_ItemKind": "Lakehouse", "ONT_WorkspaceName": config["workspace_name"], "ONT_ItemName": landing["displayName"], "ONT_SqlEndpoint": endpoint["connectionString"], "ONT_SqlDatabase": landing["displayName"], "ONT_SqlEndpointItemId": endpoint["id"], "ONT_PinnedAtUtc": verified_at}
        for key_name, value in annotations.items():
            text += f"\n\t\tannotation {key_name} = {value}\n"
        parts[f"tables/{table}.tmdl"] = text
        parts[f"entities/{entity}.tmdl"] = entity_text
        model_refs += [f"ref table {table}", f"ref entity {entity}"]
    for name, src, src_col, dest, dest_col, active in RELATIONSHIPS:
        physical = f"relationship {name}\n\tfromColumn: {tables[src]}.{src_col}\n\ttoColumn: {tables[dest]}.{dest_col}\n"
        if not active: physical += "\tisActive: false\n"
        append_part("relationships.tmdl", physical, "relationship " + name + "\n")
        relationship = f"/// Exact identifier link within the synthetic Snowflake scenario.\nentityRelationship {name}\n\tlabel: {name}\n\tlineageTag: {uid(name)}\n\tfromEntity: {src}\n\ttoEntity: {dest}\n\n\tbackingConfiguration\n\t\trelationship: {name}\n"
        append_part("entityRelationships.tmdl", relationship, "entityRelationship " + name + "\n")
    for rule, statement in RULES.items():
        if f"rules/{rule}.tmdl" in parts:
            raise ValueError("Extension would replace an existing rule: " + rule)
        parts[f"rules/{rule}.tmdl"] = f"rule {rule}\n\tlineageTag: {uid(rule)}\n\tstatement: {statement}\n" + "".join(f"\truleReferencedEntity {e}\n" for e in ENTITIES)
        model_refs.append("ref rule " + rule)
    parts["model.tmdl"] = parts["model.tmdl"].rstrip() + "\n\n" + "\n".join(model_refs) + "\n"
    return parts


def enrich_agent(base, config):
    require_legacy_layout(config)
    parts = copy.deepcopy(base)
    path = "Files/Config/draft/ontologies/ArvelisEngineeringOntology/ontology.json"
    if path not in parts:
        raise ValueError("Existing ontology context must be attached before enrichment")
    ontology = json.loads(parts[path])
    if ontology["artifactId"] != config["ontology_id"]:
        raise ValueError("Data agent references another ontology")
    seen = {e["id"] for e in ontology["elements"]}
    for entity, (_, _, description) in ENTITIES.items():
        if entity not in seen:
            ontology["elements"].append({"id": entity, "is_selected": True, "display_name": entity, "type": "ontology.entity", "description": description, "children": []})
    parts[path] = json.dumps(ontology, indent=2) + "\n"
    stage_path = "Files/Config/draft/stage_config.json"
    stage = json.loads(parts[stage_path])
    if AGENT_INSTRUCTIONS not in stage["aiInstructions"]:
        stage["aiInstructions"] += "\n\n" + AGENT_INSTRUCTIONS
    parts[stage_path] = json.dumps(stage, indent=2) + "\n"
    return parts


def selected_source_tables(parts, landing_id):
    selected = set()
    def visit(elements):
        for element in elements:
            if element.get("type") == "lakehouse_tables.table" and element.get("is_selected"):
                selected.add(element["display_name"])
            visit(element.get("children", []))
    for path, text in parts.items():
        if path.startswith("Files/Config/draft/") and path.endswith("/datasource.json"):
            source = json.loads(text)
            if source.get("artifactId") == landing_id:
                visit(source.get("elements", []))
    return selected


def verify_source_selection(parts, config, report, stage="draft"):
    """Require every observed table/column, not just a table checkbox."""
    single = lakehouse_layout(config) == "single"
    locations = table_locations(config) if single else None
    target = resolve_table_location(config, "CUSTOMER_CONTRACTS", "snowflake")
    sources = [json.loads(value) for path, value in parts.items()
               if path.startswith(f"Files/Config/{stage}/") and path.endswith("/datasource.json")]
    if single and len(sources) != 1:
        raise RuntimeError("Single layout requires exactly one datasource in " + stage)
    sources = [s for s in sources if s.get("artifactId") == target["item_id"]]
    if len(sources) != 1:
        raise RuntimeError("Expected exactly one landing datasource in " + stage)
    if single and (sources[0].get("workspaceId") != target["workspace_id"] or sources[0].get("type") != "lakehouse_tables"):
        raise RuntimeError("Selected datasource belongs to a different workspace or type")
    selected = {}
    metadata_seen = set()
    def walk(elements, table=None, schema=None):
        for element in elements:
            current = table
            current_schema = schema
            if element.get("type") == "lakehouse_tables.schema":
                current_schema = element["display_name"]
            if element.get("type") == "lakehouse_tables.table":
                current = (current_schema if current_schema is not None else (None if single else "dbo"), element["display_name"])
                if not element.get("is_selected"):
                    raise RuntimeError("Landing table is not selected: " + current[1])
                if current in selected:
                    raise RuntimeError("Ambiguous duplicate table selection")
                selected[current] = {}
            if element.get("type") == "lakehouse_tables.column" and current:
                if (single and current[0] == target["schema"] and current[1] in report["targetSchemas"]
                        and element["display_name"] == "METADATA$ROW_ID"):
                    from snowflake_fabric import verified_native_mirror_metadata
                    try:
                        verified_native_mirror_metadata(config, current[1], report)
                    except ValueError:
                        raise RuntimeError("Unselected mirror metadata lacks physical source proof") from None
                    if (current in metadata_seen or element.get("is_selected") is not False
                            or not isinstance(element.get("data_type"), str)
                            or physical_type(element["data_type"]) != "string" or element.get("children")):
                        raise RuntimeError("Mirror metadata must be a unique unselected string column")
                    metadata_seen.add(current)
                    continue
                if not element.get("is_selected"):
                    raise RuntimeError("Landing column is not selected: " + element["display_name"])
                if element["display_name"] in selected[current]:
                    raise RuntimeError("Ambiguous duplicate column selection")
                selected[current][element["display_name"]] = physical_type(element["data_type"])
            walk(element.get("children", []), current, current_schema)
    walk(sources[0].get("elements", []))
    expected = {(target["schema"], table): {c["columnName"]: physical_type(c["dataType"]) for c in columns}
                for table, columns in report["targetSchemas"].items()}
    if single:
        if set(selected) != {(v["schema"], v["table"]) for v in locations.values()}:
            raise RuntimeError("Single datasource table/schema selections differ from the exact manifest")
        # The caller separately verifies all engineering column contracts. This
        # gate compares the six physical schemas carried by Snowflake proof.
        selected = {key: value for key, value in selected.items() if key in expected}
    if selected != expected:
        raise RuntimeError("Agent table/column selections or types differ from verified live schema")
    return sum(len(columns) for columns in selected.values())


def require_legacy_layout(config):
    if lakehouse_layout(config) == "single":
        raise ValueError("Legacy ontology enrichment/mounting is dual-layout only; use manifest-aware deployment")


def verify_ontology_readback(saved, baseline, config):
    if not {p for p in baseline if p.startswith("entities/")} <= set(saved):
        raise RuntimeError("Ontology readback dropped an existing engineering entity")
    expression = saved.get("expressions.tmdl", "")
    if config["snowflake_landing_lakehouse_id"] not in expression or "SnowflakeDirectLakeSource" not in expression:
        raise RuntimeError("Ontology readback is missing the landing DirectLake source")
    for entity, (table, key, _) in ENTITIES.items():
        entity_text = saved.get(f"entities/{entity}.tmdl", "")
        table_text = saved.get(f"tables/{table}.tmdl", "")
        for field, expected in [("backingTable", table), ("keyProperty", key)]:
            if not re.search(r"(?m)^\s*" + field + r":\s*" + re.escape(expected) + r"\s*$", entity_text):
                raise RuntimeError("Ontology readback has an incorrect " + field + " for " + entity)
        for field, expected in [("entityName", table), ("schemaName", "dbo"), ("expressionSource", "SnowflakeDirectLakeSource")]:
            if not re.search(r"(?m)^\s*" + field + r":\s*" + re.escape(expected) + r"\s*$", table_text):
                raise RuntimeError("Ontology readback has an incorrect source binding for " + table)
    for name, _, _, _, _, _ in RELATIONSHIPS:
        if not re.search(r"(?m)^entityRelationship\s+" + name + r"\s*$", saved.get("entityRelationships.tmdl", "")):
            raise RuntimeError("Ontology readback is missing relationship " + name)
    return True


def call(api, method, path, body=None):
    url = path if path.startswith("https://") else BASE + path
    return api.request(method, url, body, extra_headers={"x-ms-fabric-skill": "fabriciq-ontology-cli"})


def finish(api, response, result=False):
    status, headers, body = response
    if status != 202:
        return body
    headers = {k.lower(): v for k, v in headers.items()}
    operation = str(uuid.UUID(headers["x-ms-operation-id"]))
    url = BASE + "/operations/" + operation
    deadline = time.monotonic() + 900
    while time.monotonic() < deadline:
        time.sleep(min(30, max(1, int(headers.get("retry-after", 3)))))
        _, headers, state = call(api, "GET", url)
        headers = {k.lower(): v for k, v in headers.items()}
        if state["status"] == "Succeeded":
            return call(api, "GET", url + "/result")[2] if result else state
        if state["status"] in {"Failed", "Cancelled"}:
            raise RuntimeError("Fabric operation " + state["status"])
    raise TimeoutError("Fabric operation did not complete within 15 minutes")


def list_all(api, path):
    found = []
    while path:
        _, _, body = call(api, "GET", path)
        found.extend(body.get("value", []))
        path = body.get("continuationUri")
    return found


def get_definition(api, config, item):
    result = finish(api, call(api, "POST", f'/workspaces/{config["workspace_id"]}/items/{item}/getDefinition'), result=True)
    return decode_parts(result)


def resolve(api, config):
    workspaces = list_all(api, "/workspaces")
    if not any(w["id"] == config["workspace_id"] and w["displayName"] == config["workspace_name"] for w in workspaces):
        raise ValueError("Configured workspace name and ID are not available to the current identity")
    items = list_all(api, f'/workspaces/{config["workspace_id"]}/items')
    expected = {config["ontology_id"]: "Ontology", config["agent_id"]: "DataAgent", config["snowflake_landing_lakehouse_id"]: "Lakehouse"}
    if not all(any(i["id"] == item and i["type"] == kind for i in items) for item, kind in expected.items()):
        raise ValueError("Configured ontology, agent or landing lakehouse was not resolved")
    return call(api, "GET", f'/workspaces/{config["workspace_id"]}/lakehouses/{config["snowflake_landing_lakehouse_id"]}')[2]


def write_tree(path, parts):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    for name, content in parts.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Unsafe definition part path")
        target = path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)


def prepare(config, landing, ontology, agent, output, report=None):
    require_legacy_layout(config)
    output = Path(output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("Use an empty output directory to preserve a reviewable change set")
    source = sql_schema((ROOT / "sql/snowflake/01-create-and-seed-snowflake.sql").read_text())
    schema = effective_schema(source, report)
    stamp = report["verifiedAt"] if report else "unverified-local-preview"
    enriched = enrich_ontology(ontology, config, landing, schema, stamp)
    enriched_agent = enrich_agent(agent, config)
    write_tree(output / "ontology", enriched)
    write_tree(output / "agent-preview", enriched_agent)
    write_tree(output / "baseline-ontology", ontology)
    write_tree(output / "baseline-agent", agent)
    plan = {"workspaceId": config["workspace_id"], "ontologyId": config["ontology_id"], "agentId": config["agent_id"], "landingLakehouseId": landing["id"], "baselineOntologySha256": digest(ontology), "baselineAgentSha256": digest(agent), "ontologySha256": digest(enriched), "newEntities": list(ENTITIES), "newTables": [v[0] for v in ENTITIES.values()], "newRelationships": [r[0] for r in RELATIONSHIPS], "newRules": list(RULES), "verificationSha256": digest(report) if report else None, "schemaSource": "independently observed live Fabric target schema" if report and report.get("targetSchemas") else "source Snowflake DDL only; deployment blocked"}
    (output / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    return plan


def mount_preview(current, config, landing):
    """Import a real source reference; Fabric must supply all schema element IDs."""
    require_legacy_layout(config)
    for path, content in current.items():
        if path.startswith("Files/Config/draft/") and path.endswith("/datasource.json"):
            if json.loads(content).get("artifactId") == landing["id"]:
                raise ValueError("Landing source already exists; use guarded resume")
    if landing["id"] != config["snowflake_landing_lakehouse_id"]:
        raise ValueError("Unexpected landing lakehouse")
    name = landing["displayName"]
    if not re.fullmatch(r"[A-Za-z0-9_ -]+", name):
        raise ValueError("Source display name is unsafe for a definition part")
    path = f"Files/Config/draft/lakehouse-tables-{name}/datasource.json"
    source = {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/dataAgent/definition/dataSource/1.0.0/schema.json",
              "artifactId": landing["id"], "workspaceId": config["workspace_id"],
              "dataSourceInstructions": None, "displayName": name, "type": "lakehouse_tables",
              "userDescription": None, "metadata": None, "elements": []}
    desired = dict(current)
    desired[path] = json.dumps(source, indent=2) + "\n"
    return desired, path


def prepare_source_mount(api, config, output, report):
    require_legacy_layout(config)
    reviewed_plan(config, output, report)
    landing = resolve(api, config)
    current = get_definition(api, config, config["agent_id"])
    validate_agent_resume(current, read_parts(output / "baseline-agent"), config)
    desired, path = mount_preview(current, config, landing)
    if (output / "agent-mount-plan.json").exists():
        raise ValueError("A mount review already exists; preserve and inspect it before replacing")
    write_tree(output / "agent-mount-baseline", current)
    write_tree(output / "agent-mount-preview", desired)
    plan = {"operation": "Mount observed landing lakehouse using full DataAgent definition update",
            "contract": "https://learn.microsoft.com/en-us/rest/api/fabric/articles/item-management/definitions/data-agent-definition",
            "currentAgentSha256": digest(current), "proposedAgentSha256": digest(desired),
            "newPart": path, "existingPartsChanged": [], "elementIdsSupplied": 0,
            "nextStep": "Read back and discover real source elements before selection or publication"}
    (output / "agent-mount-plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    return plan


def mount_source(api, config, output, report):
    require_legacy_layout(config)
    reviewed_plan(config, output, report)
    journal = json.loads((output / "operation-phase.json").read_text())
    if digest(get_definition(api, config, config["ontology_id"])) != journal["ontologySha256"]:
        raise ValueError("Live ontology changed; source mount refused")
    plan = json.loads((output / "agent-mount-plan.json").read_text())
    current = get_definition(api, config, config["agent_id"])
    desired = read_parts(output / "agent-mount-preview")
    if digest(current) != plan["currentAgentSha256"] or digest(desired) != plan["proposedAgentSha256"]:
        raise ValueError("Source mount review hashes changed; inspect before retrying")
    validate_agent_resume(desired, read_parts(output / "baseline-agent"), config)
    response = call(api, "POST", f'/workspaces/{config["workspace_id"]}/dataAgents/{config["agent_id"]}/updateDefinition', encode_parts(desired))
    headers = {k.lower(): v for k, v in response[1].items()}
    operation = {"httpStatus": response[0], "phase": "request-accepted"}
    if "x-ms-operation-id" in headers:
        operation["operationId"] = str(uuid.UUID(headers["x-ms-operation-id"]))
        operation["statusUrl"] = BASE + "/operations/" + operation["operationId"]
    operation_path = output / "agent-mount-operation.json"
    operation_path.write_text(json.dumps(operation, indent=2) + "\n")
    finish(api, response)
    saved = get_definition(api, config, config["agent_id"])
    validate_agent_resume(saved, read_parts(output / "baseline-agent"), config)
    write_tree(output / "agent-mount-readback", saved)
    sources = list_all(api, f'/workspaces/{config["workspace_id"]}/dataAgents/{config["agent_id"]}/staging/datasources')
    matching = [s for s in sources if s.get("lakehouseReference", {}).get("itemId") == config["snowflake_landing_lakehouse_id"]]
    result = {"status": "mounted" if len(matching) == 1 else "not-discovered",
              "method": "Supported full definition update with no invented schema element IDs",
              "readbackSha256": digest(saved), "landingSources": matching}
    (output / "agent-mount-result.json").write_text(json.dumps(result, indent=2) + "\n")
    if len(matching) != 1:
        raise RuntimeError("Landing source not discovered after definition import; inspect before retrying")
    operation.update(phase="mount-verified", readbackSha256=digest(saved))
    operation_path.write_text(json.dumps(operation, indent=2) + "\n")
    return result


def select_landing_tables(api, config):
    require_legacy_layout(config)
    path = f'/workspaces/{config["workspace_id"]}/dataAgents/{config["agent_id"]}/staging/datasources'
    sources = list_all(api, path)
    matching = [s for s in sources if s.get("lakehouseReference", {}).get("itemId") == config["snowflake_landing_lakehouse_id"]]
    if len(matching) > 1: raise ValueError("Multiple landing datasources require review")
    if not matching:
        finish(api, call(api, "POST", path, {"type": "LakehouseTables", "lakehouseReference": {"referenceType": "ById", "itemId": config["snowflake_landing_lakehouse_id"], "workspaceId": config["workspace_id"]}}))
        matching = [s for s in list_all(api, path) if s.get("lakehouseReference", {}).get("itemId") == config["snowflake_landing_lakehouse_id"]]
    if len(matching) != 1: raise ValueError("Landing datasource was not created/resolved")
    elements_path = path + "/" + matching[0]["id"] + "/elements"
    wanted = {v[0] for v in ENTITIES.values()}
    pending, selected, seen = [(None, None)], set(), set()
    while pending:
        root, active_schema = pending.pop()
        url = elements_path + ("?" + urlencode({"rootId": root}) if root else "")
        for element in list_all(api, url):
            if element["id"] in seen: continue
            seen.add(element["id"])
            schema_name = element["displayName"] if element["type"] == "Schema" else active_schema
            if element["type"] == "Table":
                if element["displayName"] in wanted and schema_name in {None, "dbo"}:
                    if element.get("state") != "Available": raise ValueError("Landing table is not available to the agent")
                    changed = element if element.get("isSelected") is True else call(api, "PATCH", elements_path + "?" + urlencode({"id": element["id"]}), {"isSelected": True})[2]
                    if changed.get("isSelected") is not True:
                        raise RuntimeError("Fabric did not confirm table selection")
                    # Select actual discovered columns as well; no schema IDs are invented.
                    for column in list_all(api, elements_path + "?" + urlencode({"rootId": element["id"]})):
                        if column["type"] == "Column":
                            changed = column if column.get("isSelected") is True else call(api, "PATCH", elements_path + "?" + urlencode({"id": column["id"]}), {"isSelected": True})[2]
                            if changed.get("isSelected") is not True:
                                raise RuntimeError("Fabric did not confirm column selection")
                    selected.add(element["displayName"])
            elif element.get("hasSubElements") and schema_name in {None, "dbo"}:
                pending.append((element["id"], schema_name))
    if selected != wanted: raise ValueError("All six landing tables must be discoverable before publication")
    return {"datasourceId": matching[0]["id"], "selectedTables": sorted(selected)}


def canonical_content(text):
    try:
        return json.dumps(json.loads(text), sort_keys=True, separators=(",", ":"))
    except json.JSONDecodeError:
        return text.replace("\r\n", "\n").strip()


def validate_agent_resume(current, baseline, config):
    """Allow only our exact draft edits and one scoped landing source addition."""
    enriched = enrich_agent(baseline, config)
    owned = {"Files/Config/draft/stage_config.json", "Files/Config/draft/ontologies/ArvelisEngineeringOntology/ontology.json"}
    def without_selection(value):
        if isinstance(value, dict):
            return {key: without_selection(child) for key, child in value.items() if key != "is_selected"}
        if isinstance(value, list):
            return [without_selection(child) for child in value]
        return value
    for path, content in baseline.items():
        if path not in current:
            raise ValueError("Agent resume would lose a pre-existing definition part: " + path)
        allowed = {canonical_content(content)}
        if path in owned:
            allowed.add(canonical_content(enriched[path]))
        if path.startswith("Files/Config/draft/") and path.endswith("/datasource.json"):
            previous_source = json.loads(content)
            if previous_source.get("artifactId") == config["snowflake_landing_lakehouse_id"]:
                if without_selection(previous_source) == without_selection(json.loads(current[path])):
                    continue
        if canonical_content(current[path]) not in allowed:
            raise ValueError("Unrelated agent edit detected during resume: " + path)
    wanted = {v[0] for v in ENTITIES.values()}
    for path in set(current) - set(baseline):
        if not path.startswith("Files/Config/draft/") or not path.endswith("/datasource.json"):
            raise ValueError("Unexpected new agent part during resume: " + path)
        source = json.loads(current[path])
        if source.get("artifactId") != config["snowflake_landing_lakehouse_id"] or source.get("workspaceId") != config["workspace_id"] or source.get("type") != "lakehouse_tables":
            raise ValueError("Unexpected datasource appeared during resume")
        if source.get("dataSourceInstructions") or source.get("userDescription"):
            raise ValueError("Landing datasource instructions changed outside this workflow")
        def check(elements):
            for element in elements:
                if element.get("type") == "lakehouse_tables.table" and element.get("display_name") not in wanted:
                    raise ValueError("Unexpected table appeared in the landing datasource")
                check(element.get("children", []))
        check(source.get("elements", []))
    return True


def save_phase(output, journal, phase, **values):
    journal.update(phase=phase, **values)
    temporary = output / "operation-phase.json.tmp"
    temporary.write_text(json.dumps(journal, indent=2) + "\n")
    temporary.replace(output / "operation-phase.json")


def reviewed_plan(config, output, report):
    validate_gate(report, config)
    plan = json.loads((output / "plan.json").read_text())
    if plan["verificationSha256"] != digest(report):
        raise ValueError("Review plan was built from different verification evidence")
    if plan["workspaceId"] != config["workspace_id"] or plan["ontologyId"] != config["ontology_id"] or plan["agentId"] != config["agent_id"] or plan["landingLakehouseId"] != config["snowflake_landing_lakehouse_id"]:
        raise ValueError("Review plan targets do not match configured resources")
    if digest(read_parts(output / "ontology")) != plan["ontologySha256"]:
        raise ValueError("Prepared ontology differs from the reviewed plan")
    if digest(read_parts(output / "baseline-ontology")) != plan["baselineOntologySha256"] or digest(read_parts(output / "baseline-agent")) != plan["baselineAgentSha256"]:
        raise ValueError("Captured baseline differs from the reviewed plan")
    return plan


def configure_agent(api, config, output, journal, publish, report):
    require_legacy_layout(config)
    selected = select_landing_tables(api, config)
    mounted = get_definition(api, config, config["agent_id"])
    validate_agent_resume(mounted, read_parts(output / "baseline-agent"), config)
    selected["selectedColumns"] = verify_source_selection(mounted, config, report)
    write_tree(output / "mounted-agent", mounted)
    save_phase(output, journal, "agent-source-verified", mountedAgentSha256=digest(mounted))
    # Preserve service-generated source elements and published configuration.
    desired_agent = enrich_agent(mounted, config)
    prefix = f'/workspaces/{config["workspace_id"]}'
    finish(api, call(api, "POST", prefix + f'/dataAgents/{config["agent_id"]}/updateDefinition', encode_parts(desired_agent)))
    saved_agent = get_definition(api, config, config["agent_id"])
    write_tree(output / "saved-agent", saved_agent)
    context_path = "Files/Config/draft/ontologies/ArvelisEngineeringOntology/ontology.json"
    selected_entities = {e["id"] for e in json.loads(saved_agent[context_path])["elements"] if e.get("is_selected")}
    if not set(ENTITIES) <= selected_entities:
        raise RuntimeError("Agent readback is missing selected Snowflake entities")
    if not {v[0] for v in ENTITIES.values()} <= selected_source_tables(saved_agent, config["snowflake_landing_lakehouse_id"]):
        raise RuntimeError("Agent readback is missing selected landing source tables")
    verify_source_selection(saved_agent, config, report)
    save_phase(output, journal, "agent-draft-verified", savedAgentSha256=digest(saved_agent))
    if publish:
        call(api, "POST", prefix + f'/dataAgents/{config["agent_id"]}/staging/publish', {"publishedDescription": "Customer/Jira engineering traceability with verified ingestion of explicitly synthetic Snowflake renewal, health and feature scenarios."})
        published = get_definition(api, config, config["agent_id"])
        write_tree(output / "published-agent", published)
        published_context = context_path.replace("/draft/", "/published/")
        if published_context not in published:
            raise RuntimeError("Publish returned success but published ontology context was not read back")
        published_entities = {e["id"] for e in json.loads(published[published_context])["elements"] if e.get("is_selected")}
        if not set(ENTITIES) <= published_entities:
            raise RuntimeError("Published agent is missing selected Snowflake entities")
        verify_source_selection(published, config, report, "published")
        save_phase(output, journal, "published-verified", publishedAgentSha256=digest(published))
    result = {"status": "published" if publish else "draft-updated", "verifiedAt": dt.datetime.now(dt.timezone.utc).isoformat(), "newEntities": list(ENTITIES), **selected, "queryVerified": False, "nextStep": "Run a combined customer/renewal/feature question and compare returned keys and values against independently queried sources."}
    (output / "deployment-result.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def deploy(api, config, output, report, publish=False):
    require_legacy_layout(config)
    output = Path(output)
    plan = reviewed_plan(config, output, report)
    resolve(api, config)
    current = get_definition(api, config, config["ontology_id"])
    agent = get_definition(api, config, config["agent_id"])
    if digest(current) != plan["baselineOntologySha256"] or digest(agent) != plan["baselineAgentSha256"]:
        raise ValueError("Live definitions changed since preparation; use reviewed recovery for a partial run")
    desired = read_parts(output / "ontology")
    prefix = f'/workspaces/{config["workspace_id"]}'
    finish(api, call(api, "POST", prefix + f'/items/{config["ontology_id"]}/updateDefinition', encode_parts(desired)))
    saved = get_definition(api, config, config["ontology_id"])
    verify_ontology_readback(saved, current, config)
    write_tree(output / "saved-ontology", saved)
    journal = {"reviewPlanSha256": digest(plan), "verificationSha256": digest(report)}
    save_phase(output, journal, "ontology-verified", ontologySha256=digest(saved))
    return configure_agent(api, config, output, journal, publish, report)


def resume_agent(api, config, output, report, publish=False):
    require_legacy_layout(config)
    output = Path(output)
    plan = reviewed_plan(config, output, report)
    journal = json.loads((output / "operation-phase.json").read_text())
    if journal["reviewPlanSha256"] != digest(plan) or journal["verificationSha256"] != digest(report):
        raise ValueError("Operation journal does not match the reviewed plan/evidence")
    saved = read_parts(output / "saved-ontology")
    if digest(saved) != journal["ontologySha256"]:
        raise ValueError("Successful ontology readback changed on disk")
    resolve(api, config)
    current = get_definition(api, config, config["ontology_id"])
    if digest(current) != journal["ontologySha256"]:
        raise ValueError("Live ontology changed after the successful update; resume refused")
    verify_ontology_readback(current, read_parts(output / "baseline-ontology"), config)
    agent = get_definition(api, config, config["agent_id"])
    if journal["phase"] == "published-verified":
        if digest(agent) != journal["publishedAgentSha256"]:
            raise ValueError("Published agent changed after verification")
        return json.loads((output / "deployment-result.json").read_text())
    validate_agent_resume(agent, read_parts(output / "baseline-agent"), config)
    return configure_agent(api, config, output, journal, publish, report)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(os.environ.get("ARVELIS_CONFIG", ROOT / "config/demo.json")))
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("--output", type=Path, required=True)
    prep.add_argument("--verification", type=Path)
    prep.add_argument("--capture-live", action="store_true")
    prep.add_argument("--landing-item", type=Path)
    mount = sub.add_parser("prepare-source-mount")
    mount.add_argument("--output", type=Path, required=True)
    mount.add_argument("--verification", type=Path, required=True)
    for command in ("deploy", "resume-agent", "mount-source"):
        apply = sub.add_parser(command)
        apply.add_argument("--output", type=Path, required=True)
        apply.add_argument("--verification", type=Path, required=True)
        if command != "mount-source":
            apply.add_argument("--publish", action="store_true")
        apply.add_argument("--apply-reviewed-plan", action="store_true", required=True)
    args = parser.parse_args(argv)
    args.output = args.output.expanduser().resolve()
    os.environ["ARVELIS_CONFIG"] = str(args.config.resolve())
    config = json.loads(args.config.read_text())
    require_legacy_layout(config)
    report = json.loads(args.verification.read_text()) if args.verification else None
    if args.command == "prepare":
        if args.capture_live:
            import fabric_api as api
            landing = resolve(api, config)
            ontology = get_definition(api, config, config["ontology_id"])
            agent = get_definition(api, config, config["agent_id"])
        else:
            if not args.landing_item: parser.error("Offline preview requires --landing-item")
            landing = json.loads(args.landing_item.read_text())
            ontology = read_parts(ROOT / "fabric/ArvelisEngineeringOntology")
            agent = read_parts(ROOT / "fabric/ArvelisEngineeringAgent")
        result = prepare(config, landing, ontology, agent, args.output, report)
    else:
        import fabric_api as api
        operations = {"deploy": deploy, "resume-agent": resume_agent, "prepare-source-mount": prepare_source_mount, "mount-source": mount_source}
        operation = operations[args.command]
        result = operation(api, config, args.output, report, args.publish) if args.command in {"deploy", "resume-agent"} else operation(api, config, args.output, report)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
