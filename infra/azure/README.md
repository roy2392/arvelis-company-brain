# Remote Company Brain on Azure

This Terraform root runs the Python MCP service in Azure Container Apps. Claude connects to its HTTPS `/mcp` endpoint and signs into the customer's Microsoft Entra tenant. The service exchanges that user's access token for a Fabric token with the OAuth on-behalf-of flow. The runtime has no Azure CLI or developer login dependency.

Fabric ontology and some Fabric data-agent authentication features are still previews. This repository provides a secured reference deployment; it does not change Microsoft's feature support status or establish a production SLA. See the [Fabric IQ tool documentation](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/fabric-iq) and [data-agent identity limitations](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-service-principal).

## Resources and trust boundaries

| Resource | Purpose and access |
|---|---|
| Container Apps environment and app | TLS ingress, one warm replica, maximum two; immutable image digest; health probes; 600-second shutdown and scale-down windows |
| Azure Container Registry Basic | Private image repository; admin credential disabled; runtime `AcrPull` |
| Runtime user-assigned managed identity | Pull image, read Key Vault credential, read/write this job container |
| Key Vault | RBAC, purge protection, OBO credential reference; Entra application secrets remain outside Terraform inputs/state |
| Storage account and `mcp-jobs` container | Private blobs, Entra authorization, shared keys disabled, one-day lifecycle cleanup |
| Network Security Perimeter | Enforced Key Vault/Storage associations, Transition/Learning Log Analytics association, one subscription-based inbound rule, access diagnostics; no operator public-IP rule |
| Log Analytics | Application/system logs and Key Vault audit; 30-day retention, 1 GB/day quota |

Key Vault and Storage keep `publicNetworkAccess=Disabled` to respect inherited
policy. An enforced Network Security Perimeter governs their HTTPS endpoints.
Its subscription rule admits managed identity traffic from this subscription;
the rule is broader than the runtime identity. Separate resource-scoped RBAC
restricts the runtime to its Key Vault and job-container operations. No operator
public-IP exception is created. This is a logical perimeter, not a VNet/private
endpoint deployment. See [NSP mode behavior](https://learn.microsoft.com/en-us/azure/private-link/network-security-perimeter-transition)
and [subscription-rule scope](https://learn.microsoft.com/en-us/azure/storage/common/storage-network-security-perimeter).

The diagnostics destination, Log Analytics, is associated with the same
perimeter in Transition/Learning mode. **Log Analytics is not perimeter-enforced.**
Its existing public ingestion/query network behavior remains in place, guarded
by normal Azure authentication/RBAC. This preserves its earlier access model;
it does not make the workspace anonymous. Verify the diagnostic route live.

Before accepting the deployment, verify public-access settings stay disabled,
Key Vault/Storage associations are Enforced, inherited policy remains compliant, the actual ACA
managed identity can access its secret and job blobs, and unauthorized network
or RBAC paths are denied. Review the matching perimeter diagnostics. These live
checks are still required; an offline Terraform test cannot establish runtime
connectivity. A failed check requires a reviewed network alternative, not an
ad hoc public-network or operator-IP exception.

The application performs issuer, audience, expiry, scope and authorized-client checks. Its public metadata routes support OAuth discovery. Azure managed identity is used only for Azure resources. Fabric calls carry a newly acquired delegated token; the incoming Company Brain token is never forwarded to Fabric. The user's existing Fabric permissions still apply.

Job results are scoped to the authenticated tenant/user, expire in the application after one hour by default, and are removed by storage lifecycle processing after one day. Application tokens remain in process memory. The app uses renewable Blob leases so results can be polled through either replica. Graceful shutdown stops new jobs and drains active work within a bounded deadline; forced termination or an expired lease returns an explicit failure. Query execution defaults to 480 seconds and is capped at 500 seconds. Transient lease/result-storage retries are bounded; they do not replay a Fabric query.

The 600-second Container Apps termination grace period leaves time for the HTTP server and active jobs to drain. Scaling uses a 600-second cooldown to reduce interruption of background queries.

## Prerequisites

- Terraform 1.14 or newer; this root pins AzureRM 5.13.0.
- Python 3.12 or newer, Azure CLI and Git on the deployment workstation.
- An Azure subscription, the intended Entra tenant, and permission to create resources and role assignments in the new resource group.
- Permission to create Entra app registrations and service principals; tenant policy must allow the delegated consent described below, or an administrator must review the narrowly scoped consent request.
- Published Fabric ontology and data agent, and a user with access to their workspace/data. Provision these with the separate Fabric deployment workflow.
- Resource providers `Microsoft.App`, `Microsoft.ContainerRegistry`, `Microsoft.Insights`, `Microsoft.KeyVault`, `Microsoft.ManagedIdentity`, `Microsoft.Network`, `Microsoft.OperationalInsights` and `Microsoft.Storage` registered in the subscription. This includes the perimeter and monitoring namespaces. This Terraform root does not register providers automatically.

Use an isolated resource group. Local state and deployment journals belong under ignored `.local/azure/` or a private directory outside the repository. Never store them in source control. This example uses a local Terraform backend for a single operator; a team should migrate the state to a separate, access-controlled Azure Blob backend with locking and Entra authentication before concurrent deployments.

Terraform state is sensitive even when application secrets are supplied through Key Vault references. AzureRM can store provider-computed storage account access keys and connection strings in state despite shared-key authentication being disabled. The helper makes no secret-free-state guarantee: it reports `secret_values_in_terraform_inputs: false` and `provider_state_may_contain_sensitive_values: true`. Entra application secrets and private keys remain outside Terraform inputs/state, but state, backups and saved plans must stay in the private deployment directory. On POSIX systems the helper uses a 0700 directory, a restrictive subprocess umask and 0600 state/plan files; Windows operators must enforce equivalent user-only ACLs. Do not print or publish state or full plan JSON. A future remote backend needs access controls and encryption appropriate for sensitive state.

## Deploy in reviewable stages

From the repository root, create a private `.local/azure/` directory and copy
`infra/azure/terraform.tfvars.json.example` to `.local/azure/azure-inputs.tfvars.json`.
Replace the example Azure subscription, tenant and operator identifiers and
review the resource names/options. `operator_object_id` is the object ID of the
deployment operator, not an application client ID. The operator receives
`Key Vault Secrets Officer` only on the new vault.

After the Fabric bootstrap has published and verified its agent, map its
generated bindings into a new foundation configuration:

```sh
python3 scripts/deploy_remote_mcp.py --workdir .local/azure bind-fabric \
  --config .local/azure/azure-inputs.tfvars.json \
  --fabric-runtime-config work/client/runtime-config.json
```

This command is offline: it validates the matching tenant and copies only the
workspace, ontology, agent, landing-lakehouse IDs and exact `agent_tool_name`.
It writes owner-only `.local/azure/foundation.tfvars.json` and refuses to
overwrite an existing file. Review the resulting mapping before continuing.
It does not verify live access or discover tools. For an independently managed
Fabric deployment, supply those same reviewed fields explicitly, including the
exact published tool name; the service phase rejects a missing name. There is
no fallback to the original demonstration agent. A renamed agent needs a new
reviewed binding and business-query validation.

Terraform builds `ARVELIS_CONFIG_JSON` from these typed inputs.
`demo_provenance_enabled` remains an explicit Azure input and defaults to
`false`; binding does not change it. Enable it for the explicitly synthetic
Arvelis `bundled-demo` profile. The notice profile is bound to the current
tenant/workspace/agent/landing IDs. This flag describes data provenance, not
operational readiness.

`ontology_metadata_preflight_enabled` defaults to `false`. Enable it temporarily
to compare a read-only ontology metadata request with MCP initialization using
the exact same delegated token. The service discards metadata content and logs
only bounded status categories. This requires the existing `Item.Read.All`
permission, adds no consent, and does not replace or bypass the MCP call. Turn
it off after collecting the diagnostic comparison.

`ontology_refresh_grant_diagnostic_enabled` also defaults to `false`. After an
ontology initialization authorization failure, this temporary diagnostic can
compare initialization using a memory-only refresh grant for the same backend
app and existing scopes. It adds no consent and preserves the original failure;
it is not an alternate production authentication route or a demonstrated fix.
The refreshed token retains its OBO lineage. Disable the flag after the
controlled comparison.

`enable_monitoring` is an explicit service-phase option. It adds failed-query
and zero-replica alert rules to the existing Azure resources. With the default
empty `monitoring_action_group_ids`, fired alerts appear in Azure Monitor but
do not notify an operator. Supply reviewed existing action-group resource IDs
to enable notification routing; this module does not create recipients. See
the [operator guide](../../docs/cloud-operations.md) for coverage and limits.

First select the intended Azure subscription and sign in with the deployment account. The helper checks the active tenant and subscription before every deployment operation; it never changes them automatically.

Check the namespace prerequisites with the separate read-only helper:

```sh
python3 scripts/azure_prerequisites.py --config .local/azure/foundation.tfvars.json
```

It reads only the active account context and the eight required provider states.
It never registers a provider or starts sign-in. Resolve a missing, transitional
or unreadable state with the subscription operator before deployment; this
check does not establish regional feature support or successful provisioning.

```sh
python3 scripts/deploy_remote_mcp.py --workdir .local/azure plan \
  --phase foundation --config .local/azure/foundation.tfvars.json
```

Review `.local/azure/foundation-review.json` and the saved Terraform plan through a private local interface. The helper refuses deletion/replacement, a different resource group, or explicit application secret inputs/resources. Provider-computed values may still make the saved plan and state sensitive. Apply that exact plan:

```sh
python3 scripts/deploy_remote_mcp.py --workdir .local/azure apply --phase foundation
```

The foundation includes no running app yet. It produces the canonical future app URL from the Container Apps environment domain. Terraform source or saved-plan changes invalidate the review hash; generate a new plan after any infrastructure edit. The foundation phase cannot be used after the service exists.

Generate and review the Entra registration plan, then register the applications:

```sh
python3 scripts/deploy_remote_mcp.py --workdir .local/azure auth-plan \
  --config .local/azure/foundation.tfvars.json
python3 scripts/deploy_remote_mcp.py --workdir .local/azure register-auth \
  --config .local/azure/foundation.tfvars.json
```

The plan is `.local/azure/auth-plan.json`. The registration helper is restartable through a private journal and refuses to adopt unrelated same-name applications. It creates:

1. A single-tenant backend API, v2 access tokens, canonical HTTPS `/mcp` identifier and delegated `tool.execute` scope.
2. A separate Claude confidential OAuth client with the exact redirect `https://claude.ai/api/mcp/auth_callback`.
3. A separate native validation client with `http://localhost` redirect. `auth-plan --without-validation-client` omits it if interactive validation is managed elsewhere.

The backend's `knownClientApplications` contains both clients so Entra can present combined user consent for the API and downstream Fabric permissions. It requests only these **delegated** permissions on the Power BI/Fabric resource (`00000009-0000-0000-c000-000000000000`):

| Permission | Why it is needed |
|---|---|
| `Item.Read.All` | Read ontology schema/metadata as the user |
| `Item.Execute.All` | Execute ontology queries as the user |
| `DataAgent.Execute.All` | Execute the published data agent as the user |

These permission names cover the user's accessible Fabric items; the service exposes only the configured ontology and agent. The helper does **not** grant tenant-wide administrator consent or assign Fabric workspace access. If tenant policy blocks user consent, an administrator must review the application and requested delegated permissions. An `AADSTS65001` downstream error usually means Fabric consent has not completed; do not bypass it by using a developer token.

Backend and Claude secrets are captured privately and written through an ARM
deployment using `secureString` parameters outside Terraform. The operator needs
the required control-plane deployment permissions; this does not require a
Key Vault data-plane IP exception. Microsoft documents ARM secret deployment as
a [control-plane operation outside the Key Vault firewall](https://learn.microsoft.com/en-us/azure/key-vault/general/network-security#restrictions-and-limitations).
A failed write retains a private pending file so retry can preserve the same
credential. Initial credentials expire after 180 days. `register-auth` resumes
bootstrap and does **not** rotate already stored credentials. Use the separate
[manual credential-rotation procedure](../../docs/credential-rotation.md), which
stages a new vault secret version through ARM, verifies its consumer, and only
then retires the old Entra key. This procedure has not been exercised as a live
rotation drill. Never put values in Terraform inputs, command
arguments, logs or release assets. The temporary files and local handoff are
owner-only; live bootstrap verification remains required.

Commit the reviewed source, then build from the exact Git commit. The helper creates an isolated build context from tracked files, so local state and credentials are not uploaded to ACR:

```sh
python3 scripts/deploy_remote_mcp.py --workdir .local/azure build \
  --config .local/azure/registered.tfvars.json
python3 scripts/deploy_remote_mcp.py --workdir .local/azure plan \
  --phase service --config .local/azure/service.tfvars.json
python3 scripts/deploy_remote_mcp.py --workdir .local/azure apply --phase service
python3 scripts/deploy_remote_mcp.py --workdir .local/azure verify
```

Review the service plan before applying it. The app must reference an immutable `@sha256:` image. `verify` checks health, storage readiness, unauthenticated rejection and correct OAuth metadata. It does not claim that a combined business query succeeded; complete the authenticated end-to-end validation separately.

## Optional GitHub deployment identity

GitHub deployment access is disabled by default. A service deployment does not enable it automatically, and foundation bootstrap cannot create it. For a reviewed CI deployment, explicitly set `enable_github_deployment: true` in the service configuration and set `github_repository` to the exact private `owner/repository`. This environment's reviewed target is `roy2392/arvelis-company-brain`. The environment must be named `production`.

Before enabling trust, create and protect that GitHub environment through a separately authorized repository administration process. It must require reviewers and restrict deployment branches. The helper reads repository visibility and protection settings before both plan and apply; it refuses a public repository, missing required reviewers, or unrestricted branch policy. Custom branch policies must exist and cannot be a catch-all `*` or `**`. This helper never creates or weakens GitHub environment protections.

The optional plan adds four resources: a separate user-assigned deployment identity, one federated credential, `Contributor` on this resource group only, and `AcrPush` on this registry only. The trust is exactly `repo:<owner/repository>:environment:production`, with GitHub's issuer and the Azure token-exchange audience. It has no runtime identity credentials, client secret, tenant-wide role or authority to grant new Azure roles. Deployment rights allow replacing running code, so the protected environment is part of the trust boundary. Keep the feature disabled when CI deployment is unused.

The template supports a client's own private repository. This portability does not authorize changing the repository in an already reviewed plan: the helper's configuration/plan hash requires a new review, and the exact trust subject appears in the Terraform plan and outputs.

## Connect Claude

In Claude's custom remote connector settings, use the Terraform `mcp_url` output and **Use your own OAuth client**. Use the Claude client ID from the registration result. To produce a temporary owner-only credential handoff:

```sh
python3 scripts/deploy_remote_mcp.py --workdir .local/azure export-claude-secret \
  --destination .local/azure/claude-credential-transfer.txt
```

The credential is retained at `.local/azure/claude-credential-handoff.txt` when it
is created. Export moves that local file to a different destination; it does not
recover a secret through the blocked Key Vault data
plane. Paste the file through a trusted local interface, then delete it. The
helper never prints the secret. If the handoff is unavailable, perform a
reviewed rotation instead of opening network access. Sign into the intended
Entra tenant and review delegated consent. The connector URL and OAuth
protected-resource metadata must match exactly, including `/mcp`.

The sign-in scope advertised in the `401` challenge and resource metadata is
`https://<service-host>/mcp/.default`. Combined consent uses this resource scope
with `knownClientApplications`; the issued API token must still contain the
delegated `tool.execute` permission. Do not replace the sign-in request with
`/mcp/tool.execute` alone. See [Microsoft's combined-consent guidance](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-on-behalf-of-flow#default-and-combined-consent).

Claude appends `offline_access` when Entra's discovery metadata advertises it,
so the protected-resource metadata need not list it separately. See
[Claude's requested-scope behavior](https://claude.com/docs/connectors/building/authentication#pkce-and-requested-scopes).

Entra does not provide dynamic client registration for this integration; the explicit client ID and secret avoid a custom OAuth broker. Claude requires a publicly reachable HTTPS endpoint. Both Claude and Container Apps have a 240-second request timeout, so long Fabric operations use short query/poll tool calls.

## Validation and operations

Use the [cloud operator handoff](../../docs/cloud-operations.md) for the manual
operating model, protected state, alert and cost-control gaps, credential
rotation, and safe rollout/recovery. That guide is included in the curated
delivery package.

```sh
python3 -m unittest discover -s tests -p test_deploy_remote_mcp.py -v
terraform -chdir=infra/azure init -backend=false
terraform -chdir=infra/azure validate
terraform -chdir=infra/azure test
```

Terraform tests use a mocked provider and create no cloud resources. They verify private Entra-only storage, purge-protected vault, disabled registry admin access, TLS ingress, scaling and secret references. Helper tests cover plan safety, credential redaction/resumption, registration boundaries, full resource scopes and combined consent.

Service wiring tests also verify actual-ID configuration, explicit demo provenance, bounded query timeout, shutdown/cooldown windows, disabled-by-default OIDC, and exact repository/environment trust with resource-scoped roles. Helper tests verify restrictive subprocess permissions, permission hardening after success or failure, and the explicit sensitive-provider-state caveat.

If a Terraform command fails, the helper retains only its latest private diagnostic at `<workdir>/diagnostics/terraform-last-failure.json` (directory 0700, file 0600). Each captured output stream is limited to its final 512 KiB and marked when truncated. The terminal receives the diagnostic path and exit code, never raw errors. Review this file locally without publishing it: provider errors may contain sensitive values. Successful commands do not create diagnostic files, and Graph/Key Vault failures are never persisted by this mechanism.

Do not run `terraform destroy` as a routine rollback. The service, storage account and vault have destruction protection. Roll back by deploying a previously verified image digest through a fresh service plan; retain the same identities and storage. Application logs should contain operation IDs and status, never prompts, business results or bearer tokens. Monitor failed authentication, readiness failures, job interruption rate and the workspace daily ingestion quota.

## Primary references

- [Container Apps MCP hosting](https://learn.microsoft.com/en-us/azure/container-apps/mcp-overview), [ingress limits](https://learn.microsoft.com/en-us/azure/container-apps/ingress-overview), [Key Vault secret references](https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets)
- [Secure MCP with Entra and canonical resource URLs](https://learn.microsoft.com/en-us/entra/agent-id/secure-mcp-server-with-entra-id), [OAuth on-behalf-of and combined consent](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-on-behalf-of-flow)
- [Fabric data-agent MCP](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-mcp-server), [Fabric IQ delegated scopes](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/fabric-iq)
- [Claude connector authentication](https://claude.com/docs/connectors/building/authentication), [custom connector setup](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp)
