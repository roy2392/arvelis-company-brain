# Arvelis Company Brain

A Microsoft Fabric demonstration that links customer accounts and support cases to Jira work, synthetic GitHub activity, and synthetic Snowflake contract, renewal, health, and feature data. A Fabric IQ ontology supplies the relationships and evidence rules; a published Fabric data agent exposes grounded questions through a scoped Claude Desktop MCP bridge.

This is the **November 2026 Arvelis project**, consolidated from the Jira/Eventhouse and Snowflake work. It is separate from the earlier September Company Brain prototype.

## Status and evidence

Read [the current integration handoff](docs/LIVE_STATUS.md) for the latest run and remaining work. Historical evidence is dated and retained under [`evidence/`](evidence/); those files do not assert that a service is running now.

The verified November 1 snapshot contains 17,973 Jira issues, 7,015 customer accounts, 15,000 support cases, 21 synthetic repositories, 17,973 synthetic pull requests, and 35,946 synthetic commits. There are 888 exact support-case-to-Jira links. On November 6, the Snowflake pipeline copied all **287 labeled synthetic rows across six tables** into Fabric. Independent checks matched complete source/target contents, verified all 61 stored column types, and resolved customer, Jira and feature references. See [the live data proof](evidence/2026-11-06/snowflake-fabric-verification.json).

The ontology and data agent are published with six new entities and eight relationships, preserving the original nine entities. Persistent instructions reconcile Jira and Snowflake by exact keys. The Company Brain MCP bridge now matches attachment names to actual returned resources and supplies a complete, explicitly scoped synthetic-data notice. Three ordinary questions across Ainsley Financial and Fieldcrest Technologies pass delivered-response checks and separate ten-field business reviews, without prompt-level join guidance. Raw service responses and original automatic-table results are preserved. See [the current end-to-end delivery evidence](evidence/2026-11-06/response-presentation-e2e/README.md), [bridge behavior](integrations/claude-fabric-mcp/README.md) and [the join runbook](docs/COMPANY_BRAIN_JOINS.md).

**All business data is demonstration data.** Jira and Salesforce records originate from Era's simulated enterprise environment. GitHub activity and Snowflake business facts are generated scenarios. A synthetic PR does not prove a production fix; seeded health scores do not predict churn. See [provenance](NOTICE.md).

## Architecture

```mermaid
flowchart LR
  Jira[Era Jira REST] --> JP[Fabric Copy pipeline]
  JP --> EH[TeamBrainEvents Eventhouse]
  EH --> GH[Synthetic GitHub generator]
  GH --> EH
  EH --> ENG[ArvelisEngineeringData lakehouse]
  CRM[Era Salesforce snapshot] --> ENG
  SF[Snowflake: six synthetic business tables] --> SP[Snowflake Copy pipeline]
  SP --> LAND[ArvelisSnowflakeLanding lakehouse]
  ENG --> ONT[Fabric IQ ontology]
  LAND --> ONT
  ONT --> AGENT[Fabric data agent]
  ONT --> MCP[Scoped local MCP bridge]
  AGENT --> MCP
  MCP --> CLAUDE[Claude Desktop]
```

The diagram shows the deployed integration. Runs are manual and the engineering layer is a dated snapshot. Terraform infrastructure and the verified Fabric and Snowflake adoptions are documented in [`infra/`](infra/).

## Repository map

| Directory | Purpose |
| --- | --- |
| `infra/` | Terraform resources, variables, provider locks and import guidance |
| `config/demo.json` | Non-secret IDs and endpoints for the existing demo |
| `fabric/` | Ontology, data-agent and pipeline definitions |
| `data/engineering/` | Eleven normalized Delta snapshot tables and manifest |
| `data/snowflake/` | Six synthetic CSV tables, checksums and manifest |
| `sql/` | Snowflake setup/analysis and synthetic GitHub KQL |
| `scripts/` | Preparation, upload, verification and integration utilities |
| `integrations/claude-fabric-mcp/` | Read-only stdio-to-Fabric MCP bridge |
| `evidence/` | Date-stamped verification artifacts |
| `docs/` | Runbooks, architecture details and historical findings |

The [artifact inventory](docs/ARTIFACT_INVENTORY.md) explains the consolidation and excluded local session material.

## Local setup and offline validation

Use Python 3.12. No cloud credentials are required for these tests.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

Tests verify the scenario's counts, checksums, provenance, keys and relationships; the engineering snapshot's joins; safe pipeline scope and stored column types; ontology preservation and deployment gates; combined-answer evaluation; Jira pagination and secure parameter handling; and the MCP bridge's background-query behavior. CI also formats and validates Terraform and tests the reader's access policy with a mocked provider.

Rebuild the deterministic Snowflake scenario into ignored working files:

```sh
.venv/bin/python scripts/prepare_snowflake_demo.py --output work/generated-snowflake
```

The generated SQL uses insert-only MERGE statements. Terraform defines the Snowflake table schemas; adopting the existing source requires an authorized deployment identity. The seed step manages the demonstration contents. Do not run the SQL against unrelated schemas.

## Cloud configuration

The committed resource IDs refer to the existing demo. For another environment, copy `config/demo.json` to an ignored local path, change the resource IDs, and set `ARVELIS_CONFIG` to that absolute path. `FABRIC_TENANT_ID` and `FABRIC_WORKSPACE_ID` override the configured identity scope. Scripts read environment variables directly; `.env.example` is a reference, not an automatically loaded credential store.

Sign in with the authorized Microsoft identity:

```sh
az login --tenant 6727d7bc-8242-4a79-84c9-3822e01d2d4b --allow-no-subscriptions
```

Azure CLI owns its token cache. The Python tools acquire short-lived tokens in memory. Snowflake private keys, passwords, Terraform state and local variable files stay outside Git. Use the Terraform runbook before adopting existing resources: the repository is not an instruction to recreate or destroy the shared workspace or capacity.

The Jira template requires an existing Fabric REST connection and an `EraAccessToken` SecureString supplied at runtime. The repository deliberately stores no default token. Its Copy activity uses secure input/output logging. See [the operations runbook](docs/RUNBOOK.md).

## Ask through Claude

Follow [the Claude MCP setup](integrations/claude-fabric-mcp/README.md). Useful questions include:

- Which open Jira issues are explicitly linked to Ainsley Financial's support cases? Count distinct issues, PRs and commits.
- Which customers have linked open Jira work, and which support cases are still open?
- What evidence is missing to establish PR merge readiness?
- Which approaching renewals intersect with open support cases and requested features, and which inputs are synthetic assumptions?

The bridge exposes only the discovered read-only ontology and data-agent tools. Long ontology requests return an in-memory query ID and are retrieved through a polling helper.

## Boundaries

The engineering layer is a snapshot, not continuous synchronization. The GitHub generator adds stable missing IDs and does not refresh existing records when Jira status changes. Its manual runs must not overlap. Unmatched CRM-to-Jira references remain unknown rather than being fabricated. The original analysis found 25 of 27 customer-linked open Jira issues had already-closed support cases; Jira status alone is insufficient to rank customer risk.
