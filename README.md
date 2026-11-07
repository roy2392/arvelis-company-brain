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

The Azure service is deployed. Claude has connected to its HTTPS endpoint with
OAuth and lists its four read-only tools. The isolated Fabric environment has
completed ingestion, independent data checks, publication and Terraform adoption.
On 7 November, revision `0000017` deployed the cleanup, checkpoint and evidence
transport fixes, passed service/storage health and reached a no-change Terraform
plan. Source `180535d` passed both CI jobs, with 375 Python and 19 Node tests.
A fresh native Claude Desktop question passed bounded chat and generated-page
review against fresh projections from 13 landed OneLake tables. The evidence
view displayed two CSV cards and 40 checked field labels, without a corrective
prompt, host Retry or artifact Refresh. The review retains one minor wording
caveat about unavailable assignee information. Complete CSV-cell fidelity was
not verified, and a separate Edge readback still failed to display the cards.
These observations do not establish current upstream Snowflake equality or
general answer accuracy. **Delegated ontology, remaining live access checks,
cross-client rendering and overall release acceptance remain incomplete.**
Both temporary ontology diagnostics are off. Earlier failures and guided
corrections remain recorded. See [the live handoff](docs/LIVE_STATUS.md) for
the exact checks and remaining client-delivery requirements, and the
[19-page paper, timed runbook and 15-slide source](docs/client-deep-dive/README.md)
for the prepared one-hour session.

| Capability | Evidence and current scope |
| --- | --- |
| Snowflake ingestion | [287 rows, six tables, 61 stored column types](evidence/2026-11-06/snowflake-fabric-verification.json), independently matched source to Fabric on 6 November 2026 |
| Fabric/Snowflake adoption | [Terraform handoff](infra/README.md), preserving the shared workspace, capacity, and source data |
| Ordinary combined questions | [Three local-bridge cases](evidence/2026-11-06/response-presentation-e2e/README.md), with presentation checks and separate bounded business-field review |
| Claude Desktop baseline | [Saved connection and activation evidence](evidence/2026-11-06/response-presentation-e2e/client-configuration.json); a historical local deployment |
| Remote MCP | [Cleanup and recovery E2E](evidence/2026-11-07/cleanup-recovery-e2e/README.md): revision `0000017` native chat, generated page and visible evidence previews passed bounded review. Full CSV-cell and cross-client rendering acceptance remain open; delegated ontology initialization still returns HTTP 401 |
| Live access checks | [Genuine expiry and client-policy denial/restoration passed](evidence/2026-11-07/cloud-access-boundaries/README.md); revision `0000013` restores the original configuration. Distinct-user and remaining independent token checks are pending |
| Monitoring | Two enabled portal-only rules, with no notification actions. Query-failure firing and resolution observed; zero-replica incident behavior and notification delivery remain unverified |
| Distinct-user access | [Runnable validator](docs/access-validation.md) prepared; a second user has not yet been provided and the distinct-user check has not run |
| Isolated Fabric deployment | Full refresh, independent checks for 11 engineering and six Snowflake tables, publication, and eleven-item Terraform adoption passed on 6 November |

See [data integration choices](docs/data-integration-options.md) for the current
Copy pipeline, Snowflake mirroring/shortcut alternatives, and the separate roles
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

The data plane uses Fabric pipelines, Eventhouse, and two lakehouses. The
ontology and data agent connect engineering/customer context to the six
Snowflake business tables. The engineering layer remains a dated demonstration
snapshot unless the client configures and verifies a refresh path.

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
