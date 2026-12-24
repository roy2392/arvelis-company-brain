"""Append a disabled P1/key-customer demo rule to a real Activator readback.

This is an offline definition builder, not an Activator deployment. The
Eventstream sink must first create its SourceEvent; no source IDs are invented.
The caller must supply observed flat field mappings and explicit recipients.
"""
from __future__ import annotations
import argparse
import copy
import json
from pathlib import Path
import re
import uuid


def argument(name, value):
    return {"name": name, "type": "boolean" if isinstance(value, bool) else "string", "value": value}


def append_disabled_rule(entities, *, source_event, container, recipients, fields):
    indexed = {item["uniqueIdentifier"]: item for item in entities}
    if len(indexed) != len(entities):
        raise ValueError("Duplicate entity IDs in source readback")
    for identity in (source_event, container):
        uuid.UUID(identity)
    event = indexed.get(source_event, {})
    if event.get("type") != "timeSeriesView-v1" or event.get("payload", {}).get("definition", {}).get("type") != "Event":
        raise ValueError("SourceEvent must exist in the decoded live readback")
    instance = json.loads(event["payload"]["definition"]["instance"])
    if instance.get("templateId") != "SourceEvent":
        raise ValueError("Expected the Eventstream sink-created SourceEvent")
    if indexed.get(container, {}).get("type") != "container-v1":
        raise ValueError("An existing source container is required")
    if not recipients or any(not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", r) for r in recipients):
        raise ValueError("Explicit Teams recipient email addresses are required")
    required = {"priority", "key_customer", "operation", "simulation"}
    if set(fields) != required or any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", f) for f in fields.values()):
        raise ValueError("Map all four observed flat fields before building the rule")
    if any(item.get("payload", {}).get("name") == "Simulated P1 for key customer" for item in entities):
        raise ValueError("Rule already exists; use read-modify-write review instead of appending a duplicate")
    def step(name, rows):
        return {"name": name, "id": str(uuid.uuid4()), "rows": rows}
    steps = [step("FieldsDefaultsStep", [{"name": "EventSelector", "kind": "Event", "arguments": [
        {"name": "event", "kind": "EventReference", "type": "complex", "arguments": [argument("entityId", source_event)]}]}])]
    for field, expected in (("priority", "P1"), ("key_customer", True), ("operation", "created"), ("simulation", True)):
        kind = "LogicalValueCondition" if isinstance(expected, bool) else "TextValueCondition"
        steps.append(step("EventDetectStep", [
            {"name": "EventFieldSelector", "kind": "EventField", "arguments": [argument("fieldName", fields[field])]},
            {"name": kind, "kind": kind, "arguments": [argument("op", "IsEqual" if isinstance(expected, bool) else "IsEqualTo"), argument("value", expected)]}]))
    steps.append(step("ActStep", [{"name": "TeamsBinding", "kind": "TeamsMessage", "arguments": [
        argument("messageLocale", ""),
        {"name": "recipients", "type": "array", "values": [{"type": "string", "value": r} for r in recipients]},
        {"name": "headline", "type": "array", "values": [{"type": "string", "value": "[SIMULATION] P1 issue opened for a key customer"}]},
        {"name": "optionalMessage", "type": "array", "values": [{"type": "string", "value": "Synthetic Company Brain alert verification. No customer incident is asserted."}]},
        {"name": "additionalInformation", "type": "array", "values": []}]}]))
    rule = {"uniqueIdentifier": str(uuid.uuid4()), "type": "timeSeriesView-v1", "payload": {
        "name": "Simulated P1 for key customer", "description": "Created by: skills-for-fabric",
        "parentContainer": {"targetUniqueIdentifier": container}, "definition": {
            "type": "Rule", "instance": json.dumps({"templateId": "EventTrigger", "templateVersion": "1.2.4", "steps": steps}, separators=(",", ":")),
            "settings": {"shouldRun": False, "shouldApplyRuleOnUpdate": False}}}}
    return copy.deepcopy(entities) + [rule]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readback", required=True, type=Path)
    parser.add_argument("--settings", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = append_disabled_rule(json.loads(args.readback.read_text()), **json.loads(args.settings.read_text()))
    from fabric_source_shortcuts import private_write
    private_write(args.output, result)
    print(json.dumps({"status": "local-disabled-definition", "deployed": False, "output": str(args.output)}))


if __name__ == "__main__":
    main()
