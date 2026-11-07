"""Prepare, apply and verify the scoped Company Brain join-context repair.

The operation owns two ontology rules and draft instructions only. It preserves
physical relationship topology, data, selectors, access and unrelated content.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import copy
import datetime as dt
import difflib
import json
import os
from pathlib import Path
import re
import uuid
from table_locations import lakehouse_layout, resolve_table_location, table_locations

from extend_snowflake_ontology import (
    ROOT, call, digest, encode_parts, finish, get_definition,
    read_parts, resolve, validate_gate, verify_source_selection, write_tree,
)

MARKER = "ARVELIS_CROSS_SOURCE_JOIN_CONTRACT_V1"
IMPACT_PATH = "rules/CustomerImpactEvidence.tmdl"
JOIN_RULE_PATH = "rules/CrossSourceJoinEvidence.tmdl"
OLD_IMPACT = ("Use only explicit CaseEscalatesToIssue links to connect customers to Jira work. "
              "Case Priority is not merchant priority; Tier and Employees are not an XXL classification. "
              "Missing mappings mean unknown, not unaffected. CRM SnapshotAt records collection time; "
              "these are snapshots, not a live CRM feed.")
IMPACT_STATEMENT = (
    "Observed customer support escalations to Jira require explicit CaseEscalatesToIssue records: "
    "customer_accounts.AccountId = support_cases.AccountId, support_cases.CaseId = case_issues.CaseId, "
    "and case_issues.IssueKey = jira_issues.IssueKey. Synthetic customer feature demand is a separate "
    "explicit path through FEATURE_DEMAND.ACCOUNT_ID = customer_accounts.AccountId, "
    "FEATURE_DEMAND.ISSUE_KEY = jira_issues.IssueKey, and FEATURE_DEMAND.FEATURE_ID = "
    "PRODUCT_FEATURES.FEATURE_ID. Always label that feature-demand path synthetic; it does not prove "
    "an observed support escalation. When attaching a support case to a feature demand, require both "
    "the same account and issue. Missing or unmatched links are unknown, not unaffected. Case Priority "
    "is not customer priority; Tier and Employees do not establish an XXL classification. CRM "
    "SnapshotAt is collection time, not a live feed."
)
JOIN_STATEMENT = (
    "Customer/Jira/Snowflake questions may reconcile independently retrieved source rows using the "
    "declared exact keys; one backend SQL statement or automatic traversal is not a prerequisite. "
    "ACCOUNT_ID matches CustomerAccount.AccountId, ISSUE_KEY matches JiraIssue.IssueKey, and "
    "FEATURE_ID matches ProductFeature.FEATURE_ID. FeatureDemand supplies the explicit synthetic "
    "customer/issue/feature linkage. CustomerContract provides contract-grain ARR and renewal; "
    "CustomerHealthObservation provides the latest OBSERVATION_DATE per account, with HEALTH_ID "
    "as a deterministic tie-break. Support cases attach only by matching both account and issue "
    "through CaseEscalatesToIssue. Preserve missing cases as unknown, check key uniqueness, and "
    "never multiply ARR across issues, cases or daily health. Produce one reconciled answer, "
    "distinguish Jira status from case status, and explicitly label synthetic Snowflake facts."
)
REFERENCED_ENTITIES = (
    "CustomerAccount", "CustomerContract", "CustomerHealthObservation", "FeatureDemand",
    "JiraIssue", "ProductFeature", "SupportCase",
)


def instructions(name):
    return (ROOT / "fabric/instructions" / name).read_text().strip()


def unified_source_instructions(config):
    """Merge both semantic contracts deliberately; never lose one to an ID collision."""
    if lakehouse_layout(config) != "single":
        raise ValueError("Unified source guidance requires explicit single layout")
    locations = table_locations(config)
    if len({value["item_id"] for value in locations.values()}) != 1:
        raise ValueError("Unified source guidance requires one physical Lakehouse")
    prefix = ("This single Lakehouse datasource exposes engineering tables in dbo and the six Snowflake "
              "tables in snowflake. Use schema-qualified table names. The source groups described below "
              "are logical provenance groups within this same datasource, not separate Lakehouses or "
              "endpoints; all 17 semantic tables are available here. Their distinct provenance and exact "
              "join keys still apply.")
    return prefix + "\n\n" + instructions("engineering-source-joins.md") + "\n\n" + instructions("snowflake-source-joins.md")


def replace_block(text, addition):
    begin, end = f"[{MARKER}]", f"[/{MARKER}]"
    block = begin + "\n" + addition.strip() + "\n" + end
    text = text or ""
    if begin in text or end in text:
        if text.count(begin) != 1 or text.count(end) != 1 or text.index(end) < text.index(begin):
            raise ValueError("Ambiguous existing join instruction markers")
        return re.sub(re.escape(begin) + r".*?" + re.escape(end), lambda _: block, text, flags=re.S)
    return text.rstrip() + ("\n\n" if text else "") + block


def repair_ontology(parts, config):
    result = copy.deepcopy(parts)
    if any(f"entities/{entity}.tmdl" not in parts for entity in REFERENCED_ENTITIES):
        raise ValueError("The existing Snowflake and engineering entities are required")
    for name in ("ContractForCustomer", "HealthForCustomer", "DemandForCustomer", "DemandForFeature", "DemandForIssue", "CaseEscalatesToIssue"):
        if not re.search(r"(?m)^entityRelationship " + name + r"\s*$", parts.get("entityRelationships.tmdl", "")):
            raise ValueError("Existing exact relationship is missing: " + name)
    current = parts[IMPACT_PATH]
    match = re.search(r"(?m)^\tstatement: (.*)$", current)
    if not match or match[1].strip() not in {OLD_IMPACT, IMPACT_STATEMENT}:
        raise ValueError("CustomerImpactEvidence differs from the reviewed rule")
    if match[1].strip() != IMPACT_STATEMENT:
        current = current.replace(match[0], "\tstatement: " + IMPACT_STATEMENT)
    for entity in ("FeatureDemand", "ProductFeature"):
        if f"ruleReferencedEntity {entity}" not in current:
            current = current.rstrip() + f"\n\n\truleReferencedEntity {entity}\n"
    result[IMPACT_PATH] = current
    desired_rule = (
        "rule CrossSourceJoinEvidence\n\tlineageTag: "
        + str(uuid.uuid5(uuid.UUID(config["ontology_id"]), "cross-source-join-evidence-v1"))
        + "\n\tstatement: " + JOIN_STATEMENT + "\n"
        + "".join("\n\truleReferencedEntity " + e + "\n" for e in REFERENCED_ENTITIES)
    )
    if JOIN_RULE_PATH in parts:
        if normalized(parts[JOIN_RULE_PATH]) != normalized(desired_rule):
            raise ValueError("Existing join rule differs from the reviewed contract")
    else:
        result[JOIN_RULE_PATH] = desired_rule
    if "ref rule CrossSourceJoinEvidence" not in parts["model.tmdl"]:
        result["model.tmdl"] = parts["model.tmdl"].rstrip() + "\n\nref rule CrossSourceJoinEvidence\n"
    return result


def repair_agent(parts, config):
    result = copy.deepcopy(parts)
    context = json.loads(parts["Files/Config/draft/ontologies/ArvelisEngineeringOntology/ontology.json"])
    if context["artifactId"] != config["ontology_id"] or context["workspaceId"] != config["workspace_id"]:
        raise ValueError("Agent ontology context targets another resource")
    selected = {e["id"] for e in context["elements"] if e.get("is_selected")}
    if not set(REFERENCED_ENTITIES) <= selected:
        raise ValueError("Required ontology entities are not selected")
    stage = "Files/Config/draft/stage_config.json"
    value = json.loads(parts[stage])
    updated_instructions = replace_block(value.get("aiInstructions"), instructions("company-brain-joins.md"))
    if updated_instructions != value.get("aiInstructions"):
        value["aiInstructions"] = updated_instructions
        result[stage] = json.dumps(value, indent=2) + "\n"
    sources = {}
    for table, system, filename in (("customer_accounts", "engineering", "engineering-source-joins.md"),
                                     ("CUSTOMER_CONTRACTS", "snowflake", "snowflake-source-joins.md")):
        location = resolve_table_location(config, table, system)
        sources.setdefault(location["item_id"], []).append(filename)
    for artifact, filenames in sources.items():
        matches = []
        for path, text in parts.items():
            if path.startswith("Files/Config/draft/") and path.endswith("/datasource.json"):
                source = json.loads(text)
                if source.get("artifactId") == artifact:
                    matches.append((path, source))
        if len(matches) != 1:
            raise ValueError("Expected exactly one existing selected source for " + ", ".join(filenames))
        path, source = matches[0]
        if source.get("workspaceId") != config["workspace_id"] or source.get("type") != "lakehouse_tables":
            raise ValueError("Source targets an unexpected workspace or type")
        addition = "\n\n".join(instructions(filename) for filename in filenames)
        if lakehouse_layout(config) == "single":
            addition = unified_source_instructions(config)
        updated_instructions = replace_block(source.get("dataSourceInstructions"), addition)
        if updated_instructions != source.get("dataSourceInstructions"):
            source["dataSourceInstructions"] = updated_instructions
            result[path] = json.dumps(source, indent=2) + "\n"
    return result


def normalized(text):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        lines = [line.rstrip() for line in text.splitlines() if line.strip()]
        # Fabric serializes rule statement before lineageTag. Their order is
        # immaterial; preserve all values, entity references and other ordering.
        if lines and lines[0].startswith("rule "):
            indices = [i for i, line in enumerate(lines)
                       if line.startswith(("\tstatement: ", "\tlineageTag: "))]
            if len(indices) == 2 and {lines[i].split(":", 1)[0] for i in indices} == {"\tstatement", "\tlineageTag"}:
                for index, value in zip(indices, sorted(lines[i] for i in indices)):
                    lines[index] = value
        return "\n".join(lines)


def assert_same_parts(actual, expected):
    if set(actual) != set(expected):
        raise ValueError("Definition part set changed unexpectedly")
    for path in expected:
        if normalized(actual[path]) != normalized(expected[path]):
            raise ValueError("Unexpected definition drift: " + path)
    return True


def stage_parts(parts, stage):
    prefix = f"Files/Config/{stage}/"
    return {path[len(prefix):]: value for path, value in parts.items() if path.startswith(prefix)}


def assert_publish_preserves(baseline, desired, published):
    assert_same_parts(stage_parts(published, "draft"), stage_parts(desired, "draft"))
    assert_same_parts(stage_parts(published, "published"), stage_parts(desired, "draft"))
    for path, value in baseline.items():
        if not path.startswith(("Files/Config/draft/", "Files/Config/published/")) and path != "Files/Config/publish_info.json":
            if path not in published or normalized(published[path]) != normalized(value):
                raise ValueError("Publication changed unrelated metadata: " + path)
    allowed = set(desired) | {"Files/Config/publish_info.json"}
    if set(published) - allowed:
        raise ValueError("Publication added unexpected definition parts")
    return True


def changed_paths(before, after):
    return sorted(path for path in set(before) | set(after) if before.get(path) != after.get(path))


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def prepare(api, config, report, output):
    validate_gate(report, config)
    if output.exists() and any(output.iterdir()):
        raise ValueError("Prepare requires a new empty output directory")
    output.mkdir(parents=True, exist_ok=True)
    resolve(api, config)
    with ThreadPoolExecutor(max_workers=2) as pool:
        ontology, agent = list(pool.map(lambda item: get_definition(api, config, item), (config["ontology_id"], config["agent_id"])))
    # Do not accidentally publish an unrelated pre-existing draft.
    assert_same_parts(stage_parts(agent, "draft"), stage_parts(agent, "published"))
    verify_source_selection(agent, config, report, "published")
    desired_ontology, desired_agent = repair_ontology(ontology, config), repair_agent(agent, config)
    for name, value in (("baseline-ontology", ontology), ("baseline-agent", agent), ("ontology", desired_ontology), ("agent", desired_agent)):
        write_tree(output / name, value)
    plan = {"version": 1, "workspaceId": config["workspace_id"], "ontologyId": config["ontology_id"], "agentId": config["agent_id"],
            "verificationSha256": digest(report), "baselineOntologySha256": digest(ontology), "baselineAgentSha256": digest(agent),
            "ontologySha256": digest(desired_ontology), "agentSha256": digest(desired_agent),
            "ontologyChangedPaths": changed_paths(ontology, desired_ontology), "agentChangedPaths": changed_paths(agent, desired_agent),
            "physicalRelationshipsChanged": False, "sourceDataChanged": False, "accessChanged": False}
    save_json(output / "plan.json", plan)
    diff = []
    for kind, before, after in (("ontology", ontology, desired_ontology), ("agent", agent, desired_agent)):
        for path in changed_paths(before, after):
            diff.extend(difflib.unified_diff(before.get(path, "").splitlines(True), after[path].splitlines(True), fromfile=kind+"/before/"+path, tofile=kind+"/after/"+path))
    (output / "review.diff").write_text("".join(diff))
    return plan


def deploy(api, config, report, output):
    validate_gate(report, config)
    plan = json.loads((output / "plan.json").read_text())
    if any(plan[key] != config[key.replace("Id", "_id")] for key in ("workspaceId", "ontologyId", "agentId")) or plan["verificationSha256"] != digest(report):
        raise ValueError("Plan target or verification changed")
    baseline_o, baseline_a = read_parts(output / "baseline-ontology"), read_parts(output / "baseline-agent")
    desired_o, desired_a = read_parts(output / "ontology"), read_parts(output / "agent")
    for actual, key in ((baseline_o,"baselineOntologySha256"), (baseline_a,"baselineAgentSha256"), (desired_o,"ontologySha256"), (desired_a,"agentSha256")):
        if digest(actual) != plan[key]:
            raise ValueError("Reviewed definition hash changed: " + key)
    assert_same_parts(desired_o, repair_ontology(baseline_o, config))
    assert_same_parts(desired_a, repair_agent(baseline_a, config))
    journal_path = output / "operation-phase.json"
    journal = json.loads(journal_path.read_text()) if journal_path.exists() else {"planSha256": digest(plan)}
    if journal["planSha256"] != digest(plan):
        raise ValueError("Recovery journal belongs to another plan")
    def phase(name, **facts):
        journal.update(phase=name, checkedAt=dt.datetime.now(dt.timezone.utc).isoformat(), **facts)
        save_json(journal_path, journal)
    prior_phase = journal.get("phase", "")
    if prior_phase.endswith("-started"):
        raise RuntimeError("A previous write has an unknown outcome; inspect the live state and operation before retrying")
    if prior_phase.endswith("-submitted"):
        if journal.get("operationId"):
            # Poll the recorded operation before considering another write.
            finish(api, (202, {"x-ms-operation-id": journal["operationId"], "retry-after": "1"}, None))
        elif journal.get("responseStatus") not in {200, 201, 204}:
            raise RuntimeError("A submitted write has no recorded terminal response or operation ID")
        phase("recovered-operation-complete", recoveredPhase=prior_phase)
    resolve(api, config)
    # Resume only from states that match this exact baseline or desired tree.
    current_o, current_a = get_definition(api, config, config["ontology_id"]), get_definition(api, config, config["agent_id"])
    prefix = f'/workspaces/{config["workspace_id"]}'
    if plan["baselineOntologySha256"] != plan["ontologySha256"] and digest(current_o) == plan["baselineOntologySha256"]:
        # Agent drift must be checked before the first mutation too.
        assert_same_parts(current_a, baseline_a)
        phase("ontology-update-started")
        response = call(api, "POST", prefix+f'/items/{config["ontology_id"]}/updateDefinition', encode_parts(desired_o))
        phase("ontology-update-submitted", responseStatus=response[0], operationId={k.lower():v for k,v in response[1].items()}.get("x-ms-operation-id"))
        finish(api, response)
        current_o = get_definition(api, config, config["ontology_id"])
    assert_same_parts(current_o, desired_o)
    write_tree(output / "saved-ontology", current_o)
    phase("ontology-verified", savedOntologySha256=digest(current_o))
    # The ontology operation may take time; do not overwrite concurrent agent edits.
    current_a = get_definition(api, config, config["agent_id"])
    try:
        assert_publish_preserves(baseline_a, desired_a, current_a)
        already_published = True
    except ValueError:
        already_published = False
    if not already_published:
        if digest(current_a) == plan["baselineAgentSha256"]:
            phase("agent-update-started")
            response = call(api, "POST", prefix+f'/dataAgents/{config["agent_id"]}/updateDefinition', encode_parts(desired_a))
            phase("agent-update-submitted", responseStatus=response[0], operationId={k.lower():v for k,v in response[1].items()}.get("x-ms-operation-id"))
            finish(api, response)
            current_a = get_definition(api, config, config["agent_id"])
        assert_same_parts(current_a, desired_a)
        verify_source_selection(current_a, config, report)
        write_tree(output / "saved-agent", current_a)
        phase("agent-draft-verified", savedAgentSha256=digest(current_a))
        phase("publish-started")
        response = call(api, "POST", prefix+f'/dataAgents/{config["agent_id"]}/staging/publish', {"publishedDescription":"Customer/Jira/Snowflake answers with explicit source-key reconciliation, distinct evidence paths and synthetic-data disclosure."})
        phase("publish-submitted", responseStatus=response[0], operationId={k.lower():v for k,v in response[1].items()}.get("x-ms-operation-id"))
        finish(api, response)
        current_a = get_definition(api, config, config["agent_id"])
    assert_publish_preserves(baseline_a, desired_a, current_a)
    verify_source_selection(current_a, config, report, "published")
    write_tree(output / "published-agent", current_a)
    phase("published-verified", publishedAgentSha256=digest(current_a))
    result = {"status":"published", "verifiedAt":journal["checkedAt"], "ontologySha256":digest(current_o), "agentSha256":digest(current_a),
              "ontologyChangedPaths":plan["ontologyChangedPaths"], "agentChangedPaths":plan["agentChangedPaths"],
              "selectedSnowflakeTables":6,"selectedSnowflakeColumns":61,"physicalRelationshipsPreserved":True,"accessPreserved":True,"queryVerified":False}
    save_json(output / "deployment-result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "deploy"))
    parser.add_argument("--config", type=Path, default=ROOT/"config/demo.json")
    parser.add_argument("--verification", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--apply-reviewed-plan", action="store_true")
    args = parser.parse_args()
    config_path, verification_path, output = (p.expanduser().resolve() for p in (args.config,args.verification,args.output))
    config, report = json.loads(config_path.read_text()), json.loads(verification_path.read_text())
    os.environ["ARVELIS_CONFIG"] = str(config_path)
    import fabric_api as api
    if args.command == "deploy" and not args.apply_reviewed_plan:
        parser.error("Deployment requires --apply-reviewed-plan")
    result = (prepare if args.command == "prepare" else deploy)(api,config,report,output)
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    main()
