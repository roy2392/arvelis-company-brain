import contextlib
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import deploy_remote_mcp as deploy


class RemoteDeploymentTests(unittest.TestCase):
    def setUp(self):
        self.config = {"subscription_id": "00000000-0000-0000-0000-000000000001",
                       "tenant_id": "00000000-0000-0000-0000-000000000002",
                       "operator_object_id": "00000000-0000-0000-0000-000000000003"}

    def test_config_forbids_secret_material_and_unknown_options(self):
        marker = "x"
        private_header = "-----BEGIN " + "PRIVATE KEY-----"
        for addition in ({"client_secret": marker}, {"tags": {"access_token": marker}},
                         {"tags": {"note": private_header}},
                         {"tags": {"note": "eyJheader.eyJclaims.signature"}}):
            with self.subTest(addition=addition), self.assertRaises(ValueError):
                deploy.validate_config({**self.config, **addition})
        deploy.validate_config({**self.config, "obo_secret_name": "mcp-obo-client-secret"})

    def test_service_requires_pinned_image_and_explicit_ids(self):
        service = {**self.config, "enable_service": True,
                   **{key: self.config["tenant_id"] for key in ("entra_client_id", "fabric_workspace_id", "fabric_ontology_id", "fabric_agent_id", "fabric_landing_lakehouse_id")},
                   "allowed_client_ids": [self.config["tenant_id"]],
                   "fabric_agent_tool_name": "DataAgent_ClientEngineeringAgent"}
        with self.assertRaises(ValueError):
            deploy.validate_config({**service, "image": "example.azurecr.io/mcp:latest"})
        deploy.validate_config({**service, "image": "example.azurecr.io/mcp@sha256:" + "a" * 64})
        with self.assertRaises(ValueError):
            deploy.validate_config({**service, "image": "example.azurecr.io/mcp@sha256:" + "a" * 64, "allowed_client_ids": []})
        for name in ("", None, "ArvelisEngineeringAgent", "DataAgent_unsafe name"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                deploy.validate_config({**service, "image": "example.azurecr.io/mcp@sha256:" + "a" * 64,
                                        "fabric_agent_tool_name": name})

    def fabric_runtime(self):
        return {"tenant_id": self.config["tenant_id"],
                "workspace_id": "00000000-0000-0000-0000-000000000011",
                "ontology_id": "00000000-0000-0000-0000-000000000012",
                "agent_id": "00000000-0000-0000-0000-000000000013",
                "snowflake_landing_lakehouse_id": "00000000-0000-0000-0000-000000000014",
                "agent_tool_name": "DataAgent_ClientDemoEngineeringAgent"}

    def test_bind_fabric_carries_custom_agent_name_and_all_ids_without_runtime_extras(self):
        runtime = {**self.fabric_runtime(), "source_connection": {"credential": "test-only-marker"}}
        original = {**self.config, "fabric_agent_tool_name": "DataAgent_ArvelisEngineeringAgent",
                    "fabric_agent_id": self.config["operator_object_id"], "demo_provenance_enabled": False,
                    "max_replicas": 2}
        bound = deploy.fabric_bound_config(original, runtime)
        self.assertEqual(bound["fabric_agent_tool_name"], "DataAgent_ClientDemoEngineeringAgent")
        self.assertEqual(bound["fabric_agent_id"], runtime["agent_id"])
        for target, source in deploy.FABRIC_RUNTIME_FIELDS.items():
            self.assertEqual(bound[target], runtime[source])
        self.assertEqual(set(bound), set(original) | set(deploy.FABRIC_RUNTIME_FIELDS))
        self.assertFalse(bound["demo_provenance_enabled"])
        self.assertEqual(bound["max_replicas"], 2)
        self.assertEqual(original["fabric_agent_tool_name"], "DataAgent_ArvelisEngineeringAgent")
        self.assertNotIn("test-only-marker", json.dumps(bound))

    def test_bind_fabric_rejects_cross_tenant_missing_and_invalid_runtime_bindings(self):
        for change in ({"tenant_id": self.config["subscription_id"]}, {"agent_id": "not-a-guid"},
                       {"agent_tool_name": ""}, {"agent_tool_name": None}, {"workspace_id": None}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                deploy.fabric_bound_config(self.config, {**self.fabric_runtime(), **change})
        for missing in ("tenant_id", *deploy.FABRIC_RUNTIME_FIELDS.values()):
            runtime = self.fabric_runtime()
            del runtime[missing]
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                deploy.fabric_bound_config(self.config, runtime)

    def test_bind_fabric_cli_is_offline_private_and_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            private = Path(directory)
            inputs, runtime = private / "inputs.json", private / "runtime-config.json"
            inputs.write_text(json.dumps(self.config))
            runtime.write_text(json.dumps(self.fabric_runtime()))
            arguments = ["deploy_remote_mcp.py", "--workdir", directory, "bind-fabric",
                         "--config", str(inputs), "--fabric-runtime-config", str(runtime)]
            with patch.object(sys, "argv", arguments), patch.object(deploy, "az") as az, \
                 patch.object(deploy, "run") as run, contextlib.redirect_stdout(io.StringIO()) as output:
                deploy.main()
            az.assert_not_called()
            run.assert_not_called()
            receipt = json.loads(output.getvalue())
            self.assertEqual(receipt["cloud_calls"], 0)
            destination = private / "foundation.tfvars.json"
            self.assertEqual(stat.S_IMODE(destination.stat().st_mode), 0o600)
            self.assertEqual(json.loads(destination.read_text())["fabric_agent_tool_name"], self.fabric_runtime()["agent_tool_name"])
            original = destination.read_bytes()
            with self.assertRaises(ValueError):
                deploy.bind_fabric(private, self.config, runtime)
            self.assertEqual(destination.read_bytes(), original)

    def test_concurrent_bind_fabric_publishes_exactly_one_complete_private_file(self):
        with tempfile.TemporaryDirectory() as directory:
            private = Path(directory)
            runtimes = [private / "first-runtime.json", private / "second-runtime.json"]
            names = ["DataAgent_FirstClient", "DataAgent_SecondClient"]
            for runtime, name in zip(runtimes, names):
                runtime.write_text(json.dumps({**self.fabric_runtime(), "agent_tool_name": name}))
            barrier = threading.Barrier(2)
            create = deploy.private_create

            def simultaneous_create(path, value):
                barrier.wait(timeout=5)
                create(path, value)

            with patch.object(deploy, "private_create", side_effect=simultaneous_create), \
                 patch.object(deploy, "az") as az, patch.object(deploy, "run") as run, \
                 ThreadPoolExecutor(max_workers=2) as executor:
                futures = [executor.submit(deploy.bind_fabric, private, self.config, runtime) for runtime in runtimes]
                succeeded, rejected = [], []
                for index, future in enumerate(futures):
                    try:
                        future.result(timeout=10)
                        succeeded.append(index)
                    except ValueError as error:
                        self.assertIn("Foundation configuration already exists", str(error))
                        rejected.append(index)
            self.assertEqual(len(succeeded), 1)
            self.assertEqual(len(rejected), 1)
            destination = private / "foundation.tfvars.json"
            self.assertEqual(json.loads(destination.read_text())["fabric_agent_tool_name"], names[succeeded[0]])
            self.assertEqual(stat.S_IMODE(destination.stat().st_mode), 0o600)
            self.assertEqual(list(private.glob(".mcp-*")), [])
            az.assert_not_called()
            run.assert_not_called()

    def test_bind_fabric_preserves_existing_and_dangling_destination_symlinks(self):
        for target_exists in (True, False):
            with self.subTest(target_exists=target_exists), tempfile.TemporaryDirectory() as directory:
                private = Path(directory)
                runtime = private / "runtime.json"
                runtime.write_text(json.dumps(self.fabric_runtime()))
                target = private / "reviewed-original.json"
                if target_exists:
                    target.write_text("reviewed original bytes")
                destination = private / "foundation.tfvars.json"
                destination.symlink_to(target.name)
                with self.assertRaisesRegex(ValueError, "Foundation configuration already exists"):
                    deploy.bind_fabric(private, self.config, runtime)
                self.assertTrue(destination.is_symlink())
                self.assertEqual(os.readlink(destination), target.name)
                self.assertEqual(target.exists(), target_exists)
                if target_exists:
                    self.assertEqual(target.read_text(), "reviewed original bytes")
                self.assertEqual(list(private.glob(".mcp-*")), [])

    def test_private_create_cleans_temporary_file_when_publication_is_unsupported(self):
        with tempfile.TemporaryDirectory() as directory:
            private = Path(directory)
            destination = private / "foundation.tfvars.json"
            with patch.object(deploy.os, "link", side_effect=OSError("unsupported")), \
                 patch.object(deploy.os, "replace") as replace:
                with self.assertRaises(OSError):
                    deploy.private_create(destination, {"reviewed": "inputs"})
            self.assertFalse(destination.exists())
            self.assertEqual(list(private.glob(".mcp-*")), [])
            replace.assert_not_called()

    def test_current_account_must_match_both_subscription_and_tenant(self):
        with patch.object(deploy, "az", return_value={"subscription": self.config["subscription_id"], "tenant": "wrong"}):
            with self.assertRaises(ValueError):
                deploy.assert_account(self.config)

    def test_demo_and_oidc_require_real_booleans_and_bounded_query_timeout(self):
        for addition in ({"demo_provenance_enabled": "true"}, {"enable_github_deployment": "false"},
                         {"query_timeout_seconds": 501}, {"query_timeout_seconds": 30.5},
                         {"github_environment": "staging"}, {"github_repository": "../.."}):
            with self.subTest(addition=addition), self.assertRaises(ValueError):
                deploy.validate_config({**self.config, **addition})

    def test_oidc_is_off_by_default_and_cannot_be_created_in_foundation(self):
        with patch.object(deploy, "run") as run:
            deploy.assert_github_boundary(self.config)
            run.assert_not_called()
        with self.assertRaises(ValueError):
            deploy.validate_config({**self.config, "enable_github_deployment": True})

    def test_diagnostics_and_monitoring_reject_ambiguous_flags_or_notification_urls(self):
        for addition in ({"ontology_metadata_preflight_enabled": "false"},
                         {"ontology_refresh_grant_diagnostic_enabled": "false"},
                         {"enable_monitoring": 1}, {"monitoring_action_group_ids": "group"},
                         {"monitoring_action_group_ids": ["https://example.com/webhook"]},
                         {"monitoring_action_group_ids": [None]},
                         {"monitoring_action_group_ids": ["/subscriptions/" + "-" * 36 +
                             "/resourceGroups/test/providers/Microsoft.Insights/actionGroups/test"]}):
            with self.subTest(addition=addition), self.assertRaises(ValueError):
                deploy.validate_config({**self.config, **addition})
        deploy.validate_config({**self.config, "ontology_metadata_preflight_enabled": False,
                                "ontology_refresh_grant_diagnostic_enabled": False,
                                "enable_monitoring": True, "monitoring_action_group_ids": []})
        group = ("/subscriptions/" + self.config["subscription_id"] +
                 "/resourceGroups/client-ops/providers/Microsoft.Insights/actionGroups/brain-ops")
        deploy.validate_config({**self.config, "monitoring_action_group_ids": [group]})

    def test_auth_code_control_requires_short_absolute_window_and_single_replica(self):
        now = int(deploy.dt.datetime.now(deploy.dt.timezone.utc).timestamp())
        for addition in ({"ontology_auth_code_diagnostic_until": True},
                         {"ontology_auth_code_diagnostic_until": -1},
                         {"ontology_auth_code_diagnostic_until": now + 901},
                         {"ontology_auth_code_diagnostic_until": now + 300},
                         {"ontology_auth_code_trust_aca_ingress": "true"}):
            with self.subTest(fields=addition.keys()), self.assertRaises(ValueError):
                deploy.validate_config(self.config | addition)
        deploy.validate_config(self.config | {"ontology_auth_code_diagnostic_until": 0,
                                              "ontology_auth_code_trust_aca_ingress": False})
        service = self.config | {"enable_service": True, "image": "example.azurecr.io/mcp@sha256:" + "a" * 64,
            **{key: self.config["tenant_id"] for key in ("entra_client_id", "fabric_workspace_id", "fabric_ontology_id", "fabric_agent_id", "fabric_landing_lakehouse_id")},
            "allowed_client_ids": [self.config["tenant_id"]], "fabric_agent_tool_name": "DataAgent_Test",
            "ontology_auth_code_diagnostic_until": now + 300, "ontology_auth_code_trust_aca_ingress": True}
        with self.assertRaises(ValueError):
            deploy.validate_config(service)
        deploy.validate_config(service | {"max_replicas": 1})

    def test_enabled_oidc_requires_private_repository_reviewers_and_branch_restrictions(self):
        enabled = {**self.config, "enable_github_deployment": True}
        private = {"private": True, "full_name": "roy2392/arvelis-company-brain"}
        protected = {"protection_rules": [{"type": "required_reviewers", "reviewers": [{"id": 123}]}],
                     "deployment_branch_policy": {"protected_branches": True}}
        with patch.object(deploy, "run", side_effect=[private, protected]):
            deploy.assert_github_boundary(enabled)
        for responses in ([{**private, "private": False}], [private, {**protected, "protection_rules": []}],
                          [private, {**protected, "deployment_branch_policy": None}],
                          [private, {**protected, "deployment_branch_policy": {"custom_branch_policies": True}}, {"branch_policies": [{"name": "*"}]}]):
            with self.subTest(responses=responses), patch.object(deploy, "run", side_effect=responses), self.assertRaises(ValueError):
                deploy.assert_github_boundary(enabled)

    def test_oidc_supports_a_clients_private_repository_with_exact_protected_subject(self):
        enabled = {**self.config, "enable_github_deployment": True, "github_repository": "client/brain"}
        with patch.object(deploy, "run", side_effect=[{"private": True, "full_name": "client/brain"},
             {"protection_rules": [{"type": "required_reviewers", "reviewers": [{"id": 123}]}],
              "deployment_branch_policy": {"custom_branch_policies": True}},
             {"branch_policies": [{"name": "main"}]}]) as run:
            deploy.assert_github_boundary(enabled)
        self.assertEqual(run.call_args_list[1].args[0], ["gh", "api", "repos/client/brain/environments/production"])

    def resource(self, actions, **after):
        return {"address": "azurerm_container_app.mcp[0]", "type": "azurerm_container_app", "mode": "managed",
                "change": {"actions": actions, "after": after}}

    def test_plan_rejects_deletes_replacements_and_wrong_group(self):
        for resource in (self.resource(["delete"]), self.resource(["delete", "create"]),
                         self.resource(["create"], resource_group_name="another-project")):
            with self.subTest(resource=resource), self.assertRaises(ValueError):
                deploy.assert_plan_safe({"resource_changes": [resource]}, self.config)

    def test_plan_rejects_credentials_in_terraform(self):
        with self.assertRaises(ValueError):
            deploy.assert_plan_safe({"resource_changes": [self.resource(["create"], secret=[{"value": "forbidden"}])]}, self.config)
        resource = self.resource(["create"])
        resource["type"] = "azurerm_key_vault_secret"
        with self.assertRaises(ValueError):
            deploy.assert_plan_safe({"resource_changes": [resource]}, self.config)
        deploy.assert_plan_safe({"resource_changes": [self.resource(["create"], secret=[{"key_vault_secret_id": "https://example.vault.azure.net/secrets/obo", "value": None}])]}, self.config)

    def test_recovery_plan_cannot_enable_existing_public_network_access(self):
        for kind, before, after in (("azurerm_key_vault", {"public_network_access_enabled": False}, {"public_network_access_enabled": True}),
                                   ("azurerm_storage_account", {"public_network_access": "Disabled"}, {"public_network_access": "Enabled"})):
            resource = {"address": kind + ".protected", "type": kind, "mode": "managed",
                        "change": {"actions": ["update"], "before": before, "after": after}}
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                deploy.assert_plan_safe({"resource_changes": [resource]}, self.config)
            resource["change"]["after"] = before
            deploy.assert_plan_safe({"resource_changes": [resource]}, self.config)

    def test_auth_plan_has_exact_callbacks_full_resource_scope_and_delegated_permissions(self):
        spec = deploy.auth_spec(self.config, "https://brain.example.com/mcp")
        self.assertEqual(spec["scope"], "https://brain.example.com/mcp/tool.execute")
        self.assertEqual(spec["login_scope"], "https://brain.example.com/mcp/.default")
        self.assertEqual(spec["claude_redirect"], "https://claude.ai/api/mcp/auth_callback")
        self.assertEqual(spec["validation_redirect"], "http://localhost")
        self.assertEqual(set(spec["fabric_delegated_permissions"]), {"Item.Execute.All", "Item.Read.All", "DataAgent.Execute.All"})
        self.assertEqual(spec["scope_id"], deploy.auth_spec(self.config, spec["resource_url"])["scope_id"])
        self.assertIsNone(deploy.auth_spec(self.config, spec["resource_url"], False)["validation_name"])

    def test_canonical_resource_rejects_query_fragment_credentials_and_http(self):
        for url in ("http://brain.example.com/mcp", "https://brain.example.com/mcp?token=x",
                    "https://brain.example.com/mcp#fragment", "https://user:password@brain.example.com/mcp",
                    "https://brain.example.com/mcp/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                deploy.valid_mcp_url(url)

    def test_private_write_is_atomic_owner_only_and_preserves_parent_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            os.chmod(parent, 0o750)
            path = parent / "secret.txt"
            path.write_text("previous value")
            deploy.private_write(path, "sensitive", json_value=False)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(parent.stat().st_mode), 0o750)
            self.assertEqual(path.read_text(), "sensitive")

    def test_cli_failure_does_not_echo_secret_from_arguments_or_stderr(self):
        response = subprocess.CompletedProcess([], 1, "", "server echoed: secret-value")
        with patch.object(subprocess, "run", return_value=response):
            with self.assertRaises(RuntimeError) as error:
                deploy.run(["az", "secret-value"])
        self.assertNotIn("secret-value", str(error.exception))

    @unittest.skipUnless(os.name == "posix", "POSIX subprocess permission boundary")
    def test_commands_use_private_umask(self):
        response = subprocess.CompletedProcess([], 0, "", "")
        with patch.object(subprocess, "run", return_value=response) as run:
            deploy.run(["terraform", "version"])
        self.assertEqual(run.call_args.kwargs["umask"], 0o077)

    def test_state_permissions_are_hardened_without_reading_contents(self):
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)
            files = [workdir / "azure.tfstate", workdir / "azure.tfstate.backup", workdir / "service.tfplan"]
            for path in files:
                path.touch()
                os.chmod(path, 0o644)
            with patch.object(Path, "read_text", side_effect=AssertionError("State must not be read")), patch.object(Path, "read_bytes", side_effect=AssertionError("State must not be read")):
                deploy.harden_terraform_artifacts(workdir)
            self.assertEqual(stat.S_IMODE(workdir.stat().st_mode), 0o700)
            self.assertTrue(all(stat.S_IMODE(path.stat().st_mode) == 0o600 for path in files))

    def test_failed_terraform_command_still_hardens_new_state(self):
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)
            def failed(*args, **kwargs):
                path = workdir / "azure.tfstate"
                path.touch()
                os.chmod(path, 0o644)
                raise RuntimeError("terraform failed")
            with patch.object(deploy, "run", side_effect=failed), self.assertRaises(RuntimeError):
                deploy.tf(workdir, "apply")
            self.assertEqual(stat.S_IMODE((workdir / "azure.tfstate").stat().st_mode), 0o600)

    def test_review_distinguishes_explicit_secret_inputs_from_sensitive_provider_state(self):
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)
            def tf(*args, **kwargs):
                if args[1] == "plan":
                    (workdir / "foundation.tfplan").write_bytes(b"private saved plan")
                    return ""
                return {"resource_changes": []}
            with patch.object(deploy, "assert_account"), patch.object(deploy, "init"), patch.object(deploy, "tf", side_effect=tf):
                review = deploy.plan(workdir, self.config, "foundation")
            self.assertFalse(review["secret_values_in_terraform_inputs"])
            self.assertTrue(review["provider_state_may_contain_sensitive_values"])
            self.assertNotIn("secret_values_in_state", review)

    def test_failed_terraform_diagnostics_are_private_bounded_and_not_echoed(self):
        with tempfile.TemporaryDirectory() as directory:
            diagnostics = Path(directory) / "diagnostics"
            response = subprocess.CompletedProcess([], 1, "x" * 600000 + "PRIVATE_STDOUT", "PRIVATE_STDERR")
            with patch.object(subprocess, "run", return_value=response), self.assertRaises(RuntimeError) as error:
                deploy.run(["terraform", "-chdir=infra/azure", "apply", "private.plan"], terraform_failure_directory=diagnostics)
            path = diagnostics / "terraform-last-failure.json"
            self.assertEqual(stat.S_IMODE(diagnostics.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            captured = json.loads(path.read_text())
            self.assertEqual(captured["operation"], "apply")
            self.assertTrue(captured["stdout"]["truncated"])
            self.assertLessEqual(len(captured["stdout"]["text"].encode()), 512 * 1024)
            self.assertIn("PRIVATE_STDOUT", captured["stdout"]["text"])
            self.assertEqual(captured["stderr"]["text"], "PRIVATE_STDERR")
            self.assertNotIn("PRIVATE", str(error.exception))
            self.assertNotIn("private.plan", path.read_text())

    def test_only_latest_terraform_failure_is_retained_and_success_writes_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            diagnostics = Path(directory) / "diagnostics"
            response = subprocess.CompletedProcess([], 0, "ok", "")
            with patch.object(subprocess, "run", return_value=response):
                deploy.run(["terraform", "-chdir=infra/azure", "validate"], terraform_failure_directory=diagnostics)
            self.assertFalse(diagnostics.exists())
            for message in ("first", "second"):
                response = subprocess.CompletedProcess([], 1, "", message)
                with patch.object(subprocess, "run", return_value=response), self.assertRaises(RuntimeError):
                    deploy.run(["terraform", "-chdir=infra/azure", "plan"], terraform_failure_directory=diagnostics)
            self.assertEqual(len(list(diagnostics.iterdir())), 1)
            self.assertEqual(json.loads((diagnostics / "terraform-last-failure.json").read_text())["stderr"]["text"], "second")

    def test_graph_and_key_vault_failures_cannot_be_persisted_as_diagnostics(self):
        with tempfile.TemporaryDirectory() as directory:
            diagnostics = Path(directory) / "diagnostics"
            with patch.object(subprocess, "run") as run, self.assertRaises(ValueError):
                deploy.run(["az", "rest"], terraform_failure_directory=diagnostics)
            run.assert_not_called()
            response = subprocess.CompletedProcess([], 1, "PRIVATE_CREDENTIAL", "PRIVATE_ERROR")
            with patch.object(subprocess, "run", return_value=response), self.assertRaises(RuntimeError) as error:
                deploy.az("keyvault", "secret", "set")
            self.assertNotIn("PRIVATE", str(error.exception))
            self.assertFalse(diagnostics.exists())

    def test_interrupted_secret_write_resumes_without_new_password(self):
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)
            pending = workdir / "obo.pending-secret"
            deploy.private_write(pending, "existing-private-value", json_value=False)
            vault_id = f'/subscriptions/{self.config["subscription_id"]}/resourceGroups/rg-arvelis-brain-prod-westus/providers/Microsoft.KeyVault/vaults/vault'
            deploy.private_write(workdir / "credential-deployments.json", {"obo": {
                "application_id": "app", "vault_id": vault_id, "status": "pending", "expires": 1900000000}})
            with patch.object(deploy, "deploy_vault_credential") as store, patch.object(deploy, "graph") as graph, patch.object(deploy, "az") as az:
                deploy.store_credential(workdir, self.config, "vault", "obo", {"id": "app"})
                graph.assert_not_called()
                az.assert_not_called()
            self.assertFalse(pending.exists())
            self.assertEqual(store.call_args.args[-2], "existing-private-value")
            self.assertEqual(json.loads((workdir / "credential-deployments.json").read_text())["obo"]["status"], "stored")

    def test_failed_vault_write_keeps_private_pending_credential(self):
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)
            with patch.object(deploy, "az", return_value=[]), patch.object(deploy, "deploy_vault_credential", side_effect=RuntimeError("vault unavailable")), patch.object(deploy, "graph", return_value={"secretText": "new-private-value"}):
                with self.assertRaises(RuntimeError):
                    deploy.store_credential(workdir, self.config, "vault", "obo", {"id": "app"})
            pending = workdir / "obo.pending-secret"
            self.assertEqual(pending.read_text(), "new-private-value")
            self.assertEqual(stat.S_IMODE(pending.stat().st_mode), 0o600)

    def test_arm_bootstrap_uses_secure_parameter_and_cleans_private_files(self):
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)
            captured = []
            def az(*args, **kwargs):
                self.assertEqual(args[:3], ("deployment", "group", "create"))
                self.assertNotIn("private-value", repr(args))
                template_path = Path(args[args.index("--template-file") + 1])
                parameters_path = Path(args[args.index("--parameters") + 1][1:])
                template = json.loads(template_path.read_text())
                self.assertEqual(template["parameters"], {"secretValue": {"type": "secureString"}})
                self.assertNotIn("outputs", template)
                self.assertNotIn("debugSetting", template)
                self.assertEqual(template["resources"][0]["properties"]["value"], "[parameters('secretValue')]")
                self.assertEqual(json.loads(parameters_path.read_text()), {"secretValue": {"value": "private-value"}})
                self.assertEqual(stat.S_IMODE(parameters_path.stat().st_mode), 0o600)
                self.assertEqual(stat.S_IMODE(parameters_path.parent.stat().st_mode), 0o700)
                captured.extend([template_path, parameters_path])
                return "Succeeded"
            with patch.object(deploy, "az", side_effect=az):
                deploy.deploy_vault_credential(workdir, self.config, "vault", "obo", "private-value", 1900000000)
            self.assertTrue(all(not path.exists() for path in captured))

    def test_arm_bootstrap_failure_removes_temporary_secret_parameters(self):
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)
            with patch.object(deploy, "az", side_effect=RuntimeError("deployment unavailable")), self.assertRaises(RuntimeError):
                deploy.deploy_vault_credential(workdir, self.config, "vault", "obo", "private-value", 1900000000)
            self.assertEqual(list(workdir.iterdir()), [])

    def test_claude_handoff_is_created_once_without_vault_data_plane_access(self):
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)
            with patch.object(deploy, "az", return_value=[]) as az, patch.object(deploy, "deploy_vault_credential") as store, patch.object(deploy, "graph", return_value={"secretText": "private-value", "keyId": "credential-id"}) as graph:
                deploy.store_credential(workdir, self.config, "vault", "claude", {"id": "app"}, claude_handoff=True)
                deploy.store_credential(workdir, self.config, "vault", "claude", {"id": "app"}, claude_handoff=True)
                graph.assert_called_once()
                store.assert_called_once()
                self.assertEqual(az.call_args.args[:3], ("rest", "--method", "GET"))
                self.assertIn("management.azure.com", az.call_args.args[4])
            handoff = workdir / "claude-credential-handoff.txt"
            self.assertEqual(handoff.read_text(), "private-value")
            self.assertEqual(stat.S_IMODE(handoff.stat().st_mode), 0o600)
            with patch.object(deploy, "az") as az:
                deploy.export_claude_secret(workdir, workdir / "operator-handoff.txt")
                az.assert_not_called()
            self.assertFalse(handoff.exists())
            self.assertEqual((workdir / "operator-handoff.txt").read_text(), "private-value")

    def test_existing_unjournaled_secret_and_wrong_binding_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)
            with patch.object(deploy, "az", return_value=["vault/obo"]), patch.object(deploy, "graph") as graph, self.assertRaises(ValueError):
                deploy.store_credential(workdir, self.config, "vault", "obo", {"id": "app"})
            graph.assert_not_called()
            deploy.private_write(workdir / "credential-deployments.json", {"obo": {"application_id": "other"}})
            with patch.object(deploy, "az") as az, self.assertRaises(ValueError):
                deploy.store_credential(workdir, self.config, "vault", "obo", {"id": "app"})
            az.assert_not_called()

    def test_unjournaled_existing_registration_cannot_be_adopted(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(deploy, "az", return_value=[{"displayName": "brain-api"}]), patch.object(deploy, "graph") as graph:
            with self.assertRaises(ValueError):
                deploy.create_registration(Path(directory), {"applications": {}}, "backend", "brain-api", {})
            graph.assert_not_called()

    def test_registration_bundles_both_clients_without_admin_consent(self):
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)
            spec = deploy.auth_spec(self.config, "https://brain.example.com/mcp")
            apps = [{"id": "object" + str(n), "appId": "client" + str(n)} for n in range(3)]
            with patch.object(deploy, "assert_account"), patch.object(deploy, "outputs", return_value={"mcp_url": spec["resource_url"], "key_vault_name": "vault"}), patch.object(deploy, "create_registration", side_effect=apps) as create, patch.object(deploy, "graph") as graph, patch.object(deploy, "ensure_principal"), patch.object(deploy, "store_credential"):
                result = deploy.register_auth(workdir, self.config, spec)
            backend_payload = create.call_args_list[0].args[-1]
            self.assertEqual(backend_payload["api"]["requestedAccessTokenVersion"], 2)
            self.assertTrue(all(p["type"] == "Scope" for p in backend_payload["requiredResourceAccess"][0]["resourceAccess"]))
            api_patch = graph.call_args_list[-1].args[-1]["api"]
            self.assertEqual(api_patch["knownClientApplications"], ["client1", "client2"])
            self.assertNotIn("oauth2PermissionGrants", repr(graph.call_args_list))
            self.assertEqual(result["claude_client_id"], "client1")

    def test_build_refuses_uncommitted_source_before_upload(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(deploy, "assert_account"), patch.object(deploy, "outputs", return_value={}), patch.object(deploy, "run", return_value=" M server.py"), patch.object(deploy, "az") as az:
            with self.assertRaises(ValueError):
                deploy.build(Path(directory), self.config)
            az.assert_not_called()

    def test_secret_export_rejects_tracked_directory_and_existing_file(self):
        with self.assertRaises(ValueError):
            deploy.export_claude_secret(Path("unused"), deploy.ROOT / "credential.txt")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "credential.txt"
            path.touch()
            with self.assertRaises(ValueError):
                deploy.export_claude_secret(Path("unused"), path)


if __name__ == "__main__":
    unittest.main()
