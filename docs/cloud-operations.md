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

No automated alert rules, notification action groups, cost budget, or recurring
source refresh are deployed by this reference. Configure and exercise approved
alerts before relying on unattended operation. Review authentication failures,
readiness failures, query interruption, source freshness, and Azure/Fabric costs.
Log Analytics has 30-day retention and a daily ingestion quota; that quota is
not a total-service spending cap.

## Protect state and credentials

The example uses local Terraform state for one operator. Keep state, backups,
saved plans, and deployment variables private, with recoverable protected
backups. Azure provider state can contain storage keys and connection strings
even when shared-key access is disabled. Before concurrent operation, migrate
to a separately secured remote backend with locking and Entra authentication.
The optional GitHub deployment identity remains disabled unless deliberately
enabled through the protected-environment workflow.

Backend and Claude OAuth credentials initially expire after 180 days. Record
actual expiration dates privately and rotate before expiry through the reviewed
ARM secret-bootstrap path. Validate delegated Fabric access, update Claude's
credential, and then retire the old credential. Delete temporary credential
handoffs after transfer. Never place credential values in commands, logs,
Terraform inputs, Git, or release attachments.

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
