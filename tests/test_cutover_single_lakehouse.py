"""Offline definition, drift and interruption tests; no authentication/cloud."""
import copy
import datetime as dt
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import cutover_single_lakehouse as cutover
import deploy_fabric_solution as deploy
from test_single_lakehouse_deployment import config, sources, uid


def fixture():
    old_config = config()
    old_config["engineering_destination_schema"] = "dbo"
    old_config["refresh_pipeline_id"] = uid(35)
    candidate = deploy.prepare_single_lakehouse_config(old_config, sources())
    ontology = deploy.rebind_ontology(old_config, "ClientEngineeringOntology")
    agent = cutover.published_from_draft(deploy.agent_seed(old_config, "ClientEngineeringOntology", "ClientEngineeringAgent"))
    refresh = {"pipeline-content.json": json.dumps(deploy.refresh_pipeline(old_config, {"properties": {
        "activities": [{"name": "CopySF" + str(i), "type": "Copy", "dependsOn": []} for i in range(6)]}})),
        ".platform": '{"metadata": {"displayName": "ClientRefreshCompanyBrain"}}'}
    defs = {"ontology": ontology, "agent": agent, "refresh": refresh}
    baseline = {"version": 1, "capturedAt": cutover.now(), "scope": cutover.scope(candidate),
        "items": {key: {"id": candidate[field], "type": kind, "displayName": name}
            for (key, (field, kind)), name in zip(cutover.KINDS.items(),
                ("ClientEngineeringOntology", "ClientEngineeringAgent", "ClientRefreshCompanyBrain"))},
        "definitions": defs, "hashes": {k: cutover.digest(v) for k, v in defs.items()}}
    return candidate, baseline


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.config, self.baseline = fixture()

    def plan(self):
        with patch.object(cutover, "validate_gate"), patch.object(deploy, "validate_engineering_gate"):
            return cutover.plan(self.config, self.baseline, {"status": "passed"}, {"status": "passed"})

    def test_plan_is_offline_and_preserves_semantic_parts_and_published_agent(self):
        original = copy.deepcopy(self.baseline)
        reviewed = self.plan()
        self.assertEqual(self.baseline, original)
        old = self.baseline["definitions"]
        desired = reviewed["desired"]
        for path, text in old["ontology"].items():
            if path != "expressions.tmdl" and not path.startswith("tables/"):
                self.assertEqual(desired["ontology"][path], text, path)
        for path, text in old["agent"].items():
            if path.startswith(cutover.PUBLISHED):
                self.assertEqual(desired["agent"][path], text, path)
        sources = [json.loads(v) for p, v in desired["agent"].items()
                   if p.startswith(cutover.DRAFT) and p.endswith("/datasource.json")]
        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0]["artifactId"], self.config["engineering_lakehouse"]["id"])
        self.assertEqual(sources[0]["elements"], [])
        self.assertEqual(len(json.loads(desired["refresh"]["pipeline-content.json"])["properties"]["activities"]), 5)
        self.assertEqual(reviewed["planSha256"], cutover.digest({k: v for k, v in reviewed.items() if k != "planSha256"}))

    def test_gates_run_before_any_plan_is_returned(self):
        with patch.object(cutover, "validate_gate", side_effect=ValueError("source proof")), \
                patch.object(deploy, "validate_engineering_gate") as engineering:
            with self.assertRaisesRegex(ValueError, "source proof"):
                cutover.plan(self.config, self.baseline, {}, {})
            engineering.assert_not_called()
        with patch.object(cutover, "validate_gate"), patch.object(deploy, "validate_engineering_gate", side_effect=ValueError("engineering proof")):
            with self.assertRaisesRegex(ValueError, "engineering proof"):
                cutover.plan(self.config, self.baseline, {}, {})

    def test_semantic_id_or_unpublished_draft_change_is_not_overwritten(self):
        for key, path in (("ontology", "model.tmdl"), ("agent", cutover.DRAFT + "stage_config.json")):
            config, baseline = fixture()
            if key == "ontology":
                baseline["definitions"][key][path] += "\nannotation Unreviewed = changed\n"
            else:
                stage = json.loads(baseline["definitions"][key][path]);stage["aiInstructions"] += "unpublished"
                baseline["definitions"][key][path] = json.dumps(stage)
            baseline["hashes"][key] = cutover.digest(baseline["definitions"][key])
            with self.subTest(key=key), patch.object(cutover, "validate_gate"), patch.object(deploy, "validate_engineering_gate"), self.assertRaises(ValueError):
                cutover.plan(config, baseline, {}, {})

    def test_baseline_hash_scope_age_and_exclusive_write(self):
        for mutate in (
            lambda b: b["scope"].update(agent_id=uid(99)),
            lambda b: b["hashes"].update(agent="0" * 64),
            lambda b: b.update(capturedAt=(dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=2)).isoformat()),
        ):
            bad = copy.deepcopy(self.baseline);mutate(bad)
            with self.assertRaises(ValueError):cutover.plan(self.config, bad, {}, {})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"baseline.json"
            cutover.write_once(path, self.baseline);before=path.read_bytes()
            with self.assertRaises(FileExistsError):cutover.write_once(path, {"replace": True})
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_live_drift_guard_allows_only_discovery_and_exact_publication(self):
        reviewed = self.plan(); current = copy.deepcopy(reviewed["desired"])
        source_path = next(p for p in current["agent"] if p.startswith(cutover.DRAFT) and p.endswith("/datasource.json"))
        value = json.loads(current["agent"][source_path]);value["elements"]=[{"id": "discovered"}]
        current["agent"][source_path]=json.dumps(value)
        cutover.guard_current(current, reviewed)
        final=copy.deepcopy(current);final["agent"]=cutover.published_from_draft(final["agent"])
        cutover.guard_current(final, reviewed)
        changed=copy.deepcopy(current)
        published_path=next(p for p in changed["agent"] if p.startswith(cutover.PUBLISHED) and p.endswith("/datasource.json"))
        value=json.loads(changed["agent"][published_path]);value["elements"]=[]
        # Make a concrete unreviewed published selector change even if a fixture starts empty.
        value["elements"]=[{"id":"foreign-selection"}]
        changed["agent"][published_path]=json.dumps(value)
        with self.assertRaisesRegex(ValueError,"agent definition drift"):cutover.guard_current(changed, reviewed)
        changed=copy.deepcopy(current);changed["refresh"]["pipeline-content.json"]='{"unrelated":true}'
        with self.assertRaisesRegex(ValueError,"refresh"):cutover.guard_current(changed, reviewed)

    def test_apply_rejects_wrong_review_hash_or_stale_gate_before_network(self):
        reviewed=self.plan()
        with tempfile.TemporaryDirectory() as folder, patch.object(cutover,"call") as request:
            with self.assertRaisesRegex(ValueError,"reviewed plan hash"):
                cutover.apply(None,self.config,reviewed,Path(folder),"wrong")
            with patch.object(cutover,"validate_gate",side_effect=ValueError("stale gate")), self.assertRaisesRegex(ValueError,"stale gate"):
                cutover.apply(None,self.config,reviewed,Path(folder),reviewed["planSha256"])
            request.assert_not_called()

    def test_apply_rejects_changed_engineering_contract_before_network(self):
        reviewed = self.plan()
        self.assertIn("config/contracts/engineering-schema.json", reviewed["codeHashes"])
        self.assertIn("config/contracts/snowflake-schema.json", reviewed["codeHashes"])
        self.assertIn("config/contracts/snowflake-row-counts.json", reviewed["codeHashes"])
        self.assertIn("fabric/templates/CompanyBrainOntology/model.tmdl", reviewed["codeHashes"])
        original = Path.read_bytes
        def edited_contract(path):
            blob = original(path)
            return blob + b"\n" if path == deploy.ENGINEERING_MANIFEST else blob
        with tempfile.TemporaryDirectory() as folder, patch.object(Path, "read_bytes", edited_contract), \
                patch.object(cutover, "call") as request, patch.object(cutover, "get_definition") as read:
            with self.assertRaisesRegex(ValueError, "implementation changed"):
                cutover.apply(None, self.config, reviewed, Path(folder), reviewed["planSha256"])
            request.assert_not_called();read.assert_not_called()


class RecoveryTests(unittest.TestCase):
    def test_full_apply_resumes_partial_selection_without_rewriting_definitions(self):
        config_value, baseline = fixture()
        contract = json.loads((deploy.ROOT / "config/contracts/snowflake-schema.json").read_text())["tables"]
        kinds = {"TEXT": "string", "NUMBER": "decimal", "DATE": "date", "TIMESTAMP_NTZ": "timestamp", "BOOLEAN": "boolean"}
        report = {"targetSchemas": {table: [{"columnName": c["columnName"], "dataType": kinds[c["dataType"]]} for c in columns]
                                    for table, columns in contract.items()}}
        with patch.object(cutover, "validate_gate"), patch.object(deploy, "validate_engineering_gate"):
            reviewed = cutover.plan(config_value, baseline, report, {})
        live = copy.deepcopy(baseline["definitions"])
        ids = {config_value[field]: key for key, (field, _) in cutover.KINDS.items()}
        updates, publications = [], []
        fail_once = {"enabled": True}
        def read(api, cfg, item):
            return copy.deepcopy(live[ids[item]])
        def call(api, method, path, body):
            self.assertEqual(method, "POST")
            if path.endswith("/updateDefinition"):
                item = path.split("/")[-2];key = ids[item]
                live[key] = deploy.decode_parts(body);updates.append(key)
            elif path.endswith("/staging/publish"):
                # Like Fabric, publication records the requested description.
                live["agent"] = cutover.with_publish_description(cutover.published_from_draft(live["agent"]), body["publishedDescription"])
                publications.append(True)
            else:
                self.fail("Unexpected mutation: " + path)
            return 200, {}, {}
        def select(api, cfg, item, wanted, schema="dbo", physical_schemas=None):
            if schema == "snowflake" and fail_once["enabled"]:
                fail_once["enabled"] = False
                raise RuntimeError("offline temporary discovery failure")
            path = next(p for p in live["agent"] if p.startswith(cutover.DRAFT) and p.endswith("/datasource.json"))
            source = json.loads(live["agent"][path])
            previous = [e for e in source["elements"] if e.get("display_name") != schema]
            def column_type(table, name):
                if schema == "snowflake":
                    return next(c["dataType"] for c in report["targetSchemas"][table] if c["columnName"] == name)
                return "string"
            previous.append({"type": "lakehouse_tables.schema", "display_name": schema, "is_selected": True,
                "children": [{"type": "lakehouse_tables.table", "display_name": table, "is_selected": True,
                    "children": [{"type": "lakehouse_tables.column", "display_name": name, "data_type": column_type(table, name), "is_selected": True}
                                 for name in columns]} for table, columns in wanted.items()]})
            source["elements"] = previous;live["agent"][path] = json.dumps(source)
            return wanted
        with tempfile.TemporaryDirectory() as folder, patch.object(cutover, "validate_gate"), patch.object(deploy, "validate_gate"), \
                patch.object(deploy, "validate_engineering_gate"), patch.object(deploy, "ensure_shortcuts"), \
                patch.object(cutover, "list_all", return_value=[]), patch.object(cutover, "get_definition", side_effect=read), \
                patch.object(deploy, "get_definition", side_effect=read), patch.object(cutover, "call", side_effect=call), \
                patch.object(deploy, "select_tables", side_effect=select):
            output = Path(folder)
            with self.assertRaisesRegex(RuntimeError, "temporary discovery"):
                cutover.apply(None, config_value, reviewed, output, reviewed["planSha256"])
            self.assertEqual(updates, ["ontology", "refresh", "agent"])
            self.assertEqual(publications, [])
            journal = json.loads((output / "cutover-journal.json").read_text())
            self.assertEqual(journal["steps"]["selection"]["status"], "in-progress")
            result = cutover.apply(None, config_value, reviewed, output, reviewed["planSha256"])
            self.assertEqual(updates, ["ontology", "refresh", "agent"])
            self.assertEqual(len(publications), 1)
            self.assertEqual(result["status"], "consumer-bindings-verified")
            self.assertFalse(result["businessQueryVerified"])
            self.assertEqual(result["retiredItems"], 0)
            cutover.apply(None, config_value, reviewed, output, reviewed["planSha256"])
            self.assertEqual(updates, ["ontology", "refresh", "agent"])
            self.assertEqual(len(publications), 1)

    def test_crash_after_effect_before_response_is_reconciled_without_second_post(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"journal.json";journal={"steps":{}};live={"done":False}
            def submit(*args):
                live["done"]=True
                raise ConnectionError("offline simulated response loss")
            with patch.object(cutover,"call",side_effect=submit) as request:
                with self.assertRaises(ConnectionError):
                    cutover.mutate(None,"/scoped",{},"ontology",journal,path,lambda:live["done"])
                recovered=json.loads(path.read_text())
                cutover.mutate(None,"/scoped",{},"ontology",recovered,path,lambda:live["done"])
                self.assertEqual(request.call_count,1)
                self.assertEqual(recovered["steps"]["ontology"]["status"],"done")

    def test_ambiguous_submission_with_old_readback_never_replays(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(cutover,"call") as request:
            journal={"steps":{"agent":{"status":"submitting"}}}
            with self.assertRaisesRegex(RuntimeError,"Ambiguous"):
                cutover.mutate(None,"/scoped",{},"agent",journal,Path(folder)/"journal.json",lambda:False)
            request.assert_not_called()

    def test_recorded_operation_is_resumed_and_then_strictly_read_back(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(cutover,"call") as request, patch.object(cutover,"wait_operation") as finish:
            journal={"steps":{"ontology":{"status":"acknowledged","operationId":uid(50),"retryAfter":5}}}
            cutover.mutate(None,"/scoped",{},"ontology",journal,Path(folder)/"journal.json",lambda:True)
            request.assert_not_called();finish.assert_called_once()
            self.assertEqual(finish.call_args.args[1],uid(50))

    def test_completed_step_drift_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(cutover,"call") as request:
            with self.assertRaisesRegex(ValueError,"Completed step"):
                cutover.mutate(None,"/scoped",{},"refresh",{"steps":{"refresh":{"status":"done"}}},Path(folder)/"journal.json",lambda:False)
            request.assert_not_called()

    def test_waiter_honors_long_retry_after_and_checks_deadline_after_sleep(self):
        clock = {"time": 0}
        def sleep(seconds): clock["time"] += seconds
        with patch.object(cutover.time, "monotonic", side_effect=lambda: clock["time"]), \
                patch.object(cutover.time, "sleep", side_effect=sleep) as sleeping, \
                patch.object(cutover, "call", return_value=(200, {}, {"status": "Succeeded"})) as request:
            cutover.wait_operation(None, uid(50), 60, timeout=100)
            sleeping.assert_called_once_with(60)
            request.assert_called_once()
        with patch.object(cutover.time, "monotonic", return_value=0), \
                patch.object(cutover.time, "sleep") as sleeping, patch.object(cutover, "call") as request:
            with self.assertRaises(TimeoutError):cutover.wait_operation(None, uid(50), 60, timeout=59)
            sleeping.assert_not_called();request.assert_not_called()
        clock["time"] = 0
        with patch.object(cutover.time, "monotonic", side_effect=lambda: clock["time"]), \
                patch.object(cutover.time, "sleep", side_effect=lambda seconds: clock.update(time=101)), \
                patch.object(cutover, "call") as request:
            with self.assertRaises(TimeoutError):cutover.wait_operation(None, uid(50), 60, timeout=100)
            request.assert_not_called()


if __name__ == "__main__":
    unittest.main()
