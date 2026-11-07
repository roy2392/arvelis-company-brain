"""Provision narrowly selected shortcut sources; never delete or rewrite consumers.

Native Snowflake mirroring replicates managed tables into OneLake. A subsequent
Lakehouse shortcut is a pointer, not a direct query of Snowflake storage. Source
permissions/change tracking must be provisioned by infra/snowflake first.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
from pathlib import Path
import tempfile
import time
from urllib.parse import quote

from snowflake_fabric import TABLE_KEYS, guid, identifier, reject_secrets

BASE = "https://api.fabric.microsoft.com/v1"


def private_write(path: Path, value):
    """Atomic owner-only JSON write for plans and receipts."""
    parent = path.parent.expanduser().resolve()
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".shortcuts-", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(value, indent=2) + "\n")
        os.chmod(temp_name, 0o600)
        os.replace(temp_name, path)
    finally:
        Path(temp_name).unlink(missing_ok=True)
RTI_TABLES = ("JiraIssues", "GitHubRepositories", "GitHubPullRequests", "GitHubCommits")


def mirror_definition(config):
    return {"properties": {
        "source": {"type": "Snowflake", "typeProperties": {
            "connection": guid(config["snowflake_connection_id"]),
            "database": identifier(config["snowflake_database"])}},
        "target": {"type": "MountedRelationalDatabase", "typeProperties": {
            "defaultSchema": identifier(config["snowflake_schema"]), "format": "Delta", "retentionInDays": 7}},
        "mountedTables": [{"source": {"typeProperties": {
            "schemaName": identifier(config["snowflake_schema"]), "tableName": table}}}
            for table in sorted(TABLE_KEYS)]}}


def mirror_scope(document):
    """Compare connection, source and exact table selection; never accept mirror-all."""
    props = document["properties"]
    source = props["source"]
    if source["type"] != "Snowflake":
        raise ValueError("Expected a native Snowflake mirror")
    tables = props.get("mountedTables")
    if not isinstance(tables, list) or len(tables) != len(TABLE_KEYS):
        raise ValueError("Mirror must select exactly the six demo tables")
    selected = {(t["source"]["typeProperties"]["schemaName"],
                 t["source"]["typeProperties"]["tableName"]) for t in tables}
    if len(selected) != len(TABLE_KEYS):
        raise ValueError("Mirror table selection contains duplicates")
    return source["typeProperties"]["connection"], source["typeProperties"]["database"], selected


def request(api, method, path, body=None):
    return api.request(method, BASE + path, body,
                       extra_headers={"x-ms-fabric-skill": "fabriciq-ontology-cli"})


def completed(api, response, timeout=600):
    status, headers, body = response
    if status != 202:
        return body
    h = {k.lower(): v for k, v in headers.items()}
    operation = guid(h["x-ms-operation-id"])
    deadline = time.monotonic() + timeout
    delay = int(h.get("retry-after", 5))
    unresolved = ("Fabric operation " + operation +
                  " remains unresolved; read status before another write")
    while True:
        wait = max(delay, 1)
        # Retry-After is the service's minimum polling delay, not a suggestion
        # to clamp. Preserve the operation ID if that delay cannot fit locally.
        if wait > deadline - time.monotonic():
            raise TimeoutError(unresolved)
        time.sleep(wait)
        if time.monotonic() >= deadline:
            raise TimeoutError(unresolved)
        _, headers, state = request(api, "GET", "/operations/" + operation)
        if state["status"] == "Succeeded":
            return request(api, "GET", "/operations/" + operation + "/result")[2]
        if state["status"] in {"Failed", "Cancelled"}:
            raise RuntimeError("Fabric operation ended: " + state["status"])
        delay = int({k.lower(): v for k, v in headers.items()}.get("retry-after", 5))


def create_mirror(api, config, name):
    identifier(name)
    workspace = guid(config["workspace_id"])
    root = "/workspaces/" + workspace + "/mirroredDatabases"
    expected = mirror_definition(config)
    matches = []
    continuation = ""
    while True:
        page = request(api, "GET", root + continuation)[2]
        matches.extend(x for x in page.get("value", []) if x["displayName"] == name)
        if not page.get("continuationToken"):
            break
        continuation = "?continuationToken=" + quote(page["continuationToken"], safe="")
    if len(matches) > 1:
        raise ValueError("Ambiguous mirror name")
    if matches:
        item = matches[0]
    else:
        payload = base64.b64encode(json.dumps(expected).encode()).decode()
        item = completed(api, request(api, "POST", root, {"displayName": name,
            "description": "Six explicitly selected synthetic Snowflake demo tables for Company Brain shortcuts.",
            "definition": {"parts": [{"path": "mirroring.json", "payload": payload, "payloadType": "InlineBase64"}]}}))
    item_id = guid(item["id"])
    definition = completed(api, request(api, "POST", root + "/" + item_id + "/getDefinition", {}))
    parts = [p for p in definition["definition"]["parts"] if p["path"] == "mirroring.json"]
    if len(parts) != 1:
        raise ValueError("Mirror definition is incomplete")
    actual = json.loads(base64.b64decode(parts[0]["payload"]))
    reject_secrets(actual)
    if mirror_scope(actual) != mirror_scope(expected):
        raise ValueError("Existing mirror source or selection differs; refusing to overwrite")
    return {"item": item, "definition": actual, "selection_verified": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create-mirror")
    create.add_argument("--name", required=True)
    args = parser.parse_args()
    os.environ["ARVELIS_CONFIG"] = str(args.config.resolve())
    import fabric_api as api
    result = create_mirror(api, api.CONFIG, args.name)
    private_write(args.output.resolve(), result)
    print(json.dumps({"item_id": result["item"]["id"], "selection_verified": True,
                      "started_by_this_command": False, "output": str(args.output)}))


if __name__ == "__main__":
    main()
