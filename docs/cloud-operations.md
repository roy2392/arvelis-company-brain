# Cloud operator handoff

This guide covers the remote MCP service and its Fabric deployment. It travels
with the curated implementation package. Deployment and a successful example
do not establish an operational SLA; complete the [release acceptance
checks](RELEASING.md#verification-before-tagging) for the intended environment.

## Assign ownership before handoff

The reference deployment is operated manually. Name a primary operator and
backup, record an escalation route, and assign responsibility for source
refresh, Fabric capacity, credentials, cost review, and incidents. Keep the
environment inventory and evidence locations in an approved private store.

Monitoring is optional and disabled during bootstrap. Enabling the Terraform
`enable_monitoring` flag after the service exists creates the two rules below.
Check the deployment receipt and Azure alert-rule read-back before claiming they
are deployed. This module creates no notification recipients, cost budget, or
recurring source refresh. Log Analytics has 30-day retention and a daily
ingestion quota; that quota is not a total-service spending cap.

## Enable and exercise operational alerts

The query-failure rule checks the existing Log Analytics workspace every five
minutes. It fires when at least one terminal failed query or upstream tool-error
event appears in that five-minute window. Its result contains only an event
timestamp and a fixed failure category; raw logs, questions, answers, tokens and
query identifiers are not included. A dedicated managed identity receives
**Log Analytics Reader on this workspace only**, keeping evaluation independent
of the last human editor without adding log access to the application runtime.

The zero-replica rule checks the app's documented `Replicas` metric every minute
and fires when its maximum is below one over five minutes. It aggregates across
revisions so a previously deactivated revision cannot create a separate alert.
This detects reported zero replicas; absent metrics, external reachability,
unhealthy-but-running replicas, and an idle Fabric capacity require separate
checks. Neither rule establishes end-to-end availability or an SLA.

`monitoring_action_group_ids` defaults to an empty set. In that configuration,
alerts are visible in Azure Monitor but **no one is paged or notified**. Operators
must inspect the portal. To enable notifications, supply only existing action
group resource IDs after separately reviewing their recipients and actions.
This deployment neither creates destinations nor authorizes external messages.

Before relying on the rules, review the plan for only the dedicated monitoring
identity, its workspace-scoped reader role, and the two alert rules. Preserve
the existing runtime, identity, network and Fabric access boundaries. Execute
the exact failure query against retained failure/success windows and confirm
the returned columns are bounded. Read back the deployed metric criterion and
current platform metric. Exercise alert firing and resolution in an approved
isolated validation window; a successful query preview or mocked Terraform test
does not prove a live alert transition. Do not stop the service or pause shared
capacity solely to manufacture a production alarm.

For a fired query alert, inspect safe upstream stage/status diagnostics, current
Fabric capacity state, source availability and credential expiry. A paused
capacity can leave `/healthz` and storage `/readyz` healthy while business queries
fail. Check the capacity's activity log and pause owner before resuming it;
resumption restores billing and must respect the approved operating schedule.
Maintain explicit ownership of source freshness, cost review and incident
response even when these alert rules are enabled.

References: [Azure Monitor log alerts](https://learn.microsoft.com/en-us/azure/azure-monitor/alerts/alerts-create-log-alert-rule)
and [Container Apps metric definitions](https://learn.microsoft.com/en-us/azure/azure-monitor/reference/supported-metrics/microsoft-app-containerapps-metrics).

## Protect state and credentials

The example uses local Terraform state for one operator. Keep state, backups,
saved plans, and deployment variables private, with recoverable protected
backups. Azure provider state can contain storage keys and connection strings
even when shared-key access is disabled. Before concurrent operation, migrate
to a separately secured remote backend with locking and Entra authentication.
The optional GitHub deployment identity remains disabled unless deliberately
enabled through the protected-environment workflow.

Backend and Claude OAuth credentials initially expire after 180 days. Record
actual expiration dates privately and use the [manual rotation procedure](credential-rotation.md)
before expiry. Bootstrap registration deliberately preserves stored credentials;
rerunning it is not rotation. Stage a new vault version, establish consumer
adoption and delegated access, then retire only the recorded old Entra key.
Claude's saved credential needs a separate operator update. Delete temporary
parameter/handoff files after recovery closure. Never place values in commands,
logs, Terraform inputs, Git, or release attachments. This rotation procedure has
not been exercised live for the current deployment.

The Snowflake reader has a separate bounded lifetime. Routine Terraform applies
preserve its expiry; they do not renew access. Review any renewal separately.
Use the [Azure credential instructions](../infra/azure/README.md) and
[Snowflake access guidance](../infra/README.md) for the supported mechanisms.

## Preserve the network and identity boundaries

Key Vault and Storage keep public network access disabled and their Network
Security Perimeter associations Enforced. The perimeter admits managed identity
traffic from the selected subscription, while resource-scoped RBAC controls
which identity can access each resource. This is not a single-identity network
allowlist or a private-endpoint deployment.

Log Analytics remains in Transition/Learning mode, with authenticated public
ingestion/query access. Verify both allowed and denied perimeter events and
continued log delivery after a change. Do not create an operator-IP exception,
enable public vault/storage access, or bypass inherited policy to recover a
failed deployment. Investigate the network and RBAC denial separately.

The MCP endpoint requires delegated Entra authentication. Fabric still evaluates
the caller's own data rights. Keep the accepted tenant, client applications,
scope, and configured Fabric targets narrow; use the documented negative tests
to verify these boundaries. Tool discovery alone does not prove data access.

## Roll out and recover safely

Build from a reviewed committed revision and retain its immutable image digest
with the matching configuration. Review a fresh Terraform plan before applying
it. Stop on unexpected resources, replacement, deletion, or expanded access.
After rollout, verify readiness, authenticated tools, a completed query, and
source-grounded business facts. Check that the next plan is genuinely unchanged,
including computed outputs; exit code 2 is not a no-change result.

Exercise revision changes and rollback before accepting a production handoff.
Rollback deploys a previously verified image and compatible configuration while
retaining identities and job storage. It does not use `terraform destroy`, undo
source writes, reverse grants, or repair incompatible data-schema changes.

During interruption, poll the existing query ID for its terminal result before
resubmitting work. The service drains queries within a bounded deadline and
reports interrupted jobs explicitly; it does not silently replay a Fabric
query. Results expire after one hour by default, with later storage lifecycle
cleanup. Keep required business evidence in a separately approved store.

## Keep the answer tied to fresh sources

Run the [Fabric refresh and verification workflow](client-deployment.md) using
approved connection authentication or secure runtime-secret injection. Preserve
job receipts, source/target comparisons, physical-schema checks, provenance, and
unmatched-reference counts. Do not treat a successful pipeline status as proof
that every row or relationship is correct.

The bundled profile uses simulated records, generated GitHub activity, and
dated CRM inputs. It supplies no live GitHub or CRM connector. Adapt production
inputs and their verification contract deliberately. After source, ontology,
agent, or service changes, test an ordinary combined question and review its
facts and citations. Retain raw answers privately and publish only reviewed
operational summaries without records or credentials.
