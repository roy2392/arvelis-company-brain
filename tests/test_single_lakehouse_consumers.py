"""Offline cutover guards and read routing; no cloud, credentials or fake live proof."""
import copy
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import snowflake_fabric as sf
import evaluate_company_brain_e2e as e2e
import evaluate_snowflake_agent as evaluation
import extend_snowflake_ontology as ontology
import repair_company_brain_joins as joins
from table_locations import ENGINEERING_TABLES, SNOWFLAKE_TABLES, table_locations
import test_snowflake_ontology as ontology_fixtures


def config():
    value = json.loads((ROOT / "config/demo.json").read_text())
    value.update(lakehouse_layout="single",
                 snowflake_landing_lakehouse_id=value["engineering_lakehouse"]["id"])
    return value


class SingleLakehouseConsumerTests(unittest.TestCase):
    def setUp(self):
        self.config = config()
        self.api = SimpleNamespace(token=Mock(return_value="offline-token"), request=Mock())

    def test_six_table_reader_uses_one_target_snowflake_schema_without_copying(self):
        calls = []
        mirror_id = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"
        self.config["snowflake_mirror"] = {"id": mirror_id}
        self.config["shortcut_sources"] = {"snowflake": {
            "workspace_id": self.config["workspace_id"], "item_id": mirror_id,
            "table_paths": {name: "Tables/SCENARIO/" + name for name in SNOWFLAKE_TABLES}}}
        def read(api, config, item, table, schema, **kwargs):
            calls.append((item, table, schema))
            types = {"TEXT": "string", "NUMBER": "decimal", "DATE": "date", "TIMESTAMP_NTZ": "timestamp", "BOOLEAN": "boolean"}
            columns = [{**column, "dataType": types[column["dataType"]]} for column in sf.column_contract()[table]]
            return {"rows": [], "schema": columns, "deltaVersion": 7, "activeFileCount": 2,
                    "deletionVectorsApplied": False, "physicalSchemasVerified": True}
        with patch.object(sf, "read_onelake_table", side_effect=read):
            rows, schemas, snapshots = sf.onelake_destination(self.api, self.config)
        self.assertEqual(set(calls), {(self.config["engineering_lakehouse"]["id"], name, "snowflake")
                                     for name in SNOWFLAKE_TABLES})
        self.assertEqual(set(rows), set(SNOWFLAKE_TABLES))
        self.assertEqual(set(schemas), set(SNOWFLAKE_TABLES))
        self.assertTrue(all(v["physicalSchemasVerified"] for v in snapshots.values()))
        self.api.token.assert_called_once_with("https://storage.azure.com/")
        self.api.request.assert_not_called()

    def test_reference_reader_uses_engineering_schema_on_same_target(self):
        calls = []
        def read(api, config, item, table, schema, columns, **kwargs):
            calls.append((item, table, schema, columns[0]))
            return {"rows": [{columns[0]: "fixture-key"}]}
        with patch.object(sf, "read_onelake_table", side_effect=read):
            self.assertEqual(sf.onelake_reference_sets(self.api, self.config), ({"fixture-key"}, {"fixture-key"}))
        self.assertEqual(set(calls), {
            (self.config["engineering_lakehouse"]["id"], "customer_accounts", "dbo", "AccountId"),
            (self.config["engineering_lakehouse"]["id"], "jira_issues", "dbo", "IssueKey")})

    def test_both_evaluators_resolve_per_source_schema_and_keep_source_groups(self):
        for reader in (e2e.independent_live_data, evaluation.independent_live_rows):
            calls = []
            def read(api, config, item, table, schema, **kwargs):
                calls.append((item, table, schema))
                return {"rows": [], "deltaVersion": 3, "activeFileCount": 1}
            with patch.object(sf, "read_onelake_table", side_effect=read), \
                    patch.object(evaluation, "expected_rows", return_value=[]):
                output = reader(self.api, self.config)
            self.assertEqual(len(calls), 7)
            for item, table, schema in calls:
                self.assertEqual(item, self.config["engineering_lakehouse"]["id"])
                self.assertEqual(schema, "snowflake" if table in SNOWFLAKE_TABLES else "dbo")
            self.assertEqual(len(output[-1]), 7)
            self.assertIn("landing.CUSTOMER_CONTRACTS", output[-1])
            self.assertIn("engineering.jira_issues", output[-1])

    def test_legacy_copy_refuses_shortcut_target_before_any_network_call(self):
        for operation in (
            lambda: sf.build_pipeline(self.config, "not-read", {}),
            lambda: sf.validate_pipeline(self.config, {}),
            lambda: sf.deploy_pipeline(self.api, self.config, {}),
            lambda: sf.run_pipeline(self.api, self.config, "not-read"),
            lambda: ontology.enrich_ontology({}, self.config, {}, {}, "not-read"),
            lambda: ontology.enrich_agent({}, self.config),
            lambda: ontology.mount_source(self.api, self.config, None, None),
            lambda: ontology.select_landing_tables(self.api, self.config),
            lambda: ontology.deploy(self.api, self.config, None, None),
            lambda: ontology.resume_agent(self.api, self.config, None, None),
        ):
            with self.assertRaises(ValueError):
                operation()
        self.api.request.assert_not_called()
        self.api.token.assert_not_called()

    def test_single_join_repair_merges_both_contracts_once_and_is_idempotent(self):
        parts = joins.read_parts(ROOT / "fabric/deployed/2026-11-06/published-agent")
        for path in tuple(parts):
            if "/draft/" in path and path.endswith("/datasource.json"):
                source = json.loads(parts[path])
                if source["artifactId"] != self.config["engineering_lakehouse"]["id"]:
                    del parts[path]
        before = copy.deepcopy(parts)
        repaired = joins.repair_agent(parts, self.config)
        self.assertEqual(parts, before)
        self.assertEqual(joins.repair_agent(repaired, self.config), repaired)
        sources = [json.loads(v) for p, v in repaired.items() if "/draft/" in p and p.endswith("/datasource.json")]
        self.assertEqual(len(sources), 1)
        text = sources[0]["dataSourceInstructions"]
        self.assertIn(joins.unified_source_instructions(self.config), text)
        self.assertEqual(text.count("[" + joins.MARKER + "]"), 1)
        self.assertIn("engineering tables in dbo", text)
        self.assertIn("tables in snowflake", text)
        for filename in ("engineering-source-joins.md", "snowflake-source-joins.md"):
            self.assertIn(joins.instructions(filename), text)

    def test_single_gate_requires_new_target_and_reference_schema_proof(self):
        fixture = ontology_fixtures.SnowflakeOntologyTests()
        fixture.setUp()
        report = copy.deepcopy(fixture.report)
        with self.assertRaises(ValueError):
            ontology.validate_gate(report, self.config, fixture.now)
        report["provenance"]["destination"].update(lakehouseId=self.config["engineering_lakehouse"]["id"], schema="snowflake")
        with self.assertRaisesRegex(ValueError, "engineering schema"):
            ontology.validate_gate(report, self.config, fixture.now)
        report["provenance"]["references"]["schema"] = "dbo"
        self.assertTrue(ontology.validate_gate(report, self.config, fixture.now))
        report["tables"]["FEATURE_DEMAND"]["allRowsSynthetic"] = False
        with self.assertRaises(ValueError):
            ontology.validate_gate(report, self.config, fixture.now)

    def test_azure_binding_and_demo_provenance_follow_explicit_unified_target(self):
        from deploy_remote_mcp import fabric_bound_config
        from test_remote_mcp import TENANT, CLIENT, OTHER, USER, settings
        runtime = {"tenant_id": TENANT, "workspace_id": TENANT, "ontology_id": USER,
            "agent_id": CLIENT, "agent_tool_name": "DataAgent_Unified", "lakehouse_layout": "single",
            "engineering_lakehouse": {"id": OTHER}, "snowflake_landing_lakehouse_id": OTHER}
        foundation = {"subscription_id": USER, "tenant_id": TENANT, "operator_object_id": CLIENT}
        bound = fabric_bound_config(foundation, runtime)
        self.assertEqual(bound["fabric_landing_lakehouse_id"], OTHER)
        self.assertNotIn("table_locations", bound)
        profile = {"profile": "arvelis-synthetic-snowflake-v1", "tenant_id": TENANT,
            "workspace_id": TENANT, "agent_id": CLIENT, "snowflake_landing_lakehouse_id": OTHER}
        runtime["response_provenance"] = profile
        self.assertTrue(settings(config=runtime).demo_provenance)
        runtime["response_provenance"] = profile | {"snowflake_landing_lakehouse_id": USER}
        self.assertFalse(settings(config=runtime).demo_provenance)
        runtime["snowflake_landing_lakehouse_id"] = USER
        with self.assertRaises(ValueError):
            fabric_bound_config(foundation, runtime)

    def test_single_agent_selection_requires_exact_schema_surface_and_live_columns(self):
        fixture = ontology_fixtures.SnowflakeOntologyTests()
        fixture.setUp()
        tables = {"dbo": [], "snowflake": []}
        for table, location in table_locations(self.config).items():
            columns = fixture.report["targetSchemas"].get(table, [{"columnName": "fixture", "dataType": "string"}])
            tables[location["schema"]].append({"type": "lakehouse_tables.table", "display_name": table,
                "is_selected": True, "children": [{"type": "lakehouse_tables.column", "display_name": c["columnName"],
                "is_selected": True, "data_type": c["dataType"]} for c in columns]})
        source = {"type": "lakehouse_tables", "artifactId": self.config["engineering_lakehouse"]["id"],
                  "workspaceId": self.config["workspace_id"], "elements": [
            {"type": "lakehouse_tables.schema", "display_name": schema, "children": children}
            for schema, children in tables.items()]}
        path = "Files/Config/draft/unified/datasource.json"
        def verify(candidate):
            return ontology.verify_source_selection({path: json.dumps(candidate)}, self.config, fixture.report)
        self.assertEqual(verify(source), 61)
        for change in (
            lambda s: s["elements"][1].update(display_name="dbo"),
            lambda s: s["elements"][1]["children"].append(copy.deepcopy(s["elements"][1]["children"][0])),
            lambda s: s["elements"][1]["children"][0]["children"].pop(),
            lambda s: s["elements"][0]["children"].pop(),
            lambda s: s.update(workspaceId="wrong-workspace"),
        ):
            wrong = copy.deepcopy(source)
            change(wrong)
            with self.assertRaises(RuntimeError):
                verify(wrong)
        flattened = copy.deepcopy(source)
        flattened["elements"] = tables["dbo"] + tables["snowflake"]
        with self.assertRaises(RuntimeError):
            verify(flattened)

    def test_only_report_proven_unselected_native_metadata_is_allowed(self):
        from test_snowflake_fabric import NativeMirrorProjectionTests
        fixture = NativeMirrorProjectionTests(); fixture.setUp()
        cfg = fixture.config
        report = {"targetSchemas": {}, "deltaSnapshots": {}}
        for table in SNOWFLAKE_TABLES:
            value = sf.project_native_mirror_result(cfg, table, fixture.result(table))
            report["targetSchemas"][table] = value["schema"]
            report["deltaSnapshots"][table] = {key: value[key] for key in (
                "physicalSchemasVerified", "physicalSchema", "excludedSourceMetadataColumns")}
        schemas = {"dbo": [], "snowflake": []}
        for table, location in table_locations(cfg).items():
            columns = report["targetSchemas"].get(table, [{"columnName": "fixture", "dataType": "string"}])
            children = [{"type": "lakehouse_tables.column", "display_name": c["columnName"],
                         "is_selected": True, "data_type": c["dataType"]} for c in columns]
            if table in SNOWFLAKE_TABLES:
                children.append({"type": "lakehouse_tables.column", "display_name": "METADATA$ROW_ID",
                                 "is_selected": False, "data_type": "string"})
            schemas[location["schema"]].append({"type": "lakehouse_tables.table", "display_name": table,
                                                "is_selected": True, "children": children})
        source = {"type": "lakehouse_tables", "workspaceId": cfg["workspace_id"],
                  "artifactId": cfg["engineering_lakehouse"]["id"], "elements": [
                      {"type": "lakehouse_tables.schema", "display_name": schema, "children": tables}
                      for schema, tables in schemas.items()]}
        def verify(value, proof=report, config=cfg):
            return ontology.verify_source_selection({"Files/Config/draft/unified/datasource.json": json.dumps(value)}, config, proof)
        self.assertEqual(verify(source), 61)
        for mutation in (
            lambda t: t["children"][-1].update(is_selected=True),
            lambda t: t["children"][-1].update(data_type="long"),
            lambda t: t["children"][-1].pop("is_selected"),
            lambda t: t["children"][-1].update(display_name="UNREVIEWED"),
            lambda t: t["children"].append(copy.deepcopy(t["children"][-1])),
            lambda t: t["children"][0].update(is_selected=False),
        ):
            wrong = copy.deepcopy(source); mutation(wrong["elements"][1]["children"][0])
            with self.subTest(mutation=mutation), self.assertRaises(RuntimeError): verify(wrong)
        for key in ("physicalSchema", "excludedSourceMetadataColumns", "physicalSchemasVerified"):
            wrong = copy.deepcopy(report)
            wrong["deltaSnapshots"][SNOWFLAKE_TABLES[0]].pop(key)
            with self.subTest(proof=key), self.assertRaises(RuntimeError): verify(source, wrong)
        wrong = copy.deepcopy(cfg); wrong.pop("snowflake_mirror")
        with self.assertRaises(RuntimeError): verify(source, config=wrong)


if __name__ == "__main__":
    unittest.main()
