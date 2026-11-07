import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import fabric_source_shortcuts as shortcuts
from fabric_source_shortcuts import mirror_definition, mirror_scope
from snowflake_fabric import TABLE_KEYS


class MirrorScopeTests(unittest.TestCase):
    def setUp(self):
        self.config = {"snowflake_connection_id": "11111111-1111-4111-8111-111111111111",
                       "snowflake_database": "DEMO", "snowflake_schema": "SCENARIO"}

    def test_native_mirror_selects_only_six_tables(self):
        definition = mirror_definition(self.config)
        connection, database, selection = mirror_scope(definition)
        self.assertEqual(connection, self.config["snowflake_connection_id"])
        self.assertEqual(database, "DEMO")
        self.assertEqual(selection, {("SCENARIO", name) for name in TABLE_KEYS})

    def test_mirror_all_duplicate_and_missing_are_rejected(self):
        for mutation in (lambda p: p.pop("mountedTables"),
                         lambda p: p["mountedTables"].pop(),
                         lambda p: p["mountedTables"].__setitem__(0, p["mountedTables"][1])):
            definition = mirror_definition(self.config)
            mutation(definition["properties"])
            with self.assertRaises(ValueError):
                mirror_scope(definition)

    def test_invalid_source_identifier_rejected(self):
        with self.assertRaises(ValueError):
            mirror_definition({**self.config, "snowflake_schema": "DEMO; DROP SCHEMA X"})


class CompletionTests(unittest.TestCase):
    OPERATION = "11111111-1111-4111-8111-111111111111"

    def test_created_item_id_is_returned_without_polling(self):
        item = {"id": "22222222-2222-4222-8222-222222222222", "type": "MirroredDatabase"}
        with patch.object(shortcuts, "request") as request, patch.object(shortcuts.time, "sleep") as sleep:
            self.assertIs(shortcuts.completed(None, (201, {}, item)), item)
        request.assert_not_called()
        sleep.assert_not_called()

    def test_accepted_definition_waits_full_backoff_then_fetches_result(self):
        now = [0]
        waits, calls = [], []
        definition = {"definition": {"parts": [{"path": "mirroring.json", "payload": "fixture"}]}}
        replies = iter(((200, {"Retry-After": "45"}, {"status": "Running"}),
                        (200, {}, {"status": "Succeeded"}), (200, {}, definition)))
        def sleep(seconds):
            waits.append(seconds)
            now[0] += seconds
        def request(api, method, path, body=None):
            calls.append((now[0], method, path))
            return next(replies)
        with patch.object(shortcuts.time, "monotonic", side_effect=lambda: now[0]), \
                patch.object(shortcuts.time, "sleep", side_effect=sleep), \
                patch.object(shortcuts, "request", side_effect=request):
            result = shortcuts.completed(None, (202, {"X-MS-Operation-ID": self.OPERATION,
                "Retry-After": "60"}, None), timeout=180)
        self.assertIs(result, definition)
        self.assertEqual(waits, [60, 45])
        self.assertEqual(calls, [(60, "GET", "/operations/" + self.OPERATION),
                                 (105, "GET", "/operations/" + self.OPERATION),
                                 (105, "GET", "/operations/" + self.OPERATION + "/result")])

    def test_insufficient_deadline_does_not_poll_early_and_preserves_operation(self):
        with patch.object(shortcuts.time, "monotonic", return_value=0), \
                patch.object(shortcuts.time, "sleep") as sleep, patch.object(shortcuts, "request") as request:
            with self.assertRaisesRegex(TimeoutError, self.OPERATION + " remains unresolved"):
                shortcuts.completed(None, (202, {"x-ms-operation-id": self.OPERATION,
                    "Retry-After": "60"}, None), timeout=50)
        sleep.assert_not_called()
        request.assert_not_called()

    def test_overslept_deadline_does_not_issue_late_poll(self):
        now = [0]
        def sleep(seconds):
            now[0] += seconds + 10
        with patch.object(shortcuts.time, "monotonic", side_effect=lambda: now[0]), \
                patch.object(shortcuts.time, "sleep", side_effect=sleep), \
                patch.object(shortcuts, "request") as request:
            with self.assertRaisesRegex(TimeoutError, self.OPERATION):
                shortcuts.completed(None, (202, {"x-ms-operation-id": self.OPERATION,
                    "Retry-After": "60"}, None), timeout=65)
        request.assert_not_called()

    def test_failed_operation_never_fetches_a_result(self):
        with patch.object(shortcuts.time, "monotonic", return_value=0), \
                patch.object(shortcuts.time, "sleep"), \
                patch.object(shortcuts, "request", return_value=(200, {}, {"status": "Failed"})) as request:
            with self.assertRaisesRegex(RuntimeError, "Fabric operation ended: Failed"):
                shortcuts.completed(None, (202, {"x-ms-operation-id": self.OPERATION}, None))
        self.assertEqual(request.call_count, 1)
        self.assertFalse(request.call_args.args[2].endswith("/result"))


if __name__ == "__main__":
    unittest.main()
