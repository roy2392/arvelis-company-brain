"""Offline exact-scope retirement review; no DELETE or Terraform state changes."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import plan_single_lakehouse_retirement as retire
from test_single_lakehouse_deployment import config, sources, uid
import deploy_fabric_solution as deploy


def fixture():
    legacy = config() | {"snowflake_pipeline_id": uid(30), "jira_pipeline_id": uid(31),
        "github_pipeline_id": uid(32), "eventhouse_id": uid(36), "refresh_pipeline_id": uid(35)}
    candidate = deploy.prepare_single_lakehouse_config(legacy, sources())
    candidate["snowflake_mirror"] = {"id": uid(20)}
    targets = {key: {"id": legacy[field], "type": kind, "displayName": "Legacy_" + key}
               for key, (field, kind) in retire.RETIRING.items()}
    return legacy, candidate, targets


class DependencyTests(unittest.TestCase):
    def setUp(self):self.legacy, self.config, self.targets = fixture()

    def test_structural_references_block_while_prose_history_is_not_a_dependency(self):
        target = self.targets["landing"]
        document = {"description": target["id"], "aiInstructions": target["displayName"],
                    "historicalLog": target["id"], "source": {"artifactId": target["id"]}}
        hits = retire.scan_dependencies(document, self.targets)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["location"], "root/source/artifactId")
        self.assertEqual(retire.scan_dependencies({"referenceName": self.targets["jira_standalone"]["displayName"]}, self.targets)[0]["target"], "jira_standalone")
        self.assertEqual(retire.scan_dependencies({"target": {"oneLake": {"itemId": target["id"]}}}, self.targets)[0]["target"], "landing")

    def test_tmdl_and_notebook_actual_sources_are_scanned_without_comment_matches(self):
        old = self.targets["landing"]["id"]
        url = f'https://onelake.dfs.fabric.microsoft.com/{uid(2)}/{old}'
        parts = {"expressions.tmdl": f'expression DirectLakeSource = AzureStorage.DataLake("{url}")',
                 "rules/Note.tmdl": f'description: Previous source was {url}'}
        hits = retire.scan_parts(parts, self.targets, "ontology")
        self.assertEqual(len(hits), 1)
        code = f'# old lakehouse {old}\nprint("{url}")\nconfig = {{"engineering_lakehouse_id": "{old}"}}\nspark.read.load("{url}")'
        notebook = {"cells": [{"cell_type": "code", "source": code}]}
        hits = retire.scan_dependencies(notebook, self.targets, "notebook")
        self.assertEqual({h["kind"] for h in hits}, {"id", "onelake-uri"})
        self.assertEqual(len(hits), 2)

    def test_unparsed_code_with_old_identifier_requires_manual_review(self):
        old = self.targets["landing"]["id"]
        hits = retire.scan_dependencies({"cells": [{"cell_type": "code", "source": f'not python syntax {old}'}]}, self.targets)
        self.assertEqual(hits[0]["kind"], "unparsed-code-reference")

    def test_notebook_structural_name_assignments_and_dictionary_fields_are_dependencies(self):
        code = (f'lakehouseName = "{self.targets["landing"]["displayName"]}"\n'
                f'config = {{"pipelineName": "{self.targets["jira_standalone"]["displayName"]}"}}')
        hits = retire.scan_dependencies({"cells": [{"cell_type": "code", "source": code}]}, self.targets)
        self.assertEqual({(h["target"], h["kind"]) for h in hits}, {("landing", "name"), ("jira_standalone", "name")})
        self.assertEqual(len(hits), 2)


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.legacy, self.config, self.targets = fixture()
        self.cutover = {"status": "consumer-bindings-verified", "workspaceId": uid(2), "ontologyId": uid(7), "agentId": uid(8)}
        self.retained = retire.retained_items(self.config)
        self.inventory = list(self.targets.values()) + [{"id": item, "type": kind, "displayName": "Retained_" + key}
            for key, (item, kind) in self.retained.items()]
        self.inventory += [{"id": uid(60 + n), "type": kind, "displayName": "Backing_" + kind}
                           for n, kind in enumerate(("Eventhouse", "KQLDatabase", "GraphModel", "SQLEndpoint"))]
        self.definitions = {item["id"]: {"definition.json": json.dumps({"description": "retained source"})} for item in self.inventory}
        self.calls = []
    def listing(self, api, path):
        if path.endswith("/items"):return self.inventory
        if path.endswith(("/jobs/instances", "/shortcuts")):return []
        self.fail("Unexpected listing")
    def call(self, api, method, path, body=None):
        self.calls.append((method, path))
        self.assertEqual(method, "GET")
        item = path.rsplit("/", 1)[1]
        return 200, {}, next(x for x in self.inventory if x["id"] == item)
    def run_plan(self):
        with patch.object(retire, "scope", return_value={"workspace_id": uid(2), "tenant_id": uid(1), "ontology_id": uid(7), "agent_id": uid(8)}), \
                patch.object(retire, "validate_gate"), patch.object(deploy, "validate_engineering_gate"), \
                patch.object(deploy, "ensure_shortcuts"), patch.object(deploy, "verify"), \
                patch.object(retire, "list_all", side_effect=self.listing), patch.object(retire, "call", side_effect=self.call), \
                patch.object(retire, "get_definition", side_effect=lambda api, config, item: self.definitions[item]):
            return retire.prepare(None, self.legacy, self.config, self.cutover, {"totalRows": 287}, {})
    def test_exact_four_backups_and_eight_retained_items_leave_backing_items_alone(self):
        result = self.run_plan()
        self.assertEqual(result["status"], "ready-for-explicit-retirement-review")
        self.assertEqual(set(result["retirementCandidates"]), set(retire.RETIRING))
        self.assertEqual(result["candidateCount"], 4)
        self.assertEqual(result["retainedAuthoredItems"], 8)
        self.assertEqual(set(result["retirementBackups"]["landing"]), {"metadata"})
        self.assertEqual(len([v for v in result["retirementBackups"].values() if "definition" in v]), 3)
        self.assertEqual(len(result["preservedOtherWorkspaceItems"]), 4)
        self.assertEqual(result["deleteRequestsMade"], 0)
        self.assertFalse(result["terraformStateChanged"])
        self.assertTrue(all(method == "GET" for method, _ in self.calls))
    def test_retained_reference_blocks_instead_of_silently_authorizing_retirement(self):
        self.definitions[self.config["agent_id"]] = {"datasource.json": json.dumps({"artifactId": self.legacy["snowflake_landing_lakehouse_id"]})}
        result = self.run_plan()
        self.assertEqual(result["status"], "blocked-dependency-review")
        self.assertEqual(result["dependencyFindings"][0]["target"], "landing")
    def test_missing_exact_item_scope_collision_and_failed_cutover_stop(self):
        original = copy.deepcopy(self.inventory)
        self.inventory = [item for item in original if item["id"] != self.legacy["github_pipeline_id"]]
        with self.assertRaisesRegex(ValueError, "missing"):self.run_plan()
        self.inventory = original
        self.legacy["jira_pipeline_id"] = self.config["refresh_pipeline_id"]
        with self.assertRaisesRegex(ValueError, "non-retained"):self.run_plan()
        self.legacy["jira_pipeline_id"] = uid(31)
        self.cutover["status"] = "pending"
        with self.assertRaisesRegex(ValueError, "successful cutover"):self.run_plan()


if __name__ == "__main__":unittest.main()
