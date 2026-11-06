"""Scope, identity and publication guards for the Company Brain join repair."""
import copy
import importlib.util
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location("join_repair", ROOT / "scripts/repair_company_brain_joins.py")
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)

DRAFT = "Files/Config/draft/"
PUBLISHED = "Files/Config/published/"
STAGE = DRAFT + "stage_config.json"
CONTEXT = DRAFT + "ontologies/ArvelisEngineeringOntology/ontology.json"
ENGINEERING = DRAFT + "lakehouse-tables-ArvelisEngineeringData/datasource.json"
LANDING = DRAFT + "lakehouse-tables-ArvelisSnowflakeLanding/datasource.json"


class JoinRepairTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((ROOT / "config/demo.json").read_text())
        self.ontology = module.read_parts(ROOT / "fabric/deployed/2026-11-06/saved-ontology")
        self.agent = module.read_parts(ROOT / "fabric/deployed/2026-11-06/published-agent")

    def published_result(self, desired):
        result = {path: text for path, text in desired.items() if not path.startswith(PUBLISHED)}
        result.update({PUBLISHED + suffix: text for suffix, text in module.stage_parts(desired, "draft").items()})
        result["Files/Config/publish_info.json"] = json.dumps({"description": "Reviewed join repair"})
        return result

    def prepared_plan(self, output):
        report = {"fixture": "source evidence is independently covered by deployment-gate tests"}
        desired_o = module.repair_ontology(self.ontology, self.config)
        desired_a = module.repair_agent(self.agent, self.config)
        for name, parts in (("baseline-ontology", self.ontology), ("baseline-agent", self.agent), ("ontology", desired_o), ("agent", desired_a)):
            module.write_tree(output / name, parts)
        plan = {
            "workspaceId": self.config["workspace_id"], "ontologyId": self.config["ontology_id"],
            "agentId": self.config["agent_id"], "verificationSha256": module.digest(report),
            "baselineOntologySha256": module.digest(self.ontology), "baselineAgentSha256": module.digest(self.agent),
            "ontologySha256": module.digest(desired_o), "agentSha256": module.digest(desired_a),
            "ontologyChangedPaths": module.changed_paths(self.ontology, desired_o),
            "agentChangedPaths": module.changed_paths(self.agent, desired_a),
        }
        module.save_json(output / "plan.json", plan)
        return report, plan, desired_o, desired_a

    def test_ontology_changes_only_reviewed_rules_and_model_reference(self):
        baseline = copy.deepcopy(self.ontology)
        repaired = module.repair_ontology(self.ontology, self.config)
        self.assertEqual(self.ontology, baseline)
        self.assertEqual(set(module.changed_paths(baseline, repaired)), {
            "model.tmdl", module.IMPACT_PATH, module.JOIN_RULE_PATH,
        })
        for path in baseline:
            if path not in {"model.tmdl", module.IMPACT_PATH}:
                self.assertEqual(repaired[path], baseline[path], path)
        self.assertEqual(repaired["relationships.tmdl"], baseline["relationships.tmdl"])
        self.assertEqual(repaired["entityRelationships.tmdl"], baseline["entityRelationships.tmdl"])
        original_tag = re.search(r"lineageTag:\s*(\S+)", baseline[module.IMPACT_PATH])[1]
        self.assertIn("lineageTag: " + original_tag, repaired[module.IMPACT_PATH])
        self.assertIn("ruleReferencedEntity FeatureDemand", repaired[module.IMPACT_PATH])
        self.assertIn("ruleReferencedEntity ProductFeature", repaired[module.IMPACT_PATH])
        self.assertNotIn(module.OLD_IMPACT, repaired[module.IMPACT_PATH])

    def test_agent_changes_only_draft_instruction_fields(self):
        baseline = copy.deepcopy(self.agent)
        repaired = module.repair_agent(self.agent, self.config)
        self.assertEqual(self.agent, baseline)
        self.assertEqual(set(module.changed_paths(baseline, repaired)), {STAGE, ENGINEERING, LANDING})
        self.assertEqual(module.stage_parts(repaired, "published"), module.stage_parts(baseline, "published"))
        self.assertEqual(repaired[CONTEXT], baseline[CONTEXT])
        for path in (ENGINEERING, LANDING):
            before, after = json.loads(baseline[path]), json.loads(repaired[path])
            self.assertTrue(after["dataSourceInstructions"])
            after.pop("dataSourceInstructions")
            before.pop("dataSourceInstructions", None)
            self.assertEqual(after, before, path)
        before, after = json.loads(baseline[STAGE]), json.loads(repaired[STAGE])
        self.assertIn(before["aiInstructions"], after["aiInstructions"])
        before.pop("aiInstructions")
        after.pop("aiInstructions")
        self.assertEqual(after, before)

    def test_repair_is_idempotent_and_preserves_unrelated_instructions(self):
        custom = copy.deepcopy(self.agent)
        retained = "Existing operator instruction: preserve the finance owner's terminology."
        for path in (ENGINEERING, LANDING):
            source = json.loads(custom[path])
            source["dataSourceInstructions"] = retained
            custom[path] = json.dumps(source)
        first_agent = module.repair_agent(custom, self.config)
        self.assertEqual(module.repair_agent(first_agent, self.config), first_agent)
        for path in (ENGINEERING, LANDING):
            text = json.loads(first_agent[path])["dataSourceInstructions"]
            self.assertIn(retained, text)
            self.assertEqual(text.count("[" + module.MARKER + "]"), 1)
        first_ontology = module.repair_ontology(self.ontology, self.config)
        self.assertEqual(module.repair_ontology(first_ontology, self.config), first_ontology)
        self.assertEqual(first_ontology["model.tmdl"].count("ref rule CrossSourceJoinEvidence"), 1)

    def test_archived_saved_ontology_repair_is_byte_exactly_idempotent(self):
        archive = ROOT / "fabric/deployed/2026-11-06/join-repair/saved-ontology"
        saved = module.read_parts(archive)
        for path in (module.IMPACT_PATH, module.JOIN_RULE_PATH):
            self.assertIn("\r\n", saved[path])
            self.assertLess(saved[path].index("\tstatement:"), saved[path].index("\tlineageTag:"))
        repaired = module.repair_ontology(saved, self.config)
        self.assertEqual(module.changed_paths(saved, repaired), [])
        for path, text in repaired.items():
            self.assertEqual(text.encode("utf-8"), (archive / path).read_bytes(), path)

    def test_archived_agent_repair_preserves_unchanged_instruction_part_bytes(self):
        fields = ((STAGE, "aiInstructions"), (ENGINEERING, "dataSourceInstructions"), (LANDING, "dataSourceInstructions"))
        for name in ("saved-agent", "published-agent"):
            with self.subTest(archive=name):
                saved = module.read_parts(ROOT / "fabric/deployed/2026-11-06/join-repair" / name)
                repaired = module.repair_agent(saved, self.config)
                for path, field in fields:
                    if json.loads(saved[path])[field] == json.loads(repaired[path])[field]:
                        self.assertEqual(repaired[path], saved[path], path)
                self.assertEqual(module.repair_agent(repaired, self.config), repaired)
                # Simulate service JSON formatting after the current refinement.
                service_formatted = dict(repaired)
                for path, _ in fields:
                    service_formatted[path] = json.dumps(json.loads(repaired[path]), separators=(",", ":")) + "\r\n"
                self.assertEqual(module.repair_agent(service_formatted, self.config), service_formatted)

    def test_instruction_contract_is_not_hardcoded_to_test_answers(self):
        repaired = module.repair_agent(self.agent, self.config)
        contracts = [module.IMPACT_STATEMENT, module.JOIN_STATEMENT]
        for path, field in ((STAGE, "aiInstructions"), (ENGINEERING, "dataSourceInstructions"), (LANDING, "dataSourceInstructions")):
            text = json.loads(repaired[path])[field]
            contracts.append(text.split("[" + module.MARKER + "]", 1)[1].split("[/" + module.MARKER + "]", 1)[0])
        joined = "\n".join(contracts).lower()
        for fixture_value in ("ainsley", "acct-278", "ca-2495", "ls-1697", "ticket-8446", "ticket-8502", "60000", "60,000", "2027-05-03"):
            self.assertNotIn(fixture_value, joined)

    def test_missing_or_unreviewed_ontology_context_is_rejected(self):
        for path in ("entities/FeatureDemand.tmdl", "entityRelationships.tmdl"):
            missing = dict(self.ontology)
            missing.pop(path)
            with self.subTest(path=path), self.assertRaises(ValueError):
                module.repair_ontology(missing, self.config)
        changed = dict(self.ontology)
        changed[module.IMPACT_PATH] = changed[module.IMPACT_PATH].replace(module.OLD_IMPACT, "A newer rule that must not be overwritten.")
        with self.assertRaises(ValueError):
            module.repair_ontology(changed, self.config)
        changed = module.repair_ontology(self.ontology, self.config)
        changed[module.JOIN_RULE_PATH] = changed[module.JOIN_RULE_PATH].replace(module.JOIN_STATEMENT, "An independently edited join policy.")
        with self.assertRaises(ValueError):
            module.repair_ontology(changed, self.config)

    def test_wrong_ontology_identity_or_missing_entity_selection_is_rejected(self):
        for field in ("artifactId", "workspaceId"):
            wrong = dict(self.agent)
            context = json.loads(wrong[CONTEXT])
            context[field] = "00000000-0000-0000-0000-000000000001"
            wrong[CONTEXT] = json.dumps(context)
            with self.subTest(field=field), self.assertRaises(ValueError):
                module.repair_agent(wrong, self.config)
        missing = dict(self.agent)
        context = json.loads(missing[CONTEXT])
        next(e for e in context["elements"] if e["id"] == "FeatureDemand")["is_selected"] = False
        missing[CONTEXT] = json.dumps(context)
        with self.assertRaises(ValueError):
            module.repair_agent(missing, self.config)

    def test_wrong_missing_or_duplicate_source_is_rejected(self):
        for field, value in (("artifactId", "00000000-0000-0000-0000-000000000001"), ("workspaceId", "00000000-0000-0000-0000-000000000001"), ("type", "kusto")):
            wrong = dict(self.agent)
            source = json.loads(wrong[LANDING])
            source[field] = value
            wrong[LANDING] = json.dumps(source)
            with self.subTest(field=field), self.assertRaises(ValueError):
                module.repair_agent(wrong, self.config)
        missing = dict(self.agent)
        missing.pop(ENGINEERING)
        with self.assertRaises(ValueError):
            module.repair_agent(missing, self.config)
        duplicate = dict(self.agent)
        duplicate[DRAFT + "duplicate-source/datasource.json"] = duplicate[LANDING]
        with self.assertRaises(ValueError):
            module.repair_agent(duplicate, self.config)

    def test_malformed_or_reversed_instruction_markers_are_rejected(self):
        begin, end = "[" + module.MARKER + "]", "[/" + module.MARKER + "]"
        for text in (begin, end, begin + begin + end, end + "Unrelated text" + begin):
            with self.subTest(text=text), self.assertRaises(ValueError):
                module.replace_block(text, "Reviewed replacement")

    def test_readback_allows_formatting_only_and_rejects_real_drift(self):
        expected = {"config.json": '{"a":1,"b":true}', "rule.tmdl": "rule Example\n\tstatement: Exact keys only.\n"}
        formatted = {"config.json": '{\n "b": true, "a": 1\n}', "rule.tmdl": "rule Example\r\n\r\n\tstatement: Exact keys only.  \r\n"}
        self.assertTrue(module.assert_same_parts(formatted, expected))
        for changed in ({**expected, "new.json": "{}"}, {"config.json": expected["config.json"]}, {**expected, "rule.tmdl": expected["rule.tmdl"].replace("Exact keys only.", "Names can be guessed.")}):
            with self.subTest(parts=list(changed)), self.assertRaises(ValueError):
                module.assert_same_parts(changed, expected)

    def test_rule_readback_accepts_scalar_order_only_and_preserves_values_and_refs(self):
        lineage = "\tlineageTag: 00000000-0000-0000-0000-000000000001"
        statement = "\tstatement: Reconcile exact account and issue keys only."
        references = "\tref entityType CustomerAccount\n\tref entityType JiraIssue\n"
        expected_text = "rule Example\n" + lineage + "\n" + statement + "\n" + references
        service_text = ("rule Example\n\n" + statement + "\n" + lineage + "\n\n" + references).replace("\n", "\r\n")
        expected = {"rules/Example.tmdl": expected_text}
        self.assertTrue(module.assert_same_parts({"rules/Example.tmdl": service_text}, expected))

        drift_cases = {
            "statement": service_text.replace("exact account and issue keys only", "customer names"),
            "lineage": service_text.replace("00000000-0000-0000-0000-000000000001", "00000000-0000-0000-0000-000000000002"),
            "missing_reference": service_text.replace("\tref entityType JiraIssue\r\n", ""),
            "changed_reference": service_text.replace("ref entityType JiraIssue", "ref entityType ProductFeature"),
            "reference_order": service_text.replace("\tref entityType CustomerAccount\r\n\tref entityType JiraIssue", "\tref entityType JiraIssue\r\n\tref entityType CustomerAccount"),
            "duplicate_statement": service_text + statement + "\r\n",
            "duplicate_lineage": service_text + lineage + "\r\n",
        }
        for reason, changed in drift_cases.items():
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                module.assert_same_parts({"rules/Example.tmdl": changed}, expected)

        # Scalar-order normalization is confined to rule definitions.
        with self.assertRaises(ValueError):
            module.assert_same_parts(
                {"entityType.tmdl": service_text.replace("rule Example", "entityType Example")},
                {"entityType.tmdl": expected_text.replace("rule Example", "entityType Example")},
            )

    def test_publication_matches_desired_draft_and_preserves_shared_metadata(self):
        desired = module.repair_agent(self.agent, self.config)
        published = self.published_result(desired)
        self.assertTrue(module.assert_publish_preserves(self.agent, desired, published))
        self.assertEqual(module.stage_parts(published, "published"), module.stage_parts(desired, "draft"))
        bad_cases = []
        bad = dict(published)
        bad[PUBLISHED + "stage_config.json"] = self.agent[PUBLISHED + "stage_config.json"]
        bad_cases.append(bad)
        bad = dict(published)
        source = json.loads(bad[LANDING])
        source["elements"] = []
        bad[LANDING] = json.dumps(source)
        bad_cases.append(bad)
        bad = dict(published)
        bad["Files/Config/data_agent.json"] = '{"unexpected":"new metadata"}'
        bad_cases.append(bad)
        bad = dict(published)
        bad["unrelated-added-part.json"] = "{}"
        bad_cases.append(bad)
        for index, bad in enumerate(bad_cases):
            with self.subTest(case=index), self.assertRaises(ValueError):
                module.assert_publish_preserves(self.agent, desired, bad)

    def test_resume_polls_recorded_operation_before_further_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            report, plan, desired_o, desired_a = self.prepared_plan(output)
            operation_id = "00000000-0000-0000-0000-000000000001"
            module.save_json(output / "operation-phase.json", {
                "planSha256": module.digest(plan), "phase": "ontology-update-submitted",
                "operationId": operation_id, "responseStatus": 202,
            })
            live = {self.config["ontology_id"]: desired_o, self.config["agent_id"]: self.agent}
            events = []

            def read_definition(api, config, item):
                events.append("read:" + item)
                return copy.deepcopy(live[item])

            def call(api, method, url, body):
                events.append("write:" + url)
                self.assertEqual(method, "POST")
                self.assertIn(self.config["agent_id"], url)
                if url.endswith("/updateDefinition"):
                    live[self.config["agent_id"]] = desired_a
                elif url.endswith("/staging/publish"):
                    live[self.config["agent_id"]] = self.published_result(desired_a)
                else:
                    self.fail("Unexpected mutation " + url)
                return 200, {}, None

            def finish(api, response):
                events.append("poll:" + response[1].get("x-ms-operation-id", "inline"))

            with patch.object(module, "validate_gate"), patch.object(module, "resolve"), patch.object(module, "verify_source_selection", return_value=61), patch.object(module, "get_definition", side_effect=read_definition), patch.object(module, "call", side_effect=call) as writes, patch.object(module, "finish", side_effect=finish):
                result = module.deploy(object(), self.config, report, output)
            self.assertEqual(events[0], "poll:" + operation_id)
            self.assertEqual(writes.call_count, 2)
            self.assertEqual(result["status"], "published")

    def test_uncertain_or_failed_prior_operation_never_resubmits(self):
        cases = [
            {"phase": "ontology-update-started"},
            {"phase": "publish-submitted", "responseStatus": 202, "operationId": None},
            {"phase": "agent-update-submitted", "responseStatus": 202, "operationId": "00000000-0000-0000-0000-000000000001"},
        ]
        for prior in cases:
            with self.subTest(phase=prior["phase"]), tempfile.TemporaryDirectory() as directory:
                output = Path(directory)
                report, plan, _, _ = self.prepared_plan(output)
                module.save_json(output / "operation-phase.json", {"planSha256": module.digest(plan), **prior})
                with patch.object(module, "validate_gate"), patch.object(module, "resolve") as resolve, patch.object(module, "get_definition") as reads, patch.object(module, "call") as writes, patch.object(module, "finish", side_effect=RuntimeError("Prior operation did not succeed")):
                    with self.assertRaises(RuntimeError):
                        module.deploy(object(), self.config, report, output)
                resolve.assert_not_called()
                reads.assert_not_called()
                writes.assert_not_called()

    def test_agent_edit_during_ontology_update_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            report, _, desired_o, _ = self.prepared_plan(output)
            live = {self.config["ontology_id"]: self.ontology, self.config["agent_id"]: self.agent}
            mutations = []

            def call(api, method, url, body):
                mutations.append(url)
                if self.config["ontology_id"] not in url:
                    self.fail("Agent mutation attempted after an unrelated concurrent edit")
                live[self.config["ontology_id"]] = desired_o
                concurrent = dict(self.agent)
                source = json.loads(concurrent[ENGINEERING])
                source["userDescription"] = "An unrelated editor's new source description"
                concurrent[ENGINEERING] = json.dumps(source)
                live[self.config["agent_id"]] = concurrent
                return 200, {}, None

            with patch.object(module, "validate_gate"), patch.object(module, "resolve"), patch.object(module, "get_definition", side_effect=lambda api, config, item: copy.deepcopy(live[item])), patch.object(module, "call", side_effect=call), patch.object(module, "finish"):
                with self.assertRaises(ValueError):
                    module.deploy(object(), self.config, report, output)
            self.assertEqual(len(mutations), 1)

    def test_instruction_only_deployment_skips_ontology_write_and_rereads_agent(self):
        self.ontology = module.read_parts(ROOT / "fabric/deployed/2026-11-06/join-repair/saved-ontology")
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            report, plan, desired_o, desired_a = self.prepared_plan(output)
            self.assertEqual(plan["baselineOntologySha256"], plan["ontologySha256"])
            live = {self.config["ontology_id"]: desired_o, self.config["agent_id"]: self.agent}
            events = []

            def read_definition(api, config, item):
                events.append("read:" + item)
                return copy.deepcopy(live[item])

            def call(api, method, url, body):
                self.assertEqual(events.count("read:" + self.config["agent_id"]), 2 if url.endswith("/updateDefinition") else 3)
                self.assertIn(self.config["agent_id"], url)
                events.append("write:" + url)
                if url.endswith("/updateDefinition"):
                    live[self.config["agent_id"]] = desired_a
                elif url.endswith("/staging/publish"):
                    live[self.config["agent_id"]] = self.published_result(desired_a)
                else:
                    self.fail("Unexpected mutation " + url)
                return 200, {}, None

            with patch.object(module, "validate_gate"), patch.object(module, "resolve"), patch.object(module, "verify_source_selection", return_value=61), patch.object(module, "get_definition", side_effect=read_definition), patch.object(module, "call", side_effect=call) as writes, patch.object(module, "finish"):
                result = module.deploy(object(), self.config, report, output)
            self.assertEqual(writes.call_count, 2)
            self.assertEqual(result["ontologyChangedPaths"], [])
            self.assertEqual(result["status"], "published")


if __name__ == "__main__":
    unittest.main()
