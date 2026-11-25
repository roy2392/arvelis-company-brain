import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from brain_event_state import choose_latest, visible_latest, deployment_commands, validate_config

TENANT = "11111111-1111-4111-8111-111111111111"
OPERATOR = "22222222-2222-4222-8222-222222222222"
ALICE = "33333333-3333-4333-8333-333333333333"
BOB = "44444444-4444-4444-8444-444444444444"
GROUP = "55555555-5555-4555-8555-555555555555"
CONFIG = {"tenant_id": TENANT, "workspace_id": TENANT,
          "eventhouse_database": {"id": TENANT},
          "brain_security": {"operator_object_ids": [OPERATOR], "mapped_group_object_ids": [GROUP]}}


def event(ts="2026-11-25T12:00:00Z", op="updated", **payload):
    return {"source": "jira", "entity_type": "issue", "entity_id": "DEMO-1", "operation": op,
            "occurred_at": ts, "actor": "test", "title": "Synthetic access-control test",
            "acl": {"resolved": True, "users": [ALICE], "groups": []},
            "payload": {"event_id": "a", "simulation": True, **payload}, "schema_version": "brain-event/v1"}


class LatestStateTests(unittest.TestCase):
    def test_late_delivery_does_not_revert_newer_state(self):
        old, new = event(), event("2026-11-25T12:01:00Z", status="Done")
        self.assertEqual(choose_latest([new, old, new]), [new])

    def test_equal_timestamp_is_deterministic(self):
        a, b = event(event_id="a"), event(event_id="b")
        self.assertEqual(choose_latest([a, b]), choose_latest([b, a]))

    def test_delete_wins_timestamp_tie_and_cannot_resurrect(self):
        for op in ("deleted", "removed", "delete"):
            deleted = event(op=op, event_id="0")
            self.assertEqual(visible_latest([deleted, event(event_id="z")], ALICE, TENANT, CONFIG), [])

    def test_revocation_uses_latest_acl_before_authorization(self):
        old, revoked = event(), event("2026-11-25T12:01:00Z", op="permissions_changed")
        revoked["acl"]["users"] = [BOB]
        self.assertEqual(visible_latest([revoked, old], ALICE, TENANT, CONFIG), [])
        self.assertEqual(visible_latest([old, revoked], BOB, TENANT, CONFIG), [revoked])

    def test_unknown_acl_and_friendly_group_names_deny(self):
        row = event()
        row["acl"] = {"groups": ["all-employees"], "visibility": "internal"}
        self.assertEqual(visible_latest([row], ALICE, TENANT, CONFIG, ["all-employees"]), [])

    def test_mapped_group_membership_required(self):
        row = event(); row["acl"] = {"resolved": True, "users": [], "groups": [GROUP]}
        self.assertEqual(visible_latest([row], ALICE, TENANT, CONFIG), [])
        self.assertEqual(visible_latest([row], ALICE, TENANT, CONFIG, [GROUP]), [row])

    def test_cross_tenant_object_id_does_not_grant_access(self):
        self.assertEqual(visible_latest([event()], ALICE, BOB, CONFIG), [])

    def test_partial_update_hides_stale_full_entity_until_hydrated(self):
        old = event(status="Open")
        partial = event("2026-11-25T12:01:00Z", partial_update=True)
        self.assertEqual(visible_latest([old, partial], ALICE, TENANT, CONFIG), [])
        full = event("2026-11-25T12:02:00Z", partial_update=False, status="Closed")
        self.assertEqual(visible_latest([old, partial, full], ALICE, TENANT, CONFIG), [full])

    def test_operator_is_explicit_and_not_end_user_proof(self):
        row = event(); row["acl"] = {"resolved": False}
        self.assertEqual(visible_latest([row], OPERATOR, TENANT, CONFIG), [row])
        self.assertEqual(visible_latest([row], BOB, TENANT, CONFIG), [])

    def test_entity_key_includes_source_and_type(self):
        a, b = event(), event(); b["source"] = "github"
        self.assertEqual(len(choose_latest([a, b])), 2)

    def test_config_rejects_kql_injection_and_empty_operators(self):
        bad = copy.deepcopy(CONFIG); bad["brain_security"]["operator_object_ids"] = []
        with self.assertRaises(ValueError): validate_config(bad)
        bad["brain_security"]["operator_object_ids"] = ['\"); BrainEvents | take 1 //']
        with self.assertRaises(ValueError): validate_config(bad)

    def test_existing_latest_signature_preserved_and_no_export(self):
        commands = deployment_commands(CONFIG)
        self.assertTrue(any("BrainEntityLatest()" in command for command in commands))
        self.assertEqual(commands[-1], '.alter table BrainEvents policy row_level_security enable "BrainEventsAccess()"')
        self.assertFalse(any("mirroring" in command for command in commands))


if __name__ == "__main__":
    unittest.main()
