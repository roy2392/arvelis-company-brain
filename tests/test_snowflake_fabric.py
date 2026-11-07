"""Offline safety and independent verification tests; no cloud writes."""
import base64
import copy
import datetime as dt
from decimal import Decimal
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("snowflake_fabric", ROOT / "scripts/snowflake_fabric.py")
sf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sf)
# Portable fixture: the client archive excludes the observed deployment config.
CONFIG = {
    "workspace_id": "11111111-1111-1111-1111-111111111111",
    "snowflake_landing_lakehouse_id": "22222222-2222-2222-2222-222222222222",
    "snowflake_database": "DEMO", "snowflake_schema": "REFERENCE",
    "snowflake_warehouse": "DEMO_WH",
}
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


def id_stream(values, name="ID"):
    # Stands in for deltalake 1.6.6 DeltaTable.scan() output; fixture, not live output.
    import pyarrow as pa
    return pa.table({name: pa.array(values, pa.int64())}).to_reader()


def read_fake_table(reader_features, configuration, scan, reader_version=3, columns=None, physical_type=None):
    """Run read_onelake_table against an offline two-file snapshot whose
    physical Parquet holds IDs 1-3 and 4-5, regardless of deletion vectors."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    files = {"part-0.parquet": [1, 2, 3], "part-1.parquet": [4, 5]}

    def parquet(values):
        sink = pa.BufferOutputStream()
        data = pa.array(values, pa.int64())
        pq.write_table(pa.table({"ID": data.cast(physical_type) if physical_type else data}), sink)
        return sink.getvalue().to_pybytes()

    class FakeDelta:
        def __init__(self, uri, storage_options):
            self.uri, self.scan_calls = uri, []
        def protocol(self): return SimpleNamespace(min_reader_version=reader_version, reader_features=reader_features)
        def metadata(self): return SimpleNamespace(configuration=configuration, partition_columns=[])
        def schema(self):
            fields = [{"name": "ID", "type": "long", "nullable": False, "metadata": {}}]
            return SimpleNamespace(to_json=lambda: json.dumps({"type": "struct", "fields": fields}))
        def file_uris(self): return [self.uri + "/" + name for name in files]
        def scan(self, columns=None, predicate=None):
            self.scan_calls.append({"columns": columns, "predicate": predicate})
            return scan(columns)
        def version(self): return 7

    created = []
    def delta_table(uri, storage_options):
        created.append(FakeDelta(uri, storage_options))
        return created[-1]
    opener = mock.Mock()
    opener.open.side_effect = lambda request, timeout: io.BytesIO(parquet(files[request.full_url.rsplit("/", 1)[1]]))
    with mock.patch.dict(sys.modules, {"deltalake": SimpleNamespace(DeltaTable=delta_table)}), \
            mock.patch.object(sf.urllib.request, "build_opener", return_value=opener):
        result = sf.read_onelake_table(mock.Mock(), CONFIG, CONNECTION, "customer_accounts", "dbo",
                                       columns=columns, storage_token="token")
    return result, created[0]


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


class NativeMirrorProjectionTests(unittest.TestCase):
    def setUp(self):
        self.mirror = "33333333-3333-4333-8333-333333333333"
        self.config = {**CONFIG, "lakehouse_layout": "single",
            "engineering_lakehouse": {"id": CONFIG["snowflake_landing_lakehouse_id"]},
            "snowflake_mirror": {"id": self.mirror}, "shortcut_sources": {"snowflake": {
                "workspace_id": CONFIG["workspace_id"], "item_id": self.mirror,
                "table_paths": {name: "Tables/REFERENCE/" + name for name in sf.TABLE_KEYS}}}}

    def result(self, table="CUSTOMER_CONTRACTS", metadata=True):
        kinds = {"TEXT": "string", "NUMBER": "decimal", "DATE": "date", "TIMESTAMP_NTZ": "timestamp", "BOOLEAN": "boolean"}
        values = {"TEXT": "fixture", "NUMBER": Decimal("18"), "DATE": dt.date(2026, 1, 1),
                  "TIMESTAMP_NTZ": dt.datetime(2026, 1, 1), "BOOLEAN": True}
        columns = [{**c, "dataType": kinds[c["dataType"]]} for c in sf.column_contract()[table]]
        row = {c["columnName"]: values[c["dataType"]] for c in sf.column_contract()[table]}
        if metadata:
            columns.append({"columnName": "METADATA$ROW_ID", "dataType": "string", "nullable": False})
            row["METADATA$ROW_ID"] = "private-stream-metadata-value"
        return {"rows": [row], "schema": columns, "deltaVersion": 0, "activeFileCount": 1,
                "deletionVectorsApplied": False, "physicalSchemasVerified": True}

    def test_all_61_business_columns_and_hashes_preserved_with_physical_schema_receipt(self):
        count = 0
        for table in sf.TABLE_KEYS:
            raw = self.result(table); before = copy.deepcopy(raw)
            projected = sf.project_native_mirror_result(self.config, table, raw)
            expected = self.result(table, metadata=False)
            self.assertEqual(projected["rows"], expected["rows"])
            self.assertEqual(projected["schema"], expected["schema"])
            self.assertEqual(sf.table_summary(table, projected["rows"]), sf.table_summary(table, expected["rows"]))
            self.assertNotEqual(sf.table_summary(table, raw["rows"]), sf.table_summary(table, expected["rows"]))
            self.assertEqual(projected["physicalSchema"], raw["schema"])
            self.assertEqual(projected["excludedSourceMetadataColumns"], [raw["schema"][-1]])
            self.assertNotIn("private-stream-metadata-value", json.dumps(projected, default=str))
            self.assertEqual(raw, before)
            count += len(projected["schema"])
        self.assertEqual(count, 61)

    def test_missing_unknown_duplicate_or_nonstring_metadata_columns_rejected(self):
        for mutation in (
            lambda r: r["schema"].pop(0),
            lambda r: r["schema"].append({"columnName": "UNREVIEWED", "dataType": "string"}),
            lambda r: r["schema"].append(copy.deepcopy(r["schema"][0])),
            lambda r: r["schema"][-1].update(dataType="long"),
            lambda r: r["rows"][0].update({"METADATA$ROW_ID": 7}),
            lambda r: r["rows"][0].pop("CONTRACT_ID"),
            lambda r: r["rows"][0].update(UNREVIEWED="extra"),
            lambda r: r.update(physicalSchemasVerified=False),
        ):
            value = self.result(); mutation(value)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                sf.project_native_mirror_result(self.config, "CUSTOMER_CONTRACTS", value)

    def test_business_types_precision_and_nullability_remain_strict(self):
        for field, updates in (("ARR_USD", {"numericScale": 2}), ("ARR_USD", {"numericPrecision": 38}),
                               ("START_DATE", {"dataType": "string"}), ("CONTRACT_ID", {"nullable": True})):
            value = self.result()
            next(c for c in value["schema"] if c["columnName"] == field).update(updates)
            with self.subTest(field=field, updates=updates), self.assertRaisesRegex(ValueError, "business type"):
                sf.project_native_mirror_result(self.config, "CUSTOMER_CONTRACTS", value)

    def test_projection_requires_exact_native_source_and_never_relaxes_dual(self):
        raw = self.result()
        self.assertIs(sf.project_native_mirror_result(CONFIG, "CUSTOMER_CONTRACTS", raw), raw)
        for mutation in (
            lambda c: c.pop("snowflake_mirror"),
            lambda c: c["snowflake_mirror"].update(id=CONFIG["snowflake_landing_lakehouse_id"]),
            lambda c: c["shortcut_sources"]["snowflake"]["table_paths"].pop("FEATURE_DEMAND"),
            lambda c: c["shortcut_sources"]["snowflake"]["table_paths"].update(FEATURE_DEMAND="Tables/REFERENCE/OTHER"),
            lambda c: c["shortcut_sources"]["snowflake"].update(item_id=CONFIG["snowflake_landing_lakehouse_id"]),
        ):
            config = copy.deepcopy(self.config); mutation(config)
            api = mock.Mock()
            with self.assertRaises(ValueError): sf.onelake_destination(api, config)
            api.token.assert_not_called()

    def test_no_metadata_is_allowed_only_with_the_same_complete_contract(self):
        value = self.result(metadata=False)
        result = sf.project_native_mirror_result(self.config, "CUSTOMER_CONTRACTS", value)
        self.assertEqual(result["rows"], value["rows"])
        self.assertEqual(result["excludedSourceMetadataColumns"], [])

    def test_destination_returns_semantic_schema_and_keeps_full_schema_in_snapshot(self):
        with mock.patch.object(sf, "read_onelake_table", side_effect=lambda api, config, item, table, schema, **kw: self.result(table)):
            rows, schemas, snapshots = sf.onelake_destination(mock.Mock(), self.config)
        for table in sf.TABLE_KEYS:
            self.assertNotIn("METADATA$ROW_ID", rows[table][0])
            self.assertNotIn("METADATA$ROW_ID", {c["columnName"] for c in schemas[table]})
            self.assertIn("METADATA$ROW_ID", {c["columnName"] for c in snapshots[table]["physicalSchema"]})
            self.assertEqual(snapshots[table]["excludedSourceMetadataColumns"][0]["dataType"], "string")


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

    def test_active_file_reader_refuses_column_mapping_unknown_protocol_and_undeclared_deletion_vectors(self):
        for version, features, config in (
            (1, [], {"delta.enableDeletionVectors": "true"}),
            (3, ["timestampNtz"], {"delta.enableDeletionVectors": "true"}),
            (2, [], {"delta.columnMapping.mode": "name"}),
            (3, ["deletionVectors"], {"delta.columnMapping.mode": "id"}),
            (4, [], {}), (4, ["deletionVectors"], {}), (2, ["deletionVectors"], {}),
            (3, ["unknownFutureFeature"], {}), (3, ["deletionVectors", "unknownFutureFeature"], {}),
        ):
            with self.subTest(version=version, features=features, config=config), self.assertRaises(ValueError):
                sf.validate_delta_features(SimpleNamespace(min_reader_version=version, reader_features=features), config)
        self.assertFalse(sf.validate_delta_features(SimpleNamespace(min_reader_version=1, reader_features=None), {}))
        self.assertFalse(sf.validate_delta_features(SimpleNamespace(min_reader_version=3, reader_features=["timestampNtz"]), {}))

    def test_malformed_protocol_and_property_declarations_are_rejected(self):
        for version, features in (
            (None, []), ("3", []), (True, []), (0, []), (3.0, []),
            (3, "deletionVectors"), (3, {"deletionVectors": True}), (3, [None]), (3, [3]),
        ):
            with self.subTest(version=version, features=features), self.assertRaises(ValueError):
                sf.validate_delta_features(SimpleNamespace(min_reader_version=version, reader_features=features), {})
        protocol = SimpleNamespace(min_reader_version=3, reader_features=["deletionVectors"])
        for config in (None, [], {"delta.enableDeletionVectors": "yes"}, {"delta.enableDeletionVectors": True},
                       {"delta.enableDeletionVectors": ""}, {"delta.columnMapping.mode": None}, {1: "true"}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                sf.validate_delta_features(protocol, config)

    def test_deletion_vector_reader_feature_requires_logical_scan(self):
        # Fresh Fabric Spark tables declare the reader feature and the table property.
        protocol = SimpleNamespace(min_reader_version=3, reader_features=["deletionVectors", "timestampNtz"])
        self.assertTrue(sf.validate_delta_features(protocol, {"delta.enableDeletionVectors": "true"}))
        self.assertTrue(sf.validate_delta_features(protocol, {"delta.enableDeletionVectors": "TRUE"}))
        # The feature alone still requires the scan: earlier commits may carry deletion vectors.
        self.assertTrue(sf.validate_delta_features(protocol, {"delta.enableDeletionVectors": "false"}))

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "pyarrow is required for deletion vector tests")
    def test_deletion_vector_table_returns_only_logical_scan_rows(self):
        # Physical part-0 still holds ID 2; the snapshot's native scan omits it.
        for columns in (None, ["ID"]):
            with self.subTest(columns=columns):
                result, delta = read_fake_table(["deletionVectors"], {"delta.enableDeletionVectors": "true"},
                                                lambda columns: id_stream([1, 3, 4, 5]), columns=columns)
                self.assertEqual([row["ID"] for row in result["rows"]], [1, 3, 4, 5])
                self.assertEqual(delta.scan_calls, [{"columns": columns, "predicate": None}])
                self.assertEqual(result["activeFileCount"], 2)
                self.assertEqual(result["deltaVersion"], 7)
                self.assertTrue(result["deletionVectorsApplied"])
                self.assertTrue(result["physicalSchemasVerified"])

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "pyarrow is required for deletion vector tests")
    def test_deletion_vector_table_fails_closed_without_physical_row_fallback(self):
        import pyarrow as pa
        def failing(columns):
            raise RuntimeError("logical scan failed")
        for name, scan, error in (
            ("scan_failure", failing, RuntimeError),
            ("more_rows_than_files", lambda columns: id_stream([1, 2, 3, 4, 5, 6]), ValueError),
            ("wrong_columns", lambda columns: id_stream([1, 3, 4, 5], name="OTHER"), ValueError),
        ):
            with self.subTest(case=name), self.assertRaises(error):
                read_fake_table(["deletionVectors"], {}, scan)
        # The logical scan never excuses physical strings declared as typed Delta columns.
        with self.assertRaises(ValueError):
            read_fake_table(["deletionVectors"], {}, lambda columns: id_stream([1, 3, 4, 5]), physical_type=pa.string())

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "pyarrow is required for deletion vector tests")
    def test_reader_without_deletion_vectors_never_calls_scan(self):
        def unexpected(columns):
            raise AssertionError("tables without deletion vectors must keep the direct-file reader")
        for version, features in ((1, None), (3, ["timestampNtz"])):
            with self.subTest(version=version, features=features):
                result, delta = read_fake_table(features, {}, unexpected, reader_version=version)
                self.assertEqual([row["ID"] for row in result["rows"]], [1, 2, 3, 4, 5])
                self.assertFalse(result["deletionVectorsApplied"])
                self.assertEqual(delta.scan_calls, [])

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
