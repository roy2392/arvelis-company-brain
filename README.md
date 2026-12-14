<p align="center">
  <img src="docs/assets/arvelis-mark.svg" width="88" height="88" alt="Arvelis Company Brain project mark" />
</p>

<h1 align="center">Arvelis Company Brain</h1>

<p align="center">
  Connect customer context, engineering work, and commercial signals through Microsoft Fabric IQ.
</p>

<p align="center">
  <a href="https://github.com/roy2392/arvelis-company-brain/actions/workflows/validate.yml"><img src="https://github.com/roy2392/arvelis-company-brain/actions/workflows/validate.yml/badge.svg?branch=codex%2Fcompany-brain-foundation" alt="Project validation" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT license" /></a>
  <a href="https://github.com/roy2392/arvelis-company-brain/releases"><img src="https://img.shields.io/github/v/release/roy2392/arvelis-company-brain?include_prereleases&amp;label=release" alt="Latest GitHub release" /></a>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&amp;logoColor=white" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/Microsoft%20Fabric-IQ%20%2B%20MCP-117865" alt="Microsoft Fabric IQ and MCP" />
</p>

<p align="center">
  <a href="docs/architecture.md">Architecture</a> ·
  <a href="infra/README.md">Deployment</a> ·
  <a href="integrations/claude-fabric-mcp/README.md">Connect Claude</a> ·
  <a href="docs/LIVE_STATUS.md">Verification</a> ·
  <a href="docs/RUNBOOK.md">Operations</a> ·
  <a href="docs/client-deep-dive/README.md">One-hour deep dive</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

Arvelis Company Brain is an independent reference solution for asking business
questions across Jira, GitHub, Snowflake, and linked customer/support records.
The engineering reference uses **one consumer Lakehouse**. A Fabric IQ ontology defines the
entities, relationships, and evidence rules. A published Fabric data agent
answers questions over that model. AI clients such as Claude reach it only
through Microsoft's **Fabric IQ MCP endpoints**, signed in as the user. No
separate hosted service is part of the solution.

**This is not an official Microsoft product or endorsed reference architecture.**
Microsoft service icons identify the services used. The included business data
is demonstration data: Jira and Salesforce come from Era's simulated enterprise
environment; GitHub activity and Snowflake facts are authored synthetic
scenarios. See [data and trademark notices](NOTICE.md).

**Nuvei renewal pilot · 14 December 2026.** A separate draft Fabric Data Agent
answered the renewal question in Arvelis using ontology context and SQL over
synthetic data. See the [pilot architecture and draw.io comparison](docs/nuvei-stage8/architecture.md)
for the query path, the seven source mappings and the remaining identity checks.

## What the solution demonstrates

- **One connected customer view.** Link support cases to Jira issues, features,
  PRs, commits, contracts, renewal dates, and dated health observations.
- **One Lakehouse, no copies of Snowflake.** Native Fabric mirroring replicates
  six Snowflake tables into OneLake; table shortcuts expose them next to the
  eleven curated engineering tables.
- **Answers with evidence.** Preserve exact keys, source timestamps, and
  attachment resources. Keep unknown relationships unknown.
- **Fabric IQ MCP delivery.** Claude calls Microsoft-hosted Streamable HTTP MCP
  endpoints for the data agent and ontology with the user's own Entra token.
- **Repeatable infrastructure.** Terraform and explicit Fabric publication
  workflows separate resource ownership, credentials, and versioned definitions.
- **Verifiable business semantics.** Keep ARR at contract grain, distinguish
  closed support cases from open Jira work, and label every synthetic domain.

## Delivery status

**Verified end to end on 7 November 2026.** In the single-Lakehouse workspace,
Claude asked combined questions through the Fabric IQ data-agent MCP endpoint
and got answers that join Snowflake contracts and retention signals, Jira
issues, product features, and support cases, with a CSV evidence attachment
and synthetic-data labels. See the
[Fabric IQ MCP end-to-end record](evidence/2026-11-07/fabric-iq-mcp-e2e/README.md).

| Capability | Status on 7 November 2026 |
| --- | --- |
| Single-Lakehouse data surface | Eleven curated `dbo` tables plus six native-mirror shortcuts under `Tables/snowflake`; four raw RTI shortcuts under `Files/raw` are outside the semantic selections. 287 Snowflake rows and 61 business columns matched through the shortcuts |
| Ontology and data agent | Fifteen-entity Generation 2 ontology bound to the one Lakehouse. The agent is published with one datasource and seventeen schema-qualified tables; strict binding readback passed |
| Claude via Fabric IQ MCP | Data-agent endpoint: combined Jira + Snowflake + CRM answers in about 60–70 seconds through the [Claude bridge](integrations/claude-fabric-mcp/README.md). Ontology endpoint: `list_ontology_entities` works; `ask_ontology` returns an empty response (open, Fabric preview) |
| Deployment and ownership | [Reviewed bootstrap/cutover workflow](docs/client-deployment.md); Terraform tracks the mirror and ten shortcuts. The legacy landing Lakehouse and three standalone pipelines remain until retirement review |
| Monitoring and refresh | Batch refresh is run by an operator; mirroring replicates continuously. No paging or SLA is configured |

Fabric IQ and data-agent capabilities can include preview dependencies. Each
client deployment must verify tenant eligibility, region, licensing, identity
requirements, and support terms. This repository does not supply a production
SLA or turn an upstream preview into a generally available service.

## Architecture

The diagram below covers the published engineering reference. The
[Nuvei pilot diagram](docs/nuvei-stage8/architecture.svg) shows the separate
Fabric chat and local gateway tests.

![Arvelis Company Brain reference architecture](docs/assets/architecture.svg)

The data path is **sources → one Lakehouse → ontology bindings → data agent →
Fabric IQ MCP → Claude**. Batch Jira and generated-GitHub ingestion lands in
KQL; a notebook normalizes eleven `dbo` Delta tables. Native Snowflake
mirroring supplies six `snowflake` table shortcuts. Four raw KQL OneLake
shortcuts live under `Files/raw`, outside the seventeen-table semantic surface.

On the consumer side, a small local bridge gives Claude Desktop or Claude Code a
stdio MCP server. For each call it gets a fresh Fabric token for the signed-in
user from Azure CLI, then forwards an allowlisted set of read-only tools to the
Fabric IQ MCP endpoints. Fabric enforces the user's own workspace and item
permissions. Nothing is hosted outside Microsoft Fabric.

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

### Deploy to Fabric and Snowflake

Start with [the infrastructure guide](infra/README.md) and the
[client deployment workflow](docs/client-deployment.md), then follow the
[current verification handoff](docs/LIVE_STATUS.md). The existing `config/demo.json`
identifies one specific demonstration environment. Do not copy those resource
IDs into a client deployment or treat them as deployment defaults.

A target environment needs an eligible active Fabric capacity and workspace,
Fabric IQ enabled for the tenant, and approved source connections. Source keys,
tokens, populated variable files, Terraform state, and saved plans stay outside
Git. Review the [security policy](SECURITY.md) before connecting client data.

### Connect Claude

Sign in with `az login --tenant <tenant-id>`, then register the two bridge
entries from [the Claude bridge guide](integrations/claude-fabric-mcp/README.md)
in Claude Desktop (or with `claude mcp add` in Claude Code). Point
`ARVELIS_CONFIG` at a JSON file with the target `tenant_id`, `workspace_id`,
`ontology_id`, `agent_id`, and the published `agent_tool_name`. Fully quit and
reopen Claude Desktop after changing its configuration.

### Ask a combined question

> Which customers with an upcoming renewal have open Jira issues that are
> blocked or in progress, and what product features and contract ARR are tied
> to them? Use the Snowflake contracts and retention signals together with Jira
> and the support cases.

The answer lists each account with its contract ARR and renewal date, the
retention signal, the Jira key and status, the requested feature, and the
linked support case, followed by a CSV attachment and synthetic-data notice.
ARR is counted once per contract. Synthetic PRs do not prove code was written,
merged, or deployed, and a closed support case does not prove the linked Jira
issue is resolved.

## Repository guide

| Path | Purpose |
| --- | --- |
| [`infra/`](infra/) | Terraform for Fabric item ownership, shortcuts, the mirror, and scoped Snowflake resources |
| [`config/`](config/) | Non-secret environment metadata and deployment configuration |
| [`fabric/`](fabric/) | Pipeline, ontology, and data-agent definitions |
| [`integrations/claude-fabric-mcp/`](integrations/claude-fabric-mcp/) | Claude bridge to the Fabric IQ MCP endpoints, with bounded presentation fixes |
| [`scripts/`](scripts/) | Provisioning, preparation, publication, cutover, ingestion, and verification |
| [`data/engineering/`](data/engineering/) | Dated, normalized Jira/CRM and synthetic GitHub Delta snapshots |
| [`data/snowflake/`](data/snowflake/) | Six synthetic scenario tables, checksums, and manifest |
| [`evidence/`](evidence/) | Dated observations, raw results, comparisons, and limitations |
| [`docs/`](docs/) | Architecture, operations, security, release, and historical handoffs |

## Operations and limits

Source refresh, Snowflake reader expiry, capacity state, and Fabric preview
behavior need an assigned operator. Batch refresh runs were manual; Snowflake
mirroring replicates continuously and consumes Snowflake compute. The synthetic
GitHub generator adds stable missing IDs and is not a real GitHub connector.
Configure and test each client's refresh policy.

The bridge relies on the user's Azure CLI sign-in. When that session expires,
tools fail with a sign-in message until the user runs `az login` again. Fabric
permissions on the workspace, ontology, and data agent decide what each user can
read.

The demo's Snowflake reader has an explicitly bounded lifetime. Terraform
preserves its original expiry rather than silently renewing access. Review the
[operations runbook](docs/RUNBOOK.md), [security review](docs/SECURITY_REVIEW.md),
and [join contract](docs/COMPANY_BRAIN_JOINS.md) before changing those boundaries.

## Contribute and release

Use [CONTRIBUTING.md](CONTRIBUTING.md) for local checks and pull-request guidance.
Report vulnerabilities privately using [SECURITY.md](SECURITY.md). See
[CHANGELOG.md](CHANGELOG.md) and [GitHub releases](https://github.com/roy2392/arvelis-company-brain/releases)
for versioned changes, and [RELEASING.md](docs/RELEASING.md) for acceptance and
packaging requirements. Client delivery uses a separately curated archive with a
file manifest and checksum; GitHub's automatic source archives are not that
package.

## License and attribution

Original project code and documentation are available under the [MIT license](LICENSE).
Microsoft architecture icons retain their [separate terms](docs/assets/icons/NOTICE.md).
Third-party names and marks belong to their owners. Read [NOTICE.md](NOTICE.md)
for demonstration-data provenance and attribution.
