"""Offline safety and independent verification tests; no cloud writes."""
import base64
import copy
import datetime as dt
from decimal import Decimal
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("snowflake_fabric", ROOT / "scripts/snowflake_fabric.py")
sf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sf)
CONFIG = json.loads((ROOT / "config/demo.json").read_text())
CONNECTION = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"


def reviewed_activity():
    # Test fixture for the supported transformation layout, not a live-run claim.
    return {
        "name": "Reviewed", "type": "Copy", "typeProperties": {
            "source": {"type": "SnowflakeV2Source", "query": "SELECT * FROM an_old_table",
                       "datasetSettings": {"type": "SnowflakeV2Table"},
                       "exportSettings": {"type": "SnowflakeExportCopyCommand"}},
            "sink": {"type": "LakehouseTableSink", "preCopyScript": "DELETE FROM another_table",
                     "datasetSettings": {"type": "LakehouseTable", "linkedService": {"properties": {"type": "Lakehouse"}}}},
            "enableStaging": True,
            "stagingSettings": {"path": "reviewed-staging-shape-preserved-by-test"},
        },
    }


def example_tables():
    result = {}
    for table, key in sf.TABLE_KEYS.items():
        row = {key: "feature-1" if table == "PRODUCT_FEATURES" else table + "-1", "IS_SYNTHETIC": True}
        if table != "PRODUCT_FEATURES":
            row["ACCOUNT_ID"] = "account-1"
        if table in {"ISSUE_FEATURE_LINKS", "FEATURE_DEMAND"}:
            row.update({"ISSUE_KEY": "DEMO-1", "FEATURE_ID": "feature-1"})
        result[table] = [row]
    return result


class PipelineScopeTests(unittest.TestCase):
    def setUp(self):
        self.pipeline = sf.build_pipeline(CONFIG, CONNECTION, reviewed_activity())

    def test_expansion_uses_only_six_scoped_idempotent_targets(self):
        self.assertTrue(sf.validate_pipeline(CONFIG, self.pipeline))
        activities = self.pipeline["properties"]["activities"]
        self.assertEqual(len(activities), 6)
        self.assertEqual({a["typeProperties"]["source"]["datasetSettings"]["typeProperties"]["table"] for a in activities}, set(sf.TABLE_KEYS))
        for activity in activities:
            p = activity["typeProperties"]
            self.assertNotIn("query", p["source"])
            self.assertNotIn("preCopyScript", p["sink"])
            self.assertEqual(p["sink"]["tableActionOption"], "OverwriteSchema")
            self.assertEqual(p["stagingSettings"], reviewed_activity()["typeProperties"]["stagingSettings"])
            self.assertNotIn("validateDataConsistency", p)
            self.assertFalse(p["enableSkipIncompatibleRow"])

    def test_build_requires_exported_staging_and_known_connector_layout(self):
        for mutation in ("missing_staging", "wrong_source", "missing_dataset", "multiple_activities"):
            with self.subTest(mutation=mutation):
                activity = reviewed_activity()
                if mutation == "missing_staging":
                    activity["typeProperties"].pop("enableStaging")
                elif mutation == "wrong_source":
                    activity["typeProperties"]["source"]["type"] = "RestSource"
                elif mutation == "missing_dataset":
                    activity["typeProperties"]["source"].pop("datasetSettings")
                else:
                    activity = {"properties": {"activities": [activity, activity]}}
                with self.assertRaises(ValueError):
                    sf.build_pipeline(CONFIG, CONNECTION, activity)

    def test_fail_closed_on_modified_table_binding_query_or_write_mode(self):
        for mutation in ("target_table", "lakehouse", "schema", "query", "append", "skip_rows", "logging", "duplicate", "inactive"):
            with self.subTest(mutation=mutation):
                pipeline = copy.deepcopy(self.pipeline)
                a = pipeline["properties"]["activities"][0]
                p = a["typeProperties"]
                if mutation == "target_table": p["sink"]["datasetSettings"]["typeProperties"]["table"] = "CUSTOMER_PRODUCTION"
                elif mutation == "lakehouse": p["sink"]["datasetSettings"]["linkedService"]["properties"]["typeProperties"]["artifactId"] = CONNECTION
                elif mutation == "schema": p["source"]["datasetSettings"]["typeProperties"]["schema"] = "PRODUCTION"
                elif mutation == "query": p["source"]["query"] = "SELECT * FROM another_table"
                elif mutation == "append": p["sink"]["tableActionOption"] = "Append"
                elif mutation == "skip_rows": p["enableSkipIncompatibleRow"] = True
                elif mutation == "logging": a["policy"]["secureInput"] = False
                elif mutation == "inactive": a["state"] = "Inactive"
                else: pipeline["properties"]["activities"][1] = copy.deepcopy(a)
                with self.assertRaises(ValueError): sf.validate_pipeline(CONFIG, pipeline)

    def test_run_checks_saved_definition_before_starting_job(self):
        pipeline = copy.deepcopy(self.pipeline)
        pipeline["properties"]["activities"][0]["typeProperties"]["sink"]["tableActionOption"] = "Append"
        body = {"definition": sf.definition_parts(pipeline)}
        api = mock.Mock()
        api.request.return_value = (200, {}, body)
        with self.assertRaises(ValueError): sf.run_pipeline(api, CONFIG, CONNECTION)
        self.assertEqual(api.request.call_count, 1)
        self.assertTrue(api.request.call_args.args[1].endswith("/getDefinition"))

    def test_each_mapping_uses_its_own_complete_table_schema(self):
        contract = sf.column_contract()
        seen = 0
        for activity in self.pipeline["properties"]["activities"]:
            props = activity["typeProperties"]
            table = props["source"]["datasetSettings"]["typeProperties"]["table"]
            mappings = props["translator"]["mappings"]
            self.assertEqual({m["sink"]["name"] for m in mappings}, {c["columnName"] for c in contract[table]})
            seen += len(mappings)
        self.assertEqual(seen, 61)
        malformed = copy.deepcopy(self.pipeline)
        activities = malformed["properties"]["activities"]
        activities[1]["typeProperties"]["translator"] = activities[0]["typeProperties"]["translator"]
        with self.assertRaises(ValueError): sf.validate_pipeline(CONFIG, malformed)


class CredentialsTests(unittest.TestCase):
    def test_connection_has_live_test_and_only_expected_snowflake_fields(self):
        body = sf.connection_payload(CONFIG, "demo-account.snowflakecomputing.com", "not-an-actual-key")
        self.assertEqual(body["connectionDetails"]["type"], "Snowflake")
        self.assertEqual(body["connectionDetails"]["creationMethod"], "Snowflake.Databases")
        self.assertFalse(body["credentialDetails"]["skipTestConnection"])
        self.assertEqual(body["credentialDetails"]["credentials"]["identifier"], "ARVELIS_FABRIC_READER")
        self.assertNotIn("passphrase", body["credentialDetails"]["credentials"])

    def test_credentials_never_persist_in_pipeline_output(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "definition.json"
            for value in ({"privateKey": "sensitive"}, {"nested": {"type": "SecureString", "defaultValue": "sensitive"}}):
                with self.assertRaises(ValueError): sf.safe_write(path, value)
                self.assertFalse(path.exists())

    def test_create_connection_only_returns_safe_metadata(self):
        api = mock.Mock()
        api.request.side_effect = [(200, {}, {"value": []}), (201, {}, {"id": CONNECTION})]
        with mock.patch.object(sf, "read_private_key", return_value="external-key-value"):
            result = sf.create_connection(api, CONFIG, "demo-account.snowflakecomputing.com", "/external/key")
        self.assertEqual(result["connectionId"], CONNECTION)
        self.assertNotIn("external-key-value", json.dumps(result))
        self.assertEqual(api.request.call_args.args[2]["credentialDetails"]["credentials"]["privateKey"], "external-key-value")

    def test_existing_connection_is_not_overwritten(self):
        api = mock.Mock()
        api.request.return_value = (200, {}, {"value": [{"displayName": CONFIG.get("snowflake_connection_name", "ArvelisSnowflakeReadOnly")} ]})
        with self.assertRaises(ValueError):
            sf.create_connection(api, CONFIG, "demo-account.snowflakecomputing.com", "/external/key")
        api.request.assert_called_once()

    def test_keys_inside_repository_and_unsafe_hosts_are_refused(self):
        with self.assertRaises(ValueError): sf.read_private_key(ROOT / ".local/credentials/key.p8")
        for host in ("UPPER.snowflakecomputing.com", "https://account.snowflakecomputing.com", "account.snowflakecomputing.com.evil.test", "account.snowflakecomputing.com/path", "account..snowflakecomputing.com"):
            with self.subTest(host=host), self.assertRaises(ValueError): sf.server_name(host)


class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.source = example_tables()
        self.sink = copy.deepcopy(self.source)
        self.expected = {name: 1 for name in sf.TABLE_KEYS}

    def compare(self):
        return sf.compare_tables(self.source, self.sink, self.expected, {"account-1"}, {"DEMO-1"})

    def test_independent_contents_counts_keys_flags_and_relationships_match(self):
        result = self.compare()
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["totalRows"], 6)
        self.assertTrue(result["sourceTargetMatch"])
        self.assertTrue(result["referencesVerified"])
        self.assertTrue(result["featureReferencesVerified"])
        self.assertNotIn("account-1", json.dumps(result))

    def test_matching_counts_are_insufficient_when_values_change(self):
        self.source["CUSTOMER_CONTRACTS"][0]["ARR_USD"] = Decimal("24000.00")
        self.sink["CUSTOMER_CONTRACTS"][0]["ARR_USD"] = Decimal("25000.00")
        with self.assertRaises(ValueError): self.compare()

    def test_equivalent_numeric_and_date_representations_compare_equal(self):
        source = self.source["CUSTOMER_CONTRACTS"][0]
        sink = self.sink["CUSTOMER_CONTRACTS"][0]
        source.update(ARR_USD=Decimal("24000.00"), START_DATE=dt.date(2026, 11, 4))
        sink.update(ARR_USD=24000, START_DATE=dt.datetime(2026, 11, 4, tzinfo=dt.timezone.utc))
        self.assertEqual(self.compare()["status"], "passed")

    def test_bad_counts_duplicate_keys_and_unlabeled_rows_fail(self):
        for mutation in ("counts", "duplicates", "flag", "missing_table"):
            with self.subTest(mutation=mutation):
                source, sink = copy.deepcopy(self.source), copy.deepcopy(self.sink)
                if mutation == "counts": sink["CUSTOMER_CONTRACTS"] = []
                elif mutation == "duplicates": sink["CUSTOMER_CONTRACTS"] *= 2
                elif mutation == "flag": sink["CUSTOMER_CONTRACTS"][0]["IS_SYNTHETIC"] = None
                else: sink.pop("CUSTOMER_CONTRACTS")
                with self.assertRaises(ValueError): sf.compare_tables(source, sink, self.expected)

    def test_both_sides_matching_bad_references_still_fail(self):
        for field, value in (("ACCOUNT_ID", "missing-customer"), ("ISSUE_KEY", "MISSING-1"), ("FEATURE_ID", "missing-feature")):
            with self.subTest(field=field):
                source, sink = copy.deepcopy(self.source), copy.deepcopy(self.sink)
                source["FEATURE_DEMAND"][0][field] = value
                sink["FEATURE_DEMAND"][0][field] = value
                with self.assertRaises(ValueError):
                    sf.compare_tables(source, sink, self.expected, {"account-1"}, {"DEMO-1"})

    def test_without_live_reference_sets_result_is_partial(self):
        self.assertEqual(sf.compare_tables(self.source, self.sink, self.expected)["status"], "partial")

    def test_active_file_reader_refuses_deletion_vectors_column_mapping_and_unknown_protocol(self):
        for version, features, config in (
            (3, ["deletionVectors"], {}), (1, [], {"delta.enableDeletionVectors": "true"}),
            (2, [], {"delta.columnMapping.mode": "name"}), (4, [], {}),
            (3, ["unknownFutureFeature"], {}),
        ):
            with self.subTest(version=version, features=features, config=config), self.assertRaises(ValueError):
                sf.validate_delta_features(SimpleNamespace(min_reader_version=version, reader_features=features), config)
        sf.validate_delta_features(SimpleNamespace(min_reader_version=1, reader_features=None), {})

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "pyarrow is required for physical-schema tests")
    def test_physical_date_boolean_and_number_strings_never_pass_as_typed_delta(self):
        import pyarrow as pa
        for declared in ("timestamp", "boolean", "decimal(18,0)"):
            with self.subTest(declared=declared), self.assertRaises(ValueError):
                sf.validate_physical_schema([{"name": "VALUE", "type": declared}], pa.schema([("VALUE", pa.string())]))
        sf.validate_physical_schema([{"name": "VALUE", "type": "timestamp"}], pa.schema([("VALUE", pa.timestamp("us"))]))
        sf.validate_physical_schema([{"name": "VALUE", "type": "decimal(18,0)"}], pa.schema([("VALUE", pa.decimal128(18, 0))]))


if __name__ == "__main__":
    unittest.main()
