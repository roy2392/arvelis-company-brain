"""Build a curated implementation archive; never package repository history/data.

Release mode reads an explicit Git revision, not the working directory. Preview
mode is deliberately marked non-release. The fixed allowlist is the primary
boundary; content checks are additional tripwires, not a data-classification
or secret-detection guarantee. Review every allowlist change before release.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import subprocess
import zipfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
POLICY_VERSION = 1

# Exact paths only: adding a file anywhere else cannot expand the deliverable.
SOURCE_FILES = tuple(sorted({
    "LICENSE", "NOTICE.md", "SECURITY.md", "CONTRIBUTING.md", "CHANGELOG.md",
    ".dockerignore", ".gitignore", "requirements.txt", ".github/workflows/delivery.yml",
    "config/client-deployment.example.json",
    "config/client-deployment.single-lakehouse.example.json",
    "config/contracts/snowflake-schema.json", "config/contracts/snowflake-row-counts.json",
    "config/contracts/engineering-schema.json",
    "tests/test_package_delivery.py",
    "tests/test_snowflake_fabric.py",
    "tests/test_validate_remote_mcp.py",
    "tests/test_validate_remote_mcp_access.py",
    "tests/test_validate_mcp_client_policy.py",
    "tests/test_validate_mcp_absent_scope.py",
    "tests/test_evidence_synthesis.py",
    "tests/test_mcp_evidence_ui.py",
    "tests/test_upstream_auth_diagnostics.py",
    "tests/test_ontology_refresh_diagnostic.py",
    "tests/test_ontology_auth_code_diagnostic.py",
    "tests/test_deploy_remote_mcp.py", "tests/test_remote_mcp.py", "tests/test_client_deployment.py",
    "tests/test_azure_prerequisites.py",
    "tests/test_fabric_source_shortcuts.py", "tests/test_single_lakehouse_deployment.py",
    "tests/test_cutover_single_lakehouse.py", "tests/test_plan_single_lakehouse_retirement.py",
    "docs/RELEASING.md", "docs/client-deployment.md", "docs/architecture.md",
    "docs/cloud-operations.md", "docs/data-integration-options.md", "docs/access-validation.md",
    "docs/absent-scope-validation.md",
    "docs/credential-rotation.md",
    "docs/assets/arvelis-mark.svg", "docs/assets/architecture.svg",
    "docs/assets/architecture.builder.json", "docs/assets/render_architecture.py",
    "docs/assets/icons/NOTICE.md", "docs/assets/icons/sources.json",
    "infra/README.md", "infra/azure/README.md",
    "infra/azure/terraform.tfvars.json.example",
    "infra/azure/credential-version.arm.json",
    "infra/azure/github_oidc.tf",
    "infra/azure/network.tf",
    "infra/azure/diagnostics.tf",
    "infra/azure/monitoring.tf",
    "infra/azure/tests/security.tftest.hcl",
    "infra/azure/tests/auth_code_control.tftest.hcl",
    "infra/azure/tests/monitoring.tftest.hcl",
    "infra/snowflake/tables.json", "infra/snowflake/observed-columns.json",
    "infra/snowflake/tests/least_privilege.tftest.hcl",
    "infra/snowflake/tests/fixtures/reader.pub",
    "integrations/claude-fabric-mcp/presentation.py",
    *["integrations/remote-mcp/" + name for name in (
        "app.py", "auth.py", "jobs.py", "settings.py", "upstream.py", "ontology_auth_code_diagnostic.py",
        "requirements.txt", "Dockerfile")],
    *["integrations/remote-mcp/ui/" + name for name in (
        ".gitignore", "README.md", "template.html", "main.mjs", "render.mjs",
        "evidence-data.mjs", "evidence-data.test.mjs", "build.mjs",
        "package.json", "package-lock.json", "evidence.html", "third-party-licenses.txt")],
    *["scripts/" + name + ".py" for name in (
        "package_delivery", "deploy_remote_mcp", "azure_prerequisites", "validate_remote_mcp", "validate_remote_mcp_access", "validate_mcp_client_policy", "validate_mcp_absent_scope", "deploy_fabric_solution",
        "fabric_api", "ontology_api", "extend_snowflake_ontology", "table_locations",
        "snowflake_fabric", "fabric_normalize_engineering", "github_setup", "fabric_source_shortcuts",
        "repair_company_brain_joins", "cutover_single_lakehouse", "plan_single_lakehouse_retirement")],
    *["infra/" + module + "/" + name + ".tf"
      for module in ("azure", "fabric", "snowflake")
      for name in ("main", "variables", "outputs", "versions")],
    "infra/fabric/bootstrap.tf", "infra/fabric/imports.tf", "infra/fabric/shortcuts.tf", "infra/snowflake/imports.tf",
    "sql/enable-rti-onelake.kql",
    *["fabric/pipelines/" + source + "_pipeline.json"
      for source in ("jira", "github", "snowflake")],
    *["fabric/instructions/" + source + "-joins.md"
      for source in ("company-brain", "engineering-source", "snowflake-source")],
    *["fabric/templates/CompanyBrainOntology/" + name for name in (
        ".platform", "database.tmdl", "entityRelationships.tmdl", "relationships.tmdl",
        "namespaces/default.tmdl", "expressions.tmdl", "model.tmdl")],
    *["fabric/templates/CompanyBrainOntology/entities/" + name + ".tmdl" for name in (
        "ProductFeature", "FeatureDemand", "SupportCase", "CustomerHealthObservation",
        "Epic", "Release", "Commit", "JiraIssue", "RetentionSignal", "CustomerAccount",
        "Repository", "IssueFeatureLink", "Project", "PullRequest", "CustomerContract")],
    *["fabric/templates/CompanyBrainOntology/tables/" + name + ".tmdl" for name in (
        "PRODUCT_FEATURES", "support_cases", "jira_issues", "releases", "case_issues",
        "ISSUE_FEATURE_LINKS", "projects", "customer_accounts", "commits", "repositories",
        "FEATURE_DEMAND", "CUSTOMER_HEALTH_DAILY", "pull_requests", "issue_releases",
        "CUSTOMER_CONTRACTS", "epics", "RETENTION_SIGNALS")],
    *["fabric/templates/CompanyBrainOntology/rules/" + name + ".tmdl" for name in (
        "RoadmapEvidence", "FeaturePlanningEvidence", "StatusSemantics", "SyntheticGitHub",
        "CrossSourceJoinEvidence", "SyntheticSnowflake", "CustomerImpactEvidence", "RenewalEvidence")],
    "fabric/templates/CompanyBrainAgent/.platform",
    "fabric/templates/CompanyBrainAgent/Files/Config/data_agent.json",
    *["fabric/templates/CompanyBrainAgent/Files/Config/draft/" + name for name in (
        "stage_config.json", "lakehouse-tables-ArvelisEngineeringData/datasource.json",
        "lakehouse-tables-ArvelisSnowflakeLanding/datasource.json",
        "ontologies/ArvelisEngineeringOntology/ontology.json")],
    *["docs/assets/icons/" + name + ".svg" for name in (
        "azure-container-apps", "entra-id", "managed-identity", "key-vault",
        "log-analytics", "storage-account", "fabric", "fabric-data-agent",
        "fabric-lakehouse", "fabric-eventhouse", "fabric-pipeline", "onelake",
        "browser", "external-data", "container-registry")],
}))
GENERATED_FILES = {"README.md", "config/demo.json",
                   "infra/fabric/terraform.tfvars.example",
                   "infra/snowflake/terraform.tfvars.example"}
FORBIDDEN_PARTS = {"data", "evidence", "history", "deployed", ".git", ".terraform",
                   ".azure", ".snowflake", "work", "outputs", "secrets", "credentials",
                   "node_modules"}
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{15,}\.eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{16,}"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{24,}"),
    re.compile(r"(?i)(?:AccountKey|SharedAccessSignature)\s*=\s*[A-Za-z0-9+/=%]{16,}"),
    re.compile(r"(?i)[?&]sig=[A-Za-z0-9%+/=-]{16,}"),
    re.compile(r'''(?ix)["']?(?:client_secret|access_token|refresh_token|password|private_key)["']?\s*[:=]\s*["'][A-Za-z0-9+/._~=-]+["']'''),
)


def sha256(value):
    return hashlib.sha256(value).hexdigest()


def check_content(path, body):
    if len(body) > 4 * 1024 * 1024:
        raise ValueError("Delivery file is unexpectedly large: " + path)
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("Binary files are not allowed in this delivery policy: " + path) from None
    # Snowflake's documented local OAuth client marker is not a credential.
    scanned = text.replace("SNOWFLAKE_OAUTH_CLIENT_SECRET='LOCAL_APPLICATION'", "")
    if "\x00" in text or any(pattern.search(scanned) for pattern in SECRET_PATTERNS):
        raise ValueError("Credential or binary-content tripwire matched: " + path)
    if path.endswith((".json", ".json.example", "/.platform")):
        value = json.loads(text)
        def visit(node):
            if isinstance(node, dict):
                keys = {key.lower().replace("_", "") for key in node}
                if ({"terraformversion", "resources"} <= keys
                        or {"serial", "lineage"} <= keys):
                    raise ValueError("Terraform state is forbidden: " + path)
                if len(keys & {"accountid", "accountname", "customerid", "customername",
                               "arrusd", "contractid", "issuekey", "summary", "casenumber"}) >= 2:
                    raise ValueError("Source-record content is forbidden: " + path)
                if keys & {"answer", "rawanswer", "queryanswer", "queryresult", "accesstoken",
                           "refreshtoken", "clientsecret", "password", "privatekey"}:
                    raise ValueError("Result or credential fields are forbidden: " + path)
                for child in node.values():
                    visit(child)
            elif isinstance(node, list):
                for child in node:
                    visit(child)
        visit(value)
    if path.endswith(".svg"):
        root = ET.fromstring(text)
        for element in root.iter():
            if element.tag.rsplit("}", 1)[-1] in {"script", "foreignObject"}:
                raise ValueError("Active SVG content is forbidden: " + path)
            for key, value in element.attrib.items():
                if key.rsplit("}", 1)[-1] == "href":
                    prefix = "data:image/svg+xml;base64,"
                    if value.startswith(prefix):
                        decoded = base64.b64decode(value[len(prefix):], validate=True)
                        # Official embedded service icons are recursively inspected.
                        if b"data:" in decoded:
                            raise ValueError("Nested embedded content is forbidden: " + path)
                        check_content(path + "-embedded.svg", decoded)
                    elif not value.startswith("#"):
                        raise ValueError("External SVG resources are forbidden: " + path)


def validate_entry(path, body):
    parts = PurePosixPath(path).parts
    if (not parts or path.startswith("/") or "\\" in path or ".." in parts
            or set(parts) & FORBIDDEN_PARTS
            or re.search(r"(?i)\.(?:tfstate(?:\..*)?|tfplan|pem|p8|key|pfx|p12|csv|parquet|log)$", path)
            or path not in set(SOURCE_FILES) | GENERATED_FILES):
        raise ValueError("Path is outside the reviewed delivery allowlist: " + path)
    check_content(path, body)


def git(repo, *args):
    process = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=False)
    if process.returncode:
        raise ValueError("Git source revision or allowlisted file is unavailable")
    return process.stdout


def read_sources(repo, revision=None, *, preview=False):
    repo = Path(repo).resolve()
    if preview:
        files = {}
        for name in SOURCE_FILES:
            path = repo / name
            if path.is_symlink() or repo not in path.resolve().parents:
                raise ValueError("Delivery inputs must be ordinary repository files: " + name)
            files[name] = path.read_bytes()
        return files, None
    if not revision or revision.startswith("-"):
        raise ValueError("Release packaging requires an explicit reviewed Git revision")
    commit = git(repo, "rev-parse", "--verify", revision + "^{commit}").decode().strip()
    entries = git(repo, "ls-tree", "-r", "-z", commit, "--", *SOURCE_FILES).split(b"\0")
    files = {}
    for entry in filter(None, entries):
        metadata, name = entry.split(b"\t", 1)
        mode, kind, object_id = metadata.decode().split()
        name = name.decode()
        if mode not in {"100644", "100755"} or kind != "blob":
            raise ValueError("Symlinks and submodules are forbidden: " + name)
        files[name] = git(repo, "cat-file", "blob", object_id)
    missing = set(SOURCE_FILES) - files.keys()
    if missing:
        raise ValueError("Reviewed revision is missing delivery files: " + ", ".join(sorted(missing)))
    return files, commit


def generated_files(version, preview):
    status = "WORKING-TREE PREVIEW — NOT A RELEASE" if preview else "Curated implementation bundle"
    readme = f"""# Arvelis Company Brain {version}

**{status}.** Independent community reference solution; no Microsoft endorsement.

This archive contains reviewed implementation, infrastructure, and documentation.
It excludes historical query answers, source-record snapshots, credentials,
Terraform state/plans, deployment receipts, screenshots, and Git history.
`DELIVERY-MANIFEST.json` lists every payload file and its SHA-256 hash.
These exclusions describe this attached archive, not GitHub's automatic source
archives or the full development repository.

## Start here

- [Architecture](docs/architecture.md) and [security policy](SECURITY.md).
- [Azure remote MCP deployment](infra/azure/README.md).
- [Fabric provisioning workflow](docs/client-deployment.md).
- [Single-Lakehouse example](config/client-deployment.single-lakehouse.example.json).
- [Cloud operator handoff](docs/cloud-operations.md).
- [Live access validation](docs/access-validation.md).
- [Terraform modules](infra/README.md) and [release gates](docs/RELEASING.md).

The included `config/demo.json` is generated with placeholder IDs and has no demo
provenance profile. Supply the intended environment through the documented
runtime configuration/environment variables. Never reuse demonstration resource
IDs or adoption defaults from module source as customer deployment inputs.
The image-build helper requires a clean committed checkout. After verifying this
archive's checksum and manifest, initialize a new private local Git repository
in its extracted directory and commit these implementation files before running
the build. Keep authorized datasets, credentials and deployment output outside
that checkout. This does not require publishing a repository.
Terraform state and saved plans are sensitive even without explicit application
secret inputs: the provider can persist computed Storage keys and connection
strings. Keep them owner-only and outside Git or release artifacts.

To run the bundled offline tests from the extracted directory:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

These tests use mocked cloud boundaries and require no sign-in. Passing them is
not evidence of a successful live deployment or business answer.

## Required separately authorized inputs

The Fabric `bundled-demo` workflow requires two separately authorized CRM Delta
inputs and approved Jira/Snowflake source connections and data. Business records
are deliberately excluded because redistribution rights
and customer-data handling must be reviewed separately. Supply inputs using the
workflow's documented external paths; missing inputs must not bypass validation.
The included `fabric/templates/` contains neutral ontology/agent definitions and
join instructions. `config/contracts/` contains column schemas and expected
synthetic-scenario row counts only; neither contains source records or row hashes.
No historical verification report is evidence for a new deployment.

The single-Lakehouse option uses an existing six-table native Snowflake mirror
and optional pre-enabled RTI OneLake sources. Their workspace, item IDs, paths,
permissions and readiness must be reviewed before bootstrap; the deployment
command does not provision or start those source services. The runbook separates
these prerequisites from creating one consumer Lakehouse and its shortcuts.
The older two-Lakehouse layout remains the default when no layout is specified.

The remote service can be deployed against an already published, authorized
Fabric ontology and data agent. It requires real Entra consent, source access,
and a fresh end-to-end verification. This package does not assert a running
service, successful client deployment, production SLA, or general availability
of Fabric preview features. References to omitted development evidence or binary
exports are labeled as excluded; retrieve authorized evidence separately.

## License

Original project code, documentation and project mark are MIT licensed. Microsoft
service icons, third-party data, dependencies and trademarks are excluded from
that license. See [LICENSE](LICENSE), [NOTICE.md](NOTICE.md), and
[Microsoft icon attribution](docs/assets/icons/NOTICE.md).
"""
    config = {key: f"00000000-0000-0000-0000-{index:012d}"
              for index, key in enumerate(("tenant_id", "workspace_id", "ontology_id", "agent_id"), 1)}
    config["agent_tool_name"] = "DataAgent_CompanyBrain"
    fabric_example = """# Manual adoption only: replace every placeholder with reviewed target values.
# For bootstrap-created items, use work/client/fabric.auto.tfvars.json instead.
tenant_id                         = "00000000-0000-0000-0000-000000000001"
workspace_id                      = "00000000-0000-0000-0000-000000000002"
existing_engineering_lakehouse_id = "00000000-0000-0000-0000-000000000003"
existing_landing_lakehouse_id     = "00000000-0000-0000-0000-000000000004"
existing_ontology_id              = "00000000-0000-0000-0000-000000000005"
existing_data_agent_id            = "00000000-0000-0000-0000-000000000006"
existing_snowflake_pipeline_id    = "00000000-0000-0000-0000-000000000007"
engineering_lakehouse_name        = "CompanyBrainEngineeringData"
landing_lakehouse_name            = "CompanyBrainSnowflakeLanding"
ontology_name                     = "CompanyBrainEngineeringOntology"
data_agent_name                   = "CompanyBrainEngineeringAgent"
snowflake_pipeline_name           = "CompanyBrainSnowflakeIngestion"
manage_snowflake_pipeline          = true
snowflake_pipeline_definition_path = "/absolute/path/to/work/client/snowflake-pipeline.json"
"""
    snowflake_example = """# Authentication stays in the approved environment/profile, never this file.
# Replace identifiers with the existing source and scoped reader being adopted.
organization_name          = "YOUR_ORGANIZATION"
account_name               = "YOUR_ACCOUNT"
database_name              = "YOUR_DATABASE"
schema_name                = "YOUR_SCHEMA"
warehouse_name             = "YOUR_EXISTING_WAREHOUSE"
reader_role_name           = "YOUR_READER_ROLE"
reader_user_name           = "YOUR_READER_USER"
reader_rsa_public_key_file = "/absolute/path/to/reader-public-key.pub"
adopt_existing_data        = true
adopt_existing_reader      = true
"""
    return {"README.md": readme.encode(), "config/demo.json": (json.dumps(config, indent=2) + "\n").encode(),
            "infra/fabric/terraform.tfvars.example": fabric_example.encode(),
            "infra/snowflake/terraform.tfvars.example": snowflake_example.encode()}


def adapt_documentation(payload):
    """Keep included links intact and label deliberately omitted references."""
    names = set(payload)
    for name, body in tuple(payload.items()):
        if not name.endswith(".md"):
            continue
        def replace(match):
            label, target = match.groups()
            if ":" in target or target.startswith("#"):
                return match.group()
            destination = posixpath.normpath(str(PurePosixPath(name).parent / target.split("#")[0]))
            if destination in names or any(path.startswith(destination.rstrip("/") + "/") for path in names):
                return match.group()
            return label + " (excluded from this curated archive)"
        payload[name] = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", replace, body.decode()).encode()


def write_bundle(files, version, commit, output, *, preview=False):
    if not re.fullmatch(r"v?\d+\.\d+\.\d+(?:-[A-Za-z0-9.-]+)?", version):
        raise ValueError("Use a semantic version, optionally with a prerelease suffix")
    if (not preview and not re.fullmatch(r"[a-f0-9]{40}", commit or "")) or (preview and commit):
        raise ValueError("Release/preview source metadata is inconsistent")
    if set(files) != set(SOURCE_FILES):
        raise ValueError("Source files must exactly match the reviewed allowlist")
    payload = dict(files)
    payload.update(generated_files(version, preview))
    adapt_documentation(payload)
    for name, body in payload.items():
        validate_entry(name, body)
    manifest = {
        "policyVersion": POLICY_VERSION, "version": version,
        "status": "working-tree-preview-not-for-release" if preview else "curated-implementation",
        "sourceCommit": commit, "includesBusinessRecords": False,
        "includesHistoricalQueryAnswers": False,
        "sourceArchivesAreEquivalent": False,
        "classification": "Reviewed allowlist plus content tripwires; not a guarantee of automated data discovery.",
        "requiredPrivateInputs": ["approved CRM Delta inputs", "Jira and Snowflake source connections and data"],
        "files": [{"path": name, "bytes": len(body), "sha256": sha256(body),
                   "sourceSha256": sha256(files[name]) if name in files else None,
                   "origin": "generated-placeholder-or-guide" if name in GENERATED_FILES else
                       "source-document-with-excluded-links-labeled" if body != files[name] else "source-revision",
                   "license": "Microsoft icon terms / project MIT composition" if
                       (name.startswith("docs/assets/icons/") or name == "docs/assets/architecture.svg")
                       else "See LICENSE and NOTICE.md"}
                  for name, body in sorted(payload.items())],
    }
    payload["DELIVERY-MANIFEST.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    output = Path(output)
    if output.suffix != ".zip":
        raise ValueError("Delivery output must have a .zip extension")
    checksum = output.with_suffix(output.suffix + ".sha256")
    if output.exists() or checksum.exists():
        raise ValueError("Refusing to overwrite an existing delivery artifact")
    output.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            created = True
            for name, body in sorted(payload.items()):
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, body)
        digest = sha256(output.read_bytes())
        with checksum.open("x") as handle:
            handle.write(digest + "  " + output.name + "\n")
    except BaseException:
        if created:
            output.unlink(missing_ok=True)
        raise
    return {"archive": str(output), "sha256": digest, "files": len(manifest["files"]),
            "sourceCommit": commit, "status": manifest["status"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--ref", help="Exact reviewed Git tag or commit")
    source.add_argument("--preview-working-tree", action="store_true", help="Non-release review only")
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    files, commit = read_sources(args.repo, args.ref, preview=args.preview_working_tree)
    print(json.dumps(write_bundle(files, args.version, commit, args.output,
                                 preview=args.preview_working_tree), indent=2))


if __name__ == "__main__":
    main()
