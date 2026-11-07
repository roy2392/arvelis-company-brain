"""Reviewable Azure deployment; Entra credentials stay outside Terraform inputs.

The Azure CLI is a deployment-time dependency only. The running service uses
managed identity for Azure and delegated Entra OBO for Fabric. Every mutating
operation is an explicit subcommand; `plan` and `auth-plan` do not create cloud
resources. Provider-computed state can still contain sensitive values and must
remain private. See infra/azure/README.md for the ordered deployment workflow.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
TERRAFORM = ROOT / "infra/azure"
FABRIC_RESOURCE = "00000009-0000-0000-c000-000000000000"
FABRIC_PERMISSIONS = {
    "Item.Execute.All": "caf40b1a-f10e-4da1-86e4-5fda17eb2b07",
    "Item.Read.All": "d2bc95fc-440e-4b0e-bafd-97182de7aef5",
    "DataAgent.Execute.All": "c6756612-6853-4145-a661-90c1d045b2dc",
}
CLAUDE_CALLBACK = "https://claude.ai/api/mcp/auth_callback"
GRAPH = "https://graph.microsoft.com/v1.0"
TF_KEYS = {
    "subscription_id", "tenant_id", "resource_group_name", "location",
    "container_app_name", "name_prefix", "operator_object_id", "enable_service",
    "image", "entra_client_id", "allowed_client_ids", "obo_secret_name",
    "fabric_workspace_id", "fabric_ontology_id", "fabric_agent_id",
    "fabric_agent_tool_name", "min_replicas", "max_replicas", "query_ttl_seconds", "tags",
    "fabric_landing_lakehouse_id", "demo_provenance_enabled", "query_timeout_seconds",
    "enable_github_deployment", "github_repository", "github_environment",
    "ontology_metadata_preflight_enabled", "enable_monitoring", "monitoring_action_group_ids",
    "ontology_refresh_grant_diagnostic_enabled",
    "ontology_auth_code_diagnostic_until", "ontology_auth_code_trust_aca_ingress",
}
GUID_KEYS = {"subscription_id", "tenant_id", "operator_object_id", "entra_client_id",
             "fabric_workspace_id", "fabric_ontology_id", "fabric_agent_id", "fabric_landing_lakehouse_id"}
SECRET_KEYS = re.compile(r"(?i)(secret(?!_name$)|password|token|credential|private.?key|connection.?string)")
AGENT_TOOL_NAME = re.compile(r"DataAgent_[A-Za-z0-9_.-]{1,160}")
FABRIC_RUNTIME_FIELDS = {
    "fabric_workspace_id": "workspace_id",
    "fabric_ontology_id": "ontology_id",
    "fabric_agent_id": "agent_id",
    "fabric_landing_lakehouse_id": "snowflake_landing_lakehouse_id",
    "fabric_agent_tool_name": "agent_tool_name",
}


def private_directory(path: Path) -> Path:
    path = path.expanduser().resolve()
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path, 0o700)
    return path


def private_write(path: Path, value, *, json_value=True):
    """Atomic owner-only writes, including plan journals and temporary secrets."""
    parent = path.parent.expanduser().resolve()
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".mcp-", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(value, indent=2) + "\n" if json_value else value)
        os.chmod(temp_name, 0o600)
        os.replace(temp_name, path)
    finally:
        Path(temp_name).unlink(missing_ok=True)


def private_create(path: Path, value):
    """Publish complete owner-only JSON only if no destination entry exists."""
    parent = path.parent.expanduser().resolve()
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".mcp-", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(value, indent=2) + "\n")
        os.chmod(temp_name, 0o600)
        # A same-directory hard link publishes the complete file atomically.
        # Unlike replace(), it refuses every existing entry, including a
        # dangling symlink or a file created by a concurrent binding command.
        # Filesystems without hard-link support fail closed; never overwrite.
        os.link(temp_name, parent / path.name)
    finally:
        Path(temp_name).unlink(missing_ok=True)


def run(args, *, env=None, json_result=False, terraform_failure_directory=None):
    """Never echo CLI arguments or stderr: upstream errors can contain secrets."""
    if terraform_failure_directory is not None and Path(str(args[0])).name != "terraform":
        raise ValueError("Private failure diagnostics are restricted to Terraform commands")
    permissions = {"umask": 0o077} if os.name == "posix" else {}
    result = subprocess.run([str(a) for a in args], capture_output=True, text=True,
                            env=env, cwd=ROOT, check=False, **permissions)
    if result.returncode:
        if terraform_failure_directory is not None:
            directory = private_directory(terraform_failure_directory)
            path = directory / "terraform-last-failure.json"
            limit = 512 * 1024
            def bounded(value):
                encoded = value.encode("utf-8")
                return {"text": encoded[-limit:].decode("utf-8", errors="ignore"), "truncated": len(encoded) > limit}
            operation = str(args[2]) if len(args) > 2 else "unknown"
            if operation not in {"init", "plan", "apply", "show", "output", "validate", "test"}:
                operation = "unknown"
            private_write(path, {"tool": "terraform", "operation": operation, "exit_code": result.returncode,
                "recorded_at": dt.datetime.now(dt.timezone.utc).isoformat(), "contains_sensitive_diagnostics": True,
                "stdout": bounded(result.stdout), "stderr": bounded(result.stderr)})
            raise RuntimeError(f"terraform failed (exit {result.returncode}); private diagnostic: {path}")
        raise RuntimeError(f"{Path(str(args[0])).name} failed (exit {result.returncode}); inspect the service's diagnostic logs")
    if json_result:
        return json.loads(result.stdout) if result.stdout.strip() else None
    return result.stdout.strip()


def az(*args, json_result=True):
    return run(["az", *args, "--only-show-errors", "--output", "json" if json_result else "tsv"],
               json_result=json_result)


def validate_config(config):
    if not isinstance(config, dict) or set(config) - TF_KEYS:
        raise ValueError("Configuration must contain only documented Terraform input names")
    def scan(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if SECRET_KEYS.search(key):
                    raise ValueError("Credential material is forbidden in deployment configuration")
                scan(child)
        elif isinstance(value, list):
            for child in value:
                scan(child)
        elif isinstance(value, str) and ("PRIVATE KEY" in value or re.search(r"eyJ[\w-]+\.eyJ[\w-]+\.", value)):
            raise ValueError("Credential material is forbidden in deployment configuration")
    scan(config)
    for key in ("subscription_id", "tenant_id", "operator_object_id"):
        if not config.get(key):
            raise ValueError("Missing required input: " + key)
    for key in GUID_KEYS:
        if config.get(key):
            if str(uuid.UUID(config[key])) != config[key].lower():
                raise ValueError("Use a canonical GUID for " + key)
    for value in config.get("allowed_client_ids", []):
        uuid.UUID(value)
    for key in ("enable_service", "demo_provenance_enabled", "enable_github_deployment",
                "ontology_metadata_preflight_enabled", "ontology_refresh_grant_diagnostic_enabled", "enable_monitoring",
                "ontology_auth_code_trust_aca_ingress"):
        if key in config and type(config[key]) is not bool:
            raise ValueError("Use an explicit JSON boolean for " + key)
    diagnostic_until = config.get("ontology_auth_code_diagnostic_until", 0)
    if (type(diagnostic_until) is not int
            or not 0 <= diagnostic_until <= dt.datetime.now(dt.timezone.utc).timestamp() + 900):
        raise ValueError("Auth-code diagnostic requires zero or absolute Unix seconds within fifteen minutes")
    if diagnostic_until and (not config.get("enable_service") or config.get("min_replicas", 1) != 1
                             or config.get("max_replicas", 2) != 1):
        raise ValueError("Auth-code diagnostic requires an enabled service with exactly one replica")
    action_groups = config.get("monitoring_action_group_ids", [])
    if (not isinstance(action_groups, list) or any(not isinstance(value, str) or not re.fullmatch(
            r"/subscriptions/[0-9a-fA-F-]{36}/resourceGroups/[A-Za-z0-9_.()-]{1,90}/providers/Microsoft.Insights/actionGroups/[A-Za-z0-9_.()-]{1,260}",
            value, re.I) for value in action_groups)):
        raise ValueError("Monitoring action groups must be explicit existing Azure action-group resource IDs")
    for value in action_groups:
        uuid.UUID(value.split("/")[2])
    timeout = config.get("query_timeout_seconds", 480)
    if type(timeout) is not int or not 30 <= timeout <= 500:
        raise ValueError("Query timeout must be 30–500 seconds to fit the service shutdown window")
    if "github_repository" in config and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*", config["github_repository"]):
        raise ValueError("GitHub repository must be an exact owner/repository")
    if config.get("github_environment", "production") != "production":
        raise ValueError("GitHub deployment trust is restricted to the production environment")
    if config.get("enable_github_deployment") and not config.get("enable_service"):
        raise ValueError("GitHub OIDC can be enabled only in an explicitly reviewed service-phase configuration")
    for key in ("resource_group_name", "container_app_name", "name_prefix", "location", "obo_secret_name"):
        if key in config and not re.fullmatch(r"[A-Za-z0-9_.-]{1,90}", config[key]):
            raise ValueError("Invalid Azure resource name: " + key)
    tool_name = config.get("fabric_agent_tool_name", "")
    if not isinstance(tool_name, str) or (tool_name and not AGENT_TOOL_NAME.fullmatch(tool_name)):
        raise ValueError("Use the exact Fabric-generated DataAgent tool name")
    if config.get("enable_service"):
        if not re.fullmatch(r"[a-z0-9.-]+\.azurecr\.io/[a-z0-9/_.-]+@sha256:[a-f0-9]{64}", config.get("image", "")):
            raise ValueError("Service image must be an immutable Azure Container Registry digest")
        for key in ("entra_client_id", "fabric_workspace_id", "fabric_ontology_id", "fabric_agent_id", "fabric_landing_lakehouse_id"):
            if not config.get(key):
                raise ValueError("Service deployment requires " + key)
        if not config.get("allowed_client_ids"):
            raise ValueError("Service deployment requires explicitly allowed OAuth clients")
        if not tool_name:
            raise ValueError("Service deployment requires fabric_agent_tool_name from the generated Fabric runtime configuration")
    return config


def fabric_bound_config(config, runtime):
    """Map only typed Fabric bindings; never copy arbitrary runtime input fields."""
    validate_config(config)
    if config.get("enable_service"):
        raise ValueError("Bind Fabric to new foundation inputs; do not rewrite a deployed service configuration")
    if not isinstance(runtime, dict):
        raise ValueError("Fabric runtime configuration must be an object")
    if "lakehouse_layout" in runtime or "table_locations" in runtime:
        from table_locations import table_locations
        # Keep the legacy Azure field name, but never bind a stale pre-cutover
        # landing ID when the runtime explicitly declares a consolidated layout.
        table_locations(runtime)
    try:
        tenant = str(uuid.UUID(runtime["tenant_id"]))
        if tenant != str(uuid.UUID(config["tenant_id"])):
            raise ValueError("Fabric runtime tenant differs from the intended Azure tenant")
        bound = {target: runtime[source] for target, source in FABRIC_RUNTIME_FIELDS.items()}
        for key in FABRIC_RUNTIME_FIELDS.keys() - {"fabric_agent_tool_name"}:
            bound[key] = str(uuid.UUID(bound[key]))
        if not isinstance(bound["fabric_agent_tool_name"], str) or not AGENT_TOOL_NAME.fullmatch(bound["fabric_agent_tool_name"]):
            raise ValueError("Fabric runtime requires an explicit generated agent tool name")
    except (KeyError, TypeError, AttributeError):
        raise ValueError("Fabric runtime is missing valid published item bindings") from None
    return validate_config({**config, "tenant_id": tenant, **bound})


def bind_fabric(workdir, config, runtime_path):
    """Offline preparation only; refuse to overwrite an earlier reviewed binding."""
    destination = workdir / "foundation.tfvars.json"
    bound = fabric_bound_config(config, json.loads(runtime_path.read_text()))
    try:
        private_create(destination, bound)
    except FileExistsError:
        raise ValueError("Foundation configuration already exists; use a new private workdir to review a new binding") from None
    return {"mode": "offline-configuration-binding", "cloud_calls": 0,
            "configuration": str(destination), "mapped_fields": sorted(FABRIC_RUNTIME_FIELDS),
            "tenant_matches": True, "live_item_or_tool_discovery_performed": False}


def assert_account(config):
    account = az("account", "show", "--query", "{subscription:id,tenant:tenantId}")
    if account != {"subscription": config["subscription_id"], "tenant": config["tenant_id"]}:
        raise ValueError("Azure CLI subscription/tenant differs from the reviewed deployment; select the intended account first")


def assert_github_boundary(config):
    """Read-only checks; never create an environment or silently enable trust."""
    if not config.get("enable_github_deployment", False):
        return
    repository = config.get("github_repository", "roy2392/arvelis-company-brain")
    metadata = run(["gh", "api", "repos/" + repository], json_result=True)
    if metadata.get("private") is not True or metadata.get("full_name", "").lower() != repository.lower():
        raise ValueError("OIDC deployment requires the reviewed repository to remain private")
    environment = run(["gh", "api", "repos/" + repository + "/environments/production"], json_result=True)
    reviewers = [rule for rule in environment.get("protection_rules", []) if rule.get("type") == "required_reviewers" and rule.get("reviewers")]
    branch_policy = environment.get("deployment_branch_policy") or {}
    if not reviewers or not (branch_policy.get("protected_branches") or branch_policy.get("custom_branch_policies")):
        raise ValueError("Production environment must require reviewers and restrict deployment branches before OIDC trust is planned")
    if branch_policy.get("custom_branch_policies"):
        policies = run(["gh", "api", "repos/" + repository + "/environments/production/deployment-branch-policies"], json_result=True)
        if not policies.get("branch_policies") or any(policy.get("name") in (None, "", "*", "**") for policy in policies["branch_policies"]):
            raise ValueError("Production environment has no allowed deployment branch policies")


def tf_environment(workdir):
    env = os.environ.copy()
    env.update(TF_DATA_DIR=str(private_directory(workdir / "terraform-data")), TF_IN_AUTOMATION="true")
    return env


def harden_terraform_artifacts(workdir):
    """Inspect permission metadata only; never read provider-computed state."""
    private_directory(workdir)
    paths = [*workdir.glob("*.tfstate*"), *workdir.glob("*.tfplan"),
             workdir / "terraform-data" / "terraform.tfstate"]
    for path in paths:
        if path.is_symlink():
            raise ValueError("Terraform state and plan files must not be symbolic links")
        if path.is_file():
            os.chmod(path, 0o600)


def tf(workdir, *args, json_result=False):
    harden_terraform_artifacts(workdir)
    try:
        return run(["terraform", f"-chdir={TERRAFORM}", *args], env=tf_environment(workdir), json_result=json_result,
                   terraform_failure_directory=workdir / "diagnostics")
    finally:
        # Terraform/provider versions can create state or backups with broad file modes.
        harden_terraform_artifacts(workdir)


def init(workdir):
    tf(workdir, "init", "-input=false", "-reconfigure", f"-backend-config=path={workdir / 'azure.tfstate'}")


def config_hash(config):
    return hashlib.sha256(json.dumps(config, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def template_hash():
    digest = hashlib.sha256()
    for path in sorted(TERRAFORM.glob("*.tf")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def assert_plan_safe(plan, config):
    """Reject destructive plans and accidental adoption outside the named group."""
    summary = []
    expected_rg = config.get("resource_group_name", "rg-arvelis-brain-prod-westus")
    for resource in plan.get("resource_changes", []):
        change = resource["change"]
        actions = change["actions"]
        if "delete" in actions:
            raise ValueError("Plan contains a deletion or replacement: " + resource["address"])
        if resource.get("mode", "managed") != "managed":
            continue
        after = change.get("after") or {}
        before = change.get("before") or {}
        if resource["type"] == "azurerm_key_vault" and before.get("public_network_access_enabled") is False and after.get("public_network_access_enabled") is True:
            raise ValueError("Plan would enable public network access on an existing Key Vault; investigate the protection before changing it")
        if resource["type"] == "azurerm_storage_account" and before.get("public_network_access") == "Disabled" and after.get("public_network_access") == "Enabled":
            raise ValueError("Plan would enable public network access on an existing storage account; investigate the protection before changing it")
        if "resource_group_name" in after and after["resource_group_name"] != expected_rg:
            raise ValueError("Plan targets another resource group")
        if resource["type"] == "azurerm_resource_group" and after.get("name") != expected_rg:
            raise ValueError("Plan creates another resource group")
        for block in after.get("secret", []):
            if block.get("value"):
                raise ValueError("Secret values must not enter Terraform")
        if resource["type"] == "azurerm_key_vault_secret":
            raise ValueError("Secret values must be provisioned outside Terraform")
        if actions != ["no-op"]:
            summary.append({"address": resource["address"], "actions": actions})
    return summary


def plan(workdir, config, phase):
    config = dict(config, enable_service=(phase == "service"))
    validate_config(config)
    assert_account(config)
    assert_github_boundary(config)
    init(workdir)
    state_path = workdir / "azure.tfstate"
    if phase == "foundation" and state_path.exists():
        state = json.loads(state_path.read_text())
        if any(r.get("type") == "azurerm_container_app" and r.get("instances") for r in state.get("resources", [])):
            raise ValueError("Foundation phase cannot be run after the service exists; use the service phase")
    vars_path = workdir / "deployment.tfvars.json"
    private_write(vars_path, config)
    plan_path = workdir / f"{phase}.tfplan"
    tf(workdir, "plan", "-input=false", "-no-color", f"-var-file={vars_path}", f"-out={plan_path}")
    os.chmod(plan_path, 0o600)
    decoded = tf(workdir, "show", "-json", plan_path, json_result=True)
    changes = assert_plan_safe(decoded, config)
    review = {"phase": phase, "config": config, "config_sha256": config_hash(config),
              "template_sha256": template_hash(), "plan_sha256": hashlib.sha256(plan_path.read_bytes()).hexdigest(),
              "changes": changes, "deletions": 0, "secret_values_in_terraform_inputs": False,
              "provider_state_may_contain_sensitive_values": True}
    private_write(workdir / f"{phase}-review.json", review)
    return review


def apply(workdir, phase):
    review = json.loads((workdir / f"{phase}-review.json").read_text())
    config = validate_config(review["config"])
    plan_path = workdir / f"{phase}.tfplan"
    if (review["config_sha256"] != config_hash(config) or review["template_sha256"] != template_hash()
            or review["plan_sha256"] != hashlib.sha256(plan_path.read_bytes()).hexdigest()):
        raise ValueError("Plan, configuration or Terraform files changed; generate and review a fresh plan")
    assert_account(config)
    assert_github_boundary(config)
    init(workdir)
    assert_plan_safe(tf(workdir, "show", "-json", plan_path, json_result=True), config)
    tf(workdir, "apply", "-input=false", "-no-color", plan_path)
    return outputs(workdir)


def outputs(workdir):
    values = tf(workdir, "output", "-json", json_result=True)
    return {key: value["value"] for key, value in values.items() if not value.get("sensitive")}


def valid_mcp_url(value):
    url = urllib.parse.urlsplit(value)
    if url.scheme != "https" or not url.hostname or url.path != "/mcp" or url.query or url.fragment or url.username or url.password:
        raise ValueError("MCP URL must be a canonical HTTPS endpoint ending exactly in /mcp")
    return value


def auth_spec(config, mcp_url, include_validation=True):
    validate_config(config)
    valid_mcp_url(mcp_url)
    prefix = config.get("container_app_name", "arvelis-brain-mcp")
    scope_id = str(uuid.uuid5(uuid.NAMESPACE_URL, mcp_url + "#tool.execute"))
    return {"tenant_id": config["tenant_id"], "resource_url": mcp_url, "scope_id": scope_id,
            "scope": mcp_url + "/tool.execute", "login_scope": mcp_url + "/.default", "backend_name": prefix + "-api",
            "claude_name": prefix + "-claude", "validation_name": prefix + "-validation" if include_validation else None,
            "claude_redirect": CLAUDE_CALLBACK, "validation_redirect": "http://localhost" if include_validation else None,
            "fabric_resource_app_id": FABRIC_RESOURCE, "fabric_delegated_permissions": FABRIC_PERMISSIONS,
            "consent": "per-user delegated consent only; no tenant-wide admin grant", "credential_lifetime_days": 180}


def graph(method, route, workdir, payload=None):
    path = None
    try:
        args = ["rest", "--method", method, "--url", GRAPH + route]
        if payload is not None:
            fd, name = tempfile.mkstemp(prefix="graph-", suffix=".json", dir=workdir)
            os.close(fd)
            path = Path(name)
            private_write(path, payload)
            args += ["--headers", "Content-Type=application/json", "--body", "@" + str(path)]
        return az(*args)
    finally:
        if path:
            path.unlink(missing_ok=True)


def create_registration(workdir, journal, key, name, payload):
    if key in journal["applications"]:
        saved = journal["applications"][key]
        current = graph("GET", f'/applications/{saved["id"]}', workdir)
        if current["appId"] != saved["appId"] or current["displayName"] != name:
            raise ValueError("Saved registration identity no longer matches")
        return current
    matches = az("ad", "app", "list", "--display-name", name)
    if any(item["displayName"] == name for item in matches):
        raise ValueError("An unjournaled Entra application already uses the planned name; refusing to adopt it")
    app = graph("POST", "/applications", workdir, {"displayName": name, "signInAudience": "AzureADMyOrg", **payload})
    journal["applications"][key] = {"id": app["id"], "appId": app["appId"], "displayName": name}
    private_write(workdir / "auth-registration.json", journal)
    return app


def ensure_principal(workdir, app_id):
    result = graph("GET", "/servicePrincipals?$filter=" + urllib.parse.quote("appId eq '" + app_id + "'"), workdir)
    if not result["value"]:
        graph("POST", "/servicePrincipals", workdir, {"appId": app_id})


def deploy_vault_credential(workdir, config, vault_name, secret_name, value, expires):
    """ARM secureString deployment works without operator data-plane access.

    This is deliberately outside Terraform. No secret values are passed in CLI
    arguments, template defaults, outputs, debug settings or durable diagnostics.
    """
    template = {"$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#",
        "contentVersion": "1.0.0.0", "parameters": {"secretValue": {"type": "secureString"}},
        "resources": [{"type": "Microsoft.KeyVault/vaults/secrets", "apiVersion": "2024-11-01",
            "name": vault_name + "/" + secret_name,
            "properties": {"value": "[parameters('secretValue')]",
                "contentType": "Entra application credential", "attributes": {"enabled": True, "exp": expires}}}]}
    with tempfile.TemporaryDirectory(prefix="vault-deployment-", dir=workdir) as directory:
        path = Path(directory)
        os.chmod(path, 0o700)
        template_path, parameters_path = path / "template.json", path / "parameters.json"
        private_write(template_path, template)
        private_write(parameters_path, {"secretValue": {"value": value}})
        state = az("deployment", "group", "create", "--subscription", config["subscription_id"],
            "--resource-group", config.get("resource_group_name", "rg-arvelis-brain-prod-westus"),
            "--name", "mcp-secret-" + hashlib.sha256((vault_name + "/" + secret_name).encode()).hexdigest()[:16],
            "--mode", "Incremental", "--template-file", str(template_path),
            "--parameters", "@" + str(parameters_path), "--query", "properties.provisioningState")
        if state != "Succeeded":
            raise RuntimeError("Credential deployment did not report success; private pending credential retained")


def store_credential(workdir, config, vault_name, secret_name, app, *, claude_handoff=False):
    """Resume secure ARM writes using a private journal, never a vault export."""
    if not re.fullmatch(r"[a-zA-Z0-9-]{1,127}", secret_name) or not re.fullmatch(r"[a-zA-Z0-9-]{3,24}", vault_name):
        raise ValueError("Invalid credential vault or secret name")
    vault_id = (f'/subscriptions/{config["subscription_id"]}/resourceGroups/'
                f'{config.get("resource_group_name", "rg-arvelis-brain-prod-westus")}/providers/Microsoft.KeyVault/vaults/{vault_name}')
    journal_path = workdir / "credential-deployments.json"
    journal = json.loads(journal_path.read_text()) if journal_path.exists() else {}
    binding = {"application_id": app["id"], "vault_id": vault_id}
    record = journal.get(secret_name)
    if record and any(record.get(key) != value for key, value in binding.items()):
        raise ValueError("Credential journal belongs to another application or vault")
    pending = workdir / (secret_name + ".pending-secret")
    handoff = workdir / "claude-credential-handoff.txt"
    if record and record.get("status") == "stored":
        pending.unlink(missing_ok=True)
        return
    if not pending.exists():
        if record:
            raise ValueError("Pending credential is missing; do not generate a replacement implicitly")
        names = az("rest", "--method", "GET", "--url", "https://management.azure.com" + vault_id +
                   "/secrets?api-version=2024-11-01", "--query", "value[].name")
        if any(name.rsplit("/", 1)[-1] == secret_name for name in names):
            raise ValueError("An unjournaled vault secret already exists; refusing to replace it")
        end = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=180)
        value = graph("POST", f'/applications/{app["id"]}/addPassword', workdir,
                      {"passwordCredential": {"displayName": "Company Brain Key Vault credential", "endDateTime": end.isoformat()}})
        private_write(pending, value["secretText"], json_value=False)
        record = {**binding, "status": "pending", "expires": int(end.timestamp()), "key_id": value.get("keyId")}
        journal[secret_name] = record
        private_write(journal_path, journal)
    if record is None:
        raise ValueError("Pending credential has no application/vault journal; review before resuming")
    value = pending.read_text()
    if claude_handoff:
        if handoff.exists() and handoff.read_text() != value:
            raise ValueError("Existing Claude handoff differs; refusing to overwrite it")
        private_write(handoff, value, json_value=False)
    deploy_vault_credential(workdir, config, vault_name, secret_name, value, record["expires"])
    journal[secret_name] = {**record, "status": "stored"}
    private_write(journal_path, journal)
    pending.unlink()


def register_auth(workdir, config, spec):
    if auth_spec(config, spec["resource_url"], bool(spec["validation_name"])) != spec:
        raise ValueError("Authentication plan no longer matches configuration")
    assert_account(config)
    values = outputs(workdir)
    if values["mcp_url"] != spec["resource_url"]:
        raise ValueError("Authentication plan URL differs from Terraform output")
    journal_path = workdir / "auth-registration.json"
    journal = json.loads(journal_path.read_text()) if journal_path.exists() else {"spec_sha256": config_hash(spec), "applications": {}}
    if journal["spec_sha256"] != config_hash(spec):
        raise ValueError("Authentication journal belongs to another plan")
    api = {"requestedAccessTokenVersion": 2, "oauth2PermissionScopes": [{
        "id": spec["scope_id"], "value": "tool.execute", "type": "User", "isEnabled": True,
        "adminConsentDisplayName": "Query Company Brain with your Fabric access",
        "adminConsentDescription": "Run read-only Company Brain tools as the signed-in user.",
        "userConsentDisplayName": "Query Company Brain with your Fabric access",
        "userConsentDescription": "Run read-only Company Brain tools using your existing Fabric access."}]}
    backend = create_registration(workdir, journal, "backend", spec["backend_name"], {
        "api": api, "requiredResourceAccess": [{"resourceAppId": FABRIC_RESOURCE,
            "resourceAccess": [{"id": value, "type": "Scope"} for value in FABRIC_PERMISSIONS.values()]}]})
    # Entra requires v2 tokens to be set before accepting a canonical HTTPS resource identifier.
    graph("PATCH", f'/applications/{backend["id"]}', workdir, {"identifierUris": [spec["resource_url"]]})
    permission = [{"resourceAppId": backend["appId"], "resourceAccess": [{"id": spec["scope_id"], "type": "Scope"}]}]
    claude = create_registration(workdir, journal, "claude", spec["claude_name"], {
        "web": {"redirectUris": [CLAUDE_CALLBACK]}, "requiredResourceAccess": permission})
    clients = [claude["appId"]]
    if spec["validation_name"]:
        validation = create_registration(workdir, journal, "validation", spec["validation_name"], {
            "publicClient": {"redirectUris": ["http://localhost"]},
            "requiredResourceAccess": permission})
        clients.append(validation["appId"])
    api["knownClientApplications"] = clients
    graph("PATCH", f'/applications/{backend["id"]}', workdir, {"api": api})
    for app_id in [backend["appId"], *clients]:
        ensure_principal(workdir, app_id)
    store_credential(workdir, config, values["key_vault_name"], config.get("obo_secret_name", "mcp-obo-client-secret"), backend)
    store_credential(workdir, config, values["key_vault_name"], "claude-oauth-client-secret", claude, claude_handoff=True)
    result = {**config, "entra_client_id": backend["appId"], "allowed_client_ids": clients}
    private_write(workdir / "registered.tfvars.json", result)
    return {"configuration": str(workdir / "registered.tfvars.json"), "backend_client_id": backend["appId"],
            "claude_client_id": claude["appId"], "validation_client_id": clients[1] if len(clients) > 1 else None,
            "resource_url": spec["resource_url"], "requested_scope": spec["login_scope"],
            "consent": spec["consent"], "secret_values": "stored through ARM secureString deployment; not emitted",
            "claude_credential_handoff": str(workdir / "claude-credential-handoff.txt")}


def build(workdir, config):
    assert_account(config)
    values = outputs(workdir)
    if run(["git", "status", "--porcelain"]):
        raise ValueError("Commit the reviewed source before building an immutable release image")
    commit = run(["git", "rev-parse", "HEAD"])
    image = "arvelis-company-brain:" + commit
    # A Git archive contains only tracked source: local credentials/state never enter ACR build context.
    with tempfile.TemporaryDirectory(prefix="build-", dir=workdir) as directory:
        archive = Path(directory) / "source.tar.gz"
        context = Path(directory) / "context"
        context.mkdir(mode=0o700)
        run(["git", "archive", "--format=tar.gz", "--output", archive, "HEAD"])
        os.chmod(archive, 0o600)
        with tarfile.open(archive) as source:
            source.extractall(context, filter="data")
        az("acr", "build", "--registry", values["registry_name"], "--image", image,
           "--file", "integrations/remote-mcp/Dockerfile", "--platform", "linux/amd64", "--no-logs", str(context), json_result=False)
    digest = az("acr", "repository", "show", "--name", values["registry_name"], "--image", image, "--query", "digest")
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
        raise ValueError("Registry did not return an immutable image digest")
    result = {**config, "enable_service": True, "image": values["registry_login_server"] + "/arvelis-company-brain@" + digest}
    validate_config(result)
    private_write(workdir / "service.tfvars.json", result)
    return {"commit": commit, "image": result["image"], "configuration": str(workdir / "service.tfvars.json")}


def export_claude_secret(workdir, destination):
    destination = destination.expanduser().resolve()
    if destination.is_relative_to(ROOT) and not destination.is_relative_to(ROOT / ".local"):
        raise ValueError("Export credentials outside the repository or under ignored .local/")
    if destination.exists():
        raise ValueError("Refusing to overwrite an existing credential handoff")
    source = workdir / "claude-credential-handoff.txt"
    if not source.is_file() or source.is_symlink():
        raise ValueError("No private creation-time Claude handoff exists; rotate explicitly instead of exporting from the vault")
    private_write(destination, source.read_text(), json_value=False)
    source.unlink()
    return {"credential_file": str(destination), "mode": "0600", "instruction": "Paste into Claude's OAuth client secret field, then delete this handoff file."}


def verify(mcp_url):
    valid_mcp_url(mcp_url)
    base = mcp_url[:-4]
    for path in ("/healthz", "/readyz"):
        with urllib.request.urlopen(base + path, timeout=20) as response:
            if response.status != 200:
                raise RuntimeError("Service health check failed")
    request = urllib.request.Request(mcp_url, data=b'{"jsonrpc":"2.0","id":1,"method":"initialize"}',
                                     headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
    try:
        urllib.request.urlopen(request, timeout=20).close()
    except urllib.error.HTTPError as exc:
        if exc.code != 401 or "resource_metadata=" not in exc.headers.get("WWW-Authenticate", ""):
            raise RuntimeError("MCP endpoint did not require discoverable OAuth authentication") from None
        match = re.search(r'resource_metadata="([^"]+)"', exc.headers["WWW-Authenticate"])
        if (not match or urllib.parse.urlsplit(match[1]).scheme != "https"
                or urllib.parse.urlsplit(match[1]).netloc != urllib.parse.urlsplit(mcp_url).netloc):
            raise RuntimeError("OAuth metadata URL must be on the MCP origin")
        with urllib.request.urlopen(match[1], timeout=20) as response:
            metadata = json.load(response)
        if metadata.get("resource") != mcp_url:
            raise RuntimeError("OAuth resource does not match the canonical connector URL")
    else:
        raise RuntimeError("MCP unexpectedly accepted an unauthenticated call")
    return {"health": "ok", "storage_readiness": "ok", "unauthenticated_mcp": 401,
            "oauth_resource": mcp_url, "business_query": "not tested; run the authenticated end-to-end validation"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path, required=True, help="Private deployment state/journal directory (use .local/azure or outside the repository)")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("plan", "auth-plan", "register-auth", "build"):
        child = sub.add_parser(command)
        child.add_argument("--config", type=Path, required=True)
        if command == "plan":
            child.add_argument("--phase", choices=("foundation", "service"), required=True)
        if command == "auth-plan":
            child.add_argument("--without-validation-client", action="store_true")
    child = sub.add_parser("bind-fabric", help="Offline: map generated Fabric runtime bindings into new Azure foundation inputs")
    child.add_argument("--config", type=Path, required=True)
    child.add_argument("--fabric-runtime-config", type=Path, required=True)
    child = sub.add_parser("apply")
    child.add_argument("--phase", choices=("foundation", "service"), required=True)
    sub.add_parser("outputs")
    sub.add_parser("verify")
    child = sub.add_parser("export-claude-secret")
    child.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    workdir = private_directory(args.workdir)
    if workdir.is_relative_to(ROOT) and not workdir.is_relative_to(ROOT / ".local"):
        raise ValueError("Use ignored .local/azure or a directory outside the repository for state")
    config = validate_config(json.loads(args.config.read_text())) if hasattr(args, "config") else None
    if args.command == "bind-fabric":
        result = bind_fabric(workdir, config, args.fabric_runtime_config)
    elif args.command == "plan":
        result = plan(workdir, config, args.phase)
    elif args.command == "apply":
        result = apply(workdir, args.phase)
    elif args.command == "outputs":
        result = outputs(workdir)
    elif args.command == "auth-plan":
        result = auth_spec(config, outputs(workdir)["mcp_url"], not args.without_validation_client)
        private_write(workdir / "auth-plan.json", result)
    elif args.command == "register-auth":
        result = register_auth(workdir, config, json.loads((workdir / "auth-plan.json").read_text()))
    elif args.command == "build":
        result = build(workdir, config)
    elif args.command == "export-claude-secret":
        result = export_claude_secret(workdir, args.destination)
    else:
        result = verify(outputs(workdir)["mcp_url"])
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        print(type(error).__name__ + ": " + str(error), file=sys.stderr)
        raise SystemExit(1) from None
