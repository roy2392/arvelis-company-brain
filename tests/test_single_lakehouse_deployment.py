"""Offline contract tests for one-Lakehouse bootstrap and safe migration prep."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import deploy_fabric_solution as deploy
from table_locations import (
    ENGINEERING_TABLES, SNOWFLAKE_TABLES, RTI_TABLES,
    table_locations, resolve_table_location,
)


def uid(number):
    return str(uuid.UUID(int=number))


def lakehouse(number, name):
    return {"id": uid(number), "displayName": name, "properties": {"sqlEndpointProperties": {
        "id": uid(number + 100), "connectionString": "fixture.datawarehouse.fabric.microsoft.com",
        "provisioningStatus": "Success"}}}


def sources():
    return {"snowflake": {"workspace_id": uid(2), "item_id": uid(20),
                "table_paths": {t: "Tables/REFERENCE/" + t for t in SNOWFLAKE_TABLES}},
            "rti": {"workspace_id": uid(2), "item_id": uid(21),
                "table_paths": {t: "Tables/" + t for t in RTI_TABLES}}}


def config():
    return {"tenant_id": uid(1), "workspace_id": uid(2), "workspace_name": "Client Single",
            "name_prefix": "Client", "data_profile": "bundled-demo", "jira_connection_id": uid(3),
            "snowflake_connection_id": uid(4), "snowflake_database": "DEMO", "snowflake_schema": "REFERENCE",
            "snowflake_warehouse": "DEMO_WH", "engineering_lakehouse": lakehouse(5, "ClientEngineeringData"),
            "snowflake_landing_lakehouse": lakehouse(6, "ClientSnowflakeLanding"),
            "snowflake_landing_lakehouse_id": uid(6), "ontology_id": uid(7), "agent_id": uid(8),
            "normalization_notebook_id": uid(9), "eventhouse_database": {"id": uid(10),
                "properties": {"queryServiceUri": "https://fixture.kusto.fabric.microsoft.com"}}}


class LocationTests(unittest.TestCase):
    def test_resolver_preserves_minimal_legacy_reader_and_nonschema_storage(self):
        minimal = {"workspace_id": uid(2), "snowflake_landing_lakehouse_id": uid(6)}
        self.assertEqual(resolve_table_location(minimal, "CUSTOMER_CONTRACTS")["item_id"], uid(6))
        self.assertIsNone(resolve_table_location(config(), "jira_issues")["schema"])
        self.assertEqual(len(table_locations(config())), 17)
        with self.assertRaises(ValueError):
            resolve_table_location(minimal, "CUSTOMER_CONTRACTS", "engineering")

    def test_single_migration_prep_is_offline_and_cannot_silently_keep_old_binding(self):
        original = config()
        original["response_provenance"] = {"old": "binding"}
        original["snowflake_pipeline_id"] = uid(30)
        original["jira_pipeline_id"] = uid(31)
        original["github_pipeline_id"] = uid(32)
        before = copy.deepcopy(original)
        prepared = deploy.prepare_single_lakehouse_config(original, sources())
        self.assertEqual(original, before)
        self.assertNotIn("response_provenance", prepared)
        for source in ("snowflake", "jira", "github"):
            self.assertNotIn(source + "_pipeline_id", prepared)
        locations = table_locations(prepared)
        self.assertEqual(len(locations), 17)
        self.assertEqual({x["item_id"] for x in locations.values()}, {uid(5)})
        self.assertEqual({locations[t]["schema"] for t in ENGINEERING_TABLES}, {"dbo"})
        self.assertEqual({locations[t]["storage_mode"] for t in SNOWFLAKE_TABLES}, {"internal_shortcut"})
        self.assertEqual({locations[t]["schema"] for t in SNOWFLAKE_TABLES}, {"snowflake"})
        stale = copy.deepcopy(prepared)
        stale["snowflake_landing_lakehouse_id"] = uid(6)
        with self.assertRaisesRegex(ValueError, "stale"):
            table_locations(stale)
        stale = copy.deepcopy(prepared)
        stale["table_locations"]["CUSTOMER_CONTRACTS"]["schema"] = "dbo"
        with self.assertRaisesRegex(ValueError, "Saved"):
            table_locations(stale)

    def test_manifest_exactly_matches_both_reviewed_schema_contracts(self):
        engineering = json.loads((deploy.ROOT / "config/contracts/engineering-schema.json").read_text())["tables"]
        snowflake = json.loads((deploy.ROOT / "config/contracts/snowflake-schema.json").read_text())["tables"]
        self.assertEqual(set(ENGINEERING_TABLES), set(engineering))
        self.assertEqual(set(SNOWFLAKE_TABLES), set(snowflake))
        self.assertFalse(set(RTI_TABLES) & set(table_locations(config())))


class ShortcutTests(unittest.TestCase):
    def setUp(self):
        self.config = deploy.prepare_single_lakehouse_config(config(), sources())
        self.desired = deploy.shortcut_definitions(self.config)

    def test_definitions_are_six_semantic_and_four_unselected_raw_shortcuts(self):
        self.assertEqual(len(self.desired), 10)
        self.assertEqual({s["name"] for s in self.desired if s["path"] == "Tables/snowflake"}, set(SNOWFLAKE_TABLES))
        self.assertEqual({s["name"] for s in self.desired if s["path"] == "Files/raw"}, set(RTI_TABLES))
        for bad_path in ("https://untrusted.invalid/table", "Tables/../outside", "Tables/a?sig=value", "Tables//table", ["Tables", "table"]):
            bad = copy.deepcopy(self.config)
            bad["shortcut_sources"]["snowflake"]["table_paths"][SNOWFLAKE_TABLES[0]] = bad_path
            with self.subTest(path=bad_path), self.assertRaises(ValueError):
                deploy.shortcut_definitions(bad)

    def test_conflict_anywhere_aborts_before_creating_any_shortcut(self):
        conflict = copy.deepcopy(self.desired[-1])
        conflict["target"]["oneLake"]["itemId"] = uid(99)
        with patch.object(deploy, "shortcut_source_readback"), patch.object(deploy, "list_all", return_value=[conflict]), \
                patch.object(deploy, "call") as request, self.assertRaisesRegex(ValueError, "refusing overwrite"):
            deploy.ensure_shortcuts(None, self.config, create_missing=True)
        request.assert_not_called()

    def test_read_only_default_and_exact_resume_after_partial_creation(self):
        existing = copy.deepcopy(self.desired[:3])
        for item in existing:
            item["target"]["type"] = "OneLake"
        requests = []
        def call(api, method, path, body):
            self.assertEqual(method, "POST")
            self.assertTrue(path.endswith("?shortcutConflictPolicy=Abort"))
            requests.append(copy.deepcopy(body))
            existing.append(copy.deepcopy(body))
            return 201, {}, body
        with patch.object(deploy, "shortcut_source_readback"), patch.object(deploy, "list_all", side_effect=lambda *a: copy.deepcopy(existing)), \
                patch.object(deploy, "call", side_effect=call):
            with self.assertRaisesRegex(ValueError, "missing"):
                deploy.ensure_shortcuts(None, self.config)
            self.assertEqual(requests, [])
            receipt = deploy.ensure_shortcuts(None, self.config, create_missing=True)
            self.assertEqual(len(receipt["created"]), 7)
            self.assertFalse(receipt["sourceContentsVerified"])
            self.assertEqual(deploy.ensure_shortcuts(None, self.config, create_missing=True)["created"], [])
            self.assertEqual(len(requests), 7)

    def test_readback_drift_or_unexpected_source_type_is_rejected(self):
        with patch.object(deploy, "call", return_value=(200, {}, {"id": uid(20), "type": "Lakehouse"})):
            with self.assertRaisesRegex(ValueError, "source type"):
                deploy.shortcut_source_readback(None, self.config)
        with patch.object(deploy, "shortcut_source_readback"), patch.object(deploy, "list_all", side_effect=[[], []]), \
                patch.object(deploy, "call", return_value=(201, {}, {})), self.assertRaisesRegex(ValueError, "readback"):
            deploy.ensure_shortcuts(None, self.config, create_missing=True)

    def test_leading_slash_parent_readback_resumes_without_post_and_targets_stay_strict(self):
        existing = copy.deepcopy(self.desired)
        for item in existing:
            item["path"] = "/" + item["path"]
        with patch.object(deploy, "shortcut_source_readback"), patch.object(deploy, "list_all", return_value=existing), \
                patch.object(deploy, "call") as request:
            self.assertEqual(deploy.ensure_shortcuts(None, self.config)["created"], [])
            self.assertEqual(deploy.ensure_shortcuts(None, self.config, create_missing=True)["created"], [])
            request.assert_not_called()
            existing[0]["target"]["oneLake"]["path"] = "/" + existing[0]["target"]["oneLake"]["path"]
            with self.assertRaisesRegex(ValueError, "differs"):
                deploy.ensure_shortcuts(None, self.config, create_missing=True)
            request.assert_not_called()
        self.assertEqual(deploy._shortcut_parent_path("//Tables/snowflake"), "//Tables/snowflake")

    def test_runtime_shortcut_target_cannot_escape_reviewed_plan_or_journal(self):
        reviewed = {"spec": {"lakehouse_layout": "single", "shortcut_sources": sources()},
                    "specSha256": "fixture", "workspace": {"id": uid(2)}}
        journal = {"specSha256": "fixture", "items": {"engineering": uid(5)}}
        deploy.validate_runtime_shortcut_scope(self.config, reviewed, journal)
        for changed in ("workspace_id", "shortcut_sources", "engineering_lakehouse"):
            bad = copy.deepcopy(self.config)
            bad[changed] = {} if changed != "workspace_id" else uid(99)
            with self.subTest(field=changed), self.assertRaisesRegex(ValueError, "Runtime shortcut targets"):
                deploy.validate_runtime_shortcut_scope(bad, reviewed, journal)


class DefinitionTests(unittest.TestCase):
    def setUp(self):
        self.config = deploy.prepare_single_lakehouse_config(config(), sources())

    def test_ontology_has_one_physical_source_and_exact_per_table_schemas(self):
        baseline = deploy.read_parts(deploy.ONTOLOGY_TEMPLATE)
        parts = deploy.rebind_ontology(self.config, "ClientEngineeringOntology")
        self.assertEqual(parts["expressions.tmdl"].count("expression "), 1)
        self.assertNotIn("SnowflakeDirectLakeSource", "\n".join(parts.values()))
        self.assertNotIn(uid(6), "\n".join(parts.values()))
        for table, location in table_locations(self.config).items():
            value = parts["tables/" + table + ".tmdl"]
            self.assertIn("schemaName: " + location["schema"], value)
            self.assertIn("expressionSource: DirectLakeSource", value)
        self.assertEqual(len([p for p in parts if p.startswith("entities/")]), 15)
        unchanged = [p for p in baseline if p.startswith(("entities/", "rules/", "namespaces/"))
                     or p in {"model.tmdl", "database.tmdl", "relationships.tmdl", "entityRelationships.tmdl"}]
        for path in unchanged:
            self.assertEqual(parts[path], baseline[path], path)
        # Table lineage/property IDs are preserved; only physical source fields
        # change. All source URLs point to the one current Lakehouse.
        import re
        for table in table_locations(self.config):
            path = "tables/" + table + ".tmdl"
            strip_sources = lambda value: re.sub(r"(?m)^\s*(schemaName|expressionSource):.*$", "", value)
            self.assertEqual(strip_sources(parts[path]), strip_sources(baseline[path]))
        urls = re.findall(r'AzureStorage.DataLake\("([^"]+)"', parts["expressions.tmdl"])
        self.assertEqual(urls, [f'https://onelake.dfs.fabric.microsoft.com/{uid(2)}/{uid(5)}'])

    def test_one_agent_source_preserves_both_families_without_foreign_ids(self):
        parts = deploy.agent_seed(self.config, "ClientEngineeringOntology", "ClientEngineeringAgent")
        entries = [json.loads(v) for p, v in parts.items() if p.endswith("/datasource.json")]
        self.assertEqual(len(entries), 1)
        source = entries[0]
        self.assertEqual(source["artifactId"], uid(5))
        self.assertEqual(source["elements"], [])
        self.assertIn("dbo", source["dataSourceInstructions"])
        self.assertIn("snowflake", source["dataSourceInstructions"])
        self.assertIn("case_issues", source["dataSourceInstructions"])
        self.assertIn("FEATURE_DEMAND", source["dataSourceInstructions"])
        self.assertNotIn(uid(6), json.dumps(parts))

    def test_schema_discovery_selects_requested_schema_and_ignores_rti(self):
        prefix = f'/workspaces/{uid(2)}/dataAgents/{uid(8)}/staging/datasources'
        def listing(api, path):
            if path == prefix:
                return [{"id": "source", "lakehouseReference": {"itemId": uid(5)}}]
            if "rootId=snowflake" in path:
                return [{"id": "contracts", "type": "Table", "displayName": "CUSTOMER_CONTRACTS", "state": "Available", "isSelected": False}]
            if "rootId=contracts" in path:
                return [{"id": "column", "type": "Column", "displayName": "CONTRACT_ID", "isSelected": False}]
            if path.endswith("/elements"):
                return [{"id": name, "type": "Schema", "displayName": name, "hasSubElements": True} for name in ("dbo", "snowflake", "rti")]
            raise AssertionError("Unexpected schema traversal: " + path)
        with patch.object(deploy, "list_all", side_effect=listing), patch.object(deploy, "call", return_value=(200, {}, {"isSelected": True})) as request:
            result = deploy.select_tables(None, self.config, uid(5), {"CUSTOMER_CONTRACTS": ["CONTRACT_ID"]}, "snowflake")
        self.assertEqual(result, {"CUSTOMER_CONTRACTS": ["CONTRACT_ID"]})
        self.assertEqual(request.call_count, 2)
        self.assertTrue(all("contracts" in c.args[2] or "column" in c.args[2] for c in request.call_args_list))

    def test_single_refresh_remains_batch_and_never_writes_to_shortcuts(self):
        definition = deploy.refresh_pipeline(self.config, {"properties": {"activities": []}})
        activities = definition["properties"]["activities"]
        self.assertEqual(len(activities), 5)  # Jira + three generated GitHub + notebook.
        self.assertIn("batch", definition["properties"]["description"])
        self.assertEqual(activities[-1]["dependsOn"], [{"activity": "Generate_GitHubCommits", "dependencyConditions": ["Succeeded"]}])
        with self.assertRaisesRegex(ValueError, "cannot run Snowflake Copy"):
            deploy.refresh_pipeline(self.config, {"properties": {"activities": [{"name": "CopySnowflake"}]}})

    def test_mirror_metadata_requires_physical_string_proof_and_stays_unselected(self):
        from snowflake_fabric import native_mirror_business_columns
        self.config["snowflake_mirror"] = {"id": uid(20)}
        names = native_mirror_business_columns(self.config, "CUSTOMER_CONTRACTS")
        fields = [{"columnName": name, "dataType": "string"} for name in names]
        fields.append({"columnName": "METADATA$ROW_ID", "dataType": "string"})
        columns = [{"id": name, "type": "Column", "displayName": name, "isSelected": True} for name in names]
        columns.append({"id": "metadata", "type": "Column", "displayName": "METADATA$ROW_ID", "isSelected": True})
        def listing(api, path):
            if path.endswith("/datasources"):
                return [{"id": "source", "lakehouseReference": {"itemId": uid(5)}}]
            if "rootId=snowflake" in path:
                return [{"id": "contracts", "type": "Table", "displayName": "CUSTOMER_CONTRACTS", "state": "Available", "isSelected": True}]
            if "rootId=contracts" in path:
                return columns
            return [{"id": "snowflake", "type": "Schema", "displayName": "snowflake", "hasSubElements": True}]
        def run(proof):
            return deploy.select_tables(None, self.config, uid(5), {"CUSTOMER_CONTRACTS": names}, "snowflake", proof)
        with patch.object(deploy, "list_all", side_effect=listing), \
                patch.object(deploy, "call", return_value=(200, {}, {"isSelected": False})) as request:
            self.assertEqual(run({"CUSTOMER_CONTRACTS": fields}), {"CUSTOMER_CONTRACTS": list(names)})
            request.assert_called_once()
            self.assertEqual(request.call_args.args[3], {"isSelected": False})
            self.assertIn("id=metadata", request.call_args.args[2])
            request.reset_mock()
            for bad in (None, {"CUSTOMER_CONTRACTS": fields[:-1]},
                        {"CUSTOMER_CONTRACTS": fields[:-1] + [{"columnName": "METADATA$ROW_ID", "dataType": "long"}]}):
                with self.subTest(proof=bad), self.assertRaisesRegex(ValueError, "metadata"):
                    run(bad)
                request.assert_not_called()
            columns.append({"id": "other", "type": "Column", "displayName": "OTHER_METADATA", "isSelected": False})
            with self.assertRaisesRegex(ValueError, "columns differ"):
                run({"CUSTOMER_CONTRACTS": fields})
            request.assert_not_called()

    def test_adoption_export_never_imports_target_lakehouse_twice(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mirroring.json"
            path.write_text('{"properties": {}}')
            self.config["snowflake_mirror"] = {"id": uid(20), "name": "ClientMirror", "definition_path": str(path)}
            journal = {"items": {key: uid(40 + n) for n, key in enumerate(("eventhouse", "events", "jira_pipeline", "github_pipeline", "refresh", "normalization"))}}
            exported = deploy.fabric_adoption_inputs(self.config, journal, Path(directory))
            self.assertFalse(exported["manage_landing_lakehouse"])
            self.assertFalse(exported["manage_snowflake_pipeline"])
            self.assertIsNone(exported["existing_landing_lakehouse_id"])
            self.assertIsNone(exported["existing_snowflake_pipeline_id"])
            self.assertEqual(exported["existing_engineering_lakehouse_id"], uid(5))
            self.assertEqual(set(exported["bootstrap_items"]), {"eventhouse", "events", "refresh", "normalization"})
            clean_journal = {"items": {k: v for k, v in journal["items"].items()
                                       if k not in {"jira_pipeline", "github_pipeline"}}}
            self.assertEqual(deploy.fabric_adoption_inputs(self.config, clean_journal, Path(directory)), exported)
            self.assertEqual(exported["snowflake_mirror"], self.config["snowflake_mirror"])
            self.assertEqual(len(exported["onelake_shortcuts"]), 10)
            self.assertEqual(exported["onelake_shortcuts"]["JiraIssues"]["path"], "Files/raw")
            self.assertEqual(exported["onelake_shortcuts"]["CUSTOMER_CONTRACTS"]["target_item_id"], uid(20))
            self.config["snowflake_mirror"]["id"] = uid(99)
            with self.assertRaisesRegex(ValueError, "Mirror adoption"):
                deploy.fabric_adoption_inputs(self.config, journal, Path(directory))

    def test_dual_layout_keeps_standalone_source_pipeline_ownership(self):
        legacy = config()
        self.assertEqual(set(deploy.deployment_items(legacy)), set(deploy.ITEMS))
        journal = {"items": {key: uid(40 + n) for n, key in enumerate(
            ("eventhouse", "events", "jira_pipeline", "github_pipeline", "refresh", "normalization"))}}
        with tempfile.TemporaryDirectory() as directory:
            exported = deploy.fabric_adoption_inputs(legacy, journal, Path(directory))
        self.assertEqual(set(exported["bootstrap_items"]), set(journal["items"]))
        self.assertNotIn("manage_snowflake_pipeline", exported)

    def test_publication_verifier_still_requires_complete_engineering_columns(self):
        ontology = deploy.rebind_ontology(self.config, "ClientEngineeringOntology")
        seed = deploy.agent_seed(self.config, "ClientEngineeringOntology", "ClientEngineeringAgent")
        eng = json.loads(deploy.ENGINEERING_MANIFEST.read_text())["tables"]
        sf = json.loads((deploy.ROOT / "config/contracts/snowflake-schema.json").read_text())["tables"]
        mapped = {"TEXT": "string", "NUMBER": "decimal", "DATE": "dateTime", "TIMESTAMP_NTZ": "dateTime", "BOOLEAN": "boolean"}
        report = {"targetSchemas": {t: [{"columnName": c["columnName"], "dataType": mapped[c["dataType"]]} for c in cs] for t, cs in sf.items()}}
        schemas = []
        for schema, tables in (("dbo", {t: [(n, typ) for n, typ in m["columns"]] for t, m in eng.items()}),
                               ("snowflake", {t: [(c["columnName"], c["dataType"]) for c in cs] for t, cs in report["targetSchemas"].items()})):
            children = [{"type": "lakehouse_tables.table", "display_name": t, "is_selected": True,
                         "children": [{"type": "lakehouse_tables.column", "display_name": n, "data_type": typ, "is_selected": True} for n, typ in cs]} for t, cs in tables.items()]
            schemas.append({"type": "lakehouse_tables.schema", "display_name": schema, "is_selected": True,
                            "children": [{"type": "table_grouping", "display_name": "Tables", "children": children}]})
        source_path = next(p for p in seed if p.endswith("/datasource.json"))
        source = json.loads(seed[source_path]);source["elements"] = [{"type": "schema_grouping", "children": schemas}]
        def agent_parts(value):
            draft = {**seed, source_path: json.dumps(value)}
            return {**draft, **{deploy.PUBLISHED + p[len(deploy.DRAFT):]: v for p, v in draft.items() if p.startswith(deploy.DRAFT)}}
        agent = agent_parts(source)
        with patch.object(deploy, "validate_gate"), patch.object(deploy, "get_definition", side_effect=lambda api, cfg, item: ontology if item == uid(7) else agent):
            result = deploy.verify(None, self.config, report)
        self.assertEqual(result["status"], "published-bindings-verified")
        self.assertFalse(result["businessQueryVerified"])
        broken = copy.deepcopy(source)
        broken["elements"][0]["children"][0]["children"][0]["children"][0]["children"].pop()
        bad_agent = agent_parts(broken)
        with patch.object(deploy, "validate_gate"), patch.object(deploy, "get_definition", side_effect=lambda api, cfg, item: ontology if item == uid(7) else bad_agent):
            with self.assertRaisesRegex(ValueError, "engineering column"):
                deploy.verify(None, self.config, report)


class BootstrapTests(unittest.TestCase):
    def test_clean_single_bootstrap_creates_one_lakehouse_no_snowflake_copy_and_resumes(self):
        cfg = config()
        spec = {k: cfg[k] for k in ("tenant_id", "workspace_id", "workspace_name", "name_prefix", "data_profile",
                    "jira_connection_id", "snowflake_database", "snowflake_schema", "snowflake_warehouse")}
        spec.update(lakehouse_layout="single", shortcut_sources=sources())
        class API:
            def __init__(self):
                self.items, self.definitions, self.shortcuts, self.created = {}, {}, [], []
            def request(self, method, url, body=None, **kwargs):
                parsed = urlsplit(url); path = parsed.path.removeprefix("/v1")
                ws = "/workspaces/" + uid(2)
                if method == "GET" and path == ws:
                    return 200, {}, {"id": uid(2), "displayName": spec["workspace_name"], "capacityId": uid(100)}
                if method == "GET" and path.startswith("/connections/"):
                    if not path.endswith(uid(3)): raise AssertionError("Single mode requested Snowflake Copy connection")
                    return 200, {}, {"id": uid(3), "connectionDetails": {"type": "RestService"}}
                if method == "GET" and path in {ws + "/items/" + uid(20), ws + "/items/" + uid(21)}:
                    return 200, {}, {"id": path.rsplit("/", 1)[1], "type": "MirroredDatabase" if path.endswith(uid(20)) else "KQLDatabase"}
                if method == "GET" and path == ws + "/items":
                    return 200, {}, {"value": list(self.items.values())}
                if method == "POST" and path == ws + "/items":
                    item_id = str(uuid.uuid5(uuid.NAMESPACE_URL, body["displayName"]))
                    if item_id in self.items: raise AssertionError("Duplicate item create")
                    item = {"id": item_id, "displayName": body["displayName"], "type": body["type"]}
                    self.items[item_id] = item
                    self.definitions[item_id] = {"definition": copy.deepcopy(body.get("definition", {}))}
                    self.created.append(item)
                    return 201, {}, item
                if path.endswith("/shortcuts"):
                    if method == "POST":
                        if parsed.query != "shortcutConflictPolicy=Abort": raise AssertionError("Unsafe shortcut overwrite")
                        self.shortcuts.append(copy.deepcopy(body)); return 201, {}, body
                    return 200, {}, {"value": self.shortcuts}
                item_id = path.split("/")[-2] if path.endswith("/getDefinition") else path.split("/")[-1]
                if method == "POST" and path.endswith("/getDefinition"):
                    return 200, {}, self.definitions[item_id]
                if method == "GET" and "/kqlDatabases/" in path:
                    return 200, {}, {**self.items[item_id], "properties": {"queryServiceUri": "https://fixture.kusto.fabric.microsoft.com"}}
                if method == "GET" and "/lakehouses/" in path:
                    return 200, {}, {**self.items[item_id], "properties": {"sqlEndpointProperties": {
                        "id": item_id, "connectionString": "fixture.datawarehouse.fabric.microsoft.com", "provisioningStatus": "Success"}}}
                raise AssertionError("Unexpected API request: " + method + " " + path)
        with tempfile.TemporaryDirectory() as temporary, patch.object(deploy, "ENGINEERING_SNAPSHOT", deploy.ENGINEERING_SNAPSHOT):
            snapshot, output = Path(temporary) / "snapshot", Path(temporary) / "output"
            for table in ("customer_accounts", "support_cases"):
                (snapshot / table / "_delta_log").mkdir(parents=True)
            spec["engineering_snapshot_path"] = str(snapshot)
            api = API()
            reviewed = deploy.plan(api, spec)
            self.assertEqual(len(reviewed["actions"]), 7)
            result = deploy.create(api, reviewed, output)
            self.assertEqual(len(api.created), 5)  # Ontology and agent are the gated publication stage.
            self.assertEqual(len([i for i in api.created if i["type"] == "Lakehouse"]), 1)
            self.assertEqual([i["displayName"] for i in api.created if i["type"] == "DataPipeline"],
                             ["ClientRefreshCompanyBrain"])
            for omitted in ("landing", "pipeline", "jira_pipeline", "github_pipeline"):
                self.assertNotIn(omitted, result["items"])
            self.assertEqual(len(api.shortcuts), 10)
            runtime = json.loads((output / "runtime-config.json").read_text())
            self.assertEqual(runtime["snowflake_landing_lakehouse_id"], runtime["engineering_lakehouse"]["id"])
            self.assertEqual(len(runtime["table_locations"]), 17)
            self.assertFalse((output / "snowflake-pipeline.json").exists())
            for source in ("snowflake", "jira", "github"):
                self.assertNotIn(source + "_pipeline_id", runtime)
            # The only deployed pipeline contains the rendered source work,
            # including its bound endpoints, with no child-pipeline invocation.
            jira = json.loads((output / "jira-pipeline.json").read_text())["properties"]["activities"]
            github = json.loads((output / "github-pipeline.json").read_text())["properties"]["activities"]
            refresh = json.loads((output / "refresh-pipeline.json").read_text())["properties"]["activities"]
            github[0]["dependsOn"] = [{"activity": a["name"], "dependencyConditions": ["Succeeded"]} for a in jira]
            self.assertEqual(refresh[:-1], jira + github)
            self.assertEqual(refresh[-1]["type"], "TridentNotebook")
            self.assertEqual(refresh[-1]["dependsOn"], [{"activity": github[-1]["name"], "dependencyConditions": ["Succeeded"]}])
            self.assertFalse(any(a["type"] in {"ExecutePipeline", "InvokePipeline"} for a in refresh))
            self.assertEqual(deploy.create(api, reviewed, output)["items"], result["items"])
            self.assertEqual((len(api.created), len(api.shortcuts)), (5, 10))


if __name__ == "__main__":
    unittest.main()
