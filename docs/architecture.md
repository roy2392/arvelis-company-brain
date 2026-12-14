# Architecture

## Nuvei renewal pilot in Arvelis

On 14 December 2026 we verified two paths over a separate synthetic Lakehouse.
Only the first runs directly in Fabric chat.

| Entry point | How a renewal answer is produced | What was verified |
| --- | --- | --- |
| Fabric **Test data agent** | Draft `NuveiRenewalAgent` uses `NuveiBrainPilotOntology` as context and generates SQL against `NuveiBrainPilotData`. | Two simulated portfolios, executed SQL, returned rows and ontology citations. |
| Local MCP gateway | The client handles a Foundry tool call. The gateway checks the dated Eventhouse scope, validates the ontology and reads pinned OneLake files. | Synthetic decisions and evidence checks. No deployed API Management gateway or delegated external reads. |

The Eventhouse index does **not** filter the native chat query. A simulated owner
in SQL cannot establish who signed in. Neither path requires a materialized
sales graph. The existing engineering deployment remains separate.

See the [pilot diagram and metadata comparison](nuvei-stage8/architecture.md)
and [operator checks](nuvei-stage8/README.md). The remaining sections describe
the engineering reference and its original deployment.

## Published engineering reference

Arvelis Company Brain connects customer context, engineering work, and commercial
signals through Microsoft Fabric. All curated and mirrored data sits in one
Lakehouse. A Fabric IQ ontology and a published data agent sit on top of it.
AI clients reach them only through Microsoft-hosted **Fabric IQ MCP endpoints**,
as the signed-in user. Source systems and Fabric keep their records; nothing is
hosted or stored outside Fabric.

**Status — 7 November 2026:** the single-Lakehouse cutover is complete. The
ontology and combined refresh point at the one Lakehouse, and the agent is
published with seventeen tables; strict binding readback passed. Claude answered
combined Jira + Snowflake + CRM questions through the data-agent MCP endpoint
([record](../evidence/2026-11-07/fabric-iq-mcp-e2e/README.md)). The native
`ask_ontology` tool still returns an empty response; ontology metadata tools
work. Four legacy authored items await retirement review. See
[LIVE_STATUS.md](LIVE_STATUS.md). This is a reference deployment, not a
production-readiness claim.

![Arvelis Company Brain reference architecture](assets/architecture.svg)

[SVG](assets/architecture.svg) · [PNG](assets/architecture.png) ·
[PDF](assets/architecture.pdf) ·
[Editable builder canvas](assets/architecture.builder.json)

## How a question becomes an answer

1. The user signs in once with Azure CLI (`az login --tenant <tenant>`) for the
   Fabric tenant. No application registration, client secret or consent grant
   is part of this solution.
2. Claude Desktop or Claude Code starts the
   [Claude bridge](../integrations/claude-fabric-mcp/README.md) as a local stdio
   MCP server. It exposes only an allowlist of read-only tools: the published
   data-agent tool, `ask_ontology`, `list_ontology_entities` and
   `list_ontology_rules`.
3. For each call the bridge asks Azure CLI for a fresh Fabric access token for
   the signed-in user and keeps it in memory only.
4. The bridge calls Microsoft's Fabric IQ MCP endpoints over Streamable HTTP:
   `…/v1/mcp/workspaces/{workspace}/dataagents/{agent}/agent` for the data
   agent and `…/v1/mcp/dataPlane/workspaces/{workspace}/items/{ontology}/ontologyEndpoint`
   for the ontology. Redirects are refused.
5. Fabric checks the user's own permissions on the workspace and items. The data
   agent uses the ontology as context, queries the one Lakehouse, and returns a
   source-backed answer with a CSV resource.
6. The bridge applies two bounded presentation fixes (exact CSV filename
   references and the synthetic-data notice) without changing returned facts.
   Claude's final prose still needs review against the attached evidence.

`ask_ontology` can outlast Claude Desktop's tool wait, so the bridge returns a
query ID at once and Claude polls `get_ontology_query_result`. Data-agent calls
complete in one tool call (about 60–70 seconds in the 7 November checks).

```mermaid
sequenceDiagram
    actor User
    participant Claude as Claude Desktop / Code
    participant Bridge as Claude bridge (local stdio)
    participant CLI as Azure CLI / Entra ID
    participant MCP as Fabric IQ MCP endpoint
    participant Agent as Fabric data agent + ontology
    User->>Claude: Ask a business question
    Claude->>Bridge: tools/call (allowlisted tool)
    Bridge->>CLI: get-access-token for Fabric (signed-in user)
    CLI-->>Bridge: Short-lived user token
    Bridge->>MCP: HTTPS MCP request + user token
    MCP->>Agent: Run as the user
    Agent-->>MCP: Answer + CSV resource
    MCP-->>Bridge: MCP result
    Bridge-->>Claude: Answer, evidence and provenance notice
```

## Data plane

The solution has one consumer Lakehouse with two semantic schemas and a separate
raw inspection area. Reusing the engineering Lakehouse preserves its identity;
consolidation does not merge the source provenance or turn the source services
into Lakehouse-owned data.

| Path or item | Responsibility | Boundary |
| --- | --- | --- |
| Era Jira and staged CRM | Simulated issues, customer accounts and support cases | Dated demonstration snapshots; CRM is staged notebook input, not a new live connector |
| Batch pipeline and KQL database | Jira REST Copy and three generated-GitHub activities retain engineering staging data | Five inlined activities including normalization; no child pipeline calls or new streaming producer |
| Normalization notebook → `Tables/dbo` | Materialize eleven curated engineering/CRM Delta tables | Exact keys and typed contracts; full-table writes are confined to owned curated outputs |
| Ordinary Snowflake tables → native mirror | Replicate the six explicitly synthetic source tables into OneLake | Source change tracking and scoped stream/SELECT access are separate prerequisites; this is real replication |
| Mirror → `Tables/snowflake` | Six internal OneLake shortcuts in the same Lakehouse | The notebook must not overwrite them. Source/target proof covers all 287 rows and 61 business fields; the verified string `METADATA$ROW_ID` remains provider metadata |
| KQL OneLake availability → `Files/raw` | Four raw shortcuts for Jira and generated-GitHub staging inspection | An independent export/retention boundary; these paths are excluded from ontology/agent semantic selection |
| Generation 2 ontology | Fifteen entities, keys, property bindings, relationships and evidence rules over seventeen tables | One physical Lakehouse source; entity/model identities are preserved. Binding is not graph-materialization proof |
| Fabric data agent | One selected Lakehouse datasource plus ontology context | Published 7 November 2026 with all seventeen schema-qualified tables; strict binding readback passed |

The [explicit location manifest](../scripts/table_locations.py) resolves each
semantic table by source family, workspace, item, schema and storage mode.
`dbo` uses managed Delta storage; `snowflake` uses internal shortcuts. The same
manifest drives rendering, source reads, selection and deployment adoption.
It prevents a table's capitalization or a copied display name from silently
choosing another source.

The combined refresh retains batch Jira/generated-GitHub ingestion and notebook
normalization. Snowflake mirroring and raw KQL OneLake availability run through
separate service lifecycles. A successful pipeline, a healthy mirror and a
visible shortcut establish different facts; none alone proves a current,
correctly published consumer. No new recurring schedule is shipped.

The existing [single-layout bootstrap](client-deployment.md) creates or reuses
seven foundation items: Eventhouse, KQL database, Lakehouse, notebook, combined
refresh pipeline, ontology and agent. The existing mirror is an eighth explicit
source item. Ten shortcut paths are not ten workspace items. The actual workspace
total also includes backing items/endpoints and must come from inventory. The
old landing Lakehouse plus three standalone pipelines are four retirement
candidates, not automatic deletions; generated Eventhouse/KQL/Graph items remain.
A GraphModel item's existence does not establish its origin, materialization or
refresh success.

The [cutover helper](../scripts/cutover_single_lakehouse.py) captures immutable
full definitions, prepares an offline plan and journals updates and selection
progress. Publication remains a separate verified transition. Partial failure
resumes known progress; an ambiguous submission does not trigger a blind replay
or blanket rollback. The [retirement planner](../scripts/plan_single_lakehouse_retirement.py)
is read-only and checks exact legacy IDs, retained dependencies and active jobs.
It does not delete resources or change Terraform state.

See [data integration choices](data-integration-options.md) for native mirroring,
the legacy Copy path, Iceberg eligibility and the distinct roles of official
Fabric skills and Project Osmos. Current ontology context guides the agent's
queries of underlying sources; it is not an ontology execution endpoint.
Optional graph materialization has its own requirements and lifecycle.
([Ontology context](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-ontology-sources),
[graph materialization](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-ontology-graph).)

Source semantics remain independent of storage layout. Count ARR once at contract
grain; keep support-case status separate from Jira status. A support escalation
and a synthetic feature-demand link are distinct exact-key paths. Synthetic
PRs, commits and health scores do not prove a production fix, real engineering
progress or a churn probability.

## Consumer boundary

| Component | What it does | What it must not do |
| --- | --- | --- |
| Fabric IQ MCP endpoints | Microsoft-hosted Streamable HTTP MCP for the published data agent and the ontology | Be reached without a valid Entra user token for the tenant |
| Claude bridge | Local stdio server; allowlists read-only tools, fetches a fresh user token per call, refuses redirects | Store tokens on disk, expose unknown remote tools, or change returned business values |
| Azure CLI sign-in | Supplies the user's Fabric token | Act as a shared service identity; each person signs in as themselves |
| Fabric permissions | Decide which workspace, ontology, agent and tables a user can read | Be widened for the demo; grant only what each reader needs |

There is no Azure subscription footprint for the consumer path: no container
host, registry, Key Vault, storage account or app registration. The remote MCP
service that earlier revisions hosted on Azure Container Apps was retired on
7 November 2026; its history stays in Git and in dated evidence.

## Failure and recovery

| Condition | Behavior |
| --- | --- |
| Azure CLI session expired | Tools return a sign-in message; the user runs `az login --tenant <tenant>` and retries |
| User lacks Fabric access | Fabric rejects the call; grant item access through normal Fabric roles |
| Data agent still running at the client's wait limit | Ask once and wait; do not resubmit the same question in parallel |
| `ask_ontology` empty response | Known open preview behavior; use the data-agent tool, which already uses the ontology as context |
| Stale or wrong workspace | Check `ARVELIS_CONFIG` and the published agent tool name; restart Claude Desktop after changes |

Rolling back a bridge release does not undo source changes, table writes,
grants or schema changes. Exercise those recovery paths before accepting a
client production handoff.

## Deployment and delivery

Fabric/Snowflake provisioning, Fabric definition publication, data ingestion
and client connection are distinct stages. Terraform state must identify the
resources it owns. REST publication must wait for asynchronous completion and
verify the read-back definition. Source credentials are configured outside Git.
See [release acceptance criteria](RELEASING.md), the
[client deployment workflow](client-deployment.md) and the
[infrastructure guide](../infra/README.md).

Fabric IQ ontology, data-agent and MCP capabilities may include preview
features. Verify their current availability, regional support, identity
requirements, licensing, limits and support terms in the target tenant. A
validated reference deployment does not turn an upstream preview into a
generally available product or supply an operational SLA.

## Diagram sources and editing

This is the project's reference architecture, not an official Microsoft
architecture or endorsement. The project mark is original. Microsoft service
icons are used under their [documented terms](assets/icons/NOTICE.md).

The editable JSON uses the Azure Architecture Diagram Builder canvas format.
The SVG embeds the original service SVGs so it renders without external image
requests. To regenerate the diagrams after a design change:

```sh
python3 docs/assets/render_architecture.py
rsvg-convert docs/assets/architecture.svg -o docs/assets/architecture.png
rsvg-convert -f pdf docs/assets/architecture.svg -o docs/assets/architecture.pdf
```


References:

- [Bind ontology data](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-bind-data)
- [Ontology as a data-agent source](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-ontology-sources)
- [Snowflake mirroring in Fabric](https://learn.microsoft.com/en-us/fabric/mirroring/snowflake)
- [Microsoft Fabric architecture icons](https://learn.microsoft.com/fabric/fundamentals/icons)
- [Azure architecture icons](https://learn.microsoft.com/azure/architecture/icons/)
