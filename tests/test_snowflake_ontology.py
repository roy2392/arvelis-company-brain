"""Offline integrity and deployment-gate tests for the Snowflake ontology extension."""
import copy
import datetime as dt
import importlib.util
import json
from pathlib import Path
import tempfile
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location("snowflake_ontology", ROOT / "scripts/extend_snowflake_ontology.py")
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class SnowflakeOntologyTests(unittest.TestCase):
    def test_definition_tree_roundtrip_preserves_live_crlf_hash(self):
        parts = {"model.tmdl": "model Model\r\n\tcompatibilityLevel: 1604\r\n", "entities/Example.tmdl": "entity Example\n"}
        with tempfile.TemporaryDirectory() as directory:
            module.write_tree(directory, parts)
            self.assertEqual(module.read_parts(Path(directory)), parts)
            self.assertEqual(module.digest(module.read_parts(Path(directory))), module.digest(parts))

    def setUp(self):
        self.config = json.loads((ROOT / "config/demo.json").read_text())
        self.ontology = module.read_parts(ROOT / "fabric/ArvelisEngineeringOntology")
        self.agent = module.read_parts(ROOT / "fabric/ArvelisEngineeringAgent")
        self.schema = module.sql_schema((ROOT / "sql/snowflake/01-create-and-seed-snowflake.sql").read_text())
        self.now = dt.datetime(2026, 11, 6, 12, tzinfo=dt.timezone.utc)
        self.landing = {"id": self.config["snowflake_landing_lakehouse_id"], "displayName": "ArvelisSnowflakeLanding", "properties": {"sqlEndpointProperties": {"id": "00000000-0000-0000-0000-000000000001", "connectionString": "test.datawarehouse.fabric.microsoft.com"}}}
        counts = json.loads((ROOT / "data/snowflake/manifest.json").read_text())["rows"]
        self.report = {
            "status": "passed", "verifiedAt": self.now.isoformat(), "sourceTargetMatch": True,
            "referencesVerified": True, "featureReferencesVerified": True, "totalRows": 287,
            "physicalSchemasVerified": True,
            "tables": {name: {"rowCount": count, "syntheticRows": count, "primaryKeysUnique": True, "allRowsSynthetic": True, "sha256": "a" * 64} for name, count in counts.items()},
            "targetSchemas": {table: [{"columnName": c, "dataType": {"string": "varchar", "decimal": "decimal", "boolean": "bit", "dateTime": "datetime2"}[t]} for c, t in columns] for table, columns in self.schema.items()},
            "provenance": {
                "source": {"kind": "Snowflake", "database": self.config["snowflake_database"], "schema": self.config["snowflake_schema"]},
                "destination": {"kind": "Fabric", "workspaceId": self.config["workspace_id"], "lakehouseId": self.config["snowflake_landing_lakehouse_id"], "schema": "dbo"},
                "references": {"kind": "Fabric", "lakehouseId": self.config["engineering_lakehouse"]["id"]},
            },
        }

    def test_extension_preserves_every_existing_entity_and_adds_exact_relationships(self):
        original = module.digest(self.ontology)
        result = module.enrich_ontology(self.ontology, self.config, self.landing, self.schema, self.now.isoformat())
        self.assertEqual(module.digest(self.ontology), original)
        for path, value in self.ontology.items():
            if path not in {"model.tmdl", "relationships.tmdl", "entityRelationships.tmdl", "expressions.tmdl"}:
                self.assertEqual(result[path], value)
        self.assertEqual(sum(p.startswith("entities/") for p in result), 15)
        self.assertEqual(sum(p.startswith("tables/") for p in result), 17)
        self.assertIn("fromColumn: CUSTOMER_CONTRACTS.ACCOUNT_ID\n\ttoColumn: customer_accounts.AccountId", result["relationships.tmdl"])
        self.assertIn("fromColumn: ISSUE_FEATURE_LINKS.ISSUE_KEY\n\ttoColumn: jira_issues.IssueKey", result["relationships.tmdl"])
        self.assertIn("not a validated churn prediction", result["entities/CustomerHealthObservation.tmdl"])
        self.assertIn("never multiply ARR", result["rules/FeaturePlanningEvidence.tmdl"])
        self.assertIn("dataType: dateTime", result["tables/CUSTOMER_CONTRACTS.tmdl"])
        self.assertIn("expressionSource: SnowflakeDirectLakeSource", result["tables/CUSTOMER_CONTRACTS.tmdl"])

    def test_repeated_extension_is_rejected_instead_of_duplicating_objects(self):
        first = module.enrich_ontology(self.ontology, self.config, self.landing, self.schema, self.now.isoformat())
        with self.assertRaisesRegex(ValueError, "already present"):
            module.enrich_ontology(first, self.config, self.landing, self.schema, self.now.isoformat())

    def test_live_schema_types_override_ddl_preview_and_schema_drift_is_rejected(self):
        report = copy.deepcopy(self.report)
        columns = report["targetSchemas"]["CUSTOMER_CONTRACTS"]
        next(c for c in columns if c["columnName"] == "ARR_USD")["dataType"] = "bigint"
        mapped = module.effective_schema(self.schema, report)
        self.assertEqual(dict(mapped["CUSTOMER_CONTRACTS"])["ARR_USD"], "int64")
        columns.pop()
        with self.assertRaisesRegex(ValueError, "column names differ"):
            module.effective_schema(self.schema, report)

    def test_gate_accepts_fresh_complete_independent_proof(self):
        self.assertTrue(module.validate_gate(self.report, self.config, self.now))

    def test_gate_rejects_local_or_partial_or_stale_or_wrong_target_proof(self):
        modifications = [
            lambda r: r.update(status="partial"),
            lambda r: r.update(sourceTargetMatch=False),
            lambda r: r.update(referencesVerified=False),
            lambda r: r.update(physicalSchemasVerified=False),
            lambda r: r.update(targetSchemas={}),
            lambda r: r.update(verifiedAt=(self.now-dt.timedelta(days=2)).isoformat()),
            lambda r: r["provenance"]["source"].update(kind="LocalCSV"),
            lambda r: r["provenance"]["destination"].update(lakehouseId="wrong"),
            lambda r: r["provenance"]["references"].update(lakehouseId="wrong"),
            lambda r: r["tables"]["CUSTOMER_CONTRACTS"].update(allRowsSynthetic=False),
            lambda r: r["tables"]["CUSTOMER_CONTRACTS"].update(sha256="missing"),
        ]
        for index, mutate in enumerate(modifications):
            report = copy.deepcopy(self.report)
            mutate(report)
            with self.subTest(case=index), self.assertRaises(ValueError):
                module.validate_gate(report, self.config, self.now)

    def test_agent_retains_base_sources_published_parts_and_adds_all_six_entities(self):
        base = dict(self.agent)
        base["Files/Config/published/stage_config.json"] = '{"aiInstructions":"unchanged published version"}'
        result = module.enrich_agent(base, self.config)
        self.assertEqual(result["Files/Config/published/stage_config.json"], base["Files/Config/published/stage_config.json"])
        source_path = "Files/Config/draft/lakehouse-tables-ArvelisEngineeringData/datasource.json"
        self.assertEqual(result[source_path], base[source_path])
        context = json.loads(result["Files/Config/draft/ontologies/ArvelisEngineeringOntology/ontology.json"])
        self.assertEqual(len(context["elements"]), 15)
        self.assertTrue(all(e["is_selected"] for e in context["elements"]))
        stage = json.loads(result["Files/Config/draft/stage_config.json"])
        self.assertIn("not a churn probability", stage["aiInstructions"])
        self.assertEqual(module.enrich_agent(result, self.config), result)

    def test_prepare_keeps_baselines_and_deterministic_review_hashes(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "review"
            plan = module.prepare(self.config, self.landing, self.ontology, self.agent, output, self.report)
            self.assertEqual(plan["baselineOntologySha256"], module.digest(self.ontology))
            self.assertEqual(module.read_parts(output / "baseline-ontology"), self.ontology)
            self.assertEqual(plan["ontologySha256"], module.digest(module.read_parts(output / "ontology")))
            self.assertEqual(plan["verificationSha256"], module.digest(self.report))
            with self.assertRaisesRegex(ValueError, "empty output"):
                module.prepare(self.config, self.landing, self.ontology, self.agent, output, self.report)

    def test_saved_definition_table_selection_is_scoped_to_landing(self):
        def item(artifact, table):
            return json.dumps({"artifactId": artifact, "elements": [{"children": [{"type": "lakehouse_tables.table", "display_name": table, "is_selected": True}]}]})
        parts = {"Files/Config/draft/a/datasource.json": item(self.landing["id"], "CUSTOMER_CONTRACTS"), "Files/Config/draft/b/datasource.json": item("unrelated", "PRIVATE_TABLE")}
        self.assertEqual(module.selected_source_tables(parts, self.landing["id"]), {"CUSTOMER_CONTRACTS"})

    def test_source_mount_preview_keeps_all_parts_and_never_invents_element_ids(self):
        desired, path = module.mount_preview(self.agent, self.config, self.landing)
        self.assertEqual(set(desired) - set(self.agent), {path})
        self.assertTrue(all(desired[p] == value for p, value in self.agent.items()))
        source = json.loads(desired[path])
        self.assertEqual(source["elements"], [])
        self.assertEqual(source["artifactId"], self.landing["id"])
        with self.assertRaisesRegex(ValueError, "already exists"):
            module.mount_preview(desired, self.config, self.landing)

    def test_readback_requires_actual_source_bindings_and_preserved_entities(self):
        saved = module.enrich_ontology(self.ontology, self.config, self.landing, self.schema, self.now.isoformat())
        self.assertTrue(module.verify_ontology_readback(saved, self.ontology, self.config))
        broken = dict(saved)
        broken["tables/CUSTOMER_CONTRACTS.tmdl"] = broken["tables/CUSTOMER_CONTRACTS.tmdl"].replace("expressionSource: SnowflakeDirectLakeSource", "expressionSource: WrongSource")
        with self.assertRaisesRegex(RuntimeError, "source binding"):
            module.verify_ontology_readback(broken, self.ontology, self.config)
        broken = dict(saved)
        del broken["entities/JiraIssue.tmdl"]
        with self.assertRaisesRegex(RuntimeError, "dropped an existing"):
            module.verify_ontology_readback(broken, self.ontology, self.config)

    def test_agent_readback_requires_all_live_columns_and_types_in_each_stage(self):
        tables = [{"type": "lakehouse_tables.table", "display_name": table, "is_selected": True,
                   "children": [{"type": "lakehouse_tables.column", "display_name": c["columnName"], "is_selected": True, "data_type": c["dataType"]} for c in columns]}
                  for table, columns in self.report["targetSchemas"].items()]
        source = {"artifactId": self.landing["id"], "elements": tables}
        draft = "Files/Config/draft/landing/datasource.json"
        parts = {draft: json.dumps(source), draft.replace("/draft/", "/published/"): json.dumps(source)}
        self.assertEqual(module.verify_source_selection(parts, self.config, self.report), 61)
        self.assertEqual(module.verify_source_selection(parts, self.config, self.report, "published"), 61)
        tables[0]["children"][0]["is_selected"] = False
        parts[draft] = json.dumps(source)
        with self.assertRaisesRegex(RuntimeError, "column is not selected"):
            module.verify_source_selection(parts, self.config, self.report)

    def test_resume_accepts_only_owned_agent_edits_and_rejects_unrelated_changes(self):
        current = module.enrich_agent(self.agent, self.config)
        landing_path = "Files/Config/draft/lakehouse-tables-ArvelisSnowflakeLanding/datasource.json"
        current[landing_path] = json.dumps({"artifactId": self.landing["id"], "workspaceId": self.config["workspace_id"], "type": "lakehouse_tables", "elements": [{"type": "lakehouse_tables.table", "display_name": "CUSTOMER_CONTRACTS", "is_selected": True}]})
        self.assertTrue(module.validate_agent_resume(current, self.agent, self.config))
        modified = dict(current)
        path = "Files/Config/draft/stage_config.json"
        stage = json.loads(modified[path])
        stage["aiInstructions"] += " Unrelated unreviewed instruction."
        modified[path] = json.dumps(stage)
        with self.assertRaisesRegex(ValueError, "Unrelated agent edit"):
            module.validate_agent_resume(modified, self.agent, self.config)
        modified = dict(current)
        modified[landing_path] = current[landing_path].replace("CUSTOMER_CONTRACTS", "UNREVIEWED_TABLE")
        with self.assertRaisesRegex(ValueError, "Unexpected table"):
            module.validate_agent_resume(modified, self.agent, self.config)


if __name__ == "__main__":
    unittest.main()
