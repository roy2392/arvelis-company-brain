"""Read-only four-item retirement review after a verified consumer cutover.

Writes one immutable private plan; never DELETEs, changes Terraform state, or
changes prevent_destroy. Dependencies are checked in recognized structural
fields, source URIs and notebook code assignments, not historical prose. Scope
is the eight explicitly retained project items in the same isolated workspace.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
from pathlib import Path
import re

import deploy_fabric_solution as deploy
from cutover_single_lakehouse import now, scope, write_once
from extend_snowflake_ontology import call, digest, get_definition, list_all, validate_gate
from snowflake_fabric import guid

RETIRING = {
    "landing": ("snowflake_landing_lakehouse_id", "Lakehouse"),
    "snowflake_copy": ("snowflake_pipeline_id", "DataPipeline"),
    "jira_standalone": ("jira_pipeline_id", "DataPipeline"),
    "github_standalone": ("github_pipeline_id", "DataPipeline"),
}
ID_FIELDS = {"artifactid", "itemid", "lakehouseid", "default_lakehouse", "defaultlakehouseid",
             "pipelineid", "notebookid", "sourceitemid", "targetitemid", "databaseid", "objectid",
             "parentEventhouseItemId".lower()}
NAME_FIELDS = {"referencename", "lakehousename", "pipelinename"}


def dependency_key(name):
    return isinstance(name, str) and (name.lower() in ID_FIELDS | NAME_FIELDS
        or name.lower().endswith(("_lakehouse_id", "_pipeline_id", "_notebook_id")))


def scan_dependencies(document, targets, location="root"):
    """Return bounded structural references; never search generic description text."""
    hits = []
    ids = {value["id"]: key for key, value in targets.items()}
    names = {value["displayName"]: key for key, value in targets.items()}
    def check(value, path, *, named=False):
        if isinstance(value, str) and value in (names if named else ids):
            hits.append({"target": (names if named else ids)[value], "location": path, "kind": "name" if named else "id"})
    def uri(value, path):
        if not isinstance(value, str):return
        for match in re.findall(r'(?:https://onelake\.[^\s\"\']+|abfss://[^\s\"\']+)', value):
            segments = re.split(r"[/@?#]", match)
            for key, target in targets.items():
                if target["id"] in segments or target["displayName"] + ".Lakehouse" in segments:
                    hits.append({"target": key, "location": path, "kind": "onelake-uri"})
    def walk(value, path, parent=""):
        if isinstance(value, dict):
            for key, child in value.items():
                here = path + "/" + str(key)
                if dependency_key(key):
                    check(child, here, named=key.lower() in NAME_FIELDS)
                if key == "id" and parent.lower() in {"onelake", "lakehousereference", "pipelinereference", "artifactreference"}:
                    check(child, here)
                if key.lower() in {"url", "uri", "path", "connectionstring", "expression"}:
                    uri(child, here)
                walk(child, here, str(key))
        elif isinstance(value, list):
            for index, child in enumerate(value):walk(child, path + "/" + str(index), parent)
    walk(document, location)
    if isinstance(document, dict) and isinstance(document.get("cells"), list):
        for index, cell in enumerate(document["cells"]):
            if cell.get("cell_type") != "code":continue
            code = cell.get("source", "");code = "".join(code) if isinstance(code, list) else code
            # Fabric's language declaration is not Python syntax.
            code = "\n".join(line for line in code.splitlines() if not line.startswith("%%"))
            try:tree = ast.parse(code)
            except SyntaxError:
                if any(token in code for token in (*ids, *names)):
                    hits.append({"target": "manual-review", "location": f"{location}/cells/{index}", "kind": "unparsed-code-reference"})
                continue
            for node in ast.walk(tree):
                here = f"{location}/cells/{index}/line/{getattr(node, 'lineno', 0)}"
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
                    for target in node.targets:
                        if isinstance(target, ast.Name) and dependency_key(target.id):
                            check(node.value.value, here, named=target.id.lower() in NAME_FIELDS)
                if isinstance(node, ast.Dict):
                    for key, value in zip(node.keys, node.values):
                        if isinstance(key, ast.Constant) and dependency_key(key.value) and isinstance(value, ast.Constant):
                            check(value.value, here, named=key.value.lower() in NAME_FIELDS)
                if isinstance(node, ast.Call) and (
                        isinstance(node.func, ast.Attribute) and node.func.attr in {"load", "save", "parquet", "delta", "table", "sql"}
                        or isinstance(node.func, ast.Name) and node.func.id == "open"):
                    for argument in node.args:
                        if isinstance(argument, ast.Constant):uri(argument.value, here)
    return hits


def scan_parts(parts, targets, item):
    hits = []
    for path, text in parts.items():
        try:document = json.loads(text)
        except json.JSONDecodeError:
            # Recognized TMDL/M source expression only; descriptions and rules
            # are not physical dependencies even when they name old sources.
            if path.endswith(".tmdl"):
                for number, line in enumerate(text.splitlines(), 1):
                    if re.match(r"\s*expression \w+ =", line) or "AzureStorage.DataLake(" in line:
                        hits.extend(scan_dependencies({"expression": line}, targets, f"{item}/{path}/{number}"))
            continue
        hits.extend(scan_dependencies(document, targets, item + "/" + path))
    return hits


def retained_items(config):
    return {
        "engineering": (guid(config["engineering_lakehouse"]["id"]), "Lakehouse"),
        "eventhouse": (guid(config["eventhouse_id"]), "Eventhouse"),
        "events": (guid(config["eventhouse_database"]["id"]), "KQLDatabase"),
        "normalization": (guid(config["normalization_notebook_id"]), "Notebook"),
        "refresh": (guid(config["refresh_pipeline_id"]), "DataPipeline"),
        "ontology": (guid(config["ontology_id"]), "Ontology"),
        "agent": (guid(config["agent_id"]), "DataAgent"),
        "mirror": (guid(config["snowflake_mirror"]["id"]), "MirroredDatabase"),
    }


def prepare(api, legacy, candidate, cutover, verification, engineering):
    bound = scope(candidate)
    if legacy["workspace_id"] != bound["workspace_id"] or legacy["tenant_id"] != bound["tenant_id"]:
        raise ValueError("Legacy and candidate scopes differ")
    if (cutover.get("status") != "consumer-bindings-verified" or cutover.get("workspaceId") != bound["workspace_id"]
            or cutover.get("ontologyId") != bound["ontology_id"] or cutover.get("agentId") != bound["agent_id"]):
        raise ValueError("A successful cutover readback for these consumers is required")
    validate_gate(verification, candidate)
    deploy.validate_engineering_gate(engineering, candidate)
    deploy.ensure_shortcuts(api, candidate)
    deploy.verify(api, candidate, verification)
    retained = retained_items(candidate)
    if len({item for item, _ in retained.values()}) != 8:
        raise ValueError("Expected eight distinct retained authored items")
    retirement = {key: (guid(legacy[field]), kind) for key, (field, kind) in RETIRING.items()}
    if len({item for item, _ in retirement.values()}) != 4 or set(item for item, _ in retirement.values()) & set(item for item, _ in retained.values()):
        raise ValueError("Retirement IDs must be four distinct non-retained items")
    workspace = candidate["workspace_id"]
    inventory = list_all(api, f"/workspaces/{workspace}/items")
    by_id = {item["id"]: item for item in inventory}
    expected = {**retained, **{"retire_" + key: value for key, value in retirement.items()}}
    observed = {}
    for key, (item, kind) in expected.items():
        if item not in by_id or by_id[item].get("type") != kind:
            raise ValueError("Explicit expected item is missing or has changed type: " + key)
        observed[key] = {field: by_id[item][field] for field in ("id", "type", "displayName")}
    targets = {key: observed["retire_" + key] for key in retirement}
    backups = {}
    for key, (item, kind) in retirement.items():
        if kind == "DataPipeline":
            jobs = list_all(api, f"/workspaces/{workspace}/items/{item}/jobs/instances")
            if any(j.get("status") not in {"Completed", "Failed", "Cancelled", "Deduped"} for j in jobs):
                raise ValueError("Retirement candidate has an active/unknown job: " + key)
            backups[key] = {"definition": get_definition(api, candidate, item)}
        else:
            backups[key] = {"metadata": call(api, "GET", f"/workspaces/{workspace}/lakehouses/{item}")[2]}
    remaining, findings = {}, []
    for key, (item, kind) in retained.items():
        metadata = call(api, "GET", f"/workspaces/{workspace}/items/{item}")[2]
        remaining[key] = {"metadata": metadata}
        findings.extend(scan_dependencies(metadata, targets, key + "/metadata"))
        if kind in {"Ontology", "DataAgent", "Notebook", "DataPipeline", "MirroredDatabase"}:
            parts = get_definition(api, candidate, item)
            remaining[key]["definition"] = parts
            findings.extend(scan_parts(parts, targets, key))
        if kind == "Lakehouse":
            shortcuts = list_all(api, f"/workspaces/{workspace}/items/{item}/shortcuts")
            remaining[key]["shortcuts"] = shortcuts
            findings.extend(scan_dependencies(shortcuts, targets, key + "/shortcuts"))
    result = {"version": 1, "preparedAt": now(), "status": "blocked-dependency-review" if findings else "ready-for-explicit-retirement-review",
        "workspaceId": workspace, "scope": bound, "legacyConfigSha256": digest(legacy), "candidateConfigSha256": digest(candidate),
        "cutoverReceiptSha256": digest(cutover), "sourceVerificationSha256": digest(verification),
        "engineeringVerificationSha256": digest(engineering), "retirementCandidates": targets,
        "retirementBackups": backups, "retirementBackupHashes": {k: digest(v) for k, v in backups.items()},
        "retained": remaining, "retainedHashes": {k: digest(v) for k, v in remaining.items()},
        "dependencyFindings": findings, "sourceRowsCompared": verification["totalRows"],
        "semanticTables": 17, "retainedAuthoredItems": len(retained), "candidateCount": len(targets),
        "deleteRequestsMade": 0, "terraformStateChanged": False, "preventDestroyChanged": False,
        "preservedOtherWorkspaceItems": [{k: item[k] for k in ("id", "type", "displayName")}
            for item in inventory if item["id"] not in {value[0] for value in expected.values()}],
        "limits": ["Read-only review, not deletion authorization or a fresh business-answer test.",
            "Scans recognized structural references and source URIs in the eight explicit retained project items; not arbitrary program analysis or an external-consumer inventory.",
            "Free prose, descriptions, historical logs and semantic instructions are not interpreted as physical dependencies.",
            "Generated backing items, GraphModel and parent-owned SQL endpoints are not independent retirement targets."],
        "terraformNextStep": "After separately reviewed external deletion, refresh and plan with single-layout variables. Inspect provider 404 reconciliation; never remove state preemptively or disable prevent_destroy."}
    result["planSha256"] = digest(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("legacy-config", "candidate-config", "cutover-verification", "verification", "engineering-verification", "output"):
        parser.add_argument("--" + flag, required=True, type=Path)
    args = parser.parse_args()
    load = lambda p: json.loads(p.read_text())
    if args.output.exists():parser.error("Output already exists; choose a new immutable review path")
    os.environ["ARVELIS_CONFIG"] = str(args.candidate_config.resolve())
    import fabric_api as api
    result = prepare(api, load(args.legacy_config), load(args.candidate_config), load(args.cutover_verification),
                     load(args.verification), load(args.engineering_verification))
    write_once(args.output, result)
    print(json.dumps({key: result[key] for key in ("status", "planSha256", "candidateCount", "retainedAuthoredItems", "deleteRequestsMade")}))


if __name__ == "__main__":
    main()
