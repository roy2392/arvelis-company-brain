"""Exercise the delivery boundary, not cloud deployment or dataset contents."""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import package_delivery as package


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.files = {name: (b"{}\n" if name.endswith((".json", ".json.example", "/.platform")) else
                            b'<svg xmlns="http://www.w3.org/2000/svg"/>\n' if name.endswith(".svg") else
                            b"Reviewed implementation.\n") for name in package.SOURCE_FILES}

    def write_inputs(self):
        for name, body in self.files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)

    def test_exact_allowlist_excludes_records_evidence_secrets_and_state(self):
        self.write_inputs()
        for name in ("data/customer.csv", "evidence/query.json", "fabric/deployed/export.json",
                     "infra/azure/current.tfstate", ".env", "work/private.p8",
                     "integrations/remote-mcp/ui/node_modules/unreviewed.js"):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("must not ship")
        files, commit = package.read_sources(self.root, preview=True)
        self.assertEqual(set(files), set(package.SOURCE_FILES))
        self.assertIsNone(commit)
        result = package.write_bundle(files, "v0.1.0-preview.1", None,
                                      self.root / "bundle.zip", preview=True)
        with zipfile.ZipFile(result["archive"]) as archive:
            self.assertFalse(any(set(Path(name).parts) & package.FORBIDDEN_PARTS
                                 for name in archive.namelist()))
            config = json.loads(archive.read("config/demo.json"))
            self.assertNotIn("response_provenance", config)
            self.assertTrue(config["workspace_id"].startswith("00000000-"))

    def test_manifest_covers_every_payload_and_archive_is_deterministic(self):
        first = package.write_bundle(self.files, "v1.2.3", "a" * 40, self.root / "one.zip")
        second = package.write_bundle(self.files, "v1.2.3", "a" * 40, self.root / "two.zip")
        self.assertEqual(first["sha256"], second["sha256"])
        with zipfile.ZipFile(first["archive"]) as archive:
            manifest = json.loads(archive.read("DELIVERY-MANIFEST.json"))
            self.assertEqual(manifest["sourceCommit"], "a" * 40)
            self.assertFalse(manifest["sourceArchivesAreEquivalent"])
            self.assertEqual({entry["path"] for entry in manifest["files"]},
                             set(archive.namelist()) - {"DELIVERY-MANIFEST.json"})
            for entry in manifest["files"]:
                data = archive.read(entry["path"])
                self.assertEqual(entry["sha256"], hashlib.sha256(data).hexdigest())
                self.assertEqual(entry["bytes"], len(data))

    def test_docker_context_allows_only_required_files_not_parent_subtrees(self):
        # Docker directory exceptions also match descendants. Restrict this
        # policy to default-deny plus ordinary exact files, so adding a sibling
        # credential, dependency or build file cannot expand the image context.
        source_root = Path(__file__).resolve().parents[1]
        rules = [line.strip() for line in (source_root / ".dockerignore").read_text().splitlines()
                 if line.strip() and not line.lstrip().startswith("#")]
        self.assertEqual(rules[0], "**")
        allowed = set()
        for rule in rules[1:]:
            self.assertTrue(rule.startswith("!"), rule)
            path = rule[1:]
            self.assertNotRegex(path, r"[!*?\[\]\\\\]")
            self.assertNotIn("..", Path(path).parts)
            self.assertFalse(Path(path).is_absolute())
            self.assertFalse(path.endswith("/"), path)
            self.assertTrue((source_root / path).is_file(), path)
            self.assertFalse((source_root / path).is_symlink(), path)
            allowed.add(path)
        self.assertEqual(len(allowed), len(rules) - 1)
        remote = "integrations/remote-mcp/"
        required = {remote + name for name in (
            "app.py", "auth.py", "jobs.py", "settings.py", "upstream.py", "ontology_auth_code_diagnostic.py",
            "requirements.txt", "Dockerfile", "ui/evidence.html", "ui/third-party-licenses.txt")}
        required |= {"integrations/claude-fabric-mcp/presentation.py", "config/demo.json"}
        self.assertEqual(allowed, required)
        for probe in ("integrations/remote-mcp/ui/node_modules/library/index.js",
                      "integrations/remote-mcp/ui/.env", "integrations/remote-mcp/debug.py",
                      "integrations/remote-mcp/__pycache__/app.pyc", "config/operator-private.json",
                      ".local/azure/service.tfvars.json"):
            self.assertNotIn(probe, allowed)

    def test_extracted_real_bundle_supports_documented_setup_and_mock_fixture(self):
        # Exercise the delivered files and runbook, not only an allowlist assertion.
        source_root = Path(__file__).resolve().parents[1]
        files, _ = package.read_sources(source_root, preview=True)
        result = package.write_bundle(files, "v0.1.0-preview", None,
                                      self.root / "handoff.zip", preview=True)
        extracted = self.root / "extracted"
        with zipfile.ZipFile(result["archive"]) as archive:
            archive.extractall(extracted)
        runbook = (extracted / "infra/README.md").read_text()
        copies = re.findall(r"Copy `(infra/[^`]+\.tfvars\.example)` to\s+`(infra/[^`]+\.tfvars)`", runbook)
        self.assertEqual(len(copies), 2)
        for source, destination in copies:
            shutil.copyfile(extracted / source, extracted / destination)
            self.assertEqual((extracted / destination).read_bytes(), (extracted / source).read_bytes())
        fabric = (extracted / "infra/fabric/terraform.tfvars").read_text()
        identifiers = re.findall(r'(?m)^\w*id\s*=\s*"([^"]+)"', fabric)
        self.assertEqual(len(identifiers), 7)
        self.assertTrue(all(value.startswith("00000000-0000-0000-0000-") for value in identifiers))
        snowflake = (extracted / "infra/snowflake/terraform.tfvars").read_text()
        self.assertIn('organization_name          = "YOUR_ORGANIZATION"', snowflake)
        self.assertIn('account_name               = "YOUR_ACCOUNT"', snowflake)
        module = extracted / "infra/snowflake"
        policy = (module / "tests/least_privilege.tftest.hcl").read_text()
        self.assertIn('mock_provider "snowflake"', policy)
        self.assertEqual(len(re.findall(r'(?m)^run "', policy)), 2)
        fixtures = re.findall(r'abspath\("([^\"]+)"\)', policy)
        self.assertTrue(fixtures)
        for fixture in fixtures:
            public_key = (module / fixture).read_text()
            self.assertTrue(public_key.startswith("-----BEGIN PUBLIC KEY-----"))
            self.assertNotIn("PRIVATE KEY", public_key)
        # Run the delivered offline bootstrap-to-Azure handoff with no CLI tools
        # on PATH: a clean package must carry the custom published tool name.
        operator = self.root / "operator"
        operator.mkdir()
        inputs = operator / "azure-inputs.json"
        inputs.write_bytes((extracted / "infra/azure/terraform.tfvars.json.example").read_bytes())
        runtime = operator / "runtime-config.json"
        runtime.write_text(json.dumps({
            "tenant_id": json.loads(inputs.read_text())["tenant_id"],
            "workspace_id": "00000000-0000-0000-0000-000000000011",
            "ontology_id": "00000000-0000-0000-0000-000000000012",
            "agent_id": "00000000-0000-0000-0000-000000000013",
            "snowflake_landing_lakehouse_id": "00000000-0000-0000-0000-000000000014",
            "agent_tool_name": "DataAgent_CustomerEngineeringAgent",
        }))
        offline_env = {key: value for key, value in os.environ.items()
                       if key not in {"PYTHONPATH", "PYTHONHOME"}}
        offline_env.update(PATH="", PYTHONDONTWRITEBYTECODE="1")
        process = subprocess.run([sys.executable, str(extracted / "scripts/deploy_remote_mcp.py"),
            "--workdir", str(operator), "bind-fabric", "--config", str(inputs),
            "--fabric-runtime-config", str(runtime)], capture_output=True, text=True,
            cwd=extracted, env=offline_env, timeout=10)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(json.loads(process.stdout)["cloud_calls"], 0)
        bound = json.loads((operator / "foundation.tfvars.json").read_text())
        self.assertEqual(bound["fabric_agent_tool_name"], "DataAgent_CustomerEngineeringAgent")
        self.assertEqual(bound["fabric_agent_id"], "00000000-0000-0000-0000-000000000013")
        # Verify helper origins with no inherited Python search-path overrides.
        # PATH is empty so these checks cannot call an authenticated cloud CLI.
        helpers = ("fabric_source_shortcuts", "table_locations", "repair_company_brain_joins",
                   "cutover_single_lakehouse", "plan_single_lakehouse_retirement")
        imported = subprocess.run([sys.executable, "-c",
            "import importlib,sys;from pathlib import Path;sys.path.insert(0,'scripts');" +
            "root=Path('scripts').resolve();" +
            ";".join("assert Path(importlib.import_module(" + repr(name) +
                     ").__file__).resolve().parent == root" for name in helpers)],
            cwd=extracted, capture_output=True, text=True, env=offline_env, timeout=10)
        self.assertEqual(imported.returncode, 0, imported.stderr)
        for helper in helpers:
            if helper == "table_locations":
                continue  # A shared resolver module, not a command-line tool.
            command = subprocess.run([sys.executable, str(extracted / "scripts" / (helper + ".py")), "--help"],
                cwd=extracted, capture_output=True, text=True, env=offline_env, timeout=10)
            self.assertEqual(command.returncode, 0, command.stderr)
            self.assertIn("usage:", command.stdout)
        for pattern in ("test_*lakehouse*.py", "test_fabric_source_shortcuts.py"):
            checked = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", pattern],
                cwd=extracted, capture_output=True, text=True, env=offline_env, timeout=30)
            self.assertEqual(checked.returncode, 0, checked.stderr)

    def test_single_layout_example_is_neutral_and_validates_with_external_inputs(self):
        source_root = Path(__file__).resolve().parents[1]
        name = "config/client-deployment.single-lakehouse.example.json"
        body = (source_root / name).read_bytes()
        package.validate_entry(name, body)
        spec = json.loads(body)
        self.assertEqual(spec["lakehouse_layout"], "single")
        self.assertNotIn("response_provenance", spec)
        self.assertEqual(spec["workspace_id"], spec["shortcut_sources"]["snowflake"]["workspace_id"])
        self.assertEqual(spec["snowflake_mirror"]["id"], spec["shortcut_sources"]["snowflake"]["item_id"])
        # The example intentionally cannot provision missing source prerequisites.
        self.assertTrue(Path(spec["engineering_snapshot_path"]).is_absolute())
        self.assertTrue(Path(spec["snowflake_mirror"]["definition_path"]).is_absolute())
        from unittest.mock import patch
        import deploy_fabric_solution as deploy
        import table_locations
        mirror = self.root / "mirroring.json"
        mirror.write_text("{}")  # Offline path prerequisite only; no live-source proof.
        spec["snowflake_mirror"]["definition_path"] = str(mirror)
        with patch.object(deploy, "configure_inputs"):
            deploy.validate_spec(spec)
        self.assertEqual(len(deploy.deployment_items(spec)), 7)
        self.assertEqual(set(spec["shortcut_sources"]["snowflake"]["table_paths"]), set(table_locations.SNOWFLAKE_TABLES))
        self.assertEqual(set(spec["shortcut_sources"]["rti"]["table_paths"]), set(table_locations.RTI_TABLES))
        required = {"scripts/" + helper + ".py" for helper in (
            "fabric_source_shortcuts", "table_locations", "repair_company_brain_joins",
            "cutover_single_lakehouse", "plan_single_lakehouse_retirement")}
        required |= {name, "infra/fabric/shortcuts.tf", "sql/enable-rti-onelake.kql",
            "tests/test_single_lakehouse_deployment.py", "tests/test_cutover_single_lakehouse.py",
            "tests/test_plan_single_lakehouse_retirement.py", "tests/test_fabric_source_shortcuts.py"}
        self.assertLessEqual(required, set(package.SOURCE_FILES))
        self.assertNotIn("tests/test_single_lakehouse_consumers.py", package.SOURCE_FILES)

    def test_secrets_in_allowed_files_fail_before_archive_creation(self):
        specimens = [
            ("-----BEGIN " + "PRIVATE KEY-----\nsecret\n").encode(),
            ("client_secret = '" + "A" * 32 + "'\n").encode(),
            ("Bearer " + "b" * 32).encode(),
            ("eyJ" + "a" * 24 + ".eyJ" + "b" * 24 + "." + "c" * 24).encode(),
            ("AccountKey=" + "d" * 40).encode(),
        ]
        for specimen in specimens:
            with self.subTest(kind=specimen[:10]):
                files = dict(self.files, **{"scripts/fabric_api.py": specimen})
                with self.assertRaisesRegex(ValueError, "tripwire"):
                    package.write_bundle(files, "v1.0.0", "a" * 40, self.root / "secret.zip")
                self.assertFalse((self.root / "secret.zip").exists())

    def test_state_records_and_query_answers_cannot_hide_in_allowed_json(self):
        for value in ({"terraform_version": "1.14", "resources": []},
                      {"AccountId": "fixture-account", "AccountName": "Fixture"},
                      {"queryAnswer": "Historical answer"}, {"access_" + "token": "short"}):
            with self.subTest(keys=list(value)):
                with self.assertRaises(ValueError):
                    package.validate_entry("config/client-deployment.example.json", json.dumps(value).encode())

    def test_outside_paths_and_unreviewed_files_are_rejected(self):
        for name in ("../LICENSE", "/LICENSE", "data/example.csv", "evidence/answer.json",
                     "infra/azure/current.tfstate", "scripts/unreviewed.py",
                     "integrations/remote-mcp/ui/node_modules/unreviewed.js"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                package.validate_entry(name, b"safe")
        with self.assertRaises(ValueError):
            package.write_bundle(dict(self.files, unexpected=b"safe"), "v1.0.0", "a" * 40,
                                 self.root / "unexpected.zip")

    def test_embedded_or_external_svg_content_is_checked(self):
        bad = base64.b64encode(("-----BEGIN " + "PRIVATE KEY-----").encode()).decode()
        for href in ("https://example.invalid/private", "data:image/svg+xml;base64," + bad):
            body = ('<svg xmlns="http://www.w3.org/2000/svg"><image href="' + href + '"/></svg>').encode()
            with self.assertRaises(ValueError):
                package.validate_entry("docs/assets/architecture.svg", body)

    def test_excluded_evidence_links_are_labeled_without_copying_evidence(self):
        files = dict(self.files)
        files["SECURITY.md"] = b"[Policy](LICENSE) and [raw answer](evidence/query.json).\n"
        result = package.write_bundle(files, "v1.0.0", "a" * 40, self.root / "links.zip")
        with zipfile.ZipFile(result["archive"]) as archive:
            self.assertEqual(archive.read("SECURITY.md"),
                             b"[Policy](LICENSE) and raw answer (excluded from this curated archive).\n")
            manifest = json.loads(archive.read("DELIVERY-MANIFEST.json"))
            entry = next(e for e in manifest["files"] if e["path"] == "SECURITY.md")
            self.assertEqual(entry["sourceSha256"], hashlib.sha256(files["SECURITY.md"]).hexdigest())
            self.assertNotEqual(entry["sourceSha256"], entry["sha256"])

    def test_symlink_input_is_rejected(self):
        self.write_inputs()
        target = self.root / "LICENSE"
        target.unlink()
        target.symlink_to(self.root / "NOTICE.md")
        with self.assertRaisesRegex(ValueError, "ordinary repository files"):
            package.read_sources(self.root, preview=True)

    def test_release_reads_reviewed_commit_and_ignores_working_tree(self):
        self.write_inputs()
        def git(*args):
            return subprocess.run(["git", "-C", str(self.root), *args], check=True,
                                  capture_output=True).stdout.decode().strip()
        git("init", "-q")
        git("add", ".")
        git("-c", "user.name=Delivery Test", "-c", "user.email=delivery@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-qm", "Reviewed fixture")
        commit = git("rev-parse", "HEAD")
        (self.root / "scripts/fabric_api.py").write_text("unreviewed working change")
        files, actual = package.read_sources(self.root, commit)
        self.assertEqual(actual, commit)
        self.assertEqual(files["scripts/fabric_api.py"], self.files["scripts/fabric_api.py"])

    def test_preview_cannot_masquerade_as_release_or_overwrite_archive(self):
        with self.assertRaises(ValueError):
            package.write_bundle(self.files, "v1.0.0", None, self.root / "bad.zip")
        package.write_bundle(self.files, "v1.0.0-preview", None, self.root / "preview.zip", preview=True)
        with self.assertRaisesRegex(ValueError, "overwrite"):
            package.write_bundle(self.files, "v1.0.0-preview", None, self.root / "preview.zip", preview=True)


if __name__ == "__main__":
    unittest.main()
