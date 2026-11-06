"""Create the scoped Snowflake connection, deploy reviewed Copy JSON and verify it.

No credentials are printed or written. Pipeline generation deliberately requires
one Copy activity exported from Fabric after reviewing workspace staging in the UI.
The generator does not guess Fabric's evolving staging contract.
"""
from __future__ import annotations

import argparse
import base64
import copy
import datetime as dt
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
import time
from urllib.parse import urlsplit
import uuid

ROOT = Path(__file__).resolve().parents[1]
TABLE_KEYS = {
    "CUSTOMER_CONTRACTS": "CONTRACT_ID",
    "CUSTOMER_HEALTH_DAILY": "HEALTH_ID",
    "RETENTION_SIGNALS": "SIGNAL_ID",
    "PRODUCT_FEATURES": "FEATURE_ID",
    "ISSUE_FEATURE_LINKS": "LINK_ID",
    "FEATURE_DEMAND": "DEMAND_ID",
}
BASE = "https://api.fabric.microsoft.com/v1"


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
        raise ValueError("A plain database identifier is required")
    return value


def guid(value):
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("A valid Fabric item identifier is required") from None


def settings(config):
    return {
        "workspace": guid(config["workspace_id"]),
        "lakehouse": guid(config["snowflake_landing_lakehouse_id"]),
        "database": identifier(config["snowflake_database"]),
        "schema": identifier(config["snowflake_schema"]),
        "warehouse": identifier(config["snowflake_warehouse"]),
        "role": identifier(config.get("snowflake_role", "ARVELIS_FABRIC_READONLY")),
        "username": identifier(config.get("snowflake_username", "ARVELIS_FABRIC_READER")),
        "destination_schema": identifier(config.get("snowflake_destination_schema", "dbo")),
    }


def server_name(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"[a-z0-9][a-z0-9.-]*\.snowflakecomputing\.com", value
    ) or ".." in value:
        raise ValueError("Use a lowercase Snowflake account hostname without a URL or path")
    return value


def reject_secrets(value):
    """Reject credential-bearing definitions before they can become repo artifacts."""
    if isinstance(value, dict):
        for key, child in value.items():
            if key.lower() in {"privatekey", "password", "passphrase", "accesstoken", "authorization"}:
                raise ValueError("Credential fields are forbidden in saved pipeline definitions")
            if str(value.get("type", "")).lower() == "securestring" and value.get("defaultValue"):
                raise ValueError("SecureString defaults are forbidden in saved definitions")
            reject_secrets(child)
    elif isinstance(value, list):
        for child in value:
            reject_secrets(child)
    elif isinstance(value, str):
        if re.search(r"-----BEGIN (?:RSA |EC |ENCRYPTED )?PRIVATE KEY-----|eyJ[\w-]{15,}\.[\w-]{15,}\.[\w-]{15,}|[?&](?:sig|access_token)=[^&\s]{12,}", value):
            raise ValueError("Credential-like content is forbidden in saved definitions")


def read_private_key(path):
    path = Path(path).expanduser().resolve()
    if path.is_relative_to(ROOT):
        raise ValueError("Keep the private key outside the repository")
    if stat.S_IMODE(path.stat().st_mode) & 0o077:
        raise ValueError("Private-key file permissions must allow only its owner")
    pem = path.read_text()
    if not re.fullmatch(
        r"-----BEGIN (?:ENCRYPTED )?PRIVATE KEY-----\s+[A-Za-z0-9+/=\s]+-----END (?:ENCRYPTED )?PRIVATE KEY-----\s*", pem
    ):
        raise ValueError("The private key must be a PKCS #8 PEM file")
    return pem


def connection_payload(config, server, private_key, passphrase=None):
    s = settings(config)
    credentials = {"credentialType": "KeyPair", "identifier": s["username"], "privateKey": private_key}
    if passphrase:
        credentials["passphrase"] = passphrase
    return {
        "connectivityType": "ShareableCloud",
        "displayName": config.get("snowflake_connection_name", "ArvelisSnowflakeReadOnly"),
        "connectionDetails": {
            "type": "Snowflake", "creationMethod": "Snowflake.Databases",
            "parameters": [
                {"dataType": "Text", "name": "server", "value": server_name(server)},
                {"dataType": "Text", "name": "warehouse", "value": s["warehouse"]},
                {"dataType": "Text", "name": "Role", "value": s["role"]},
            ],
        },
        "privacyLevel": "Organizational",
        "credentialDetails": {
            "singleSignOnType": "None", "connectionEncryption": "NotEncrypted",
            "skipTestConnection": False, "credentials": credentials,
        },
    }


def create_connection(api, config, server, key_path, passphrase=None):
    """Do not overwrite or silently reuse credentials of an existing connection."""
    name = config.get("snowflake_connection_name", "ArvelisSnowflakeReadOnly")
    url = BASE + "/connections"
    while url:
        _, _, body = api.request("GET", url)
        if any(c.get("displayName") == name for c in body.get("value", [])):
            raise ValueError("A connection with this name exists; verify its ID and reuse it explicitly")
        url = body.get("continuationUri")
    payload = connection_payload(config, server, read_private_key(key_path), passphrase)
    _, _, result = api.request("POST", BASE + "/connections", payload)
    return {"connectionId": guid(result["id"]), "displayName": name, "testConnectionRequired": True}


def extract_activity(document):
    reject_secrets(document)
    if document.get("type") == "Copy":
        return document
    activities = document.get("properties", {}).get("activities", [])
    if len(activities) != 1 or activities[0].get("type") != "Copy":
        raise ValueError("The reviewed input must contain exactly one Copy activity")
    return activities[0]


def build_pipeline(config, connection_id, reviewed_document):
    """Expand a tenant-exported, reviewed Copy activity to only the six demo tables."""
    s = settings(config)
    connection_id = guid(connection_id)
    template = extract_activity(reviewed_document)
    props = template.get("typeProperties", {})
    if props.get("enableStaging") is not True:
        raise ValueError("Review and enable workspace staging in the exported Copy activity first")
    source = props.get("source", {})
    sink = props.get("sink", {})
    if source.get("type") not in {"SnowflakeV2Source", "SnowflakeSource"} or sink.get("type") != "LakehouseTableSink":
        raise ValueError("Only Snowflake-to-Lakehouse Copy activities are supported")
    if not source.get("datasetSettings") or not sink.get("datasetSettings"):
        raise ValueError("This exported connector layout is not yet supported; review its dataset settings")
    source_dataset = source["datasetSettings"]
    sink_dataset = sink["datasetSettings"]
    if source_dataset.get("type") not in {"SnowflakeV2Table", "SnowflakeTable"} or sink_dataset.get("type") != "LakehouseTable":
        raise ValueError("Only explicit Snowflake and Lakehouse table datasets are supported")
    if sink_dataset.get("linkedService", {}).get("properties", {}).get("type") != "Lakehouse":
        raise ValueError("The reviewed destination must have an inline Lakehouse binding")
    activities = []
    for table in TABLE_KEYS:
        activity = {
            "name": "Copy_" + table, "type": "Copy", "dependsOn": [],
            "description": "Copy labeled synthetic Snowflake demo data into its isolated landing table.",
            "policy": {"timeout": "0.00:55:00", "retry": 0, "retryIntervalInSeconds": 30,
                       "secureInput": True, "secureOutput": True},
            "typeProperties": {k: copy.deepcopy(props[k]) for k in
                               ("source", "sink", "enableStaging", "stagingSettings") if k in props},
        }
        p = activity["typeProperties"]
        # Fabric rejects validateDataConsistency with staging (observed error 2200).
        # The verify command independently compares all source/destination rows.
        p["enableSkipIncompatibleRow"] = False
        p["parallelCopies"] = 1
        src = p["source"]
        src.pop("query", None)
        src.pop("sqlReaderQuery", None)
        src.pop("additionalColumns", None)
        src["datasetSettings"] = {
            "type": source_dataset["type"], "schema": [],
            "typeProperties": {"database": s["database"], "schema": s["schema"], "table": table},
            "externalReferences": {"connection": connection_id},
        }
        # Remove arbitrary pre-copy scripts and template partition/upsert settings.
        p["sink"] = {
            "type": "LakehouseTableSink", "tableActionOption": "OverwriteSchema",
            "datasetSettings": {
                "type": "LakehouseTable", "schema": [],
                "typeProperties": {"schema": s["destination_schema"], "table": table},
                "linkedService": {
                    "name": "ArvelisSnowflakeLanding",
                    "properties": {"type": "Lakehouse", "typeProperties": {
                        "workspaceId": s["workspace"], "artifactId": s["lakehouse"], "rootFolder": "Tables"}},
                },
            },
        }
        activities.append(activity)
    result = {"properties": {"description": "Six synthetic Snowflake demo tables; reviewed staging; no schedule.", "activities": activities}}
    validate_pipeline(config, result)
    return result


def validate_pipeline(config, pipeline):
    reject_secrets(pipeline)
    s = settings(config)
    activities = pipeline.get("properties", {}).get("activities", [])
    if len(activities) != len(TABLE_KEYS):
        raise ValueError("The pipeline must contain exactly the six demo Copy activities")
    seen = set()
    connections = set()
    for activity in activities:
        if activity.get("type") != "Copy" or activity.get("state", "Active") != "Active":
            raise ValueError("Every demo activity must be an active Copy")
        p = activity.get("typeProperties", {})
        src, sink = p.get("source", {}), p.get("sink", {})
        sd, dd = src.get("datasetSettings", {}), sink.get("datasetSettings", {})
        sp, dp = sd.get("typeProperties", {}), dd.get("typeProperties", {})
        table = sp.get("table")
        binding = dd.get("linkedService", {}).get("properties", {}).get("typeProperties", {})
        if table not in TABLE_KEYS or table in seen or dp.get("table") != table:
            raise ValueError("A Copy activity targets a table outside the six-table demo scope")
        if sp.get("database") != s["database"] or sp.get("schema") != s["schema"]:
            raise ValueError("The source database/schema differs from the reviewed configuration")
        if binding.get("workspaceId") != s["workspace"] or binding.get("artifactId") != s["lakehouse"]:
            raise ValueError("The destination differs from the isolated demo lakehouse")
        if dp.get("schema") != s["destination_schema"] or binding.get("rootFolder") != "Tables":
            raise ValueError("The destination table schema or root is outside the demo scope")
        if sink.get("type") != "LakehouseTableSink" or sink.get("tableActionOption") != "OverwriteSchema":
            raise ValueError("Demo refresh must use an idempotent table overwrite")
        if sd.get("type") not in {"SnowflakeV2Table", "SnowflakeTable"} or dd.get("type") != "LakehouseTable":
            raise ValueError("Only explicit Snowflake and Lakehouse table datasets are permitted")
        if dd.get("linkedService", {}).get("properties", {}).get("type") != "Lakehouse":
            raise ValueError("The destination must use the reviewed Lakehouse binding")
        if any(key in p for key in ("destination", "scriptLines")) or any(key in sd for key in ("linkedService", "linkedServiceName")):
            raise ValueError("Alternate source bindings or destination operations are not permitted")
        if src.get("type") not in {"SnowflakeV2Source", "SnowflakeSource"} or any(k in src for k in ["query", "sqlReaderQuery"]):
            raise ValueError("Demo sources must read the six explicit Snowflake tables")
        if sink.get("preCopyScript") or p.get("enableStaging") is not True or p.get("enableSkipIncompatibleRow") is not False:
            raise ValueError("Staging and fail-on-incompatible-row safeguards are required")
        if p.get("validateDataConsistency") is True:
            raise ValueError("Fabric does not support validateDataConsistency with staged copy; use independent verification")
        policy = activity.get("policy", {})
        if not policy.get("secureInput") or not policy.get("secureOutput"):
            raise ValueError("Secure Copy input and output logging is required")
        connections.add(guid(sd.get("externalReferences", {}).get("connection")))
        seen.add(table)
    if len(connections) != 1:
        raise ValueError("The six tables must use one reviewed Snowflake connection")
    return True


def safe_write(path, value):
    reject_secrets(value)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n")


def finish_operation(api, status, headers, body):
    if status != 202:
        return body
    location = next((v for k, v in headers.items() if k.lower() == "location"), None)
    if not location or urlsplit(location).hostname != "api.fabric.microsoft.com":
        raise RuntimeError("Fabric operation did not return an approved status location")
    for _ in range(30):
        delay = int(next((v for k, v in headers.items() if k.lower() == "retry-after"), "2"))
        # Honor server retry guidance; sleep in short pieces to remain interruptible.
        remaining = max(delay, 1)
        while remaining:
            step = min(remaining, 30)
            time.sleep(step)
            remaining -= step
        _, headers, result = api.request("GET", location)
        if result.get("status") == "Succeeded":
            return api.request("GET", location.rstrip("/") + "/result")[2]
        if result.get("status") in {"Failed", "Cancelled"}:
            raise RuntimeError("Fabric operation failed; inspect the operation in Fabric")
    raise RuntimeError("Fabric operation is still pending; inspect status before retrying")


def definition_parts(pipeline):
    return {"parts": [{"path": "pipeline-content.json", "payloadType": "InlineBase64",
                        "payload": base64.b64encode(json.dumps(pipeline).encode()).decode()}]}


def deploy_pipeline(api, config, pipeline, pipeline_id=None):
    validate_pipeline(config, pipeline)
    s = settings(config)
    name = config.get("snowflake_pipeline_name", "ArvelisSnowflakeIngestion")
    endpoint = f"{BASE}/workspaces/{s['workspace']}/dataPipelines"
    if pipeline_id:
        pipeline_id = guid(pipeline_id)
        _, _, item = api.request("GET", endpoint + "/" + pipeline_id)
        if item.get("displayName") != name:
            raise ValueError("Refusing to update a pipeline with a different display name")
        finish_operation(api, *api.request("POST", endpoint + "/" + pipeline_id + "/updateDefinition", {"definition": definition_parts(pipeline)}))
    else:
        _, _, existing = api.request("GET", endpoint)
        if any(item.get("displayName") == name for item in existing.get("value", [])):
            raise ValueError("Demo pipeline already exists; pass its reviewed ID to update it")
        item = finish_operation(api, *api.request("POST", endpoint, {
            "displayName": name, "description": "Six labeled synthetic Snowflake demo tables.",
            "definition": definition_parts(pipeline)}))
        pipeline_id = guid(item["id"])
    return {"pipelineId": pipeline_id, "displayName": name, "scheduled": False, "runVerified": False}


def run_pipeline(api, config, pipeline_id):
    s = settings(config)
    pipeline_id = guid(pipeline_id)
    endpoint = f"{BASE}/workspaces/{s['workspace']}/dataPipelines/{pipeline_id}"
    definition = finish_operation(api, *api.request("POST", endpoint + "/getDefinition", {}))
    part = next(p for p in definition["definition"]["parts"] if p["path"] == "pipeline-content.json")
    validate_pipeline(config, json.loads(base64.b64decode(part["payload"])))
    _, headers, _ = api.request("POST", endpoint + "/jobs/execute/instances", {})
    location = next((v for k, v in headers.items() if k.lower() == "location"), "")
    job_id = guid(location.rstrip("/").split("/")[-1])
    return {"pipelineId": pipeline_id, "jobId": job_id, "status": "Submitted", "dataVerified": False}


def job_status(api, config, pipeline_id, job_id):
    s = settings(config)
    _, _, result = api.request("GET", f"{BASE}/workspaces/{s['workspace']}/items/{guid(pipeline_id)}/jobs/instances/{guid(job_id)}")
    return {key: result.get(key) for key in ("id", "status", "startTimeUtc", "endTimeUtc")}


def normalize(value):
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float, Decimal)):
        number = Decimal(str(value))
        if not number.is_finite():
            raise ValueError("Non-finite numeric values are unsupported")
        return {"number": format(number.normalize(), "f")}
    if isinstance(value, dt.datetime):
        if value.tzinfo:
            value = value.astimezone(dt.timezone.utc).replace(tzinfo=None)
        return value.date().isoformat() if value.time() == dt.time() else value.isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    if isinstance(value, str):
        return value
    raise ValueError("An unsupported data type was returned during verification")


def table_summary(table, rows):
    records = [{k.upper(): v for k, v in row.items()} for row in rows]
    key = TABLE_KEYS[table]
    ids = [r.get(key) for r in records]
    if any(not isinstance(v, str) or not v for v in ids) or len(set(ids)) != len(ids):
        raise ValueError("A demo table has missing or duplicate primary keys")
    if any(r.get("IS_SYNTHETIC") is not True for r in records):
        raise ValueError("A demo table contains missing or non-true synthetic flags")
    encoded = [json.dumps({k: normalize(v) for k, v in r.items()}, sort_keys=True, separators=(",", ":")) for r in records]
    return {"rowCount": len(rows), "sha256": hashlib.sha256("\n".join(sorted(encoded)).encode()).hexdigest(),
            "syntheticRows": len(rows), "primaryKeysUnique": True, "allRowsSynthetic": True}


def compare_tables(source, sink, expected, account_ids=None, jira_keys=None):
    if set(source) != set(TABLE_KEYS) or set(sink) != set(TABLE_KEYS) or set(expected) != set(TABLE_KEYS):
        raise ValueError("Verification requires all six source and destination tables")
    results = {}
    for name in TABLE_KEYS:
        left, right = table_summary(name, source[name]), table_summary(name, sink[name])
        if left["rowCount"] != expected[name] or right["rowCount"] != expected[name]:
            raise ValueError("Source or destination row counts differ from the committed scenario")
        if left != right:
            raise ValueError("Source and destination contents differ")
        results[name] = left
    if (account_ids is None) != (jira_keys is None):
        raise ValueError("Both customer and Jira reference sets are required")
    features = {r.get("FEATURE_ID", r.get("feature_id")) for r in sink["PRODUCT_FEATURES"]}
    for rows in sink.values():
        for original in rows:
            row = {k.upper(): v for k, v in original.items()}
            if "FEATURE_ID" in row and row["FEATURE_ID"] not in features:
                raise ValueError("A feature reference is missing from the product feature table")
    if account_ids is not None:
        for rows in sink.values():
            for original in rows:
                row = {k.upper(): v for k, v in original.items()}
                if "ACCOUNT_ID" in row and row["ACCOUNT_ID"] not in account_ids:
                    raise ValueError("A customer reference is missing from the engineering lakehouse")
                if "ISSUE_KEY" in row and row["ISSUE_KEY"] not in jira_keys:
                    raise ValueError("A Jira reference is missing from the engineering lakehouse")
    return {"status": "passed" if account_ids is not None else "partial",
            "verifiedAt": dt.datetime.now(dt.timezone.utc).isoformat(), "tables": results,
            "totalRows": sum(x["rowCount"] for x in results.values()), "sourceTargetMatch": True,
            "referencesVerified": account_ids is not None, "featureReferencesVerified": True}


def source_tables(config, server, key_path, passphrase=None):
    import snowflake.connector
    from cryptography.hazmat.primitives.serialization import load_pem_private_key, Encoding, PrivateFormat, NoEncryption
    s = settings(config)
    key = load_pem_private_key(read_private_key(key_path).encode(), passphrase.encode() if passphrase else None)
    host = server_name(server)
    account = config.get("snowflake_account") or host.removesuffix(".snowflakecomputing.com")
    connection = snowflake.connector.connect(
        account=account, host=host, user=s["username"], private_key=key.private_bytes(Encoding.DER, PrivateFormat.PKCS8, NoEncryption()),
        warehouse=s["warehouse"], database=s["database"], schema=s["schema"], role=s["role"],
        login_timeout=30, network_timeout=60, session_parameters={"QUERY_TAG": "arvelis-fabric-independent-verification"},
        enable_server_session_keep_alive_auto_detection=False,
    )
    try:
        result = {}
        with connection.cursor() as cursor:
            for table in TABLE_KEYS:
                cursor.execute(f'SELECT * FROM "{s["database"]}"."{s["schema"]}"."{table}"')
                names = [column[0] for column in cursor.description]
                result[table] = [dict(zip(names, row)) for row in cursor.fetchall()]
        return result
    finally:
        connection.close()


def sql_connection(api, config, lakehouse_id):
    import pyodbc
    s = settings(config)
    _, _, item = api.request("GET", f"{BASE}/workspaces/{s['workspace']}/lakehouses/{guid(lakehouse_id)}")
    host = item["properties"]["sqlEndpointProperties"]["connectionString"]
    if not re.fullmatch(r"[a-zA-Z0-9.-]+\.datawarehouse\.fabric\.microsoft\.com", host):
        raise ValueError("The SQL endpoint is outside the Fabric service")
    name = identifier(item["displayName"])
    token_bytes = api.token("https://database.windows.net/").encode("utf-16-le")
    attrs = {1256: struct.pack("<I", len(token_bytes)) + token_bytes}
    return pyodbc.connect(f"Driver={{ODBC Driver 18 for SQL Server}};Server={host},1433;Database={name};Encrypt=yes;TrustServerCertificate=no;", attrs_before=attrs, timeout=30)


def destination_tables(api, config):
    s = settings(config)
    conn = sql_connection(api, config, s["lakehouse"])
    try:
        cursor = conn.cursor()
        result = {}
        for table in TABLE_KEYS:
            cursor.execute(f"SELECT * FROM [{s['destination_schema']}].[{table}]")
            names = [column[0] for column in cursor.description]
            result[table] = [dict(zip(names, row)) for row in cursor.fetchall()]
        return result
    finally:
        conn.close()


def destination_schemas(api, config):
    """Read physical SQL types for subsequent ontology bindings, without guessing."""
    s = settings(config)
    conn = sql_connection(api, config, s["lakehouse"])
    try:
        cursor = conn.cursor()
        query = (
            "SELECT TABLE_NAME,COLUMN_NAME,DATA_TYPE,NUMERIC_PRECISION,NUMERIC_SCALE,"
            "DATETIME_PRECISION,IS_NULLABLE FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_SCHEMA=? AND TABLE_NAME IN (" + ",".join("?" for _ in TABLE_KEYS) + ") "
            "ORDER BY TABLE_NAME,ORDINAL_POSITION"
        )
        rows = cursor.execute(query, s["destination_schema"], *TABLE_KEYS).fetchall()
        result = {table: [] for table in TABLE_KEYS}
        for table, column, data_type, precision, scale, date_precision, nullable in rows:
            result[table.upper()].append({
                "columnName": column, "dataType": data_type,
                "numericPrecision": precision, "numericScale": scale,
                "datetimePrecision": date_precision, "nullable": nullable == "YES",
            })
        if any(not columns for columns in result.values()):
            raise ValueError("The SQL analytics endpoint has not exposed all six table schemas")
        return result
    finally:
        conn.close()


def reference_sets(api, config):
    conn = sql_connection(api, config, config["engineering_lakehouse"]["id"])
    try:
        cursor = conn.cursor()
        accounts = {r[0] for r in cursor.execute("SELECT AccountId FROM dbo.customer_accounts").fetchall()}
        issues = {r[0] for r in cursor.execute("SELECT IssueKey FROM dbo.jira_issues").fetchall()}
        return accounts, issues
    finally:
        conn.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(os.environ.get("ARVELIS_CONFIG", ROOT / "config/demo.json")))
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("create-connection", "verify"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--server", required=True)
        cmd.add_argument("--private-key-file", type=Path, required=True)
        cmd.add_argument("--passphrase-env", default="SNOWFLAKE_PRIVATE_KEY_PASSPHRASE")
        if name == "verify":
            cmd.add_argument("--output", type=Path, required=True)
    build = commands.add_parser("build-pipeline")
    build.add_argument("--connection-id", required=True)
    build.add_argument("--reviewed-activity", type=Path, required=True)
    build.add_argument("--output", type=Path, required=True)
    deploy = commands.add_parser("deploy-pipeline")
    deploy.add_argument("--definition", type=Path, required=True)
    deploy.add_argument("--pipeline-id")
    run = commands.add_parser("run")
    run.add_argument("--pipeline-id", required=True)
    status = commands.add_parser("status")
    status.add_argument("--pipeline-id", required=True)
    status.add_argument("--job-id", required=True)
    args = parser.parse_args(argv)
    # fabric_api changes cwd for legacy scripts. Resolve user paths first.
    for attribute in ("config", "private_key_file", "reviewed_activity", "definition", "output"):
        value = getattr(args, attribute, None)
        if value is not None:
            setattr(args, attribute, value.expanduser().resolve())
    config = json.loads(args.config.read_text())
    settings(config)
    if args.command == "build-pipeline":
        pipeline = build_pipeline(config, args.connection_id, json.loads(args.reviewed_activity.read_text()))
        safe_write(args.output, pipeline)
        print(json.dumps({"definition": str(args.output), "copyActivities": len(TABLE_KEYS), "deployed": False}))
        return
    # Match Azure CLI authentication settings to the selected deployment config.
    os.environ["ARVELIS_CONFIG"] = str(args.config.resolve())
    import fabric_api as api
    if args.command == "create-connection":
        result = create_connection(api, config, args.server, args.private_key_file, os.getenv(args.passphrase_env))
    elif args.command == "deploy-pipeline":
        result = deploy_pipeline(api, config, json.loads(args.definition.read_text()), args.pipeline_id)
    elif args.command == "run":
        result = run_pipeline(api, config, args.pipeline_id)
    elif args.command == "status":
        result = job_status(api, config, args.pipeline_id, args.job_id)
    else:
        source = source_tables(config, args.server, args.private_key_file, os.getenv(args.passphrase_env))
        sink = destination_tables(api, config)
        accounts, issues = reference_sets(api, config)
        expected = json.loads((ROOT / "data/snowflake/manifest.json").read_text())["rows"]
        result = compare_tables(source, sink, expected, accounts, issues)
        result["targetSchemas"] = destination_schemas(api, config)
        s = settings(config)
        result["provenance"] = {
            "source": {"kind": "Snowflake", "method": "Authenticated SQL using service-user key pair",
                       "server": server_name(args.server), "database": s["database"], "schema": s["schema"]},
            "destination": {"kind": "Fabric", "method": "Independent SQL analytics endpoint queries",
                            "workspaceId": s["workspace"], "lakehouseId": s["lakehouse"],
                            "schema": s["destination_schema"]},
            "references": {"kind": "Fabric", "method": "Live customer_accounts and jira_issues SQL queries",
                           "lakehouseId": guid(config["engineering_lakehouse"]["id"])},
        }
        safe_write(args.output, result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, SystemExit):
        raise
    except Exception as exc:
        # Cloud/driver errors can echo credential-bearing requests; never print them.
        print(f"Snowflake/Fabric operation failed ({type(exc).__name__}). No credential details are logged.", file=sys.stderr)
        sys.exit(1)
