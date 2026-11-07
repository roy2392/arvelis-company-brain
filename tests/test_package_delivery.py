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
            "app.py", "auth.py", "jobs.py", "settings.py", "upstream.py",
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
        process = subprocess.run([sys.executable, str(extracted / "scripts/deploy_remote_mcp.py"),
            "--workdir", str(operator), "bind-fabric", "--config", str(inputs),
            "--fabric-runtime-config", str(runtime)], capture_output=True, text=True,
            env={**os.environ, "PATH": "", "PYTHONDONTWRITEBYTECODE": "1"}, timeout=10)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(json.loads(process.stdout)["cloud_calls"], 0)
        bound = json.loads((operator / "foundation.tfvars.json").read_text())
        self.assertEqual(bound["fabric_agent_tool_name"], "DataAgent_CustomerEngineeringAgent")
        self.assertEqual(bound["fabric_agent_id"], "00000000-0000-0000-0000-000000000013")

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
