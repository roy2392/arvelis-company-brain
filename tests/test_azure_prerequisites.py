import contextlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import azure_prerequisites as prerequisites


class AzurePrerequisiteTests(unittest.TestCase):
    config = {
        "subscription_id": "11111111-1111-4111-8111-111111111111",
        "tenant_id": "22222222-2222-4222-8222-222222222222",
    }

    def check(self, reader, account_reader=None):
        return prerequisites.check_prerequisites(
            self.config, reader, account_reader=account_reader or (lambda: self.config),
        )

    def test_inventory_covers_each_terraform_resource_type_without_extra_providers(self):
        # Deliberately explicit: adding a Terraform resource type forces review
        # of its provider prerequisite, rather than silently missing a namespace.
        ownership = {
            "azurerm_resource_group": "Microsoft.Resources",
            "azurerm_role_assignment": "Microsoft.Authorization",
            "azurerm_container_app": "Microsoft.App",
            "azurerm_container_app_environment": "Microsoft.App",
            "azurerm_container_registry": "Microsoft.ContainerRegistry",
            "azurerm_monitor_diagnostic_setting": "Microsoft.Insights",
            "azurerm_monitor_metric_alert": "Microsoft.Insights",
            "azurerm_monitor_scheduled_query_rules_alert_v2": "Microsoft.Insights",
            "azurerm_key_vault": "Microsoft.KeyVault",
            "azurerm_user_assigned_identity": "Microsoft.ManagedIdentity",
            "azurerm_federated_identity_credential": "Microsoft.ManagedIdentity",
            "azurerm_network_security_perimeter": "Microsoft.Network",
            "azurerm_network_security_perimeter_profile": "Microsoft.Network",
            "azurerm_network_security_perimeter_access_rule": "Microsoft.Network",
            "azurerm_network_security_perimeter_association": "Microsoft.Network",
            "azurerm_log_analytics_workspace": "Microsoft.OperationalInsights",
            "azurerm_storage_account": "Microsoft.Storage",
            "azurerm_storage_container": "Microsoft.Storage",
            "azurerm_storage_management_policy": "Microsoft.Storage",
        }
        root = Path(__file__).resolve().parents[1] / "infra/azure"
        actual = {kind for path in root.glob("*.tf")
                  for kind in re.findall(r'^resource\s+"([^"]+)"', path.read_text(), re.M)}
        self.assertEqual(actual, set(ownership))
        manual = set(ownership.values()) - {"Microsoft.Resources", "Microsoft.Authorization"}
        self.assertEqual(set(prerequisites.REQUIRED_NAMESPACES), manual)
        self.assertEqual(len(prerequisites.REQUIRED_NAMESPACES), len(manual))

    def test_all_registered_is_ready_and_only_fixed_names_are_read(self):
        reader = Mock(return_value="Registered")
        report = self.check(reader)
        self.assertEqual(report["status"], "ready")
        self.assertEqual(report["account_context"], "Matched")
        self.assertEqual(reader.call_count, 8)
        self.assertEqual([call.args for call in reader.call_args_list], [
            (self.config["subscription_id"], namespace) for namespace in prerequisites.REQUIRED_NAMESPACES
        ])
        self.assertEqual(set(report), {"status", "account_context", "providers"})
        self.assertTrue(all(set(row) == {"namespace", "state"} for row in report["providers"]))
        self.assertNotIn(self.config["subscription_id"], json.dumps(report))
        self.assertNotIn(self.config["tenant_id"], json.dumps(report))

    def test_nonregistered_or_transitional_state_requires_review(self):
        for state in ("NotRegistered", "Unregistered", "Registering", "Unregistering"):
            with self.subTest(state=state):
                report = self.check(lambda subscription, namespace: state if namespace == "Microsoft.Network" else "Registered")
                self.assertEqual(report["status"], "review_required")
                self.assertIn({"namespace": "Microsoft.Network", "state": state}, report["providers"])

    def test_untrusted_states_and_reader_errors_cannot_escape_report(self):
        marker = "secret-user@example.test/token/sensitive-error"
        for value in (marker, {"registrationState": marker}, [marker], None, 42):
            with self.subTest(value=type(value).__name__):
                report = self.check(lambda subscription, namespace: value)
                self.assertEqual(report["status"], "review_required")
                self.assertTrue(all(row["state"] == "Unknown" for row in report["providers"]))
                self.assertNotIn(marker, json.dumps(report))
        report = self.check(Mock(side_effect=RuntimeError(marker)))
        self.assertTrue(all(row["state"] == "Unavailable" for row in report["providers"]))
        self.assertNotIn(marker, json.dumps(report))

    def test_mismatched_or_unavailable_account_stops_before_provider_reads(self):
        for key in self.config:
            with self.subTest(key=key):
                reader = Mock()
                other = {**self.config, key: "33333333-3333-4333-8333-333333333333"}
                report = self.check(reader, lambda: other)
                self.assertEqual(report["account_context"], "Mismatch")
                self.assertEqual(report["providers"], [])
                reader.assert_not_called()
        for account in (lambda: {"user": "sensitive"}, Mock(side_effect=RuntimeError("secret"))):
            reader = Mock()
            report = self.check(reader, account)
            self.assertEqual(report["account_context"], "Unavailable")
            self.assertNotIn("secret", json.dumps(report))
            reader.assert_not_called()

    def test_invalid_config_rejected_before_any_reader(self):
        for config in (None, [], {}, {**self.config, "subscription_id": "--bad"},
                       {**self.config, "tenant_id": 1},
                       {**self.config, "subscription_id": self.config["subscription_id"].replace("-", "")}):
            with self.subTest(config=config):
                account, provider = Mock(), Mock()
                with self.assertRaises(ValueError):
                    prerequisites.check_prerequisites(config, provider, account_reader=account)
                account.assert_not_called()
                provider.assert_not_called()

    def test_cli_queries_are_read_only_narrow_and_subscription_scoped(self):
        responses = [subprocess.CompletedProcess([], 0, json.dumps(self.config), ""), *[
            subprocess.CompletedProcess([], 0, '"Registered"', "") for _ in prerequisites.REQUIRED_NAMESPACES
        ]]
        with patch.object(prerequisites.subprocess, "run", side_effect=responses) as run:
            report = prerequisites.check_prerequisites(self.config)
        self.assertEqual(report["status"], "ready")
        self.assertEqual(run.call_count, 9)
        self.assertEqual(run.call_args_list[0].args[0], [
            "az", "account", "show", "--query", "{subscription_id:id,tenant_id:tenantId}",
            "--only-show-errors", "--output", "json",
        ])
        for call, namespace in zip(run.call_args_list[1:], prerequisites.REQUIRED_NAMESPACES):
            self.assertEqual(call.args[0], [
                "az", "provider", "show", "--namespace", namespace,
                "--subscription", self.config["subscription_id"], "--query", "registrationState",
                "--only-show-errors", "--output", "json",
            ])
            self.assertEqual(call.kwargs["timeout"], 30)
            self.assertTrue(call.kwargs["capture_output"])

    def test_cli_failure_and_malformed_output_are_sanitized(self):
        for response in (subprocess.CompletedProcess([], 1, "secret stdout", "secret stderr"),
                         subprocess.CompletedProcess([], 0, "secret non-json", "")):
            with patch.object(prerequisites.subprocess, "run", return_value=response):
                report = prerequisites.check_prerequisites(self.config)
            self.assertEqual(report["account_context"], "Unavailable")
            self.assertNotIn("secret", json.dumps(report))
        with patch.object(prerequisites.subprocess, "run", side_effect=subprocess.TimeoutExpired("secret", 30)):
            report = prerequisites.check_prerequisites(self.config)
        self.assertEqual(report["account_context"], "Unavailable")

    def test_namespace_reader_rejects_out_of_scope_input_without_cloud_read(self):
        with patch.object(prerequisites.subprocess, "run") as run:
            with self.assertRaises(ValueError):
                prerequisites.read_provider_state(self.config["subscription_id"], "Microsoft.Unrelated")
            run.assert_not_called()

    def test_main_exit_code_and_bounded_config_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "inputs.json"
            path.write_text(json.dumps(self.config))
            with patch.object(prerequisites, "read_active_account", return_value=self.config), \
                 patch.object(prerequisites, "read_provider_state", return_value="Registered"), \
                 contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(prerequisites.main(["--config", str(path)]), 0)
            self.assertEqual(json.loads(output.getvalue())["status"], "ready")
            path.write_text('{"sensitive": "not a full document"')
            with patch.object(prerequisites.subprocess, "run") as run, \
                 contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(prerequisites.main(["--config", str(path)]), 1)
            self.assertEqual(json.loads(output.getvalue()), {
                "status": "review_required", "account_context": "InvalidConfig", "providers": [],
            })
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
