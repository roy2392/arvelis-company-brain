"""Provision a separately named Fabric reference deployment without copying IDs.

The bundled engineering data is a dated, simulated enterprise snapshot. This
bootstrap is not a live Jira/GitHub/CRM connector. The dual layout copies
Snowflake through the configured Fabric connection; the single layout exposes
an existing reviewed mirror through internal shortcuts. Both require independent
verification before publication. Existing resources are never replaced.

Commands plan, create, seed-engineering, initialize-events, start-refresh,
status, verify-engineering, create-shortcuts, verify-shortcuts, publish and verify keep provisioning, execution and
independent verification separate. Run --help for required inputs.
"""
from __future__ import annotations

import argparse
import base64
import copy
import datetime as dt
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

from extend_snowflake_ontology import (
    call, canonical_content, decode_parts, digest, encode_parts, finish,
    get_definition, list_all, read_parts, validate_gate, verify_source_selection,
)
from snowflake_fabric import build_pipeline, guid, reject_secrets
from table_locations import (
    ENGINEERING_TABLES, SNOWFLAKE_TABLES, RTI_TABLES, lakehouse_layout,
    table_locations, resolve_table_location,
)

ROOT = Path(__file__).resolve().parents[1]
ONTOLOGY_TEMPLATE = ROOT / "fabric/templates/CompanyBrainOntology"
AGENT_TEMPLATE = ROOT / "fabric/templates/CompanyBrainAgent"
ENGINEERING_MANIFEST = ROOT / "config/contracts/engineering-schema.json"
ENGINEERING_SNAPSHOT = ROOT / "data/engineering"
DEFAULT_INPUTS = {"ontology_template_path": ONTOLOGY_TEMPLATE, "agent_template_path": AGENT_TEMPLATE,
                  "engineering_manifest_path": ENGINEERING_MANIFEST, "engineering_snapshot_path": ENGINEERING_SNAPSHOT}
DRAFT = "Files/Config/draft/"
PUBLISHED = "Files/Config/published/"
ITEMS = {
    "eventhouse": ("Eventhouse", "Eventhouse"),
    "events": ("KQLDatabase", "Events"),
    "engineering": ("Lakehouse", "EngineeringData"),
    "landing": ("Lakehouse", "SnowflakeLanding"),
    "ontology": ("Ontology", "EngineeringOntology"),
    "agent": ("DataAgent", "EngineeringAgent"),
    "pipeline": ("DataPipeline", "SnowflakeIngestion"),
    "jira_pipeline": ("DataPipeline", "JiraIngestion"),
    "github_pipeline": ("DataPipeline", "GitHubDemoGeneration"),
    "normalization": ("Notebook", "NormalizeEngineering"),
    "refresh": ("DataPipeline", "RefreshCompanyBrain"),
}


def deployment_items(config):
    """Single layout uses one inlined batch pipeline and an existing mirror."""
    omitted = {"landing", "pipeline", "jira_pipeline", "github_pipeline"} if lakehouse_layout(config) == "single" else set()
    return {key: value for key, value in ITEMS.items() if key not in omitted}


def validate_shortcut_sources(config):
    sources = config.get("shortcut_sources", {})
    if lakehouse_layout(config) != "single":
        if sources:
            raise ValueError("Shortcut source configuration requires the single layout")
        return sources
    if not isinstance(sources, dict) or "snowflake" not in sources or set(sources) - {"snowflake", "rti"}:
        raise ValueError("Single layout requires an explicit six-table Snowflake mirror source")
    for family, source in sources.items():
        if not isinstance(source, dict) or set(source) != {"workspace_id", "item_id", "table_paths"}:
            raise ValueError("Shortcut sources require workspace_id, item_id and table_paths only")
        guid(source["workspace_id"])
        guid(source["item_id"])
        expected = SNOWFLAKE_TABLES if family == "snowflake" else RTI_TABLES
        paths = source["table_paths"]
        if not isinstance(paths, dict) or set(paths) != set(expected):
            raise ValueError("Shortcut source must include exactly the reviewed " + family + " tables")
        if any(not isinstance(path, str) for path in paths.values()):
            raise ValueError("Shortcut source paths must be strings")
        if len(set(paths.values())) != len(paths):
            raise ValueError("Shortcut source tables must have distinct target paths")
        for path in paths.values():
            if (not isinstance(path, str) or not re.fullmatch(r"Tables(?:/[A-Za-z0-9_.-]+)+", path)
                    or any(part in {".", ".."} for part in path.split("/"))):
                raise ValueError("Shortcut targets must be explicit relative OneLake table paths")
    if config.get("snowflake_mirror") is not None:
        mirror = config["snowflake_mirror"]
        source = sources["snowflake"]
        if (not isinstance(mirror, dict) or set(mirror) != {"id", "name", "definition_path"}
                or mirror["id"] != source["item_id"] or source["workspace_id"] != config.get("workspace_id")
                or not isinstance(mirror["name"], str) or not mirror["name"].strip()
                or not isinstance(mirror["definition_path"], str) or not Path(mirror["definition_path"]).is_file()):
            raise ValueError("Mirror adoption requires the matching in-workspace source and an existing reviewed definition file")
    return sources


def shortcut_source_readback(api, config):
    """Read only the configured source items; do not enable mirroring or RTI."""
    result = {}
    for family, source in validate_shortcut_sources(config).items():
        item = call(api, "GET", f'/workspaces/{source["workspace_id"]}/items/{source["item_id"]}')[2]
        allowed = {"MirroredDatabase"} if family == "snowflake" else {"KQLDatabase", "Eventhouse"}
        if item.get("id") != source["item_id"] or item.get("type") not in allowed:
            raise ValueError("Shortcut source item does not match the reviewed source type: " + family)
        result[family] = {"id": item["id"], "type": item["type"], "table_paths": source["table_paths"]}
    return result


def shortcut_definitions(config):
    """Prepare internal shortcuts; raw RTI remains outside semantic Tables."""
    locations = table_locations(config)
    definitions = []
    for family, source in validate_shortcut_sources(config).items():
        if (source["workspace_id"], source["item_id"]) == (config["workspace_id"], config["engineering_lakehouse"]["id"]):
            raise ValueError("Shortcut sources cannot loop back to the target Lakehouse")
        for table, target_path in sorted(source["table_paths"].items()):
            path = "Tables/" + locations[table]["schema"] if family == "snowflake" else "Files/raw"
            definitions.append({"path": path, "name": table, "target": {"oneLake": {
                "workspaceId": source["workspace_id"], "itemId": source["item_id"], "path": target_path}}})
    return definitions


def _shortcut_parent_path(value):
    # Fabric projects the parent as /Tables/... or /Files/... on readback.
    # This equivalence does not apply to the external OneLake target path.
    return value.removeprefix("/") if isinstance(value, str) and not value.startswith("//") else value


def _shortcut_binding(value):
    target = value.get("target", {})
    if set(target) - {"type", "oneLake"} or target.get("type", "OneLake") != "OneLake" or "oneLake" not in target or value.get("transform"):
        raise ValueError("Expected an untransformed internal OneLake shortcut")
    return {"path": _shortcut_parent_path(value.get("path")), "name": value.get("name"), "target": {"oneLake": target["oneLake"]}}


def ensure_shortcuts(api, config, *, create_missing=False):
    """Idempotent, no-overwrite primitive; default is read-only verification."""
    desired = shortcut_definitions(config)
    shortcut_source_readback(api, config)
    prefix = f'/workspaces/{config["workspace_id"]}/items/{config["engineering_lakehouse"]["id"]}/shortcuts'
    existing = list_all(api, prefix)
    by_path = {}
    for item in existing:
        key = (_shortcut_parent_path(item.get("path")), item.get("name"))
        if key in by_path:
            raise ValueError("Duplicate shortcut path in target Lakehouse")
        by_path[key] = item
    # Preflight every collision before creating any missing shortcut.
    for wanted in desired:
        actual = by_path.get((wanted["path"], wanted["name"]))
        if actual is not None and _shortcut_binding(actual) != wanted:
            raise ValueError("Existing shortcut differs; refusing overwrite: " + wanted["name"])
        if actual is None and not create_missing:
            raise ValueError("Required shortcut is missing: " + wanted["name"])
    created = []
    for wanted in desired:
        if (wanted["path"], wanted["name"]) not in by_path:
            status, _, _ = call(api, "POST", prefix + "?shortcutConflictPolicy=Abort", wanted)
            if status != 201:
                raise RuntimeError("Shortcut creation was not confirmed; inspect before retrying")
            created.append(wanted["name"])
    observed = list_all(api, prefix) if created else existing
    for wanted in desired:
        matches = [item for item in observed if (_shortcut_parent_path(item.get("path")), item.get("name")) == (wanted["path"], wanted["name"])]
        if len(matches) != 1 or _shortcut_binding(matches[0]) != wanted:
            raise ValueError("Shortcut readback differs: " + wanted["name"])
    return {"status": "shortcut-bindings-verified", "shortcuts": desired, "created": created,
            "sourceContentsVerified": False, "oneLakeAvailabilityEnabledByThisCommand": False}


def prepare_single_lakehouse_config(config, shortcut_sources):
    """Offline migration primitive; no journal, state or live definition edits."""
    prepared = copy.deepcopy(config)
    prepared.pop("table_locations", None)
    prepared.pop("response_provenance", None)  # Must be explicitly rebound after verified publication.
    prepared.update(lakehouse_layout="single", shortcut_sources=copy.deepcopy(shortcut_sources),
                    engineering_destination_schema="dbo", snowflake_destination_schema="snowflake",
                    snowflake_landing_lakehouse_id=config["engineering_lakehouse"]["id"],
                    snowflake_landing_lakehouse=copy.deepcopy(config["engineering_lakehouse"]))
    for source in ("snowflake", "jira", "github"):
        prepared.pop(source + "_pipeline_id", None)
        prepared.pop(source + "_pipeline_name", None)
    validate_shortcut_sources(prepared)
    prepared["table_locations"] = table_locations(prepared)
    return prepared


def validate_runtime_shortcut_scope(config, reviewed, journal):
    """Reject edited runtime targets before the explicit CLI mutation stage."""
    spec = reviewed["spec"]
    workspace = journal.get("workspaceId") or (reviewed.get("workspace") or {}).get("id")
    if (lakehouse_layout(config) != "single" or lakehouse_layout(spec) != "single"
            or config.get("workspace_id") != workspace
            or config.get("engineering_lakehouse", {}).get("id") != journal.get("items", {}).get("engineering")
            or config.get("shortcut_sources") != spec.get("shortcut_sources")
            or config.get("snowflake_mirror") != spec.get("snowflake_mirror")
            or journal.get("specSha256") != reviewed["specSha256"]):
        raise ValueError("Runtime shortcut targets differ from the reviewed deployment and journal")
    table_locations(config)


def validate_saved(value):
    """Permit exactly the reviewed parameter expression, never a bearer value."""
    checked = copy.deepcopy(value)
    def visit(node):
        if isinstance(node, dict):
            if node.get("Authorization") == "@concat('Bearer ',pipeline().parameters.EraAccessToken)":
                del node["Authorization"]
            for child in node.values():
                visit(child)
        elif isinstance(node, list):
            for child in node:
                visit(child)
    visit(checked)
    reject_secrets(checked)


def safe_write(path, value):
    """Publish complete owner-only JSON without truncating the last checkpoint."""
    validate_saved(value)
    serialized = json.dumps(value, indent=2) + "\n"
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix="." + path.name + "-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(serialized)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        # Persist the directory entry where supported. A failure after replace
        # leaves the complete new checkpoint, never a partially written one.
        if os.name == "posix":
            directory = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                try:
                    os.fsync(directory)
                except OSError as error:
                    if error.errno not in {errno.EINVAL, errno.ENOTSUP}:
                        raise
            finally:
                os.close(directory)
    finally:
        Path(temporary).unlink(missing_ok=True)


def validate_spec(spec):
    reject_secrets(spec)
    guid(spec["tenant_id"])
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{2,50}", spec["name_prefix"]):
        raise ValueError("name_prefix must be 3-51 letters, digits or underscores")
    if not isinstance(spec.get("workspace_name"), str) or not 1 <= len(spec["workspace_name"]) <= 100:
        raise ValueError("An explicit workspace_name is required")
    if spec.get("workspace_id"):
        guid(spec["workspace_id"])
    else:
        guid(spec["capacity_id"])
    if lakehouse_layout(spec) == "dual":
        guid(spec["snowflake_connection_id"])
    validate_shortcut_sources(spec)
    guid(spec["jira_connection_id"])
    if spec.get("jira_auth_mode", "runtime-bearer") not in {"runtime-bearer", "connection"}:
        raise ValueError("jira_auth_mode must be runtime-bearer or connection")
    if spec.get("data_profile") != "bundled-demo":
        raise ValueError("Only the explicit bundled-demo profile is supported; do not label it production data")
    for key in ("snowflake_database", "snowflake_schema", "snowflake_warehouse"):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", spec[key]):
            raise ValueError("Invalid Snowflake identifier: " + key)
    configure_inputs(spec)
    return spec


def configure_inputs(spec):
    """Curated distribution excludes private snapshots; inputs may live externally."""
    global ONTOLOGY_TEMPLATE, AGENT_TEMPLATE, ENGINEERING_MANIFEST, ENGINEERING_SNAPSHOT
    paths = {}
    for key, default in DEFAULT_INPUTS.items():
        path = Path(spec.get(key, default)).expanduser()
        path = (ROOT / path).resolve() if not path.is_absolute() else path.resolve()
        if not path.exists():
            raise ValueError(f"Required reviewed input is absent: {key}. Supply its absolute path in the specification; customer snapshots are not bundled in the client distribution.")
        paths[key] = path
    ONTOLOGY_TEMPLATE, AGENT_TEMPLATE = paths["ontology_template_path"], paths["agent_template_path"]
    ENGINEERING_MANIFEST, ENGINEERING_SNAPSHOT = paths["engineering_manifest_path"], paths["engineering_snapshot_path"]
    for table in ("customer_accounts", "support_cases"):
        if not (ENGINEERING_SNAPSHOT / table / "_delta_log").is_dir():
            raise ValueError("Missing approved CRM Delta input: " + table)


def names(spec):
    return {key: spec["name_prefix"] + suffix for key, (_, suffix) in ITEMS.items()}


def unique_match(items, kind, name):
    matches = [item for item in items if item.get("type") == kind and item.get("displayName") == name]
    if len(matches) > 1:
        raise ValueError("Ambiguous existing item: " + name)
    return matches[0] if matches else None


def inventory(api, spec):
    validate_spec(spec)
    if spec.get("workspace_id"):
        workspace = call(api, "GET", "/workspaces/" + guid(spec["workspace_id"]))[2]
        if workspace["displayName"] != spec["workspace_name"]:
            raise ValueError("Workspace ID and name do not match")
    else:
        matches = [w for w in list_all(api, "/workspaces") if w["displayName"] == spec["workspace_name"]]
        if len(matches) > 1:
            raise ValueError("Workspace name is ambiguous; supply workspace_id")
        workspace = matches[0] if matches else None
    if workspace and not workspace.get("capacityId"):
        raise ValueError("The target workspace must be assigned to a supported Fabric capacity")
    if workspace and spec.get("capacity_id") and workspace["capacityId"] != spec["capacity_id"]:
        raise ValueError("Refusing to move an existing workspace to another capacity")
    items = list_all(api, f'/workspaces/{workspace["id"]}/items') if workspace else []
    found = {key: unique_match(items, kind, names(spec)[key]) for key, (kind, _) in deployment_items(spec).items()}
    return workspace, found


def template_hashes():
    return {"ontology": digest(read_parts(ONTOLOGY_TEMPLATE)), "agent": digest(read_parts(AGENT_TEMPLATE)),
            "engineeringManifest": hashlib.sha256(ENGINEERING_MANIFEST.read_bytes()).hexdigest(),
            "crmSnapshots": {p.relative_to(ENGINEERING_SNAPSHOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for table in ("customer_accounts", "support_cases") for p in sorted((ENGINEERING_SNAPSHOT / table).rglob("*"))
                if p.is_file() and p.suffix in {".json", ".parquet"}},
            **{name + "Pipeline": hashlib.sha256((ROOT / f"fabric/pipelines/{name}_pipeline.json").read_bytes()).hexdigest()
               for name in ("snowflake", "jira", "github")},
            "normalization": hashlib.sha256((ROOT / "scripts/fabric_normalize_engineering.py").read_bytes()).hexdigest()}


def plan(api, spec):
    workspace, found = inventory(api, spec)
    connections = {}
    required_connections = [("jira", "RestService")]
    if lakehouse_layout(spec) == "dual":
        required_connections.append(("snowflake", "Snowflake"))
    for source, expected_type in required_connections:
        connection = call(api, "GET", "/connections/" + spec[source + "_connection_id"])[2]
        if connection.get("connectionDetails", {}).get("type") != expected_type:
            raise ValueError("Unexpected connection type: " + source)
        connections[source] = {key: connection.get(key) for key in ("id", "displayName", "connectivityType")}
    return {"version": 1, "spec": spec, "specSha256": digest(spec), "templates": template_hashes(),
            "workspace": workspace, "items": found, "connections": connections,
            "actions": [{"name": names(spec)[key], "type": kind,
                         "action": "verify-existing" if found[key] else "create"}
                        for key, (kind, _) in deployment_items(spec).items()],
            "shortcutSources": shortcut_source_readback(api, spec),
            "dataProfile": "bundled-demo", "deletes": 0,
            "publicationRequires": "fresh independent Snowflake/Fabric verification and complete live table discovery",
            "notProvisioned": ["Fabric capacity", "Snowflake account or login credentials", "Jira source connection/credential", "a real GitHub connector (generation is explicitly synthetic)", "a live CRM connector (bundled CRM is a dated demo snapshot)"],
            "ingestionMode": "batch Jira/GitHub normalization; external Snowflake mirror shortcuts" if lakehouse_layout(spec) == "single" else "batch Jira/GitHub normalization and Snowflake Copy",
            "externalSourcePrerequisites": ["Existing six-table Snowflake mirror; this deployer creates no streams or grants", "OneLake availability must already expose any configured RTI shortcut targets"] if lakehouse_layout(spec) == "single" else [],
            "checkedAt": dt.datetime.now(dt.timezone.utc).isoformat()}


def check_plan(reviewed):
    spec = validate_spec(reviewed["spec"])
    if digest(spec) != reviewed["specSha256"] or template_hashes() != reviewed["templates"]:
        raise ValueError("Deployment specification or reviewed templates changed; generate a new plan")
    return spec


def checkpoint(path, journal):
    safe_write(path, journal)


def ensure_item(api, workspace_id, kind, name, expected_id, payload=None):
    current = unique_match(list_all(api, f"/workspaces/{workspace_id}/items"), kind, name)
    if current:
        if not expected_id or current["id"] != expected_id:
            raise ValueError("An unreviewed item appeared at the target name: " + name)
        return current, False
    if expected_id:
        raise ValueError("A reviewed or previously created item disappeared: " + name)
    body = {"type": kind, "displayName": name, "description": "Company Brain reference deployment. Demonstration data; see repository provenance."}
    body.update(payload or {})
    result = finish(api, call(api, "POST", f"/workspaces/{workspace_id}/items", body), result=True)
    if not result or not result.get("id"):
        raise RuntimeError("Creation did not return an item ID; inspect Fabric before rerunning")
    return result, True


def lakehouse_ready(api, workspace_id, item_id, deadline_seconds=300):
    deadline = time.monotonic() + deadline_seconds
    while True:
        item = call(api, "GET", f"/workspaces/{workspace_id}/lakehouses/{item_id}")[2]
        endpoint = item.get("properties", {}).get("sqlEndpointProperties", {})
        if endpoint.get("id") and endpoint.get("connectionString") and endpoint.get("provisioningStatus") == "Success":
            return item
        if time.monotonic() >= deadline:
            raise TimeoutError("Lakehouse SQL endpoint is still provisioning; resume without recreating it")
        time.sleep(5)


def preserve_publication_bindings(config, journal, previous, found):
    """A repeated create must not erase a later publication's runtime bindings."""
    if previous and previous.get("workspace_id") != config["workspace_id"]:
        raise ValueError("Existing runtime configuration belongs to another workspace")
    for key in ("ontology", "agent"):
        expected = journal["items"].get(key)
        if not expected:
            continue
        if (found.get(key) or {}).get("id") != expected:
            raise ValueError("Published item no longer matches the deployment journal: " + key)
        if previous.get(key + "_id") not in {None, expected}:
            raise ValueError("Runtime publication binding differs from the deployment journal: " + key)
        config[key + "_id"] = expected
    provenance = previous.get("response_provenance")
    if provenance:
        bindings = ("tenant_id", "workspace_id", "agent_id", "snowflake_landing_lakehouse_id")
        if any(not config.get(key) or provenance.get(key) != config[key] for key in bindings):
            raise ValueError("Runtime provenance is not bound to this deployment")
        config["response_provenance"] = copy.deepcopy(provenance)


def create(api, reviewed, output):
    spec = check_plan(reviewed)
    shortcut_source_readback(api, spec)
    output.mkdir(parents=True, exist_ok=True)
    path = output / "bootstrap-journal.json"
    journal = json.loads(path.read_text()) if path.exists() else {"specSha256": reviewed["specSha256"], "items": {}, "created": []}
    if journal["specSha256"] != reviewed["specSha256"]:
        raise ValueError("Journal belongs to another reviewed deployment")
    workspace, found = inventory(api, spec)
    expected_workspace = journal.get("workspaceId") or (reviewed["workspace"] or {}).get("id")
    if workspace and workspace["id"] != expected_workspace:
        raise ValueError("An unreviewed workspace appeared at the target name")
    if not workspace:
        if expected_workspace:
            raise ValueError("The reviewed workspace disappeared")
        workspace = finish(api, call(api, "POST", "/workspaces", {
            "displayName": spec["workspace_name"], "capacityId": guid(spec["capacity_id"]),
            "description": "Company Brain isolated reference deployment with explicitly simulated source data."}), result=True)
        journal["workspaceId"] = guid(workspace["id"])
        checkpoint(path, journal)
    ws = workspace["id"]
    config = copy.deepcopy(spec)
    config["workspace_id"] = ws
    config["agent_tool_name"] = "DataAgent_" + names(spec)["agent"]
    for key in ("eventhouse", "events"):
        expected = journal["items"].get(key) or (reviewed["items"][key] or {}).get("id")
        payload = {"creationPayload": {"databaseType": "ReadWrite", "parentEventhouseItemId": journal["items"]["eventhouse"]}} if key == "events" else None
        item, created = ensure_item(api, ws, ITEMS[key][0], names(spec)[key], expected, payload)
        journal["items"][key] = item["id"]
        if created:
            journal["created"].append(item["id"])
        checkpoint(path, journal)
    config["eventhouse_database"] = call(api, "GET", f'/workspaces/{ws}/kqlDatabases/{journal["items"]["events"]}')[2]
    config["eventhouse_id"] = journal["items"]["eventhouse"]
    for key in (("engineering",) if lakehouse_layout(config) == "single" else ("engineering", "landing")):
        expected = journal["items"].get(key) or (reviewed["items"][key] or {}).get("id")
        item, created = ensure_item(api, ws, "Lakehouse", names(spec)[key], expected,
                                    {"creationPayload": {"enableSchemas": True}})
        journal["items"][key] = item["id"]
        if created:
            journal["created"].append(item["id"])
        checkpoint(path, journal)
        item = lakehouse_ready(api, ws, item["id"])
        if key == "engineering":
            config["engineering_lakehouse"] = item
            # The new lakehouse is schema-enabled and the notebook writes dbo.
            # Carry that binding into independent OneLake reference validation.
            config["engineering_destination_schema"] = "dbo"
        else:
            config["snowflake_landing_lakehouse_id"] = item["id"]
            config["snowflake_landing_lakehouse"] = item
    pipeline = {"properties": {"activities": []}}
    if lakehouse_layout(config) == "single":
        config = prepare_single_lakehouse_config(config, spec["shortcut_sources"])
        safe_write(output / "shortcut-verification.json", ensure_shortcuts(api, config, create_missing=True))
    else:
        config["snowflake_pipeline_name"] = names(spec)["pipeline"]
        template = json.loads((ROOT / "fabric/pipelines/snowflake_pipeline.json").read_text())["properties"]["activities"][0]
        pipeline = build_pipeline(config, spec["snowflake_connection_id"], template)
        payload = encode_parts({"pipeline-content.json": json.dumps(pipeline)})
        expected = journal["items"].get("pipeline") or (reviewed["items"]["pipeline"] or {}).get("id")
        item, created = ensure_item(api, ws, "DataPipeline", names(spec)["pipeline"], expected, payload)
        if not created:
            actual = get_definition(api, config, item["id"])
            if json.loads(actual["pipeline-content.json"]) != pipeline:
                raise ValueError("Existing pipeline definition differs; refusing an unreviewed update")
        journal["items"]["pipeline"] = item["id"]
        if created:
            journal["created"].append(item["id"])
        checkpoint(path, journal)
        config["snowflake_pipeline_id"] = item["id"]
    for key, source in (("jira_pipeline", "jira"), ("github_pipeline", "github")):
        definition = ingestion_pipeline(config, source)
        # Keep the rendered source definitions for inspection. The combined
        # refresh embeds their activities and needs no standalone pipeline IDs.
        if key not in deployment_items(config):
            safe_write(output / (source + "-pipeline.json"), definition)
            continue
        expected = journal["items"].get(key) or (reviewed["items"][key] or {}).get("id")
        item, created = ensure_item(api, ws, "DataPipeline", names(spec)[key], expected,
                                    encode_parts({"pipeline-content.json": json.dumps(definition)}))
        journal["items"][key] = item["id"]
        if created:
            journal["created"].append(item["id"])
        elif json.loads(get_definition(api, config, item["id"])["pipeline-content.json"]) != definition:
            raise ValueError("Existing ingestion pipeline differs; refusing an unreviewed update")
        checkpoint(path, journal)
        config[key + "_id"] = item["id"]
        safe_write(output / (source + "-pipeline.json"), definition)
    expected = journal["items"].get("normalization") or (reviewed["items"]["normalization"] or {}).get("id")
    notebook = normalization_notebook(config)
    payload = encode_parts({"notebook-content.ipynb": json.dumps(notebook)})
    payload["definition"]["format"] = "ipynb"
    item, created = ensure_item(api, ws, "Notebook", names(spec)["normalization"], expected, payload)
    journal["items"]["normalization"] = item["id"]
    if created:
        journal["created"].append(item["id"])
    checkpoint(path, journal)
    verify_notebook_definition(api, config, item["id"], notebook)
    config["normalization_notebook_id"] = item["id"]
    definition = refresh_pipeline(config, pipeline)
    expected = journal["items"].get("refresh") or (reviewed["items"]["refresh"] or {}).get("id")
    item, created = ensure_item(api, ws, "DataPipeline", names(spec)["refresh"], expected,
                               encode_parts({"pipeline-content.json": json.dumps(definition)}))
    if not created and json.loads(get_definition(api, config, item["id"])["pipeline-content.json"]) != definition:
        raise ValueError("Existing refresh pipeline differs; refusing an unreviewed update")
    journal["items"]["refresh"] = item["id"]
    if created:
        journal["created"].append(item["id"])
    checkpoint(path, journal)
    config["refresh_pipeline_id"] = item["id"]
    previous_path = output / "runtime-config.json"
    previous = json.loads(previous_path.read_text()) if previous_path.exists() else {}
    preserve_publication_bindings(config, journal, previous, found)
    safe_write(output / "refresh-pipeline.json", definition)
    safe_write(output / "normalization.ipynb", notebook)
    if lakehouse_layout(config) == "dual":
        safe_write(output / "snowflake-pipeline.json", pipeline)
    safe_write(output / "table-locations.json", table_locations(config))
    safe_write(output / "runtime-config.json", config)
    return {"status": "data-targets-created", "workspaceId": ws, "items": journal["items"],
            "next": "Stage approved demo CRM, initialize events, run batch refresh and independently verify all source tables before publish. Single layout requires a ready external Snowflake mirror; no streaming producer is created."}


def ingestion_pipeline(config, source):
    definition = json.loads((ROOT / f"fabric/pipelines/{source}_pipeline.json").read_text())
    def walk(value):
        if isinstance(value, dict):
            if value.get("type") == "KustoDatabase":
                value["typeProperties"].update(workspaceId=config["workspace_id"],
                    database=config["eventhouse_database"]["id"],
                    endpoint=config["eventhouse_database"]["properties"]["queryServiceUri"])
            if value.get("type") == "RestResource":
                value["externalReferences"]["connection"] = config["jira_connection_id"]
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)
    walk(definition)
    if source == "jira" and config.get("jira_auth_mode") == "connection":
        definition["properties"].pop("parameters", None)
        for activity in definition["properties"]["activities"]:
            activity["typeProperties"]["source"].pop("additionalHeaders", None)
    validate_saved(definition)
    return definition


def refresh_pipeline(config, snowflake):
    """All work runs in Fabric; no local process is needed after submission."""
    if lakehouse_layout(config) == "single" and snowflake["properties"]["activities"]:
        raise ValueError("Single layout cannot run Snowflake Copy into shortcut tables")
    jira, github = ingestion_pipeline(config, "jira"), ingestion_pipeline(config, "github")
    activities = copy.deepcopy(jira["properties"]["activities"])
    generated = copy.deepcopy(github["properties"]["activities"])
    generated[0]["dependsOn"] = [{"activity": a["name"], "dependencyConditions": ["Succeeded"]} for a in activities]
    activities += generated + copy.deepcopy(snowflake["properties"]["activities"])
    activities.append({"name": "NormalizeEngineering", "type": "TridentNotebook",
        "dependsOn": [{"activity": a["name"], "dependencyConditions": ["Succeeded"]}
                      for a in [generated[-1]] + snowflake["properties"]["activities"]],
        "policy": {"timeout": "0.01:00:00", "retry": 0, "secureInput": True, "secureOutput": True},
        "typeProperties": {"notebookId": config["normalization_notebook_id"], "workspaceId": config["workspace_id"]}})
    if len({a["name"] for a in activities}) != len(activities):
        raise ValueError("Refresh activity names are not unique")
    description = ("Reference batch refresh: Jira REST Copy to KQL, synthetic GitHub generation and normalization with staged demo CRM. Snowflake mirroring runs independently; this is not streaming ingestion."
                   if lakehouse_layout(config) == "single" else "Reference refresh: live Jira, synthetic GitHub generation, Snowflake copy, cloud normalization with staged demo CRM.")
    return {"properties": {"description": description,
        "concurrency": 1, "parameters": copy.deepcopy(jira["properties"].get("parameters", {})), "activities": activities}}


def normalization_notebook(config):
    notebook_config = {key: config[key] for key in ("workspace_id", "data_profile")}
    notebook_config.update(engineering_lakehouse_id=config["engineering_lakehouse"]["id"],
                          kql_database_id=config["eventhouse_database"]["id"],
                          kql_query_uri=config["eventhouse_database"]["properties"]["queryServiceUri"],
                          schemas={table: value["columns"] for table, value in json.loads(ENGINEERING_MANIFEST.read_text())["tables"].items()})
    source = "CONFIG = " + repr(notebook_config) + "\n" + (ROOT / "scripts/fabric_normalize_engineering.py").read_text()
    return {"nbformat": 4, "nbformat_minor": 5,
            "metadata": {"kernelspec": {"name": "synapse_pyspark", "display_name": "Synapse PySpark"},
                         "language_info": {"name": "python"},
                         "dependencies": {"lakehouse": {"default_lakehouse": config["engineering_lakehouse"]["id"],
                           "default_lakehouse_name": config["engineering_lakehouse"]["displayName"],
                           "default_lakehouse_workspace_id": config["workspace_id"]}}},
            "cells": [{"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                       "source": source.splitlines(keepends=True)}]}


def verify_notebook_definition(api, config, item_id, desired):
    path = f'/workspaces/{config["workspace_id"]}/notebooks/{guid(item_id)}/getDefinition?format=ipynb'
    saved = decode_parts(finish(api, call(api, "POST", path), result=True))
    notebooks = [json.loads(value) for name, value in saved.items() if name.endswith(".ipynb")]
    if len(notebooks) != 1:
        raise ValueError("Notebook readback did not return exactly one ipynb definition")
    actual = notebooks[0]
    code = lambda notebook: [(cell["cell_type"], "".join(cell["source"])) for cell in notebook["cells"]]
    if code(actual) != code(desired) or actual.get("metadata", {}).get("dependencies", {}).get("lakehouse") != desired["metadata"]["dependencies"]["lakehouse"]:
        raise ValueError("Notebook source or default lakehouse differs from the reviewed definition")
    return True


def update_normalization(api, config, output):
    """Update only our created notebook after exact previous-source readback."""
    journal = json.loads((output / "bootstrap-journal.json").read_text())
    item_id = guid(config["normalization_notebook_id"])
    if item_id not in journal["created"] or journal["items"].get("normalization") != item_id:
        raise ValueError("Normalization update requires a notebook created by this deployment")
    previous = json.loads((output / "normalization.ipynb").read_text())
    verify_notebook_definition(api, config, item_id, previous)
    desired = normalization_notebook(config)
    if desired != previous:
        body = encode_parts({"notebook-content.ipynb": json.dumps(desired)})
        body["definition"]["format"] = "ipynb"
        finish(api, call(api, "POST", f'/workspaces/{config["workspace_id"]}/notebooks/{item_id}/updateDefinition', body))
        verify_notebook_definition(api, config, item_id, desired)
        safe_write(output / "normalization.ipynb", desired)
    return {"status": "normalization-definition-verified", "notebookId": item_id}


def kql(api, config, query, management=False):
    endpoint = config["eventhouse_database"]["properties"]["queryServiceUri"].rstrip("/")
    # Rebind the allowlist only to the service-returned target Eventhouse URI.
    api.CONFIG["eventhouse_database"] = config["eventhouse_database"]
    result = api.request("POST", endpoint + "/v1/rest/" + ("mgmt" if management else "query"),
        {"db": config["eventhouse_database"]["id"], "csl": query}, resource="https://kusto.kusto.windows.net")[2]
    if result.get("Exceptions") or not result.get("Tables"):
        raise ValueError("Eventhouse query did not return complete data")
    table = result["Tables"][0]
    return [dict(zip([c["ColumnName"] for c in table["Columns"]], row)) for row in table["Rows"]]


def initialize_events(api, config):
    from github_setup import schemas
    contracts = {"JiraIssues": "id:string,key:string,self:string,fields:dynamic", **schemas}
    existing = {row["TableName"] for row in kql(api, config, ".show tables", True)}
    created = []
    for name, columns in contracts.items():
        expected = dict(pair.strip().split(":") for pair in columns.split(","))
        if name not in existing:
            kql(api, config, f".create table {name} ({columns})", True)
            created.append(name)
        result = kql(api, config, f".show table {name} schema as json", True)
        actual = {column["Name"]: column["CslType"] for column in json.loads(result[0]["Schema"])["OrderedColumns"]}
        if actual != expected:
            raise ValueError("Existing Eventhouse schema differs; no alteration performed: " + name)
    return {"status": "schemas-verified", "created": created, "tables": sorted(contracts)}


def read_runtime_jira_credential(api, config, source_workspace_id, source_pipeline_id):
    """Explicit legacy handoff only: read in memory, never update/export source."""
    try:
        source = {"workspace_id": guid(source_workspace_id)}
        parts = get_definition(api, source, guid(source_pipeline_id))
        definition = json.loads(parts["pipeline-content.json"])
        parameter = definition["properties"]["parameters"]["EraAccessToken"]
        credential = parameter.get("defaultValue")
        activities = definition["properties"]["activities"]
        connection_ids = {a.get("typeProperties", {}).get("source", {}).get("datasetSettings", {}).get("externalReferences", {}).get("connection") for a in activities}
        if (str(parameter.get("type", "")).lower() != "securestring" or not isinstance(credential, str)
            or len(credential) < 20 or any(c in credential for c in "\r\n")
            or config["jira_connection_id"] not in connection_ids):
            raise ValueError("Unexpected credential source contract")
        return credential
    except Exception:
        # Definition/driver errors can reflect secret defaults. No raw error chaining.
        raise RuntimeError("Could not read the explicitly selected Jira runtime credential; check source access and connection binding") from None


def start_refresh(api, config, output, credential_source=None):
    """One submission only. Repeated calls return the saved job rather than rerun."""
    path = output / "refresh-job.json"
    if path.exists():
        return refresh_status(api, config, output)
    item_id = guid(config["refresh_pipeline_id"])
    actual = get_definition(api, config, item_id)
    expected = json.loads((output / "refresh-pipeline.json").read_text())
    if json.loads(actual["pipeline-content.json"]) != expected:
        raise ValueError("Refresh definition changed after deployment; review before execution")
    verify_notebook_definition(api, config, config["normalization_notebook_id"], normalization_notebook(config))
    prefix = f'/workspaces/{config["workspace_id"]}/items/{item_id}'
    jobs = list_all(api, prefix + "/jobs/instances")
    if any(job.get("status") not in {"Completed", "Failed", "Cancelled", "Deduped"} for job in jobs):
        raise ValueError("An existing refresh job is active; inspect its handle before another submission")
    body = {}
    if config.get("jira_auth_mode", "runtime-bearer") == "runtime-bearer":
        credential = (read_runtime_jira_credential(api, config, *credential_source)
                      if credential_source else os.environ.get("ERA_ACCESS_TOKEN", ""))
        if not credential or len(credential) < 20 or any(c in credential for c in "\r\n"):
            raise ValueError("ERA_ACCESS_TOKEN is required in process memory for this Jira source")
        # Data Factory's documented execution-data contract differs from the
        # generic scheduler's not-yet-supported top-level parameters list.
        body = {"executionData": {"parameters": {"EraAccessToken": credential}}}
    # SecureString is defined on the pipeline. Runtime value is never journaled.
    status, headers, _ = call(api, "POST", prefix + "/jobs/Pipeline/instances", body)
    location = next((value for key, value in headers.items() if key.lower() == "location"), "")
    parsed = urllib.parse.urlsplit(location)
    expected = f'/v1{prefix}/jobs/instances/'
    if status != 202 or parsed.hostname != "api.fabric.microsoft.com" or not parsed.path.startswith(expected):
        raise RuntimeError("Submission did not return a concrete job handle; inspect Fabric before any retry")
    record = {"jobId": guid(parsed.path.rsplit("/", 1)[-1]), "itemId": item_id,
              "workspaceId": config["workspace_id"], "status": "Submitted",
              "submittedAt": dt.datetime.now(dt.timezone.utc).isoformat()}
    safe_write(path, record)  # Capture immediately, before polling or other API work.
    return record


def refresh_status(api, config, output):
    path = output / "refresh-job.json"
    record = json.loads(path.read_text())
    if record["workspaceId"] != config["workspace_id"] or record["itemId"] != config["refresh_pipeline_id"]:
        raise ValueError("Job handle belongs to another deployment")
    result = call(api, "GET", f'/workspaces/{record["workspaceId"]}/items/{record["itemId"]}/jobs/instances/{guid(record["jobId"])}')[2]
    # Failure text can echo runtime source credentials. Persist status/codes only.
    record.update({key: result.get(key) for key in ("status", "startTimeUtc", "endTimeUtc")})
    record["failureCode"] = (result.get("failureReason") or {}).get("errorCode")
    safe_write(path, record)
    return record


def verify_engineering(api, config, output):
    """Compare every live Delta row with freshly queried Eventhouse + staged CRM."""
    from deltalake import DeltaTable
    from fabric_normalize_engineering import JIRA_QUERY, normalized_tables
    from snowflake_fabric import read_onelake_table
    job = refresh_status(api, config, output)
    if job["status"] != "Completed":
        raise ValueError("The cloud refresh job has not completed successfully")
    snapshot = ENGINEERING_SNAPSHOT
    github = {table: kql(api, config, source) for table, source in (("repositories", "GitHubRepositories"), ("pull_requests", "GitHubPullRequests"), ("commits", "GitHubCommits"))}
    expected, quality = normalized_tables(kql(api, config, JIRA_QUERY), github,
        DeltaTable(str(snapshot / "customer_accounts")).to_pyarrow_table().to_pylist(),
        DeltaTable(str(snapshot / "support_cases")).to_pyarrow_table().to_pylist())
    contract = json.loads(ENGINEERING_MANIFEST.read_text())["tables"]
    token = api.token("https://storage.azure.com/")
    def row_hash(rows):
        return hashlib.sha256("\n".join(sorted(json.dumps(row, sort_keys=True, default=str, separators=(",", ":")) for row in rows)).encode()).hexdigest()
    checks = {}
    for table, rows in expected.items():
        actual = read_onelake_table(api, config, config["engineering_lakehouse"]["id"], table, "dbo", storage_token=token)
        types = {"string": "string", "bool": "boolean", "int64": "long", "double": "double"}
        wanted = {name: types[kind] for name, kind in contract[table]["columns"]}
        if {column["columnName"]: column["dataType"] for column in actual["schema"]} != wanted:
            raise ValueError("Engineering physical schema mismatch: " + table)
        expected_hash, actual_hash = row_hash(rows), row_hash(actual["rows"])
        if expected_hash != actual_hash or len(rows) != len(actual["rows"]):
            raise ValueError("Engineering rows differ from current upstream sources: " + table)
        checks[table] = {"rows": len(rows), "sha256": actual_hash, "deltaVersion": actual["deltaVersion"]}
    result = {"status": "passed", "workspaceId": config["workspace_id"], "lakehouseId": config["engineering_lakehouse"]["id"],
        "verifiedAt": dt.datetime.now(dt.timezone.utc).isoformat(), "sourceTargetMatch": True,
        "physicalSchemasVerified": True, "cloudJobId": job["jobId"], "tables": checks, "quality": quality}
    safe_write(output / "engineering-verification.json", result)
    return result


def validate_engineering_gate(report, config):
    fresh = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(report["verifiedAt"])
    tables = set(json.loads(ENGINEERING_MANIFEST.read_text())["tables"])
    if (report.get("status") != "passed" or report.get("sourceTargetMatch") is not True
        or report.get("physicalSchemasVerified") is not True or fresh.total_seconds() < 0 or fresh > dt.timedelta(hours=24)
        or report.get("workspaceId") != config["workspace_id"] or report.get("lakehouseId") != config["engineering_lakehouse"]["id"]
        or set(report.get("tables", {})) != tables):
        raise ValueError("A fresh complete engineering source/target verification is required")


def upload_engineering(api, config):
    """Immutable PUT + full GET hash check. A conflicting existing blob is fatal."""
    manifest = json.loads(ENGINEERING_MANIFEST.read_text())
    source = ENGINEERING_SNAPSHOT
    lakehouse = config["engineering_lakehouse"]
    prefix = "Files/bootstrap/engineering/"
    endpoint = f'https://onelake.blob.fabric.microsoft.com/{guid(config["workspace_id"])}/{guid(lakehouse["id"])}/{prefix}'
    auth = {"Authorization": "Bearer " + api.token("https://storage.azure.com/"), "x-ms-version": "2023-11-03"}
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    opener = urllib.request.build_opener(NoRedirect)
    records = []
    marker_url = endpoint.split("Files/bootstrap/engineering/")[0] + "Files/bootstrap/deployment.json"
    marker = json.dumps({"workspaceId": config["workspace_id"], "lakehouseId": lakehouse["id"], "profile": "bundled-demo"}, sort_keys=True).encode()
    try:
        with opener.open(urllib.request.Request(marker_url, data=marker, headers={**auth, "x-ms-blob-type": "BlockBlob", "If-None-Match": "*", "Content-Type": "application/json"}, method="PUT"), timeout=60):
            pass
    except urllib.error.HTTPError as exc:
        if exc.code != 412:
            raise RuntimeError(f"Deployment marker failed with HTTP {exc.code}") from None
    with opener.open(urllib.request.Request(marker_url, headers=auth), timeout=60) as response:
        if response.read() != marker:
            raise ValueError("The lakehouse has a different deployment marker")
    for table in ("customer_accounts", "support_cases"):
        directory = source / table
        parquet = sorted(directory.rglob("*.parquet"))
        logs = sorted((directory / "_delta_log").glob("*.json"))
        if not parquet or not logs:
            raise ValueError("Missing committed Delta snapshot: " + table)
        for file in parquet + logs:  # commit logs follow all referenced data files
            relative = file.relative_to(source).as_posix()
            blob = file.read_bytes()
            url = endpoint + urllib.parse.quote(relative, safe="/")
            headers = {**auth, "x-ms-blob-type": "BlockBlob", "If-None-Match": "*", "Content-Type": "application/octet-stream"}
            try:
                with opener.open(urllib.request.Request(url, data=blob, headers=headers, method="PUT"), timeout=120) as response:
                    status = response.status
            except urllib.error.HTTPError as exc:
                if exc.code != 412:
                    raise RuntimeError(f"OneLake upload failed with HTTP {exc.code}") from None
                status = 412
            with opener.open(urllib.request.Request(url, headers=auth), timeout=120) as response:
                uploaded = response.read()
            if hashlib.sha256(uploaded).digest() != hashlib.sha256(blob).digest():
                raise ValueError("Existing OneLake content differs; no overwrite allowed: " + relative)
            records.append({"path": prefix + relative, "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest(), "status": status})
    return {"status": "verified", "dataProfile": "bundled-demo", "tables": 2, "files": records,
            "verifiedAt": dt.datetime.now(dt.timezone.utc).isoformat(), "workspaceId": config["workspace_id"], "lakehouseId": lakehouse["id"]}


def rebind_ontology(config, ontology_name):
    parts = read_parts(ONTOLOGY_TEMPLATE)
    locations = table_locations(config)
    if {Path(path).stem for path in parts if path.startswith("tables/")} != set(locations):
        raise ValueError("Ontology table template differs from the 17-table location contract")
    single = lakehouse_layout(config) == "single"
    for path, text in list(parts.items()):
        if path == ".platform":
            platform = json.loads(text)
            platform["metadata"]["displayName"] = ontology_name
            platform["config"]["logicalId"] = str(uuid.uuid5(uuid.UUID(config["workspace_id"]), ontology_name))
            parts[path] = json.dumps(platform)
        elif path == "expressions.tmdl":
            if single:
                text, count = re.subn(r'(?ms)^expression SnowflakeDirectLakeSource = .*?(?=^expression |\Z)', "", text)
                if count != 1:
                    raise ValueError("Expected exactly one Snowflake source expression to consolidate")
            sources = [("DirectLakeSource", config["engineering_lakehouse"]["id"])]
            if not single:
                sources.append(("SnowflakeDirectLakeSource", config["snowflake_landing_lakehouse_id"]))
            for source_name, lakehouse_id in sources:
                pattern = rf'(expression {source_name} = .*?AzureStorage.DataLake\(")[^"]+(".*)'
                text, count = re.subn(pattern, lambda match: match[1] + f'https://onelake.dfs.fabric.microsoft.com/{config["workspace_id"]}/{lakehouse_id}' + match[2], text)
                if count != 1:
                    raise ValueError("Expected exactly one ontology source expression: " + source_name)
            parts[path] = text
        elif path.startswith("tables/"):
            location = locations[Path(path).stem]
            lakehouse = config["engineering_lakehouse"] if location["item_id"] == config["engineering_lakehouse"]["id"] else config["snowflake_landing_lakehouse"]
            expression = "SnowflakeDirectLakeSource" if not single and location["source_system"] == "snowflake" else "DirectLakeSource"
            for field, value in (("entityName", location["table"]), ("schemaName", location["schema"] or "dbo"), ("expressionSource", expression)):
                text, count = re.subn(rf'(?m)^(\s*{field}: ).*$', lambda match: match[1] + value, text)
                if count != 1:
                    raise ValueError("Expected exactly one table source field: " + field)
            endpoint = lakehouse["properties"]["sqlEndpointProperties"]
            values = {"ONT_WorkspaceId": config["workspace_id"], "ONT_WorkspaceName": config["workspace_name"],
                      "ONT_ItemId": lakehouse["id"], "ONT_ItemName": lakehouse["displayName"],
                      "ONT_SqlEndpoint": endpoint["connectionString"], "ONT_SqlDatabase": lakehouse["displayName"],
                      "ONT_SqlEndpointItemId": endpoint["id"]}
            for name, value in values.items():
                if "\n" in value or "\r" in value:
                    raise ValueError("Unsafe source annotation")
                text, count = re.subn(rf'(?m)^(\s*annotation {name} = ).*$', lambda match: match[1] + value, text)
                if count > 1:
                    raise ValueError("Missing or duplicate ontology source annotation: " + name)
            parts[path] = text
    return parts


def agent_seed(config, ontology_name, agent_name):
    """Reuse reviewed instructions, never another lakehouse's schema-element IDs."""
    template = read_parts(AGENT_TEMPLATE)
    parts = {key: value for key, value in template.items() if key in {".platform", "Files/Config/data_agent.json", DRAFT + "stage_config.json"}}
    platform = json.loads(parts[".platform"])
    platform["metadata"]["displayName"] = agent_name
    platform["config"]["logicalId"] = str(uuid.uuid5(uuid.UUID(config["workspace_id"]), agent_name))
    parts[".platform"] = json.dumps(platform)
    replacements = {"ArvelisEngineeringOntology": ontology_name,
                    "ArvelisEngineeringData": config["engineering_lakehouse"]["displayName"],
                    "ArvelisSnowflakeLanding": config["snowflake_landing_lakehouse"]["displayName"]}
    stage = json.loads(parts[DRAFT + "stage_config.json"])
    for old, new in replacements.items():
        stage["aiInstructions"] = stage["aiInstructions"].replace(old, new)
    parts[DRAFT + "stage_config.json"] = json.dumps(stage)
    single = lakehouse_layout(config) == "single"
    if single:
        from repair_company_brain_joins import unified_source_instructions
        stage["aiInstructions"] += ("\nThe underlying tables are mounted in ONE Lakehouse. Engineering tables use dbo; Snowflake tables use snowflake. "
                                    "These are distinct provenance families in the same datasource, not separate Lakehouses. Query only the 17 selected semantic tables; raw RTI shortcuts are not evidence tables.")
        parts[DRAFT + "stage_config.json"] = json.dumps(stage)
    for old_name, lakehouse in (("ArvelisEngineeringData", config["engineering_lakehouse"]),
                                ("ArvelisSnowflakeLanding", config["snowflake_landing_lakehouse"])):
        if single and old_name == "ArvelisSnowflakeLanding":
            continue
        source = json.loads(template[DRAFT + f"lakehouse-tables-{old_name}/datasource.json"])
        source.update(artifactId=lakehouse["id"], workspaceId=config["workspace_id"], displayName=lakehouse["displayName"], elements=[])
        for old, new in replacements.items():
            source["dataSourceInstructions"] = source.get("dataSourceInstructions", "").replace(old, new)
        if single:
            source["dataSourceInstructions"] = unified_source_instructions(config)
        parts[DRAFT + f'lakehouse-tables-{lakehouse["displayName"]}/datasource.json'] = json.dumps(source)
    context = json.loads(template[DRAFT + "ontologies/ArvelisEngineeringOntology/ontology.json"])
    context.update(artifactId=config["ontology_id"], workspaceId=config["workspace_id"], displayName=ontology_name)
    parts[DRAFT + f"ontologies/{ontology_name}/ontology.json"] = json.dumps(context)
    return parts


def refresh_sql_metadata(api, config, lakehouse, wanted, schema="dbo"):
    """Synchronize the exact source tables before the agent caches its schema.

    Fabric can cache an empty schema when an agent is created before the SQL
    endpoint finishes its first sync. Never drop/recreate SQL tables to fix it.
    https://learn.microsoft.com/rest/api/fabric/sqlendpoint/items/refresh-sql-endpoint-metadata
    """
    endpoint_id = lakehouse["properties"]["sqlEndpointProperties"]["id"]
    path = f'/workspaces/{config["workspace_id"]}/sqlEndpoints/{endpoint_id}/refreshMetadata'
    result = finish(api, call(api, "POST", path, {
        "recreateTables": False,
        "tables": [{"schema": schema, "tableNames": sorted(wanted)}],
    }), result=True)
    expected = {schema + "." + name for name in wanted}
    statuses = {}
    for table in result.get("value", []):
        name = table["tableName"]
        # Non-schema lakehouses report bare names, but resolve only under dbo.
        qualified = name if "." in name else "dbo." + name
        if qualified in statuses or qualified not in expected:
            raise ValueError("Unexpected or duplicate SQL refresh table: " + name)
        if table.get("status") not in {"Success", "NotRun"} or not table.get("lastSuccessfulSyncDateTime"):
            raise ValueError("SQL endpoint table has not synchronized: " + name)
        statuses[qualified] = {key: table[key] for key in ("status", "lastSuccessfulSyncDateTime")}
    if set(statuses) != expected:
        raise ValueError("SQL endpoint refresh did not confirm all reviewed source tables")
    return {"lakehouseId": lakehouse["id"], "sqlEndpointId": endpoint_id, "tables": statuses}


def select_tables(api, config, lakehouse_id, wanted, schema_name="dbo", physical_schemas=None):
    prefix = f'/workspaces/{config["workspace_id"]}/dataAgents/{config["agent_id"]}/staging/datasources'
    sources = [s for s in list_all(api, prefix) if s.get("lakehouseReference", {}).get("itemId") == lakehouse_id]
    if len(sources) != 1:
        raise RuntimeError("Fabric has not discovered exactly one configured lakehouse source")
    path = prefix + "/" + sources[0]["id"] + "/elements"
    pending, seen, found = [(None, None)], set(), {}
    while pending:
        parent, schema = pending.pop()
        url = path + ("?" + urllib.parse.urlencode({"rootId": parent}) if parent else "")
        for element in list_all(api, url):
            if element["id"] in seen:
                continue
            seen.add(element["id"])
            current_schema = element["displayName"] if element["type"] == "Schema" else schema
            allowed_schemas = {schema_name, None} if schema_name == "dbo" else {schema_name}
            if element["type"] == "Table" and current_schema in allowed_schemas:
                name = element["displayName"]
                if name not in wanted:
                    continue
                if name in found or element.get("state") != "Available":
                    raise ValueError("Duplicate or unavailable source table: " + name)
                children = list_all(api, path + "?" + urllib.parse.urlencode({"rootId": element["id"]}))
                columns = [column for column in children if column["type"] == "Column"]
                names_found = {column["displayName"] for column in columns}
                if len(names_found) != len(columns):
                    raise ValueError("Duplicate discovered source column: " + name)
                extra = names_found - set(wanted[name])
                metadata = []
                if extra == {"METADATA$ROW_ID"} and schema_name == "snowflake" and lakehouse_layout(config) == "single":
                    from snowflake_fabric import native_mirror_business_columns
                    observed = (physical_schemas or {}).get(name, [])
                    fields = {column["columnName"]: column for column in observed}
                    if (set(wanted[name]) != set(native_mirror_business_columns(config, name))
                            or len(fields) != len(observed) or set(fields) != names_found
                            or fields["METADATA$ROW_ID"].get("dataType") != "string"):
                        raise ValueError("Mirror metadata requires exact verified string-schema proof: " + name)
                    metadata = [column for column in columns if column["displayName"] == "METADATA$ROW_ID"]
                    columns = [column for column in columns if column["displayName"] != "METADATA$ROW_ID"]
                if {column["displayName"] for column in columns} != set(wanted[name]):
                    raise ValueError("Discovered source columns differ from the reviewed contract: " + name)
                for excluded in metadata:
                    if excluded.get("isSelected") is not False:
                        changed = call(api, "PATCH", path + "?" + urllib.parse.urlencode({"id": excluded["id"]}), {"isSelected": False})[2]
                        if changed.get("isSelected") is not False:
                            raise RuntimeError("Fabric did not deselect mirror metadata")
                for selected in [element] + columns:
                    if selected.get("isSelected") is not True:
                        changed = call(api, "PATCH", path + "?" + urllib.parse.urlencode({"id": selected["id"]}), {"isSelected": True})[2]
                        if changed.get("isSelected") is not True:
                            raise RuntimeError("Fabric did not confirm the source selection")
                found[name] = [column["displayName"] for column in columns]
            elif element.get("hasSubElements") and current_schema in {None, schema_name}:
                pending.append((element["id"], current_schema))
    if set(found) != set(wanted):
        missing = ", ".join(sorted(set(wanted) - set(found)))
        raise ValueError("Source tables are not discoverable: " + missing +
                         ". If SQL synchronization has completed, refresh this datasource in the Data Agent editor before retrying.")
    return found


def normalized_parts(parts):
    return {path: canonical_content(value) for path, value in parts.items() if path != ".platform"}


def publish(api, reviewed, output, verification):
    spec = check_plan(reviewed)
    config = json.loads((output / "runtime-config.json").read_text())
    journal_path = output / "bootstrap-journal.json"
    journal = json.loads(journal_path.read_text())
    if journal["specSha256"] != reviewed["specSha256"]:
        raise ValueError("Journal belongs to another deployment")
    validate_gate(verification, config)
    seed = json.loads((output / "engineering-upload.json").read_text())
    if seed.get("status") != "verified" or seed.get("workspaceId") != config["workspace_id"] or seed.get("lakehouseId") != config["engineering_lakehouse"]["id"]:
        raise ValueError("The target engineering snapshot has not been verified")
    validate_engineering_gate(json.loads((output / "engineering-verification.json").read_text()), config)
    engineering = json.loads(ENGINEERING_MANIFEST.read_text())["tables"]
    locations = table_locations(config)
    single = lakehouse_layout(config) == "single"
    if single:
        safe_write(output / "shortcut-verification.json", ensure_shortcuts(api, config))
    snowflake_schema = locations[SNOWFLAKE_TABLES[0]]["schema"]
    sql_refresh = [refresh_sql_metadata(api, config, config["engineering_lakehouse"], engineering),
                   refresh_sql_metadata(api, config, config["snowflake_landing_lakehouse"], verification["targetSchemas"], snowflake_schema)]
    safe_write(output / "sql-metadata-verification.json", {"sources": sql_refresh,
               "verifiedAt": dt.datetime.now(dt.timezone.utc).isoformat()})
    ontology = rebind_ontology(config, names(spec)["ontology"])
    expected = journal["items"].get("ontology") or (reviewed["items"]["ontology"] or {}).get("id")
    item, created = ensure_item(api, config["workspace_id"], "Ontology", names(spec)["ontology"], expected, encode_parts(ontology))
    journal["items"]["ontology"] = item["id"]
    if created:
        journal["created"].append(item["id"])
    checkpoint(journal_path, journal)
    config["ontology_id"] = item["id"]
    if normalized_parts(get_definition(api, config, item["id"])) != normalized_parts(ontology):
        raise ValueError("Ontology readback differs; no automatic overwrite is allowed")
    desired = agent_seed(config, names(spec)["ontology"], names(spec)["agent"])
    expected = journal["items"].get("agent") or (reviewed["items"]["agent"] or {}).get("id")
    item, created = ensure_item(api, config["workspace_id"], "DataAgent", names(spec)["agent"], expected, encode_parts(desired))
    journal["items"]["agent"] = item["id"]
    if created:
        journal["created"].append(item["id"])
    checkpoint(journal_path, journal)
    config["agent_id"] = item["id"]
    safe_write(output / "runtime-config.json", config)
    if not created and item["id"] not in journal["created"]:
        # An existing customer agent may contain unrelated drafts. Never publish it.
        return verify(api, config, verification)
    selected_engineering = select_tables(api, config, config["engineering_lakehouse"]["id"], {table: [c[0] for c in metadata["columns"]] for table, metadata in engineering.items()})
    selected_landing = select_tables(api, config, config["snowflake_landing_lakehouse_id"], {table: [c["columnName"] for c in columns] for table, columns in verification["targetSchemas"].items()}, snowflake_schema,
        {table: snapshot.get("physicalSchema", []) for table, snapshot in verification.get("deltaSnapshots", {}).items()})
    draft = get_definition(api, config, config["agent_id"])
    verify_source_selection(draft, config, verification)
    finish(api, call(api, "POST", f'/workspaces/{config["workspace_id"]}/dataAgents/{config["agent_id"]}/staging/publish', {"publishedDescription": "Company Brain reference deployment: dated enterprise snapshots and explicitly synthetic GitHub/Snowflake scenarios."}))
    result = verify(api, config, verification)
    result.update(selectedEngineering=selected_engineering, selectedSnowflake=selected_landing)
    config["response_provenance"] = {"profile": "arvelis-synthetic-snowflake-v1", "tenant_id": config["tenant_id"], "workspace_id": config["workspace_id"], "agent_id": config["agent_id"], "snowflake_landing_lakehouse_id": config["snowflake_landing_lakehouse_id"]}
    safe_write(output / "runtime-config.json", config)
    tfvars = fabric_adoption_inputs(config, journal, output)
    safe_write(output / "fabric.auto.tfvars.json", tfvars)
    safe_write(output / "publication-verification.json", result)
    return result


def fabric_adoption_inputs(config, journal, output):
    """Prepare import inputs only; never remove old Terraform ownership/state."""
    table_locations(config)
    validate_shortcut_sources(config)
    single = lakehouse_layout(config) == "single"
    tfvars = {"tenant_id": config["tenant_id"], "workspace_id": config["workspace_id"],
        "existing_engineering_lakehouse_id": config["engineering_lakehouse"]["id"], "engineering_lakehouse_name": names(config)["engineering"],
        "existing_landing_lakehouse_id": config["snowflake_landing_lakehouse_id"], "landing_lakehouse_name": names(config)["landing"],
        "existing_ontology_id": config["ontology_id"], "ontology_name": names(config)["ontology"],
        "existing_data_agent_id": config["agent_id"], "data_agent_name": names(config)["agent"],
        "existing_snowflake_pipeline_id": config.get("snowflake_pipeline_id"), "snowflake_pipeline_name": names(config)["pipeline"],
        "snowflake_pipeline_definition_path": str((output / "snowflake-pipeline.json").resolve()),
        "bootstrap_items": {key: {"id": journal["items"][key], "name": names(config)[key],
             **({"definition_path": str((output / filename).resolve())} if filename else {})}
             for key, filename in {"eventhouse": None, "events": None, "jira_pipeline": "jira-pipeline.json",
                 "github_pipeline": "github-pipeline.json", "refresh": "refresh-pipeline.json", "normalization": "normalization.ipynb"}.items()
             if key in deployment_items(config)}}
    if single:
        tfvars.update(manage_landing_lakehouse=False, manage_snowflake_pipeline=False,
                      existing_landing_lakehouse_id=None, existing_snowflake_pipeline_id=None)
        tfvars["onelake_shortcuts"] = {
            item["name"]: {"name": item["name"], "path": item["path"],
                "target_workspace_id": item["target"]["oneLake"]["workspaceId"],
                "target_item_id": item["target"]["oneLake"]["itemId"],
                "target_path": item["target"]["oneLake"]["path"]}
            for item in shortcut_definitions(config)}
        if config.get("snowflake_mirror") is not None:
            mirror = config["snowflake_mirror"]
            source = config["shortcut_sources"]["snowflake"]
            if (set(mirror) != {"id", "name", "definition_path"} or mirror["id"] != source["item_id"]
                    or source["workspace_id"] != config["workspace_id"]):
                raise ValueError("Mirror adoption must match the reviewed source in this workspace")
            tfvars["snowflake_mirror"] = copy.deepcopy(mirror)
    return tfvars


def verify(api, config, verification):
    validate_gate(verification, config)
    ontology = get_definition(api, config, config["ontology_id"])
    agent = get_definition(api, config, config["agent_id"])
    entities = {Path(path).stem for path in ontology if path.startswith("entities/")}
    if len(entities) != 15:
        raise ValueError("Expected all 15 reference ontology entities")
    single = lakehouse_layout(config) == "single"
    if single:
        expected_ontology = rebind_ontology(config, names(config)["ontology"])
        bound_paths = [path for path in expected_ontology if path == "expressions.tmdl" or path.startswith("tables/")]
        if any(canonical_content(ontology.get(path, "")) != canonical_content(expected_ontology[path]) for path in bound_paths):
            raise ValueError("Published ontology table locations differ from the single-Lakehouse manifest")
    contexts = [json.loads(value) for path, value in agent.items() if path.startswith(PUBLISHED + "ontologies/")]
    if len(contexts) != 1 or contexts[0]["artifactId"] != config["ontology_id"] or contexts[0]["workspaceId"] != config["workspace_id"]:
        raise ValueError("Published agent has an incorrect ontology context")
    if {e["id"] for e in contexts[0]["elements"] if e.get("is_selected")} != entities:
        raise ValueError("Published agent is missing selected ontology entities")
    verify_source_selection(agent, config, verification, "published")
    expected_engineering = json.loads(ENGINEERING_MANIFEST.read_text())["tables"]
    engineering_sources = [json.loads(value) for path, value in agent.items()
                           if path.startswith(PUBLISHED + "lakehouse-tables-") and path.endswith("/datasource.json")
                           and json.loads(value).get("artifactId") == config["engineering_lakehouse"]["id"]]
    if len(engineering_sources) != 1:
        raise ValueError("Published engineering source is missing or duplicated")
    def flatten(elements):
        for element in elements:
            yield element
            yield from flatten(element.get("children", []))
    selected = {element["display_name"]: element for element in flatten(engineering_sources[0].get("elements", []))
                if element.get("is_selected") and element.get("type") == "lakehouse_tables.table"}
    if single:
        # verify_source_selection above has already required the exact schema-
        # qualified 17-table manifest, including absence of raw RTI selections.
        selected = {name: value for name, value in selected.items() if name in ENGINEERING_TABLES}
    if set(selected) != set(expected_engineering):
        raise ValueError("Published engineering table selection is incomplete")
    for table, element in selected.items():
        if {e["display_name"] for e in element.get("children", []) if e.get("is_selected")} != {c[0] for c in expected_engineering[table]["columns"]}:
            raise ValueError("Published engineering column selection is incomplete: " + table)
    published = {path[len(PUBLISHED):]: value for path, value in agent.items() if path.startswith(PUBLISHED)}
    draft = {path[len(DRAFT):]: value for path, value in agent.items() if path.startswith(DRAFT)}
    if normalized_parts(published) != normalized_parts(draft):
        raise ValueError("Agent has an unpublished draft")
    return {"status": "published-bindings-verified", "workspaceId": config["workspace_id"], "ontologyId": config["ontology_id"],
            "agentId": config["agent_id"], "ontologyEntities": sorted(entities), "ontologySha256": digest(ontology),
            "agentSha256": digest(agent), "verifiedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
            "businessQueryVerified": False, "next": "Run a combined question through the Fabric IQ MCP endpoint as a signed-in user; definition publication alone is not a business-data test."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "create", "seed-engineering", "initialize-events", "update-normalization", "start-refresh", "status", "verify-engineering", "create-shortcuts", "verify-shortcuts", "publish", "verify"))
    parser.add_argument("--spec", type=Path, help="Non-secret deployment specification; required for plan")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verification", type=Path, help="Fresh output of snowflake_fabric.py verify")
    parser.add_argument("--apply-reviewed-plan", action="store_true")
    parser.add_argument("--jira-credential-source-workspace-id", help="Explicit read-only legacy credential handoff, only for start-refresh")
    parser.add_argument("--jira-credential-source-pipeline-id", help="Existing authorized Jira pipeline with a SecureString default; never exported or altered")
    args = parser.parse_args(argv)
    credential_source = (args.jira_credential_source_workspace_id, args.jira_credential_source_pipeline_id)
    if any(credential_source) and (not all(credential_source) or args.command != "start-refresh"):
        parser.error("Both credential source IDs are required, and only supported by start-refresh")
    output = args.output.expanduser().resolve()
    spec_path = args.spec.expanduser().resolve() if args.spec else None
    verification_path = args.verification.expanduser().resolve() if args.verification else None
    if args.command == "plan":
        if not spec_path:
            parser.error("plan requires --spec")
        spec = validate_spec(json.loads(spec_path.read_text()))
        # Minimal config works before target item IDs exist. No Eventhouse needed.
        bootstrap_config = {**spec, "workspace_id": spec.get("workspace_id") or str(uuid.UUID(int=0))}
        output.mkdir(parents=True, exist_ok=True)
        safe_write(output / "bootstrap-auth-config.json", bootstrap_config)
        os.environ["ARVELIS_CONFIG"] = str(output / "bootstrap-auth-config.json")
    else:
        reviewed = json.loads((output / "plan.json").read_text())
        check_plan(reviewed)
        if args.command in {"create", "seed-engineering", "initialize-events", "update-normalization", "start-refresh", "create-shortcuts", "publish"} and not args.apply_reviewed_plan:
            parser.error("Mutation commands require --apply-reviewed-plan")
        os.environ["ARVELIS_CONFIG"] = str(output / ("runtime-config.json" if (output / "runtime-config.json").exists() else "bootstrap-auth-config.json"))
    import fabric_api as api
    if args.command == "plan":
        result = plan(api, spec)
        safe_write(output / "plan.json", result)
    elif args.command == "create":
        result = create(api, reviewed, output)
    elif args.command in {"create-shortcuts", "verify-shortcuts"}:
        config = json.loads((output / "runtime-config.json").read_text())
        journal = json.loads((output / "bootstrap-journal.json").read_text())
        validate_runtime_shortcut_scope(config, reviewed, journal)
        result = ensure_shortcuts(api, config, create_missing=args.command == "create-shortcuts")
        safe_write(output / "shortcut-verification.json", result)
    elif args.command == "seed-engineering":
        config = json.loads((output / "runtime-config.json").read_text())
        journal = json.loads((output / "bootstrap-journal.json").read_text())
        if config["engineering_lakehouse"]["id"] not in journal["created"]:
            raise ValueError("Seeding is allowed only for a lakehouse created by this deployment")
        result = upload_engineering(api, config)
        safe_write(output / "engineering-upload.json", result)
    elif args.command in {"initialize-events", "update-normalization", "start-refresh", "status", "verify-engineering"}:
        config = json.loads((output / "runtime-config.json").read_text())
        if args.command == "initialize-events":
            result = initialize_events(api, config)
        elif args.command == "start-refresh":
            result = start_refresh(api, config, output, credential_source if all(credential_source) else None)
        else:
            operation = {"update-normalization": update_normalization, "status": refresh_status, "verify-engineering": verify_engineering}[args.command]
            result = operation(api, config, output)
    else:
        if not verification_path:
            parser.error("publish and verify require --verification")
        report = json.loads(verification_path.read_text())
        result = publish(api, reviewed, output, report) if args.command == "publish" else verify(api, json.loads((output / "runtime-config.json").read_text()), report)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
