import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from brain_activator_rule import append_disabled_rule

CONTAINER = "11111111-1111-4111-8111-111111111111"
EVENT = "22222222-2222-4222-8222-222222222222"
ENTITIES = [
    {"uniqueIdentifier": CONTAINER, "type": "container-v1", "payload": {"name": "Observed container"}},
    {"uniqueIdentifier": EVENT, "type": "timeSeriesView-v1", "payload": {"definition": {
        "type": "Event", "instance": json.dumps({"templateId": "SourceEvent"})}}},
]
SETTINGS = {"source_event": EVENT, "container": CONTAINER, "recipients": ["demo@example.com"],
            "fields": {"priority": "priority", "key_customer": "is_key_customer", "operation": "operation", "simulation": "simulation"}}


class ActivatorRuleTests(unittest.TestCase):
    def test_preserves_graph_and_appends_disabled_rule(self):
        original = copy.deepcopy(ENTITIES)
        result = append_disabled_rule(ENTITIES, **SETTINGS)
        self.assertEqual(ENTITIES, original)
        self.assertEqual(result[:-1], original)
        definition = result[-1]["payload"]["definition"]
        self.assertEqual(definition["settings"], {"shouldRun": False, "shouldApplyRuleOnUpdate": False})
        template = json.loads(definition["instance"])
        self.assertEqual(template["templateId"], "EventTrigger")
        self.assertEqual([s["name"] for s in template["steps"]], ["FieldsDefaultsStep"] + ["EventDetectStep"] * 4 + ["ActStep"])
        selector = template["steps"][0]["rows"][0]
        self.assertEqual(selector["name"], "EventSelector")
        self.assertEqual(selector["arguments"][0]["arguments"][0]["value"], EVENT)
        conditions = [s["rows"][1]["arguments"][-1]["value"] for s in template["steps"][1:-1]]
        self.assertEqual(conditions, ["P1", True, "created", True])

    def test_rejects_missing_source_and_recipients(self):
        with self.assertRaises(ValueError): append_disabled_rule([], **SETTINGS)
        with self.assertRaises(ValueError): append_disabled_rule(ENTITIES, **{**SETTINGS, "recipients": []})
        with self.assertRaises(ValueError): append_disabled_rule(ENTITIES, **{**SETTINGS, "recipients": ["https://teams.microsoft.com/channel"]})

    def test_rejects_nested_fields_without_projection(self):
        fields = {**SETTINGS["fields"], "priority": "payload.priority"}
        with self.assertRaises(ValueError): append_disabled_rule(ENTITIES, **{**SETTINGS, "fields": fields})

    def test_rejects_duplicate_rule(self):
        built = append_disabled_rule(ENTITIES, **SETTINGS)
        with self.assertRaises(ValueError): append_disabled_rule(built, **SETTINGS)


if __name__ == "__main__":
    unittest.main()
