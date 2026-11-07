import copy
from contextlib import contextmanager
import datetime as dt
import errno
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import deploy_fabric_solution as deploy
from fabric_normalize_engineering import normalized_tables, onelake_root


class CheckpointTests(unittest.TestCase):
    def test_replacement_publishes_complete_private_json_after_file_sync(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journal.json"
            path.write_text('{"old": true}\n')
            path.chmod(0o644)
            previous = path.read_bytes()
            value = {"items": {"eventhouse": "fixture"}, "created": ["fixture"]}
            real_replace, real_fsync = os.replace, os.fsync
            synced = []

            def sync(descriptor):
                synced.append(stat.S_ISDIR(os.fstat(descriptor).st_mode))
                return real_fsync(descriptor)

            def replace(source, destination):
                self.assertEqual(Path(source).parent, path.parent)
                self.assertEqual(path.read_bytes(), previous)
                self.assertEqual(json.loads(Path(source).read_text()), value)
                self.assertEqual(stat.S_IMODE(Path(source).stat().st_mode), 0o600)
                self.assertEqual(synced, [False])
                real_replace(source, destination)

            with patch.object(deploy.os, "fsync", side_effect=sync), patch.object(deploy.os, "replace", side_effect=replace):
                deploy.safe_write(path, value)
            self.assertEqual(json.loads(path.read_text()), value)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(synced, [False, True] if os.name == "posix" else [False])
            self.assertEqual(list(Path(directory).iterdir()), [path])

    def test_partial_temporary_write_preserves_previous_checkpoint_and_cleans_up(self):
        real_fdopen = os.fdopen

        @contextmanager
        def partial_writer(*args, **kwargs):
            with real_fdopen(*args, **kwargs) as stream:
                class InterruptedWriter:
                    def write(self, value):
                        stream.write(value[:7])
                        stream.flush()
                        raise OSError("Injected partial temporary write")
                yield InterruptedWriter()

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journal.json"
            deploy.checkpoint(path, {"items": {"eventhouse": "preserved"}})
            previous = path.read_bytes()
            with patch.object(deploy.os, "fdopen", side_effect=partial_writer), self.assertRaises(OSError):
                deploy.checkpoint(path, {"items": {"eventhouse": "replacement"}})
            self.assertEqual(path.read_bytes(), previous)
            self.assertEqual(json.loads(path.read_text())["items"]["eventhouse"], "preserved")
            self.assertEqual(list(Path(directory).iterdir()), [path])

    def test_sync_or_replace_interruption_preserves_previous_checkpoint(self):
        for operation, failure in (("fsync", OSError("Injected file sync failure")),
                                   ("replace", KeyboardInterrupt("Injected replace interruption"))):
            with self.subTest(operation=operation), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "journal.json"
                deploy.checkpoint(path, {"items": {"eventhouse": "preserved"}})
                previous = path.read_bytes()
                with patch.object(deploy.os, operation, side_effect=failure), self.assertRaises(type(failure)):
                    deploy.checkpoint(path, {"items": {"eventhouse": "replacement"}})
                self.assertEqual(path.read_bytes(), previous)
                self.assertEqual(list(Path(directory).iterdir()), [path])

    def test_rejected_content_never_touches_existing_or_new_destination(self):
        offline_credential = "-".join(("offline", "fixture"))
        for value, error in (({"password": offline_credential}, ValueError), ({"invalid": object()}, TypeError)):
            with self.subTest(error=error), tempfile.TemporaryDirectory() as directory:
                existing = Path(directory) / "journal.json"
                existing.write_text('{"old": true}\n')
                missing = Path(directory) / "uncreated" / "journal.json"
                for path in (existing, missing):
                    with self.assertRaises(error):
                        deploy.safe_write(path, value)
                self.assertEqual(existing.read_text(), '{"old": true}\n')
                self.assertEqual(list(Path(directory).iterdir()), [existing])

    @unittest.skipUnless(os.name == "posix", "Directory fsync is a POSIX durability step")
    def test_directory_sync_unsupported_is_tolerated_but_io_failure_is_reported(self):
        real_fsync = os.fsync
        for failure in (errno.EINVAL, errno.ENOTSUP, errno.EIO):
            with self.subTest(errno=failure), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "journal.json"

                def sync(descriptor):
                    if stat.S_ISDIR(os.fstat(descriptor).st_mode):
                        raise OSError(failure, "Injected directory sync failure")
                    return real_fsync(descriptor)

                with patch.object(deploy.os, "fsync", side_effect=sync):
                    if failure == errno.EIO:
                        with self.assertRaises(OSError):
                            deploy.safe_write(path, {"complete": True})
                    else:
                        deploy.safe_write(path, {"complete": True})
                # Replacement already happened: a durability error must never
                # remove the valid new checkpoint or leave a temporary behind.
                self.assertEqual(json.loads(path.read_text()), {"complete": True})
                self.assertEqual(list(Path(directory).iterdir()), [path])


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

    def test_create_resumes_preserved_journal_without_duplicate_cloud_creation(self):
        spec = {key: self.config[key] for key in (
            "tenant_id", "workspace_name", "workspace_id", "name_prefix", "data_profile",
            "jira_connection_id", "snowflake_connection_id", "snowflake_database", "snowflake_schema", "snowflake_warehouse")}

        class FabricAPI:
            def __init__(self):
                self.items, self.definitions, self.created = {}, {}, []

            def request(self, method, url, body=None, **kwargs):
                path = urlsplit(url).path.removeprefix("/v1")
                workspace = "/workspaces/" + spec["workspace_id"]
                if method == "GET" and path == workspace:
                    return 200, {}, {"id": spec["workspace_id"], "displayName": spec["workspace_name"],
                                     "capacityId": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"}
                if method == "GET" and path.startswith("/connections/"):
                    kind = "RestService" if path.endswith(spec["jira_connection_id"]) else "Snowflake"
                    return 200, {}, {"id": path.rsplit("/", 1)[1], "connectionDetails": {"type": kind}}
                if method == "GET" and path == workspace + "/items":
                    return 200, {}, {"value": list(self.items.values())}
                if method == "POST" and path == workspace + "/items":
                    item_id = str(uuid.uuid5(uuid.NAMESPACE_URL, body["displayName"]))
                    if item_id in self.items:
                        raise AssertionError("Duplicate remote creation")
                    item = {"id": item_id, "type": body["type"], "displayName": body["displayName"]}
                    self.items[item_id] = item
                    self.definitions[item_id] = {"definition": copy.deepcopy(body.get("definition", {}))}
                    self.created.append(item_id)
                    return 201, {}, item
                item_id = path.split("/")[-2] if path.endswith("/getDefinition") else path.split("/")[-1]
                if method == "POST" and path.endswith("/getDefinition"):
                    return 200, {}, self.definitions[item_id]
                if method == "GET" and "/kqlDatabases/" in path:
                    return 200, {}, {**self.items[item_id], "properties": {"queryServiceUri": "https://fixture.kusto.fabric.microsoft.com"}}
                if method == "GET" and "/lakehouses/" in path:
                    return 200, {}, {**self.items[item_id], "properties": {"sqlEndpointProperties": {
                        "id": item_id, "connectionString": "fixture.datawarehouse.fabric.microsoft.com", "provisioningStatus": "Success"}}}
                raise AssertionError("Unexpected fake API request: " + method + " " + path)

        with tempfile.TemporaryDirectory() as directory, patch.object(deploy, "ENGINEERING_SNAPSHOT", deploy.ENGINEERING_SNAPSHOT):
            snapshot, output = Path(directory) / "snapshot", Path(directory) / "deployment"
            for table in ("customer_accounts", "support_cases"):
                (snapshot / table / "_delta_log").mkdir(parents=True)
            spec["engineering_snapshot_path"] = str(snapshot)
            api = FabricAPI()
            reviewed = deploy.plan(api, spec)
            eventhouse = api.request("POST", "https://api.fabric.microsoft.com/v1/workspaces/" + spec["workspace_id"] + "/items",
                {"type": "Eventhouse", "displayName": deploy.names(spec)["eventhouse"]})[2]
            path = output / "bootstrap-journal.json"
            deploy.checkpoint(path, {"specSha256": reviewed["specSha256"], "workspaceId": spec["workspace_id"],
                                     "items": {"eventhouse": eventhouse["id"]}, "created": [eventhouse["id"]]})
            previous = path.read_bytes()
            with patch.object(deploy.os, "replace", side_effect=KeyboardInterrupt("Interrupted checkpoint")), self.assertRaises(KeyboardInterrupt):
                deploy.create(api, reviewed, output)
            self.assertEqual(path.read_bytes(), previous)
            self.assertEqual(list(output.iterdir()), [path])
            self.assertEqual(api.created, [eventhouse["id"]])
            result = deploy.create(api, reviewed, output)
            journal = json.loads(path.read_text())
            self.assertEqual(result["status"], "data-targets-created")
            self.assertEqual(result["items"], journal["items"])
            self.assertEqual(journal["items"]["eventhouse"], eventhouse["id"])
            self.assertEqual(len(api.created), 9)  # Ontology/agent publication is a later phase.
            self.assertEqual(len(set(api.created)), 9)
            created = list(api.created)
            self.assertEqual(deploy.create(api, reviewed, output)["items"], result["items"])
            self.assertEqual(api.created, created)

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
