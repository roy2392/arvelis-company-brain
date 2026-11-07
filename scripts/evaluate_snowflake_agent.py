"""Compare a published Fabric agent answer with freshly read live Delta facts.

The question contains no expected numeric values. A complete CSV result, matching
record keys and values, is required for a machine-verified pass.
"""
from __future__ import annotations

import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
import csv
import datetime as dt
from decimal import Decimal, InvalidOperation
import importlib.util
import io
import json
import os
from pathlib import Path
import re
from table_locations import resolve_table_location

ROOT = Path(__file__).resolve().parents[1]
COLUMNS = ["ACCOUNT_ID", "CONTRACT_ID", "ARR_USD", "CURRENCY", "RENEWAL_DATE", "OBSERVATION_DATE", "HEALTH_SCORE", "ISSUE_KEY", "JiraStatus", "FEATURE_ID", "FEATURE_NAME", "CaseId", "SupportCaseStatus", "IS_SYNTHETIC"]
QUESTION = (
    "Use the published Arvelis ontology and connected lakehouses to investigate Ainsley Financial. "
    "Return contract ARR/currency and renewal date, the latest dated health observation, "
    "the product features demanded by this account linked to its open Jira issues, and the "
    "status of each support case explicitly linking this account to each issue. Use exact "
    "ACCOUNT_ID/AccountId, ISSUE_KEY/IssueKey and FEATURE_ID joins. Return one row per "
    "contract, issue, feature and associated support case; do not multiply by daily health rows. "
    "Provide a CSV result resource with these exact columns: " + ", ".join(COLUMNS) + ". "
    "Use ISO dates, raw numeric values, and true/false for IS_SYNTHETIC. Cite the included "
    "record keys, explicitly disclose which facts are synthetic, and do not infer churn "
    "probability or production fixes. Query the sources; do not guess missing values."
)


def expected_rows(target, engineering, account_name="Ainsley Financial"):
    issues = {r["IssueKey"]: r for r in engineering["jira_issues"]}
    cases = {r["CaseId"]: r for r in engineering["support_cases"]}
    features = {r["FEATURE_ID"]: r for r in target["PRODUCT_FEATURES"]}
    result = []
    for contract in target["CUSTOMER_CONTRACTS"]:
        if contract["ACCOUNT_NAME"] != account_name:
            continue
        aid = contract["ACCOUNT_ID"]
        health = sorted([r for r in target["CUSTOMER_HEALTH_DAILY"] if r["ACCOUNT_ID"] == aid], key=lambda r: (str(r["OBSERVATION_DATE"]), r["HEALTH_ID"]))
        if not health:
            raise ValueError("No independently observed health record for the account")
        latest = health[-1]
        for demand in target["FEATURE_DEMAND"]:
            if demand["ACCOUNT_ID"] != aid:
                continue
            issue = issues[demand["ISSUE_KEY"]]
            if issue["StatusGroup"] != "Open":
                continue
            feature = features[demand["FEATURE_ID"]]
            matching = [cases[link["CaseId"]] for link in engineering["case_issues"] if link["IssueKey"] == demand["ISSUE_KEY"] and cases[link["CaseId"]]["AccountId"] == aid]
            for case in matching or [{"CaseId": None, "Status": None}]:
                result.append({
                    "ACCOUNT_ID": aid, "CONTRACT_ID": contract["CONTRACT_ID"], "ARR_USD": contract["ARR_USD"],
                    "CURRENCY": contract["CURRENCY"], "RENEWAL_DATE": contract["RENEWAL_DATE"],
                    "OBSERVATION_DATE": latest["OBSERVATION_DATE"], "HEALTH_SCORE": latest["HEALTH_SCORE"],
                    "ISSUE_KEY": issue["IssueKey"], "JiraStatus": issue["Status"],
                    "FEATURE_ID": feature["FEATURE_ID"], "FEATURE_NAME": feature["FEATURE_NAME"],
                    "CaseId": case["CaseId"], "SupportCaseStatus": case["Status"], "IS_SYNTHETIC": contract["IS_SYNTHETIC"],
                })
    if not result:
        raise ValueError("The live sources produced no complete rows for the requested account")
    return result


def canonical_row(row):
    lower = {k.lower(): v for k, v in row.items()}
    if not {name.lower() for name in COLUMNS} <= set(lower):
        raise ValueError("Agent CSV is missing required comparison columns")
    result = {}
    for column in COLUMNS:
        value = lower[column.lower()]
        if value is None or str(value).strip().lower() in {"null", "none", ""}:
            result[column] = None
        elif column in {"ARR_USD", "HEALTH_SCORE"}:
            try:
                result[column] = format(Decimal(str(value).strip()).normalize(), "f")
            except InvalidOperation:
                raise ValueError("Agent returned a nonnumeric value for " + column) from None
        elif column in {"RENEWAL_DATE", "OBSERVATION_DATE"}:
            if isinstance(value, dt.datetime):
                result[column] = value.date().isoformat()
            elif isinstance(value, dt.date):
                result[column] = value.isoformat()
            else:
                text = str(value).strip()
                result[column] = (dt.date.fromisoformat(text) if len(text) == 10 else dt.datetime.fromisoformat(text.replace("Z", "+00:00")).date()).isoformat()
        elif column == "IS_SYNTHETIC":
            text = str(value).strip().lower()
            if text not in {"true", "false", "1", "0"}:
                raise ValueError("Agent returned an ambiguous synthetic flag")
            result[column] = text in {"true", "1"}
        else:
            result[column] = str(value).strip()
    return result


def canonical_rows(rows):
    return sorted([canonical_row(r) for r in rows], key=lambda r: json.dumps(r, sort_keys=True))


def evaluate(expected, response):
    if response.get("isError"):
        return {"status": "failed", "reason": "Published data-agent tool returned an error"}
    expected = canonical_rows(expected)
    narrative = " ".join(c.get("text", "") for c in response.get("content", []) if c.get("type") == "text")
    candidates = []
    origins = []
    def add_candidate(text, origin):
        try:
            candidates.append(canonical_rows(list(csv.DictReader(io.StringIO(text)))))
            origins.append(origin)
        except (ValueError, KeyError):
            pass
    for content in response.get("content", []):
        resource = content.get("resource", {})
        if resource.get("mimeType", "").startswith("text/csv") and isinstance(resource.get("text"), str):
            add_candidate(resource["text"], "embedded-csv-resource")
        if content.get("type") == "text":
            for block in re.findall(r"(?:^|\n)```csv[ \t]*\r?\n(.*?)\r?\n```(?=\s|$)", content.get("text", ""), re.I | re.S):
                add_candidate(block, "narrative-csv-fence")
    matching = any(rows == expected for rows in candidates)
    disclosed = "synthetic" in narrative.lower()
    return {"status": "passed" if matching and disclosed else "needs-review", "exactRowsMatch": matching,
            "syntheticDisclosurePresent": disclosed, "expectedRows": len(expected),
            "comparableCsvResults": len(candidates), "comparedColumns": COLUMNS,
            "candidateOrigins": origins, "matchingCandidateOrigins": [origin for rows, origin in zip(candidates, origins) if rows == expected],
            "reason": "Complete CSV rows and synthetic disclosure matched" if matching and disclosed else "The answer requires review; incomplete/changed CSV or missing disclosure is not a verified pass"}


def independent_live_rows(api, config):
    from snowflake_fabric import read_onelake_table
    target, engineering, snapshots = {}, {}, {}
    sources = []
    for group, system, names in (("landing", "snowflake", ("CUSTOMER_CONTRACTS", "CUSTOMER_HEALTH_DAILY", "PRODUCT_FEATURES", "FEATURE_DEMAND")),
                                  ("engineering", "engineering", ("jira_issues", "support_cases", "case_issues"))):
        for name in names:
            location = resolve_table_location(config, name, system)
            sources.append((group, location["item_id"], location["table"], location["schema"]))
    storage_token = api.token("https://storage.azure.com/")
    def read(source):
        group, lakehouse, table, schema = source
        result = read_onelake_table(api, config, lakehouse, table, schema=schema, storage_token=storage_token)
        return group, table, result
    with ThreadPoolExecutor(max_workers=3) as pool:
        for group, table, result in pool.map(read, sources):
            (target if group == "landing" else engineering)[table] = result["rows"]
            snapshots[group + "." + table] = {k: result[k] for k in ("deltaVersion", "activeFileCount")}
    return expected_rows(target, engineering), snapshots


async def ask_agent():
    from datetime import timedelta
    spec = importlib.util.spec_from_file_location("arvelis_agent_bridge", ROOT / "integrations/claude-fabric-mcp/server.py")
    bridge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bridge)
    tool_name = next(iter(bridge.ALLOWED_TOOLS["agent"]))
    async with bridge.remote_session("agent") as session:
        tools = await session.list_tools()
        if tool_name not in {tool.name for tool in tools.tools}:
            raise ValueError("Configured published data-agent tool was not discovered")
        response = await session.call_tool(tool_name, {"userQuestion": QUESTION}, read_timeout_seconds=timedelta(seconds=600))
        return response.model_dump(mode="json"), tool_name


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(os.environ.get("ARVELIS_CONFIG", ROOT / "config/demo.json")))
    parser.add_argument("--verification", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-only", action="store_true", help="Read independent live facts without asking the agent")
    args = parser.parse_args(argv)
    for attr in ("config", "verification", "output"):
        setattr(args, attr, getattr(args, attr).expanduser().resolve())
    os.environ["ARVELIS_CONFIG"] = str(args.config)
    config = json.loads(args.config.read_text())
    from extend_snowflake_ontology import validate_gate
    validate_gate(json.loads(args.verification.read_text()), config)
    import fabric_api as api
    expected, snapshots = independent_live_rows(api, config)
    result = {"verifiedAt": dt.datetime.now(dt.timezone.utc).isoformat(), "question": QUESTION,
              "independentMethod": "Authenticated live OneLake Delta reads and exact identifier joins; no local snapshot fallback",
              "snapshots": snapshots, "expected": canonical_rows(expected)}
    if args.expected_only:
        result["status"] = "independent-facts-read"
    else:
        response, tool = asyncio.run(ask_agent())
        result.update(evaluate(expected, response))
        result["tool"] = tool
        result["agentResponse"] = response
    from snowflake_fabric import safe_write
    safe_write(args.output, result)
    print(json.dumps({k: v for k, v in result.items() if k not in {"expected", "agentResponse", "snapshots", "question"}}, indent=2))
    if result["status"] not in {"passed", "independent-facts-read"}:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
