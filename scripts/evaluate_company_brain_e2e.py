"""Exercise the published Company Brain with ordinary business questions.

Prompts contain no expected values, technical join instructions or output schema.
Complete combined tables can pass automatically. Human-facing prose/table answers
remain needs-review until a separately recorded reviewer transcribes and verifies
the business facts; separate component resources never constitute a joined answer.
"""
from __future__ import annotations

import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import hashlib
import importlib.util
import io
import csv
import json
import os
from pathlib import Path
import re

from evaluate_snowflake_agent import COLUMNS, canonical_rows, expected_rows
from table_locations import resolve_table_location

ROOT = Path(__file__).resolve().parents[1]
CASE_IDS = ("ainsley", "ainsley-paraphrase", "second-account")
BUSINESS_COLUMNS = (
    "ARR_USD", "CURRENCY", "RENEWAL_DATE", "OBSERVATION_DATE", "HEALTH_SCORE",
    "ISSUE_KEY", "JiraStatus", "FEATURE_NAME", "CaseId", "SupportCaseStatus",
)
REVIEW_CHECKS = (
    "transcribedFromCombinedAnswer", "accountScopeConfirmed", "latestHealthDateConfirmed",
    "contractArrNotMultiplied", "syntheticDisclosureAffirmative",
    "jiraAndCaseStatusesDistinguished", "noUnsupportedRiskOrFixClaims", "noContradictoryClaims",
)


def utc_now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def ordinary_cases(target, engineering):
    """Choose a second eligible customer from actual reads, preferring an open case."""
    candidates = []
    for name in sorted({c["ACCOUNT_NAME"] for c in target["CUSTOMER_CONTRACTS"]}):
        if name == "Ainsley Financial":
            continue
        try:
            rows = expected_rows(target, engineering, name)
        except ValueError as error:
            # An account with no open linked demand is an ineligible test case.
            # Missing health or another source-quality failure must stop the run,
            # not silently select a different customer that happens to work.
            if str(error) == "The live sources produced no complete rows for the requested account":
                continue
            raise
        if not all(row["CaseId"] for row in rows):
            continue
        has_open_case = any(str(row["SupportCaseStatus"]).casefold() != "closed" for row in rows)
        candidates.append((not has_open_case, name, rows))
    if not candidates:
        raise ValueError("No second customer with independently linked issue and case facts")
    _, second_name, second_rows = min(candidates, key=lambda item: item[:2])
    ainsley = expected_rows(target, engineering, "Ainsley Financial")
    return [
        {
            "caseId": "ainsley", "accountName": "Ainsley Financial",
            "question": "For Ainsley Financial, which open Jira issues relate to requested features, what are the customer's ARR, renewal date and latest health score, and are the linked support cases still open?",
            "expected": canonical_rows(ainsley),
        },
        {
            "caseId": "ainsley-paraphrase", "accountName": "Ainsley Financial",
            "question": "Give me Ainsley Financial's customer-to-engineering picture: its annual recurring revenue and next renewal, its most recent dated health score, and the requested features associated with unfinished Jira work. Show each Jira issue's status and whether its related support case is still open.",
            "expected": canonical_rows(ainsley),
        },
        {
            "caseId": "second-account", "accountName": second_name,
            "question": f"For {second_name}, show its ARR and renewal date, its latest health score and observation date, and the open Jira issues connected to requested product features. Include the status of each issue and each related support case.",
            "expected": canonical_rows(second_rows),
        },
    ]


def independent_live_data(api, config):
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
        return group, table, read_onelake_table(api, config, lakehouse, table, schema=schema, storage_token=storage_token)

    with ThreadPoolExecutor(max_workers=3) as pool:
        for group, table, result in pool.map(read, sources):
            (target if group == "landing" else engineering)[table] = result["rows"]
            snapshots[group + "." + table] = {key: result[key] for key in ("deltaVersion", "activeFileCount")}
    return target, engineering, snapshots


def narrative_text(response):
    return "\n\n".join(item.get("text", "") for item in response.get("content", []) if item.get("type") == "text")


def narrative_checks(response):
    text = narrative_text(response)
    # A refusal cannot be turned into a pass merely because resources contain the facts.
    refused = bool(re.search(
        r"\b(?:cannot|can['’]t|could not|couldn['’]t|unable to|won['’]t|will not|refus\w*)\b[^.\n]{0,180}\b(?:join\w*|combin\w*|reconcil\w*|cross[- ]source)\b"
        r"|\b(?:join|combined result|combined answer)\b[^.\n]{0,100}\b(?:not possible|unverified|unavailable)\b",
        text, re.I,
    ))
    negated = bool(re.search(
        r"\b(?:not|never|isn't|aren't)\s+(?:all\s+|actually\s+|necessarily\s+)?synthetic\b"
        r"|\bnon[- ]synthetic\b|\b(?:IS_SYNTHETIC|synthetic)\s*[:=]\s*false\b", text, re.I,
    ))
    return {"explicitJoinRefusal": refused, "syntheticDisclosurePresent": bool(re.search(r"\bsynthetic\b", text, re.I)),
            "contradictorySyntheticDisclosure": negated}


def normalized_header(value):
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


ALIASES = {normalized_header(column): column for column in COLUMNS}
ALIASES.update({
    "account": "ACCOUNT_ID", "contract": "CONTRACT_ID", "arrusd": "ARR_USD",
    "renewal": "RENEWAL_DATE", "healthdate": "OBSERVATION_DATE", "healthobservationdate": "OBSERVATION_DATE",
    "latesthealthscore": "HEALTH_SCORE", "jiraissuekey": "ISSUE_KEY", "jiraissue": "ISSUE_KEY",
    "jirastatus": "JiraStatus", "feature": "FEATURE_NAME", "requestedfeature": "FEATURE_NAME",
    "supportcaseid": "CaseId", "supportcase": "CaseId", "casestatus": "SupportCaseStatus",
    "synthetic": "IS_SYNTHETIC",
})


def clean_cell(value):
    if not isinstance(value, str):
        return value
    value = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", value)
    return value.strip().strip("`*").strip()


def canonical_table(rows):
    """Accept only complete combined rows; never synthesize missing columns."""
    converted = []
    for row in rows:
        mapped = {}
        for key, value in row.items():
            canonical = ALIASES.get(normalized_header(key))
            if canonical is not None:
                if canonical in mapped:
                    raise ValueError("Ambiguous duplicate columns")
                mapped[canonical] = clean_cell(value)
        if set(COLUMNS) - set(mapped):
            raise ValueError("Not a complete combined table")
        converted.append(mapped)
    if not converted:
        raise ValueError("An empty table cannot verify this scenario")
    return canonical_rows(converted)


def markdown_tables(text):
    lines = text.splitlines()
    for index in range(len(lines) - 1):
        if "|" not in lines[index]:
            continue
        separator = lines[index + 1].strip().strip("|")
        if not separator or not all(re.fullmatch(r"\s*:?-{3,}:?\s*", cell) for cell in separator.split("|")):
            continue
        headers = [clean_cell(cell) for cell in lines[index].strip().strip("|").split("|")]
        rows = []
        for line in lines[index + 2:]:
            if not line.strip() or "|" not in line:
                break
            values = [clean_cell(cell) for cell in line.strip().strip("|").split("|")]
            if len(values) != len(headers):
                raise ValueError("Malformed Markdown table row")
            rows.append(dict(zip(headers, values)))
        yield rows


def combined_candidates(response):
    """Return only tables with all 14 fields; unrelated source components are skipped."""
    candidates = []

    def add(rows, origin):
        try:
            candidates.append({"origin": origin, "rows": canonical_table(rows)})
        except (ValueError, KeyError, TypeError):
            pass

    def parse(text, mime, origin):
        if mime.startswith("text/csv"):
            add(list(csv.DictReader(io.StringIO(text))), origin)
        elif "json" in mime:
            try:
                value = json.loads(text)
                if isinstance(value, dict):
                    value = value.get("rows", value.get("data"))
                if isinstance(value, list) and all(isinstance(row, dict) for row in value):
                    add(value, origin)
            except (ValueError, TypeError):
                pass

    for item in response.get("content", []):
        resource = item.get("resource", {})
        if isinstance(resource.get("text"), str):
            parse(resource["text"], resource.get("mimeType", ""), "combined-resource")
        if item.get("type") == "text":
            text = item.get("text", "")
            for language, block in re.findall(r"(?:^|\n)```(csv|json)[ \t]*\r?\n(.*?)\r?\n```", text, re.I | re.S):
                parse(block, "text/csv" if language.lower() == "csv" else "application/json", "narrative-" + language.lower())
            try:
                for rows in markdown_tables(text):
                    add(rows, "narrative-markdown")
            except ValueError:
                pass
    return candidates


def evaluate_response(expected, response):
    if response.get("isError"):
        return {"status": "failed", "reason": "Published agent returned a tool error"}
    expected = canonical_rows(expected)
    checks = narrative_checks(response)
    candidates = combined_candidates(response)
    matches = [candidate["rows"] == expected for candidate in candidates]
    # Conflicting complete tables are not hidden by selecting only the matching one.
    exact = bool(matches) and all(matches)
    passed = exact and checks["syntheticDisclosurePresent"] and not checks["contradictorySyntheticDisclosure"] and not checks["explicitJoinRefusal"]
    return {"status": "passed" if passed else "needs-review", "method": "complete-combined-table-comparison",
            "exactRowsMatch": exact, "expectedRows": len(expected), "comparedColumns": COLUMNS,
            "completeCombinedTables": len(candidates), "candidateOrigins": [c["origin"] for c in candidates],
            "conflictingCombinedTables": bool(matches) and not all(matches), **checks,
            "reason": "All complete combined rows and affirmative synthetic disclosure matched" if passed else
            "No automatic pass: missing, refused, changed or conflicting combined answer; normal prose needs independent narrative review"}


def review_business_answer(case, review):
    """Verify a separately transcribed human answer without relabeling it an auto-pass.

    Reviewers must transcribe observedRows from the actual combined narrative/table,
    never copy expected rows or merge component resources themselves. The ten
    business columns are compared exactly, preserving duplicate counts. Non-business
    identifier columns may be omitted when the ordinary answer did not display them.
    Each checklist value is {passed: true, evidence: <specific response quotation or
    location>}; a reviewer identifier and substantive summary are also required.
    """
    response = case["agentResponse"]
    checks = narrative_checks(response)
    if response.get("isError") or checks["explicitJoinRefusal"] or checks["contradictorySyntheticDisclosure"]:
        raise ValueError("A refused, errored or contradictory answer cannot pass narrative review")
    if not checks["syntheticDisclosurePresent"]:
        raise ValueError("Answer lacks an explicit synthetic disclosure")
    if not str(review.get("reviewer", "")).strip() or len(str(review.get("summary", "")).strip()) < 20:
        raise ValueError("Reviewer and substantive review summary are required")
    for name in REVIEW_CHECKS:
        check = review.get("checks", {}).get(name, {})
        if check.get("passed") is not True or len(str(check.get("evidence", "")).strip()) < 10:
            raise ValueError("Missing affirmative review evidence: " + name)
    observed = review.get("observedRows")
    if not isinstance(observed, list) or not observed:
        raise ValueError("Transcribed business rows are required")
    visible = re.sub(r"\s+", " ", narrative_text(response)).casefold()
    for row in observed:
        for column in ("ISSUE_KEY", "FEATURE_NAME", "CaseId"):
            value = row.get(column)
            if value is not None and re.sub(r"\s+", " ", str(value)).casefold() not in visible:
                raise ValueError("A transcribed row anchor is absent from the combined narrative: " + column)

    def project(rows):
        result = []
        for row in rows:
            if set(BUSINESS_COLUMNS) - set(row):
                raise ValueError("Transcription omits requested business facts")
            # Only normalize values that were actually transcribed; placeholders
            # for non-business columns are removed immediately after normalization.
            full = {column: row[column] if column in row else None for column in COLUMNS}
            normalized = canonical_rows([full])[0]
            result.append({column: normalized[column] for column in BUSINESS_COLUMNS})
        return sorted(result, key=lambda row: json.dumps(row, sort_keys=True))

    if project(observed) != project(case["expected"]):
        raise ValueError("Transcribed business facts do not exactly match independent rows")
    return {"reviewer": review["reviewer"], "summary": review["summary"],
            "checks": review["checks"], "observedRows": review["observedRows"],
            "status": "passed-manual-review", "method": "independent-transcription-and-narrative-review",
            "comparedColumns": list(BUSINESS_COLUMNS), "exactBusinessRowsMatch": True,
            "reviewedAt": utc_now()}


async def ask_published(question):
    spec = importlib.util.spec_from_file_location("ordinary_e2e_bridge", ROOT / "integrations/claude-fabric-mcp/server.py")
    bridge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bridge)
    if (bridge.WORKSPACE, bridge.AGENT, bridge.TENANT) != (
        bridge.CONFIG["workspace_id"], bridge.CONFIG["agent_id"], bridge.CONFIG["tenant_id"]
    ):
        raise ValueError("Environment overrides would query a different configured agent target")
    name = next(iter(bridge.ALLOWED_TOOLS["agent"]))
    # Each independent case gets a fresh session and exactly its recorded question.
    async with bridge.remote_session("agent") as session:
        discovered = await session.list_tools()
        if name not in {tool.name for tool in discovered.tools}:
            raise ValueError("Expected published agent tool was not discovered")
        response = await session.call_tool(name, {"userQuestion": question}, read_timeout_seconds=dt.timedelta(seconds=600))
        return response.model_dump(mode="json"), name


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "config/demo.json")
    parser.add_argument("--verification", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--case", action="append", choices=CASE_IDS, dest="selected_cases")
    parser.add_argument("--expected-only", action="store_true")
    args = parser.parse_args(argv)
    args.config, args.verification, args.output = (p.expanduser().resolve() for p in (args.config, args.verification, args.output))
    if args.output.exists():
        raise ValueError("Use a new output path; prior evidence must not be overwritten")
    os.environ["ARVELIS_CONFIG"] = str(args.config)
    config = json.loads(args.config.read_text())
    from extend_snowflake_ontology import validate_gate
    from snowflake_fabric import safe_write
    import fabric_api as api
    validate_gate(json.loads(args.verification.read_text()), config)
    target, engineering, snapshots = independent_live_data(api, config)
    cases = ordinary_cases(target, engineering)
    if args.selected_cases:
        cases = [case for case in cases if case["caseId"] in args.selected_cases]
    result = {"startedAt": utc_now(), "independentFactsReadAt": utc_now(),
              "independentMethod": "Authenticated active OneLake Delta reads; exact source identifier joins; no fixture fallback",
              "sourceVerificationSha256": hashlib.sha256(args.verification.read_bytes()).hexdigest(),
              "promptsContainJoinGuidance": False, "promptsContainExpectedValues": False,
              "snapshots": snapshots, "cases": cases, "status": "independent-facts-read" if args.expected_only else "running"}
    safe_write(args.output, result)
    if args.expected_only:
        print(json.dumps({"status": result["status"], "cases": [{"caseId": c["caseId"], "accountName": c["accountName"]} for c in cases]}))
        return
    for case in cases:
        case["startedAt"] = utc_now()
        print(json.dumps({"caseId": case["caseId"], "status": "running"}), flush=True)
        try:
            response, tool = asyncio.run(ask_published(case["question"]))
            case.update(agentResponse=response, tool=tool, evaluation=evaluate_response(case["expected"], response))
        except Exception as exc:
            # Do not persist credential-bearing exception messages or HTTP bodies.
            case["evaluation"] = {"status": "failed", "reason": "Published request failed", "errorType": type(exc).__name__}
        case["completedAt"] = utc_now()
        safe_write(args.output, result)
        print(json.dumps({"caseId": case["caseId"], **case["evaluation"]}), flush=True)
    result["completedAt"] = utc_now()
    result["status"] = "passed" if all(c["evaluation"]["status"] == "passed" for c in cases) else "needs-review"
    safe_write(args.output, result)
    print(json.dumps({"status": result["status"], "cases": len(cases), "output": str(args.output)}))
    if result["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, SystemExit):
        raise
    except Exception as error:
        print("Company Brain evaluation stopped (" + type(error).__name__ + "); no credential details logged.")
        raise SystemExit(1)
