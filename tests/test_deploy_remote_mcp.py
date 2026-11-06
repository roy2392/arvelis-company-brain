import contextlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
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
                   "allowed_client_ids": [self.config["tenant_id"]]}
        with self.assertRaises(ValueError):
            deploy.validate_config({**service, "image": "example.azurecr.io/mcp:latest"})
        deploy.validate_config({**service, "image": "example.azurecr.io/mcp@sha256:" + "a" * 64})
        with self.assertRaises(ValueError):
            deploy.validate_config({**service, "image": "example.azurecr.io/mcp@sha256:" + "a" * 64, "allowed_client_ids": []})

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

    def test_interrupted_secret_write_resumes_without_new_password(self):
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)
            pending = workdir / "obo.pending-secret"
            deploy.private_write(pending, "existing-private-value", json_value=False)
            calls = []
            def az(*args, **kwargs):
                calls.append(args)
                return [] if args[2] == "list" else "stored"
            with patch.object(deploy, "az", side_effect=az), patch.object(deploy, "graph") as graph:
                deploy.store_credential(workdir, "vault", "obo", {"id": "app"})
                graph.assert_not_called()
            self.assertFalse(pending.exists())
            self.assertIn("--file", calls[-1])
            self.assertNotIn("existing-private-value", repr(calls))

    def test_failed_vault_write_keeps_private_pending_credential(self):
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)
            with patch.object(deploy, "az", side_effect=[[], RuntimeError("vault unavailable")]), patch.object(deploy, "graph", return_value={"secretText": "new-private-value"}):
                with self.assertRaises(RuntimeError):
                    deploy.store_credential(workdir, "vault", "obo", {"id": "app"})
            pending = workdir / "obo.pending-secret"
            self.assertEqual(pending.read_text(), "new-private-value")
            self.assertEqual(stat.S_IMODE(pending.stat().st_mode), 0o600)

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
