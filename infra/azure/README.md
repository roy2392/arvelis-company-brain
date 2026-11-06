# Remote Company Brain on Azure

This Terraform root runs the Python MCP service in Azure Container Apps. Claude connects to its HTTPS `/mcp` endpoint and signs into the customer's Microsoft Entra tenant. The service exchanges that user's access token for a Fabric token with the OAuth on-behalf-of flow. The runtime has no Azure CLI or developer login dependency.

Fabric ontology and some Fabric data-agent authentication features are still previews. This repository provides a secured reference deployment; it does not change Microsoft's feature support status or establish a production SLA. See the [Fabric IQ tool documentation](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/fabric-iq) and [data-agent identity limitations](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-service-principal).

## Resources and trust boundaries

| Resource | Purpose and access |
|---|---|
| Container Apps environment and app | TLS ingress, one warm replica, maximum two; immutable image digest; health probes; 600-second shutdown and scale-down windows |
| Azure Container Registry Basic | Private image repository; admin credential disabled; runtime `AcrPull` |
| Runtime user-assigned managed identity | Pull image, read Key Vault credential, read/write this job container |
| Key Vault | RBAC, purge protection, OBO credential reference; no secret values in Terraform |
| Storage account and `mcp-jobs` container | Private blobs, Entra authorization, shared keys disabled, one-day lifecycle cleanup |
| Log Analytics | Application/system logs and Key Vault audit; 30-day retention, 1 GB/day quota |

The Blob endpoint is network-reachable but denies anonymous requests. A private blob container is not a private network endpoint. Organizations requiring private networking should add a VNet and private endpoints before production use.

The application performs issuer, audience, expiry, scope and authorized-client checks. Its public metadata routes support OAuth discovery. Azure managed identity is used only for Azure resources. Fabric calls carry a newly acquired delegated token; the incoming Company Brain token is never forwarded to Fabric. The user's existing Fabric permissions still apply.

Job results are scoped to the authenticated tenant/user, expire in the application after one hour by default, and are removed by storage lifecycle processing after one day. Application tokens remain in process memory. The app uses renewable Blob leases so results can be polled through either replica. Graceful shutdown stops new jobs and drains active work within a bounded deadline; forced termination or an expired lease returns an explicit failure. Query execution defaults to 480 seconds and is capped at 500 seconds. Transient lease/result-storage retries are bounded; they do not replay a Fabric query.

The 600-second Container Apps termination grace period leaves time for the HTTP server and active jobs to drain. Scaling uses a 600-second cooldown to reduce interruption of background queries.

## Prerequisites

- Terraform 1.14 or newer; this root pins AzureRM 5.13.0.
- Python 3.12 or newer, Azure CLI and Git on the deployment workstation.
- An Azure subscription, the intended Entra tenant, and permission to create resources and role assignments in the new resource group.
- Permission to create Entra app registrations and service principals; tenant policy must allow the delegated consent described below, or an administrator must review the narrowly scoped consent request.
- Published Fabric ontology and data agent, and a user with access to their workspace/data. Provision these with the separate Fabric deployment workflow.
- Resource providers `Microsoft.App`, `Microsoft.ContainerRegistry`, `Microsoft.ManagedIdentity`, `Microsoft.KeyVault`, `Microsoft.Storage` and `Microsoft.OperationalInsights` registered in the subscription. This Terraform root does not register providers automatically.

Use an isolated resource group. Local state and deployment journals belong under ignored `.local/azure/` or a private directory outside the repository. Never store them in source control. This example uses a local Terraform backend for a single operator; a team should migrate the state to a separate, access-controlled Azure Blob backend with locking and Entra authentication before concurrent deployments.

## Deploy in reviewable stages

From the repository root, copy `infra/azure/terraform.tfvars.json.example` to `.local/azure/foundation.tfvars.json`. Replace every example identifier. `operator_object_id` is the object ID of the deployment operator, not an application client ID. The operator receives `Key Vault Secrets Officer` only on the new vault.

Supply the actual Fabric workspace, ontology, agent and Snowflake landing lakehouse IDs. Terraform builds `ARVELIS_CONFIG_JSON` from these typed inputs, so customer deployments cannot inherit the repository's bundled demo identity. `demo_provenance_enabled` defaults to `false`. Enable it only when deploying the explicitly synthetic Arvelis reference dataset; the generated notice profile is bound to the current tenant/workspace/agent/landing IDs. This flag describes data provenance, not operational readiness.

First select the intended Azure subscription and sign in with the deployment account. The helper checks the active tenant and subscription before every deployment operation; it never changes them automatically.

```sh
python3 scripts/deploy_remote_mcp.py --workdir .local/azure plan \
  --phase foundation --config .local/azure/foundation.tfvars.json
```

Review `.local/azure/foundation-review.json` and the saved Terraform plan. The helper refuses deletion/replacement, a different resource group, or secret values in Terraform. Apply that exact plan:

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

Backend and Claude secrets are captured privately and placed in Key Vault, outside Terraform. A failed vault write retains a private pending file so a retry does not create a second credential. Initial credentials expire after 180 days. Schedule rotation before that date; update the backend Key Vault secret with a new Entra credential, validate OBO, then retire the old credential. Claude's OAuth credential must also be updated in its connector when rotated. Never paste a secret into `.tfvars`, command-line arguments, logs or issue reports.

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
  --destination .local/azure/claude-credential-handoff.txt
```

Paste that file's contents into Claude's OAuth client secret field through a trusted local interface, then delete the handoff file. The helper never prints the secret. Sign into the intended Entra tenant and review the delegated consent screen. The connector URL and OAuth protected-resource metadata must match exactly, including `/mcp`.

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

```sh
python3 -m unittest discover -s tests -p test_deploy_remote_mcp.py -v
terraform -chdir=infra/azure init -backend=false
terraform -chdir=infra/azure validate
terraform -chdir=infra/azure test
```

Terraform tests use a mocked provider and create no cloud resources. They verify private Entra-only storage, purge-protected vault, disabled registry admin access, TLS ingress, scaling and secret references. Helper tests cover plan safety, credential redaction/resumption, registration boundaries, full resource scopes and combined consent.

Service wiring tests also verify actual-ID configuration, explicit demo provenance, bounded query timeout, shutdown/cooldown windows, disabled-by-default OIDC, and exact repository/environment trust with resource-scoped roles.

Do not run `terraform destroy` as a routine rollback. The service, storage account and vault have destruction protection. Roll back by deploying a previously verified image digest through a fresh service plan; retain the same identities and storage. Application logs should contain operation IDs and status, never prompts, business results or bearer tokens. Monitor failed authentication, readiness failures, job interruption rate and the workspace daily ingestion quota.

## Primary references

- [Container Apps MCP hosting](https://learn.microsoft.com/en-us/azure/container-apps/mcp-overview), [ingress limits](https://learn.microsoft.com/en-us/azure/container-apps/ingress-overview), [Key Vault secret references](https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets)
- [Secure MCP with Entra and canonical resource URLs](https://learn.microsoft.com/en-us/entra/agent-id/secure-mcp-server-with-entra-id), [OAuth on-behalf-of and combined consent](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-on-behalf-of-flow)
- [Fabric data-agent MCP](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-mcp-server), [Fabric IQ delegated scopes](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/fabric-iq)
- [Claude connector authentication](https://claude.com/docs/connectors/building/authentication), [custom connector setup](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp)
