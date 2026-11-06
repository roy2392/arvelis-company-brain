import copy
import datetime as dt
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import deploy_fabric_solution as deploy
from fabric_normalize_engineering import normalized_tables, onelake_root


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        # Complete non-secret fixture: portable to the data-free client archive.
        self.config = {
            "tenant_id": "99999999-9999-9999-9999-999999999999",
            "workspace_name": "Fresh Client", "name_prefix": "ClientDemo", "data_profile": "bundled-demo",
            "workspace_id": "22222222-2222-2222-2222-222222222222",
            "jira_connection_id": "11111111-1111-1111-1111-111111111111",
            "engineering_lakehouse": {
                "id": "33333333-3333-3333-3333-333333333333", "displayName": "ClientEngineeringData",
                "properties": {"sqlEndpointProperties": {
                    "id": "33333333-3333-3333-3333-333333333334",
                    "connectionString": "fixture.datawarehouse.fabric.microsoft.com"}}},
            "snowflake_landing_lakehouse": {
                "id": "44444444-4444-4444-4444-444444444444", "displayName": "ClientSnowflakeLanding",
                "properties": {"sqlEndpointProperties": {
                    "id": "44444444-4444-4444-4444-444444444445",
                    "connectionString": "fixture.datawarehouse.fabric.microsoft.com"}}},
            "snowflake_landing_lakehouse_id": "44444444-4444-4444-4444-444444444444",
            "snowflake_database": "DEMO", "snowflake_schema": "REFERENCE", "snowflake_warehouse": "DEMO_WH",
            "snowflake_connection_id": "11111111-1111-1111-1111-111111111112",
            "ontology_id": "55555555-5555-5555-5555-555555555555",
            "normalization_notebook_id": "66666666-6666-6666-6666-666666666666",
            "refresh_pipeline_id": "66666666-6666-6666-6666-666666666667",
            "eventhouse_database": {"id": "77777777-7777-7777-7777-777777777777",
                "properties": {"queryServiceUri": "https://fixture.kusto.fabric.microsoft.com"}},
        }

    def test_complete_topology_and_new_bindings(self):
        self.assertEqual(len(deploy.ITEMS), 11)
        jira = deploy.ingestion_pipeline(self.config, "jira")
        text = json.dumps(jira)
        self.assertNotIn("1e8e1b3b-3d46-4c5d-83fb-1a53ac180fb8", text)
        self.assertIn(self.config["jira_connection_id"], text)
        self.assertNotIn("defaultValue", text)
        self.config["jira_auth_mode"] = "connection"
        text = json.dumps(deploy.ingestion_pipeline(self.config, "jira"))
        self.assertNotIn("EraAccessToken", text)
        self.assertNotIn("Authorization", text)

    def test_only_parameter_expression_is_permitted_in_saved_authorization(self):
        deploy.validate_saved({"Authorization": "@concat('Bearer ',pipeline().parameters.EraAccessToken)"})
        with self.assertRaises(ValueError):
            deploy.validate_saved({"Authorization": " ".join(("Bearer", "should-never-be-persisted"))})
        with self.assertRaises(ValueError):
            deploy.validate_saved({"EraAccessToken": {"type": "SecureString", "defaultValue": "not-allowed"}})

    def test_legacy_handoff_returns_only_in_memory_and_sanitizes_errors(self):
        source = deploy.ingestion_pipeline(self.config, "jira")
        source["properties"]["parameters"]["EraAccessToken"]["type"] = "securestring"
        source["properties"]["parameters"]["EraAccessToken"]["defaultValue"] = "opaque-test-credential-not-for-production"
        source_id = "88888888-8888-8888-8888-888888888888"
        with patch.object(deploy, "get_definition", return_value={"pipeline-content.json": json.dumps(source)}):
            value = deploy.read_runtime_jira_credential(None, self.config, self.config["workspace_id"], source_id)
            self.assertEqual(value, "opaque-test-credential-not-for-production")
        fresh = deploy.ingestion_pipeline(self.config, "jira")
        self.assertNotIn("defaultValue", fresh["properties"]["parameters"]["EraAccessToken"])
        with patch.object(deploy, "get_definition", side_effect=RuntimeError("secret-exception-value")):
            with self.assertRaises(RuntimeError) as caught:
                deploy.read_runtime_jira_credential(None, self.config, self.config["workspace_id"], source_id)
            self.assertNotIn("secret-exception-value", str(caught.exception))
            self.assertTrue(caught.exception.__suppress_context__)

    def test_pipeline_execution_data_contains_runtime_input_but_journal_does_not(self):
        marker = "test-only-" + "runtime-value" * 2
        definition = {"properties": {"activities": []}}
        job_id = "88888888-8888-8888-8888-888888888888"
        url = f'https://api.fabric.microsoft.com/v1/workspaces/{self.config["workspace_id"]}/items/{self.config["refresh_pipeline_id"]}/jobs/instances/{job_id}'
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / "refresh-pipeline.json").write_text(json.dumps(definition))
            with patch.object(deploy, "get_definition", return_value={"pipeline-content.json": json.dumps(definition)}), \
                 patch.object(deploy, "verify_notebook_definition", return_value=True), \
                 patch.object(deploy, "list_all", return_value=[]), \
                 patch.object(deploy, "read_runtime_jira_credential", return_value=marker), \
                 patch.object(deploy, "call", return_value=(202, {"Location": url}, None)) as request:
                deploy.start_refresh(None, self.config, output, (self.config["workspace_id"], job_id))
            self.assertEqual(request.call_args.args[3], {"executionData": {"parameters": {"EraAccessToken": marker}}})
            self.assertNotIn(marker, (output / "refresh-job.json").read_text())

    def test_curated_distribution_requires_explicit_private_inputs(self):
        with self.assertRaisesRegex(ValueError, "Required reviewed input is absent"):
            deploy.configure_inputs({"engineering_snapshot_path": "/nonexistent/reviewed-input-bundle"})

    def test_refresh_orders_live_jira_before_synthetic_generation_and_notebook(self):
        pipeline = deploy.refresh_pipeline(self.config, {"properties": {"activities": [{"name": "CopySnowflake", "dependsOn": []}]}})
        acts = {a["name"]: a for a in pipeline["properties"]["activities"]}
        self.assertEqual(acts["Generate_GitHubRepositories"]["dependsOn"][0]["activity"], "Copy_Jira_Issues_to_Eventhouse")
        self.assertEqual({d["activity"] for d in acts["NormalizeEngineering"]["dependsOn"]}, {"Generate_GitHubCommits", "CopySnowflake"})
        self.assertEqual(pipeline["properties"]["concurrency"], 1)

    def test_agent_seed_does_not_copy_foreign_schema_ids(self):
        seed = deploy.agent_seed(self.config, "ClientOntology", "ClientAgent")
        sources = [json.loads(v) for k, v in seed.items() if k.endswith("/datasource.json")]
        self.assertEqual(len(sources), 2)
        self.assertTrue(all(source["elements"] == [] for source in sources))
        self.assertTrue(all(source["workspaceId"] == self.config["workspace_id"] for source in sources))
        self.assertFalse(any(k.startswith(deploy.PUBLISHED) for k in seed))
        self.assertNotIn("ArvelisEngineeringData", " ".join(source.get("dataSourceInstructions", "") for source in sources))
        self.assertIn("ClientEngineeringData", " ".join(source.get("dataSourceInstructions", "") for source in sources))

    def test_sql_refresh_scopes_tables_without_recreation_and_accepts_already_synced(self):
        result = {"value": [
            {"tableName": "dbo.jira_issues", "status": "Success", "lastSuccessfulSyncDateTime": "2026-11-06T19:00:00Z"},
            {"tableName": "customer_accounts", "status": "NotRun", "lastSuccessfulSyncDateTime": "2026-11-06T19:00:00Z"},
        ]}
        with patch.object(deploy, "call", return_value=(200, {}, result)) as request:
            actual = deploy.refresh_sql_metadata(None, self.config, self.config["engineering_lakehouse"],
                                                 {"jira_issues": [], "customer_accounts": []})
        self.assertEqual(request.call_args.args[3], {"recreateTables": False,
            "tables": [{"schema": "dbo", "tableNames": ["customer_accounts", "jira_issues"]}]})
        self.assertEqual(set(actual["tables"]), {"dbo.jira_issues", "dbo.customer_accounts"})

    def test_sql_refresh_rejects_missing_failed_or_never_synced_table(self):
        for rows in ([], [{"tableName": "dbo.jira_issues", "status": "Failure"}],
                     [{"tableName": "dbo.jira_issues", "status": "NotRun"}],
                     [{"tableName": "other.jira_issues", "status": "Success", "lastSuccessfulSyncDateTime": "2026-11-06T19:00:00Z"}]):
            with self.subTest(rows=rows), patch.object(deploy, "call", return_value=(200, {}, {"value": rows})):
                with self.assertRaises(ValueError):
                    deploy.refresh_sql_metadata(None, self.config, self.config["engineering_lakehouse"], {"jira_issues": []})

    def test_ontology_rebinding_and_notebook_compile(self):
        parts = deploy.rebind_ontology(self.config, "ClientOntology")
        self.assertNotIn("1e8e1b3b-3d46-4c5d-83fb-1a53ac180fb8", "\n".join(parts.values()))
        nb = deploy.normalization_notebook(self.config)
        compile("".join(nb["cells"][0]["source"]), "notebook", "exec")
        self.assertEqual(nb["metadata"]["dependencies"]["lakehouse"]["default_lakehouse"], self.config["engineering_lakehouse"]["id"])

    def test_notebook_readback_rejects_modified_code_before_run(self):
        notebook = deploy.normalization_notebook(self.config)
        payload = deploy.encode_parts({"notebook-content.ipynb": json.dumps(notebook)})
        with patch.object(deploy, "call", return_value=(200, {}, payload)):
            self.assertTrue(deploy.verify_notebook_definition(None, self.config, self.config["normalization_notebook_id"], notebook))
        altered = copy.deepcopy(notebook)
        altered["cells"][0]["source"].append("raise RuntimeError('unexpected code')\n")
        payload = deploy.encode_parts({"notebook-content.ipynb": json.dumps(altered)})
        with patch.object(deploy, "call", return_value=(200, {}, payload)), self.assertRaisesRegex(ValueError, "differs"):
            deploy.verify_notebook_definition(None, self.config, self.config["normalization_notebook_id"], notebook)

    def test_collision_is_not_automatically_adopted(self):
        with patch.object(deploy, "list_all", return_value=[{"type": "Lakehouse", "displayName": "Taken", "id": "unexpected"}]):
            with self.assertRaisesRegex(ValueError, "unreviewed"):
                deploy.ensure_item(None, self.config["workspace_id"], "Lakehouse", "Taken", None)

    def test_repeat_create_preserves_only_matching_publication_bindings(self):
        agent_id = "88888888-8888-8888-8888-888888888888"
        previous = {**self.config, "agent_id": agent_id}
        provenance = {key: previous[key] for key in ("tenant_id", "workspace_id", "agent_id", "snowflake_landing_lakehouse_id")}
        previous["response_provenance"] = {"profile": "arvelis-synthetic-snowflake-v1", **provenance}
        journal = {"items": {"ontology": previous["ontology_id"], "agent": agent_id}}
        found = {key: {"id": value} for key, value in journal["items"].items()}
        config = {key: value for key, value in self.config.items() if key != "ontology_id"}
        deploy.preserve_publication_bindings(config, journal, previous, found)
        self.assertEqual(config["agent_id"], agent_id)
        self.assertEqual(config["response_provenance"], previous["response_provenance"])
        for bad in ({**previous, "workspace_id": "another-workspace"},
                    {**previous, "agent_id": "another-agent"},
                    {**previous, "response_provenance": {**previous["response_provenance"], "agent_id": "another-agent"}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                deploy.preserve_publication_bindings(config, journal, bad, found)
        with self.assertRaises(ValueError):
            deploy.preserve_publication_bindings(config, journal, previous, {**found, "agent": {"id": "replacement"}})

    def test_engineering_gate_checks_scope_complete_tables_and_freshness(self):
        report = {"status": "passed", "sourceTargetMatch": True, "physicalSchemasVerified": True,
            "workspaceId": self.config["workspace_id"], "lakehouseId": self.config["engineering_lakehouse"]["id"],
            "tables": json.loads(deploy.ENGINEERING_MANIFEST.read_text())["tables"],
            "verifiedAt": dt.datetime.now(dt.timezone.utc).isoformat()}
        deploy.validate_engineering_gate(report, self.config)
        for field, bad in (("tables", {}), ("workspaceId", "elsewhere"), ("sourceTargetMatch", False),
                           ("verifiedAt", (dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=2)).isoformat())):
            with self.subTest(field=field), self.assertRaises(ValueError):
                deploy.validate_engineering_gate({**report, field: bad}, self.config)


class TransformTests(unittest.TestCase):
    def test_onelake_endpoint_accepts_service_url_or_hostname_without_duplicate_scheme(self):
        config = {"workspace_id": "workspace", "engineering_lakehouse_id": "lakehouse"}
        for endpoint in ("https://onelake.dfs.fabric.microsoft.com", "https://onelake.dfs.fabric.microsoft.com/", "onelake.dfs.fabric.microsoft.com"):
            self.assertEqual(onelake_root(config, endpoint), "abfss://workspace@onelake.dfs.fabric.microsoft.com/lakehouse")
        for endpoint in ("https://unrelated.example", "https://user@onelake.dfs.fabric.microsoft.com", "https://onelake.dfs.fabric.microsoft.com/path"):
            with self.assertRaises(ValueError):
                onelake_root(config, endpoint)

    def sample(self):
        issue = {"IssueId": "100", "IssueKey": "ABC-1", "ProjectKey": "ABC", "ProjectName": "ABC", "IssueType": "Task",
                 "ParentKey": "", "ParentType": "", "FixVersions": []}
        github = {"repositories": [{"RepositoryId": "r", "IsSynthetic": True}],
                  "pull_requests": [{"PullRequestId": "p", "IsSynthetic": True, "JiraIssueKey": "ABC-1"}],
                  "commits": [{"Sha": "s", "IsSynthetic": True, "JiraIssueKey": "ABC-1"}]}
        return [issue], github, [{"AccountId": "a"}], [{"CaseId": "c", "AccountId": "a", "SourceJiraReference": "100"}]

    def test_exact_source_id_join_and_no_mutation(self):
        values = self.sample()
        original = copy.deepcopy(values)
        tables, quality = normalized_tables(*values)
        self.assertEqual(values, original)
        self.assertEqual(tables["case_issues"][0]["IssueKey"], "ABC-1")
        self.assertEqual(quality["matchedCaseIssueLinks"], 1)
        values[3][0]["SourceJiraReference"] = "ABC-10"
        tables, quality = normalized_tables(*values)
        self.assertEqual(tables["case_issues"], [])
        self.assertEqual(quality["unmatchedCaseIssueReferences"], 1)

    def test_refuses_duplicate_jira_and_unlabeled_github(self):
        values = self.sample()
        values[0].append(copy.deepcopy(values[0][0]))
        with self.assertRaisesRegex(ValueError, "non-unique"):
            normalized_tables(*values)
        values = self.sample()
        values[1]["commits"][0]["IsSynthetic"] = False
        with self.assertRaisesRegex(ValueError, "synthetic"):
            normalized_tables(*values)


if __name__ == "__main__":
    unittest.main()
