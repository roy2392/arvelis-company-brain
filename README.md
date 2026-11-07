<p align="center">
  <img src="docs/assets/arvelis-mark.svg" width="88" height="88" alt="Arvelis Company Brain project mark" />
</p>

<h1 align="center">Arvelis Company Brain</h1>

<p align="center">
  Connect customer context, engineering work, and commercial signals through Microsoft Fabric.
</p>

<p align="center">
  <a href="https://github.com/roy2392/arvelis-company-brain/actions/workflows/validate.yml"><img src="https://github.com/roy2392/arvelis-company-brain/actions/workflows/validate.yml/badge.svg?branch=codex%2Fcompany-brain-foundation" alt="Project validation" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT license" /></a>
  <a href="https://github.com/roy2392/arvelis-company-brain/releases"><img src="https://img.shields.io/github/v/release/roy2392/arvelis-company-brain?include_prereleases&amp;label=release" alt="Latest GitHub release" /></a>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&amp;logoColor=white" alt="Python 3.12" />
</p>

<p align="center">
  <a href="docs/architecture.md">Architecture</a> ·
  <a href="infra/README.md">Deployment</a> ·
  <a href="docs/LIVE_STATUS.md">Verification</a> ·
  <a href="docs/RUNBOOK.md">Operations</a> ·
  <a href="docs/client-deep-dive/README.md">One-hour deep dive</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

Arvelis Company Brain is an independent reference solution for asking business
questions across Jira, GitHub, Snowflake, and linked customer/support records.
A Fabric IQ ontology defines the relationships and evidence rules. A published
Fabric data agent and a scoped MCP service make that context available to AI
clients while preserving source identity and provenance.

**This is not an official Microsoft product or endorsed reference architecture.**
Microsoft service icons identify the services used. The included business data
is demonstration data: Jira and Salesforce come from Era's simulated enterprise
environment; GitHub activity and Snowflake facts are authored synthetic
scenarios. See [data and trademark notices](NOTICE.md).

## What the solution demonstrates

- **One connected customer view.** Link support cases to Jira issues, features,
  PRs, commits, contracts, renewal dates, and dated health observations.
- **Answers with evidence.** Preserve exact keys, source timestamps, and
  attachment resources. Keep unknown relationships unknown.
- **Remote MCP delivery.** The selected Azure design hosts Streamable HTTP on
  Container Apps, with Entra delegated access and owner-bound query jobs.
- **Repeatable infrastructure.** Terraform and explicit Fabric publication
  workflows separate resource ownership, credentials, and versioned definitions.
- **Verifiable business semantics.** Keep ARR at contract grain, distinguish
  closed support cases from open Jira work, and label every synthetic domain.

## Delivery status

**Single-Lakehouse consolidation is in progress; consumer publication is not
accepted yet.** The existing engineering Lakehouse now exposes eleven curated
`dbo` tables, six native Snowflake mirror shortcuts under `Tables/snowflake`,
and four raw RTI shortcuts under `Files/raw`. Fresh checks matched all 287
synthetic Snowflake rows and 61 business columns through the shortcuts, alongside
the eleven engineering table checks. All ten shortcut targets were read back.

The Generation 2 ontology and combined batch-refresh definitions have been
updated. The agent draft now targets one Lakehouse, but its selected-column
serialization still needs strict verification before publication. No new
single-source consumer success is claimed. The legacy landing Lakehouse and
three standalone pipelines remain in place pending successful cutover and
explicit retirement review. **Native ontology MCP authorization still returns
HTTP 401; remaining access and client-rendering gates also remain open.**

The Azure remote MCP service and its four read-only tools have a separate,
previously verified baseline. Revision `0000017` passed a bounded native Claude
Desktop chat, generated-page and evidence-card review on 7 November. That
historical result does not establish the current consolidation's acceptance,
complete CSV-cell fidelity, browser-host support or general answer accuracy.
See [current live status](docs/LIVE_STATUS.md) and the
[one-hour engineering materials](docs/client-deep-dive/README.md).

| Capability | Evidence and current scope |
| --- | --- |
| Single-Lakehouse data surface | Eleven curated `dbo` tables plus six native-mirror shortcuts; four raw RTI Files shortcuts are excluded from the semantic selections. Source/target and shortcut-binding checks passed; consumer cutover is pending |
| Native Snowflake mirroring | Six ordinary source tables replicate into a Fabric mirrored database. The Lakehouse pointers are internal shortcuts, not a Snowflake Copy pipeline or direct Iceberg access |
| Ontology and agent | Fifteen-entity Generation 2 model; the target agent selects seventeen tables in one datasource. Definitions are updated, but the draft selection readback has not yet passed publication verification |
| Deployment and retirement | [Reviewed bootstrap/cutover workflow](docs/client-deployment.md). Target: seven foundation items plus one mirror. Four authored retirement candidates remain; generated backing items and total workspace count are handled separately |
| Historical remote MCP baseline | [Cleanup and recovery E2E](evidence/2026-11-07/cleanup-recovery-e2e/README.md): bounded revision `0000017` native success, with full CSV-cell and cross-client limitations retained |
| Latest technical rehearsal | [Recorded technical rehearsal](evidence/2026-11-07/fabric-technical-rehearsal/README.md): retained limitations and failures; it is not a new single-Lakehouse acceptance result |
| Live access checks | [Genuine expiry and client-policy denial/restoration](evidence/2026-11-07/cloud-access-boundaries/README.md) passed in their recorded scope. Distinct-user and remaining independent token checks are pending |
| Monitoring | Two portal-only rules with no notification actions; query-failure firing and resolution were observed. This does not establish paging or zero-replica incident behavior |
| Historical dual-layout deployment | Full refresh, source checks, publication and eleven-item Terraform adoption passed on 6 November. That evidence remains a dated baseline |

See [data integration choices](docs/data-integration-options.md) for the chosen
mirror-and-shortcut path, the retained legacy Copy option, and the separate roles
of official Fabric skills and Project Osmos.

The [one-hour presenter materials](docs/client-deep-dive/README.md) include a
component-by-component paper, editable document and PDF, timed demo runbook,
slide source and primary-source map. They are preparation materials with explicit
readiness gates, not evidence that the live demo has passed. They use repository
relative references and are separate from the curated implementation ZIP.

Fabric IQ and data-agent capabilities can include preview dependencies. Each
client deployment must verify tenant eligibility, region, licensing, identity
requirements, and support terms. This repository does not supply a production
SLA or turn an upstream preview into a generally available service.

## Architecture

![Arvelis Company Brain reference architecture](docs/assets/architecture.svg)

The remote service exchanges the caller's Entra token for a delegated Fabric
token. Managed identity accesses Azure infrastructure dependencies; it does not
replace the user's Fabric permissions. Short MCP calls submit and poll long
queries, with owner-bound result storage and explicit interruption handling.

The target data path is **sources → one Lakehouse → ontology bindings → data
agent and MCP**. Batch Jira/generated-GitHub ingestion lands in KQL; a notebook
normalizes eleven `dbo` Delta tables. Native Snowflake mirroring supplies six
`snowflake` table shortcuts. Four raw KQL OneLake shortcuts live under
`Files/raw`, outside the seventeen-table semantic surface. Replication, raw
OneLake availability, batch refresh and agent publication have separate clocks.
The diagram shows this target and explicitly marks the pending consumer cutover.

Read [the full architecture](docs/architecture.md) for trust boundaries,
authentication, source mappings, failure behavior, and editable diagrams.

## Get started

### Validate the repository locally

Use Python 3.12. These checks do not require cloud credentials:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m compileall -q scripts integrations
```

CI also formats and validates each Terraform root and runs mocked Snowflake
access-policy tests. Offline tests are not a substitute for live deployment,
authorization, ingestion, or business-answer checks.

### Deploy to Azure and Fabric

Start with [the infrastructure guide](infra/README.md) and the
[client deployment workflow](docs/client-deployment.md), then follow the
[current verification handoff](docs/LIVE_STATUS.md). The existing `config/demo.json`
identifies one specific demonstration environment. Do not copy those resource
IDs into a client deployment or treat them as deployment defaults.

A target environment needs an authorized Azure subscription, Entra application
permissions and consent, an eligible active Fabric capacity/workspace, and
approved source connections. Source keys, OAuth secrets, tokens, populated
variable files, Terraform state, and saved plans stay outside Git. Review the
[security policy](SECURITY.md) before connecting client data.

Azure state is sensitive: provider-computed Storage keys and connection strings
can be present even with shared-key access disabled and no application secrets
in Terraform inputs. The selected network design retains policy-disabled public
access on Key Vault/Storage and uses enforced NSP plus scoped RBAC. Its
subscription-wide network admission and live-verification requirements are
documented in [the architecture](docs/architecture.md#network-boundary-under-inherited-policy).

The [release guide](docs/RELEASING.md) defines the evidence required before a
client handoff, including a clean-target deployment, a second idempotent run,
negative authorization tests, source fidelity checks, and a real remote MCP
question. A successful container start alone does not satisfy those gates.

Client delivery uses a separately curated implementation archive with a file
manifest and checksum. Historical source records and query answers remain in
this development repository and are excluded from that archive. GitHub's
automatic tag source archives include tracked repository content and are **not**
the curated client package. Authorized seed/template inputs are supplied
separately; see [packaging and release boundaries](docs/RELEASING.md).

### Ask a combined question

Use a configured Company Brain MCP connection:

> Brief me on Ainsley Financial. Combine its open Jira issues and linked GitHub
> PRs and commits with Snowflake ARR, renewal date, and latest dated health.
> Include requested features, linked support-case status, and source references.
> Label synthetic data and distinguish recorded issue status from demo code
> activity and evidence of a released fix.

The validated scenario includes two open Jira issues tied to the same contract.
The contract's ARR must be counted once. Synthetic PRs do not prove code was
written, merged, or deployed, and a closed support case does not prove the
linked Jira issue is resolved.

The [local Claude bridge](integrations/claude-fabric-mcp/README.md) remains
available for development and historical reproduction. It is separate from the
remote deployment target.

## Repository guide

| Path | Purpose |
| --- | --- |
| [`infra/`](infra/) | Terraform for Azure hosting, Fabric ownership, and scoped Snowflake resources |
| [`config/`](config/) | Non-secret environment metadata and deployment configuration |
| [`fabric/`](fabric/) | Pipeline, ontology, and data-agent definitions |
| [`integrations/remote-mcp/`](integrations/remote-mcp/) | Authenticated remote MCP implementation |
| [`integrations/claude-fabric-mcp/`](integrations/claude-fabric-mcp/) | Local development bridge and bounded presentation correction |
| [`scripts/`](scripts/) | Provisioning, preparation, publication, ingestion, and verification |
| [`data/engineering/`](data/engineering/) | Dated, normalized Jira/CRM and synthetic GitHub Delta snapshots |
| [`data/snowflake/`](data/snowflake/) | Six synthetic scenario tables, checksums, and manifest |
| [`evidence/`](evidence/) | Dated observations, raw results, comparisons, and limitations |
| [`docs/`](docs/) | Architecture, operations, security, release, and historical handoffs |

## Operations and limits

Source refresh, identity expiry, capacity state, and monitoring need an assigned
operator. Existing source runs were manual. The synthetic GitHub generator adds
stable missing IDs and does not turn into a real GitHub connector or continuously
refresh existing records. Configure and test each client's refresh policy.

The current deployment uses private local Terraform state and manual operations.
Diagnostic logs are flowing and two scoped alert rules are enabled with no
notification actions or paging. A query-failure alert fired; resolution and a
zero-replica outage were not demonstrated. No cost budget is deployed.
Azure application credentials require rotation before their 180-day
expiry. The [cloud operator handoff](docs/cloud-operations.md), also included in
the curated package, covers these responsibilities and recovery checks.

The demo's Snowflake reader has an explicitly bounded lifetime. Terraform
preserves its original expiry rather than silently renewing access. Review the
[operations runbook](docs/RUNBOOK.md), [security review](docs/SECURITY_REVIEW.md),
and [join contract](docs/COMPANY_BRAIN_JOINS.md) before changing those boundaries.

## Contribute and release

Use [CONTRIBUTING.md](CONTRIBUTING.md) for local checks and pull-request guidance.
Report vulnerabilities privately using [SECURITY.md](SECURITY.md). See
[CHANGELOG.md](CHANGELOG.md) and [GitHub releases](https://github.com/roy2392/arvelis-company-brain/releases)
for versioned changes, and [RELEASING.md](docs/RELEASING.md) for acceptance and
packaging requirements.

## License and attribution

Original project code and documentation are available under the [MIT license](LICENSE).
Microsoft architecture icons retain their [separate terms](docs/assets/icons/NOTICE.md).
Third-party names and marks belong to their owners. Read [NOTICE.md](NOTICE.md)
for demonstration-data provenance and attribution.
