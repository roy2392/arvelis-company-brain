"""Deploy deterministic latest state and fail-closed KQL access for BrainEvents.

Raw events remain append-only. Authorization uses the newest ACL for each entity,
so a historical grant cannot survive a later revocation. This is KQL security;
the script deliberately does not export restricted data into OneLake.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import uuid

ROOT = Path(__file__).resolve().parents[1]
COLS = ("source", "entity_type", "entity_id", "operation", "occurred_at", "actor",
        "title", "acl", "payload", "schema_version")
TYPES = ("string", "string", "string", "string", "datetime", "string",
         "string", "dynamic", "dynamic", "string")
TOMBSTONES = ("deleted", "removed", "delete")
PROJECT_COLS = ", ".join("['" + name + "']" for name in COLS)


def guid(value):
    parsed = uuid.UUID(value)
    if not parsed.int:
        raise ValueError("An explicit non-empty UUID is required")
    return str(parsed)


def validate_config(config):
    for key in ("tenant_id", "workspace_id"):
        guid(config[key])
    guid(config["eventhouse_database"]["id"])
    security = config["brain_security"]
    operators = security["operator_object_ids"]
    groups = security.get("mapped_group_object_ids", [])
    if not operators or not isinstance(operators, list) or not isinstance(groups, list):
        raise ValueError("Explicit operator IDs and a group mapping list are required")
    for value in operators + groups:
        guid(value)
    if len(set(operators)) != len(operators) or len(set(groups)) != len(groups):
        raise ValueError("Duplicate security principal IDs")
    return config


def latest_kql(table="BrainEvents"):
    # The full event hash resolves equal timestamps / repeated delivery IDs
    # deterministically. Deletes win timestamp ties before the ID/hash tiebreak.
    return f'''{table}
| where isnotempty(source) and isnotempty(entity_type) and isnotempty(entity_id) and isnotnull(occurred_at)
| extend _brain_order = strcat(tostring(occurred_at), "|",
    iff(tolower(operation) in ("deleted", "removed", "delete"), "1", "0"), "|",
    tostring(payload.event_id), "|", hash_sha256(tostring(pack_array(operation, actor, ['title'], acl, payload, schema_version))))
| summarize arg_max(_brain_order, *) by source, entity_type, entity_id
| project {PROJECT_COLS}'''


def access_predicate(config, *, principal="current_principal_details()", acl="acl"):
    validate_config(config)
    tenant = guid(config["tenant_id"])
    operators = ", ".join(json.dumps(guid(x)) for x in config["brain_security"]["operator_object_ids"])
    # Entra group IDs must be approved in configuration; arbitrary incoming group
    # names never trigger directory queries or grant everyone access.
    groups = [
        f'(set_has_element({acl}.groups, "{guid(g)}") and current_principal_is_member_of("aadgroup={guid(g)};{tenant}"))'
        for g in config["brain_security"].get("mapped_group_object_ids", [])]
    user = f'set_has_element({acl}.users, tostring({principal}.ObjectId))'
    membership = " or ".join([user] + groups)
    return f'''(tostring({principal}.Authority) == "{tenant}" and
    (tostring({principal}.ObjectId) in ({operators}) or
     (tobool({acl}.resolved) == true and ({membership}))))'''


def definitions(config):
    predicate = access_predicate(config)
    # Fabric RLS rejects summarize (including arg_max), even inside functions.
    # An anti-join removes every version with a strictly newer rank. Exact
    # duplicate maximum rows are harmless because authorization is a semijoin.
    ranked = latest_kql().split("| summarize", 1)[0]
    latest_acl = f'''let Ranked = {ranked};
let Superseded = Ranked
| project source, entity_type, entity_id, _brain_order
| join kind=inner (Ranked | project source, entity_type, entity_id, _newer_order=_brain_order) on source, entity_type, entity_id
| where strcmp(_newer_order, _brain_order) > 0
| project source, entity_type, entity_id, _brain_order;
let LatestAcl = Ranked
| join kind=leftanti Superseded on source, entity_type, entity_id, _brain_order;'''
    # Filter AFTER selecting the latest ACL. Filtering before arg_max would
    # resurrect an older grant after permissions_changed or a deletion.
    policy = f'''{latest_acl}
let AllowedEntities = LatestAcl
| where {predicate}
| project source, entity_type, entity_id;
BrainEvents
| join kind=leftsemi AllowedEntities on source, entity_type, entity_id
| project {PROJECT_COLS}'''
    return {
        "BrainEventsAccess": policy,
        "BrainEntityState": latest_kql(),
        "BrainEntityLatest": '''BrainEntityState()
| where tolower(operation) !in ("deleted", "removed", "delete")
| where coalesce(tobool(payload.partial_update), false) == false''',
        "BrainBackboneHealth": '''BrainEvents
| where ingestion_time() > ago(1h)
| summarize events=count(), unique_events=dcount(tostring(payload.event_id)),
    last_event=max(occurred_at), unresolved_acl=countif(tobool(acl.resolved) != true or isnull(acl.resolved)),
    pending_hydration=countif(tobool(payload.partial_update) == true) by source, entity_type''',
    }


def deployment_commands(config):
    commands = [f'.create-or-alter function with (folder="CompanyBrain/Backbone") {name}() {{\n{body}\n}}'
                for name, body in definitions(config).items()]
    commands.append('.alter table BrainEvents policy row_level_security enable "BrainEventsAccess()"')
    return commands


def choose_latest(events):
    """Executable reference semantics used by connector/state contract tests."""
    latest = {}
    for event in events:
        key = tuple(event[x] for x in ("source", "entity_type", "entity_id"))
        if not all(key):
            raise ValueError("Empty entity key")
        timestamp = dt.datetime.fromisoformat(event["occurred_at"].replace("Z", "+00:00"))
        if timestamp.tzinfo is None:
            raise ValueError("Events require timezone-aware timestamps")
        rank = (timestamp, event["operation"].lower() in TOMBSTONES,
                str(event["payload"].get("event_id", "")),
                hashlib.sha256(json.dumps(event, sort_keys=True, separators=(",", ":")).encode()).hexdigest())
        if key not in latest or rank > latest[key][0]:
            latest[key] = (rank, event)
    return [value[1] for _, value in sorted(latest.items())]


def visible_latest(events, user_id, tenant_id, config, member_group_ids=()):
    """Reference end-user behavior; membership inputs stand in for trusted Entra."""
    validate_config(config)
    if tenant_id != config["tenant_id"]:
        return []
    operator = user_id in config["brain_security"]["operator_object_ids"]
    permitted_groups = set(member_group_ids) & set(config["brain_security"].get("mapped_group_object_ids", []))
    result = []
    for e in choose_latest(events):
        acl = e.get("acl") or {}
        permitted = operator or (acl.get("resolved") is True and
            (user_id in acl.get("users", []) or bool(permitted_groups & set(acl.get("groups", [])))))
        if permitted and e["operation"].lower() not in TOMBSTONES and e["payload"].get("partial_update") is not True:
            result.append(e)
    return result


def rows(result):
    table = result["Tables"][0]
    names = [x["ColumnName"] for x in table["Columns"]]
    return [dict(zip(names, row)) for row in table["Rows"]]


def regression_query(config):
    """Exercise the real KQL engine without ingesting test rows or impersonation."""
    alice = "33333333-3333-4333-8333-333333333333"
    bob = "44444444-4444-4444-8444-444444444444"
    fixtures = []
    for key in ("active", "revoked", "removed", "partial", "unresolved"):
        for version in (0, 1):
            acl = {"resolved": key != "unresolved", "users": [bob if key == "revoked" and version else alice]}
            payload = {"event_id": str(version), "simulation": True,
                       "partial_update": key == "partial" and version == 1}
            fixtures.append(["test", "issue", key,
                "removed" if key == "removed" and version else "updated",
                "2026-11-25T12:00:00Z" if key == "removed" else f"2026-11-25T12:0{version}:00Z",
                "fixture", "Synthetic engine regression", acl, payload, "brain-event/v1"])
    # Reverse delivery order and replay the newest active event.
    fixtures = list(reversed(fixtures)) + [fixtures[1]]
    def literal(value, kind):
        if kind == "dynamic": return "dynamic(" + json.dumps(value) + ")"
        if kind == "datetime": return "datetime(" + value + ")"
        return json.dumps(value)
    values = ",\n".join(", ".join(literal(v, t) for v, t in zip(row, TYPES)) for row in fixtures)
    schema = ", ".join("['" + n + "']:" + t for n, t in zip(COLS, TYPES))
    principal = "dynamic(" + json.dumps({"Authority": config["tenant_id"], "ObjectId": alice}) + ")"
    test_config = {**config, "brain_security": {**config["brain_security"], "mapped_group_object_ids": []}}
    policy = definitions(test_config)["BrainEventsAccess"].replace("BrainEvents", "TestEvents").replace("current_principal_details()", principal)
    return f'''let TestEvents = datatable({schema}) [\n{values}\n];
let Authorized = () {{ {policy} }};
let Latest = {latest_kql("Authorized()")}
| where tolower(operation) !in ("deleted", "removed", "delete")
| where coalesce(tobool(payload.partial_update), false) == false;
print latest_count=toscalar(Latest | count),
    active_newest=toscalar(Latest | where entity_id == "active" and tostring(payload.event_id) == "1" | count),
    revoked_history=toscalar(Authorized() | where entity_id == "revoked" | count),
    unresolved_history=toscalar(Authorized() | where entity_id == "unresolved" | count)'''


def run_kql(api, config, query):
    db = config["eventhouse_database"]
    path = "/v1/rest/mgmt" if query.lstrip().startswith(".") else "/v1/rest/query"
    result = api.request("POST", db["properties"]["queryServiceUri"].rstrip("/") + path,
        {"db": db["displayName"], "csl": query}, resource="https://kusto.kusto.windows.net")[2]
    if result.get("Exceptions"):
        raise RuntimeError("KQL returned a partial-query failure")
    return rows(result)


def inspect(api, config):
    workspace = guid(config["workspace_id"])
    db_id = guid(config["eventhouse_database"]["id"])
    observed = api.request("GET", f"https://api.fabric.microsoft.com/v1/workspaces/{workspace}/kqlDatabases/{db_id}",
        extra_headers={"x-ms-fabric-skill": "eventhouse-cli"})[2]
    if observed["properties"]["queryServiceUri"] != config["eventhouse_database"]["properties"]["queryServiceUri"]:
        raise ValueError("Configured KQL endpoint differs from live item")
    schema = json.loads(run_kql(api, config, '.show table BrainEvents schema as json')[0]["Schema"])
    actual = tuple((c["Name"], c["CslType"]) for c in schema["OrderedColumns"])
    if actual != tuple(zip(COLS, TYPES)):
        raise ValueError("BrainEvents schema drift; refusing to alter it")
    security = run_kql(api, config, '.show table BrainEvents policy row_level_security')[0]["Policy"]
    policy = json.loads(security) if security else None
    mirror = run_kql(api, config, '.show table BrainEvents policy mirroring')[0]["Policy"]
    mirroring = json.loads(mirror) if mirror else None
    return {"schema_verified": True, "row_level_security": policy,
            "mirroring_enabled": bool(mirroring and mirroring.get("IsEnabled")),
            "functions": run_kql(api, config, '.show functions | where Name startswith "Brain" | project Name, Parameters, Body')}


def apply(api, config):
    before = inspect(api, config)
    if before["mirroring_enabled"]:
        raise ValueError("Raw BrainEvents mirroring is enabled; reconcile export security before enabling KQL RLS")
    policy = before["row_level_security"]
    if policy and policy.get("Query") != "BrainEventsAccess()":
        raise ValueError("An unrelated RLS policy exists; refusing to overwrite it")
    executed = []
    for command in deployment_commands(config):
        try:
            run_kql(api, config, command)
        except RuntimeError as exc:
            raise RuntimeError(command.split("\n", 1)[0] + ": " + str(exc)) from None
        executed.append(command.split("\n", 1)[0])
    after = inspect(api, config)
    if not after["row_level_security"] or not after["row_level_security"].get("IsEnabled"):
        raise RuntimeError("RLS policy was not observed enabled")
    return {"before": before, "after": after, "executed": executed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "inspect", "apply", "verify", "regression"))
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    config = validate_config(json.loads(args.config.read_text()))
    os.environ["ARVELIS_CONFIG"] = str(args.config.resolve())
    import fabric_api as api
    if args.command == "plan":
        result = {"commands": deployment_commands(config), "onelake_export": False,
                  "operator_exception": config["brain_security"]["operator_object_ids"]}
    elif args.command == "inspect":
        result = inspect(api, config)
    elif args.command == "apply":
        result = apply(api, config)
    elif args.command == "regression":
        observed = run_kql(api, config, regression_query(config))[0]
        expected = {"latest_count": 1, "active_newest": 1, "revoked_history": 0, "unresolved_history": 0}
        if observed != expected:
            raise RuntimeError("Live KQL contract regression failed")
        result = {"status": "passed", "observed": observed, "persistent_test_data": False,
                  "end_user_access_verified": False, "method": "Synthetic datatable with explicit simulated principal"}
    else:
        result = {"state": inspect(api, config), "latest_by_source": run_kql(api, config,
            'BrainEntityLatest() | summarize entities=count(), unresolved_acl=countif(tobool(acl.resolved) != true or isnull(acl.resolved)) by source'),
            "end_user_access_verified": False}
    from fabric_source_shortcuts import private_write
    private_write(args.output, result)
    print(json.dumps({"command": args.command, "output": str(args.output),
                      "onelake_export": False, "end_user_access_verified": False}))


if __name__ == "__main__":
    main()
