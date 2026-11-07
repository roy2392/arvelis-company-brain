"""Review and apply a single-Lakehouse consumer cutover; never delete resources.

capture is read-only against Fabric and writes an immutable full baseline.
plan is offline. apply requires its exact reviewed hash and fresh source gates.
Re-run apply to reconcile recorded progress; ambiguous submissions stop rather
than replaying blindly. No automatic rollback, data refresh or Azure rebind.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import time

import deploy_fabric_solution as deploy
from extend_snowflake_ontology import (
    call, canonical_content, digest, encode_parts, get_definition,
    list_all, validate_gate, verify_source_selection,
)
from repair_company_brain_joins import unified_source_instructions
from snowflake_fabric import guid
from table_locations import lakehouse_layout, table_locations

DRAFT, PUBLISHED = deploy.DRAFT, deploy.PUBLISHED
KINDS = {"ontology": ("ontology_id", "Ontology"), "agent": ("agent_id", "DataAgent"),
         "refresh": ("refresh_pipeline_id", "DataPipeline")}


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def scope(config):
    if lakehouse_layout(config) != "single":
        raise ValueError("Cutover requires an explicit single-Lakehouse candidate")
    table_locations(config)
    deploy.validate_shortcut_sources(config)
    result = {key: guid(config[key]) for key in ("tenant_id", "workspace_id", "ontology_id", "agent_id", "refresh_pipeline_id")}
    result["lakehouse_id"] = guid(config["engineering_lakehouse"]["id"])
    if len({result[key] for key in ("ontology_id", "agent_id", "refresh_pipeline_id", "lakehouse_id")}) != 4:
        raise ValueError("Consumer and Lakehouse identities must be distinct")
    return result


def write_once(path, value):
    """Exclusive private capture: a partial local failure never replaces a baseline."""
    deploy.validate_saved(value)
    blob = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(blob)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def capture(api, config, output):
    if output.exists():
        raise ValueError("Baseline already exists; use a new capture path")
    bound = scope(config)
    definitions, items = {}, {}
    for key, (field, kind) in KINDS.items():
        item = call(api, "GET", f'/workspaces/{config["workspace_id"]}/items/{config[field]}')[2]
        if item.get("id") != config[field] or item.get("type") != kind:
            raise ValueError("Existing consumer identity/type differs: " + key)
        items[key] = {k: item[k] for k in ("id", "type", "displayName")}
        definitions[key] = get_definition(api, config, config[field])
    baseline = {"version": 1, "capturedAt": now(), "scope": bound, "items": items,
                "definitions": definitions, "hashes": {k: digest(v) for k, v in definitions.items()}}
    write_once(output, baseline)
    return {"status": "captured-read-only", "baselineSha256": digest(baseline), "definitionHashes": baseline["hashes"]}


def ontology_candidate(config, original, name):
    rendered = deploy.rebind_ontology(config, name)
    if set(original) != set(rendered):
        raise ValueError("Ontology part inventory differs from the reviewed Generation 2 template")
    result = copy.deepcopy(original)
    strip_physical = lambda text: re.sub(r"(?m)^\s*(schemaName|expressionSource):[^\r\n]*", "", text.replace("\r\n", "\n")).strip()
    for path in original:
        if path.startswith("tables/"):
            if strip_physical(original[path]) != strip_physical(rendered[path]):
                raise ValueError("Ontology table semantics/IDs differ: " + path)
            result[path] = rendered[path]
        elif path == "expressions.tmdl":
            names = re.findall(r"(?m)^expression (\w+) =", original[path])
            if set(names) not in ({"DirectLakeSource", "SnowflakeDirectLakeSource"}, {"DirectLakeSource"}):
                raise ValueError("Unexpected ontology source expression")
            def source_shape(text):
                text = text.replace("\r\n", "\n")
                text = re.sub(r"(?ms)^expression SnowflakeDirectLakeSource = .*?(?=^expression |\Z)", "", text)
                return re.sub(r'AzureStorage.DataLake\("[^"]+"', 'AzureStorage.DataLake("<location>"', text).strip()
            if source_shape(original[path]) != source_shape(rendered[path]):
                raise ValueError("Retained ontology expression semantics/IDs differ")
            result[path] = rendered[path]
        elif path != ".platform" and canonical_content(original[path]) != canonical_content(rendered[path]):
            raise ValueError("Ontology semantic definitions differ; review separately: " + path)
    # Original semantic parts and .platform remain byte-for-byte untouched.
    return result


def agent_candidate(config, original, entities):
    if not definition_equal(original, published_from_draft(original)):
        raise ValueError("Existing agent has an unpublished draft; reconcile it before cutover")
    result = copy.deepcopy(original)
    sources = [(p, json.loads(v)) for p, v in original.items()
               if p.startswith(DRAFT) and p.endswith("/datasource.json")]
    if not 1 <= len(sources) <= 2 or any(s.get("type") != "lakehouse_tables" or s.get("workspaceId") != config["workspace_id"] for _, s in sources):
        raise ValueError("Expected only the existing one/two Lakehouse draft sources")
    retained = [(p, s) for p, s in sources if s.get("artifactId") == config["engineering_lakehouse"]["id"]]
    if len(retained) != 1:
        raise ValueError("The retained Lakehouse must already be a unique agent source")
    for path, source in sources:
        siblings = [p for p in result if p.startswith(path.rsplit("/", 1)[0] + "/")]
        if siblings != [path]:
            raise ValueError("Unexpected source-owned files; review before removal")
        del result[path]
    path, source = copy.deepcopy(retained[0])
    source.update(elements=[], dataSourceInstructions=unified_source_instructions(config))
    result[path] = json.dumps(source, indent=2) + "\n"
    contexts = [json.loads(v) for p, v in result.items() if p.startswith(DRAFT + "ontologies/")]
    if len(contexts) != 1 or contexts[0].get("artifactId") != config["ontology_id"] or contexts[0].get("workspaceId") != config["workspace_id"]:
        raise ValueError("Existing ontology context differs")
    if {e["id"] for e in contexts[0]["elements"] if e.get("is_selected")} != entities:
        raise ValueError("All fifteen existing ontology entities must be selected")
    stage_path = DRAFT + "stage_config.json"
    stage = json.loads(result[stage_path])
    marker = "[SINGLE_LAKEHOUSE_LOCATION_CONTRACT_V1]"
    if marker in stage.get("aiInstructions", ""):
        raise ValueError("A single-source stage contract already exists; capture/review its state separately")
    stage["aiInstructions"] = (stage.get("aiInstructions", "") + "\n\n" + marker + "\n" +
        "There is ONE mounted Lakehouse datasource. Use dbo for the eleven engineering/CRM tables and snowflake for the six mirrored Snowflake tables. "
        "References above to two mounted sources mean two logical provenance groups, not two physical Lakehouses. "
        "Raw Files shortcuts are not selected semantic tables. Preserve all source provenance and exact-key evidence rules.\n" +
        "[/SINGLE_LAKEHOUSE_LOCATION_CONTRACT_V1]")
    result[stage_path] = json.dumps(stage, indent=2) + "\n"
    return result


def refresh_candidate(config, original):
    desired = copy.deepcopy(original)
    document = json.loads(original["pipeline-content.json"])
    rendered = deploy.refresh_pipeline(config, {"properties": {"activities": []}})
    previous = {a["name"]: a for a in document["properties"]["activities"]}
    for activity in rendered["properties"]["activities"]:
        before = copy.deepcopy(previous.get(activity["name"], {})); after = copy.deepcopy(activity)
        before.pop("dependsOn", None); after.pop("dependsOn", None)
        if before != after:
            raise ValueError("Retained refresh activity differs beyond dependencies: " + activity["name"])
    document["properties"].update(rendered["properties"])
    desired["pipeline-content.json"] = json.dumps(document, indent=2) + "\n"
    return desired


def code_hashes():
    paths = [Path(__file__), Path(deploy.__file__), Path(deploy.ROOT / "scripts/extend_snowflake_ontology.py"),
             Path(deploy.ROOT / "scripts/table_locations.py"), Path(deploy.ROOT / "scripts/snowflake_fabric.py"),
             Path(deploy.ROOT / "scripts/repair_company_brain_joins.py"), deploy.ENGINEERING_MANIFEST,
             deploy.ROOT / "config/contracts/snowflake-schema.json", deploy.ROOT / "config/contracts/snowflake-row-counts.json"]
    paths.extend(p for p in deploy.ONTOLOGY_TEMPLATE.rglob("*") if p.is_file())
    return {p.resolve().relative_to(deploy.ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def plan(config, baseline, verification, engineering):
    bound = scope(config)
    if baseline.get("scope") != bound or baseline.get("hashes") != {k: digest(v) for k, v in baseline["definitions"].items()}:
        raise ValueError("Baseline scope or definition hashes differ")
    age = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(baseline["capturedAt"])
    if not dt.timedelta(0) <= age <= dt.timedelta(hours=24):
        raise ValueError("Capture a fresh baseline before planning")
    validate_gate(verification, config)
    deploy.validate_engineering_gate(engineering, config)
    old = baseline["definitions"]
    ontology = ontology_candidate(config, old["ontology"], baseline["items"]["ontology"]["displayName"])
    entities = {Path(p).stem for p in ontology if p.startswith("entities/")}
    if len(entities) != 15:
        raise ValueError("Expected the fifteen-entity model")
    desired = {"ontology": ontology, "agent": agent_candidate(config, old["agent"], entities),
               "refresh": refresh_candidate(config, old["refresh"])}
    result = {"version": 1, "createdAt": now(), "scope": bound, "configSha256": digest(config),
              "codeHashes": code_hashes(), "baseline": baseline, "baselineSha256": digest(baseline),
              "desired": desired, "desiredHashes": {k: digest(v) for k, v in desired.items()},
              "verification": verification, "engineeringVerification": engineering,
              "changedParts": {key: sorted(p for p in set(old[key]) | set(desired[key])
                  if old[key].get(p) != desired[key].get(p)) for key in KINDS},
              "deletes": 0, "submitsRefresh": False, "automaticRollback": False,
              "operatorNote": "Run in a quiet consumer window. Keep old data items until consumer validation and reviewed ownership reconciliation complete."}
    result["planSha256"] = digest(result)
    return result


PUBLISH_INFO = "Files/Config/publish_info.json"
PUBLISH_INFO_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/dataAgent/definition/publishInfo/1.0.0/schema.json"
PUBLISH_DESCRIPTION = "One Lakehouse with verified engineering tables and explicitly synthetic mirrored Snowflake scenarios."


def with_publish_description(parts, description=PUBLISH_DESCRIPTION):
    """Publishing records its description in publish_info.json; expect exactly that change."""
    result = dict(parts)
    info = json.loads(result.get(PUBLISH_INFO) or json.dumps({"$schema": PUBLISH_INFO_SCHEMA}))
    info["description"] = description
    result[PUBLISH_INFO] = json.dumps(info)
    return result


def published_from_draft(parts):
    result = {p: v for p, v in parts.items() if not p.startswith(PUBLISHED)}
    result.update({PUBLISHED + p[len(DRAFT):]: v for p, v in parts.items() if p.startswith(DRAFT)})
    return result


def agent_shape(parts, include_published=False):
    result = copy.deepcopy(parts)
    for path, text in result.items():
        if path.endswith("/datasource.json") and (path.startswith(DRAFT) or include_published):
            value = json.loads(text); value["elements"] = []
            result[path] = json.dumps(value)
    return deploy.normalized_parts(result)


def definition_equal(a, b):
    return deploy.normalized_parts(a) == deploy.normalized_parts(b)


def read_current(api, config):
    return {key: get_definition(api, config, config[field]) for key, (field, _) in KINDS.items()}


def guard_current(current, reviewed):
    old, wanted = reviewed["baseline"]["definitions"], reviewed["desired"]
    for key in ("ontology", "refresh"):
        if not any(definition_equal(current[key], candidate) for candidate in (old[key], wanted[key])):
            raise ValueError("Unreviewed live definition drift: " + key)
    # The publish description is the one field publication itself changes.
    agent = with_publish_description(current["agent"])
    wanted = dict(wanted, agent=with_publish_description(wanted["agent"]))
    old = dict(old, agent=with_publish_description(old["agent"]))
    published_matches_draft = definition_equal(agent, published_from_draft(agent))
    final_shape_matches = published_matches_draft and agent_shape(agent, True) == agent_shape(published_from_draft(wanted["agent"]), True)
    if not definition_equal(agent, old["agent"]) and agent_shape(agent) != agent_shape(wanted["agent"]) and not final_shape_matches:
        raise ValueError("Unreviewed agent definition drift outside discovered selections")


def save_journal(path, journal):
    journal["updatedAt"] = now()
    deploy.safe_write(path, journal)


def wait_operation(api, operation, retry_after=3, timeout=900):
    """Honor the service minimum and leave a journaled handle on timeout."""
    operation = guid(operation)
    deadline = time.monotonic() + timeout
    delay = int(retry_after)
    while True:
        wait = max(1, delay)
        if wait > deadline - time.monotonic():
            raise TimeoutError("Recorded Fabric operation is unresolved; resume its handle before another write")
        time.sleep(wait)
        if time.monotonic() >= deadline:
            raise TimeoutError("Recorded Fabric operation is unresolved; resume its handle before another write")
        status, headers, result = call(api, "GET", "/operations/" + operation)
        if status != 200:
            raise RuntimeError("Fabric operation status could not be read")
        if result.get("status") == "Succeeded":
            return
        if result.get("status") in {"Failed", "Cancelled"}:
            raise RuntimeError("Recorded Fabric operation ended unsuccessfully")
        if result.get("status") not in {"NotStarted", "Running", "InProgress"}:
            raise RuntimeError("Unknown Fabric operation state; inspect its recorded handle")
        delay = int({k.lower(): v for k, v in headers.items()}.get("retry-after", 3))


def mutate(api, path, body, step, journal, journal_path, already_done):
    """Persist intent + operation handle; never blindly replay an ambiguous POST."""
    entry = journal["steps"].get(step, {})
    if entry.get("operationId") and entry.get("status") != "done":
        wait_operation(api, entry["operationId"], entry.get("retryAfter", 3))
    elif entry.get("status") in {"submitting", "acknowledged"}:
        if not already_done():
            raise RuntimeError("Ambiguous prior submission; inspect its status before any replay: " + step)
    elif entry.get("status") == "done":
        if not already_done():
            raise ValueError("Completed step no longer matches readback: " + step)
        return
    elif already_done():
        pass
    else:
        journal["steps"][step] = {"status": "submitting"}; save_journal(journal_path, journal)
        response = call(api, "POST", path, body)
        status, headers, _ = response
        if status not in {200, 201, 202, 204}:
            raise RuntimeError("Mutation was not acknowledged: " + step)
        entry = {"status": "acknowledged"}
        if status == 202:
            h = {k.lower(): v for k, v in headers.items()}
            entry.update(operationId=guid(h["x-ms-operation-id"]), retryAfter=int(h.get("retry-after", 3)))
        journal["steps"][step] = entry; save_journal(journal_path, journal)
        if entry.get("operationId"):
            wait_operation(api, entry["operationId"], entry.get("retryAfter", 3))
    if not already_done():
        raise ValueError("Strict post-mutation readback differs: " + step)
    journal["steps"][step] = {"status": "done"}; save_journal(journal_path, journal)


def check_selected(parts, config, verification):
    verify_source_selection(parts, config, verification)
    contract = json.loads(deploy.ENGINEERING_MANIFEST.read_text())["tables"]
    def walk(elements):
        for item in elements:
            yield item
            yield from walk(item.get("children", []))
    source = next(json.loads(v) for p, v in parts.items() if p.startswith(DRAFT) and p.endswith("/datasource.json"))
    selected = {e["display_name"]: e for e in walk(source["elements"])
                if e.get("type") == "lakehouse_tables.table" and e.get("is_selected")}
    for table, metadata in contract.items():
        if {e["display_name"] for e in selected[table].get("children", []) if e.get("is_selected")} != {c[0] for c in metadata["columns"]}:
            raise ValueError("Engineering column selection differs: " + table)


def apply(api, config, reviewed, output, approved_hash):
    unhashed = {k: v for k, v in reviewed.items() if k != "planSha256"}
    if approved_hash != reviewed.get("planSha256") or digest(unhashed) != approved_hash:
        raise ValueError("The exact reviewed plan hash is required")
    if scope(config) != reviewed["scope"] or digest(config) != reviewed["configSha256"] or code_hashes() != reviewed["codeHashes"]:
        raise ValueError("Candidate configuration or implementation changed after review")
    validate_gate(reviewed["verification"], config)
    deploy.validate_engineering_gate(reviewed["engineeringVerification"], config)
    deploy.ensure_shortcuts(api, config)
    jobs = list_all(api, f'/workspaces/{config["workspace_id"]}/items/{config["refresh_pipeline_id"]}/jobs/instances')
    if any(j.get("status") not in {"Completed", "Failed", "Cancelled", "Deduped"} for j in jobs):
        raise ValueError("A refresh job is active or has an unknown state")
    current = read_current(api, config); guard_current(current, reviewed)
    output.mkdir(parents=True, exist_ok=True)
    path = output / "cutover-journal.json"
    journal = json.loads(path.read_text()) if path.exists() else {"planSha256": approved_hash, "steps": {}}
    if journal.get("planSha256") != approved_hash:
        raise ValueError("Recovery journal belongs to a different plan")
    if not path.exists():
        # Before the first mutation, all three live definitions must still be
        # the captured baseline. Partial progress is only accepted with a journal.
        if any(not definition_equal(current[k], reviewed["baseline"]["definitions"][k]) for k in KINDS):
            raise ValueError("Live definitions changed since capture; do not adopt unjournaled progress")
        save_journal(path, journal)
    try:
        prefix = f'/workspaces/{config["workspace_id"]}'
        for key in ("ontology", "refresh", "agent"):
            field = KINDS[key][0]; wanted = reviewed["desired"][key]
            def matches(key=key, field=field, wanted=wanted):
                actual = get_definition(api, config, config[field])
                return agent_shape(actual) == agent_shape(wanted) if key == "agent" else definition_equal(actual, wanted)
            # Agent selection/publication legitimately evolves its elements and
            # published stage after the draft update. Never reset that progress.
            if key == "agent" and journal["steps"].get("agent", {}).get("status") == "done":
                continue
            collection = "dataAgents" if key == "agent" else "items"
            mutate(api, prefix + f'/{collection}/{config[field]}/updateDefinition', encode_parts(wanted), key, journal, path, matches)
        agent = get_definition(api, config, config["agent_id"])
        selected_hash = journal.get("selectedAgentSha256")
        if selected_hash:
            if digest(agent) != selected_hash and not definition_equal(agent, with_publish_description(published_from_draft(journal["selectedAgent"]))):
                raise ValueError("Agent changed after verified selection")
        else:
            journal["steps"]["selection"] = {"status": "in-progress"}; save_journal(path, journal)
            engineering = json.loads(deploy.ENGINEERING_MANIFEST.read_text())["tables"]
            deploy.select_tables(api, config, config["engineering_lakehouse"]["id"],
                {t: [c[0] for c in m["columns"]] for t, m in engineering.items()}, "dbo")
            deploy.select_tables(api, config, config["engineering_lakehouse"]["id"],
                {t: [c["columnName"] for c in cs] for t, cs in reviewed["verification"]["targetSchemas"].items()}, "snowflake",
                {t: snapshot.get("physicalSchema", []) for t, snapshot in reviewed["verification"].get("deltaSnapshots", {}).items()})
            agent = get_definition(api, config, config["agent_id"])
            guard_current(read_current(api, config), reviewed)
            check_selected(agent, config, reviewed["verification"])
            journal.update(selectedAgent=agent, selectedAgentSha256=digest(agent))
            journal["steps"]["selection"] = {"status": "done"}; save_journal(path, journal)
        expected_published = with_publish_description(published_from_draft(journal["selectedAgent"]))
        mutate(api, prefix + f'/dataAgents/{config["agent_id"]}/staging/publish',
            {"publishedDescription": PUBLISH_DESCRIPTION},
            "publish", journal, path,
            lambda: definition_equal(get_definition(api, config, config["agent_id"]), expected_published))
        result = deploy.verify(api, config, reviewed["verification"])
        guard_current(read_current(api, config), reviewed)
        result.update(status="consumer-bindings-verified", planSha256=approved_hash,
                      businessQueryVerified=False, azureBindingUpdated=False, retiredItems=0)
        deploy.safe_write(output / "cutover-verification.json", result)
        journal["steps"]["verification"] = {"status": "done"}; save_journal(path, journal)
        return result
    except BaseException as exc:
        journal["lastFailure"] = {"type": type(exc).__name__, "at": now()}
        save_journal(path, journal)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("capture", "plan", "apply"))
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="Capture/plan JSON path, or apply journal directory")
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--verification", type=Path)
    parser.add_argument("--engineering-verification", type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--reviewed-plan-sha256")
    args = parser.parse_args()
    config = json.loads(args.config.read_text()); scope(config)
    if args.command == "plan":
        if not all((args.baseline, args.verification, args.engineering_verification)):
            parser.error("plan requires --baseline, --verification and --engineering-verification")
        reviewed = plan(config, json.loads(args.baseline.read_text()), json.loads(args.verification.read_text()), json.loads(args.engineering_verification.read_text()))
        write_once(args.output, reviewed)
        print(json.dumps({"status": "offline-plan", "planSha256": reviewed["planSha256"], "changedParts": reviewed["changedParts"], "deletes": 0}))
        return
    if args.command == "apply" and (not args.plan or not args.reviewed_plan_sha256):
        parser.error("apply requires --plan and --reviewed-plan-sha256")
    os.environ["ARVELIS_CONFIG"] = str(args.config.resolve())
    import fabric_api as api
    if args.command == "capture":
        result = capture(api, config, args.output)
    else:
        result = apply(api, config, json.loads(args.plan.read_text()), args.output, args.reviewed_plan_sha256)
    print(json.dumps({k: v for k, v in result.items() if k in {"status", "planSha256", "baselineSha256", "definitionHashes", "businessQueryVerified", "retiredItems"}}))


if __name__ == "__main__":
    main()
