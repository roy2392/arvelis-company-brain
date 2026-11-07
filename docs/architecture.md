# Architecture

Arvelis Company Brain connects customer context, engineering work, and commercial
signals through Microsoft Fabric. An authenticated remote MCP service exposes
the scoped Fabric tools to Claude and other compatible clients. Source systems
and Fabric retain their records. Returned answers are temporarily stored in
private Azure Blob storage and sent to the requesting AI client. The service
preserves the caller's delegated Fabric access.

**Implementation status — 7 November 2026:** the single-Lakehouse data path has
passed fresh Snowflake/engineering source checks and all ten shortcut-target
readbacks. Ontology and combined-refresh definitions are updated. The agent
draft targets the retained Lakehouse, but strict selected-column readback and
publication remain pending. The four legacy authored retirement candidates are
still present. Native ontology MCP authorization remains blocked with HTTP 401.
The Azure/data-agent historical baseline is separate from this incomplete
cutover. See [LIVE_STATUS.md](LIVE_STATUS.md); the diagram is a target topology,
not a production-readiness or successful-migration claim.

![Arvelis Company Brain reference architecture](assets/architecture.svg)

[SVG](assets/architecture.svg) · [PNG](assets/architecture.png) ·
[PDF](assets/architecture.pdf) ·
[Editable builder canvas](assets/architecture.builder.json)

## How a question becomes an answer

1. The user signs in through Microsoft Entra ID. A dedicated OAuth client
   requests the Company Brain resource's `/mcp/.default` scope for combined
   consent and obtains a delegated token containing `tool.execute`.
2. The client calls the HTTPS `/mcp` endpoint hosted in Azure Container Apps.
   The API checks the signature, issuer, audience, expiry, tenant, required
   scope, and permitted client application.
3. The service exchanges the caller's token through Entra's on-behalf-of flow.
   The resulting delegated Fabric token carries that user's authority. The
   service's managed identity is not a substitute for Fabric user access.
4. The service calls the configured Fabric ontology or published data-agent
   MCP endpoint. Only the read-only tool allowlist is exposed to clients.
5. Long questions return a job handle. The client polls for the result rather
   than holding one tool call open through a desktop wait limit. Job ownership
   is tied to the authenticated caller; another caller cannot read it.
6. The response wrapper preserves source records, timestamps and resource bytes,
   and supplies evidence-interpretation guidance before the saved result is
   returned. The client's final answer still requires independent review.

### Answer policy and question limits

The service exposes the same evidence policy in MCP initialization instructions,
business-tool descriptions and successful business results. It also prefixes
the Fabric data agent's `userQuestion` with that policy, followed by a marker
and the original question verbatim through the end of the message. It does not
modify ontology requests or source values. The existing resource-backed filename
repair remains separate from these added instructions.

The policy treats missing fields or unreturned values as unavailable, preserves
timestamp meanings and release uncertainty, and requires a cited comparison
window and criterion for trends or comparative evidence for risk rankings.
Seeded scores do not establish current customer health. With the verified demo
profile enabled, instructions explicitly require Era simulated Jira/CRM,
generated GitHub and synthetic Snowflake labels in chat, pages and slides.
Neutral profiles receive no assertion that their sources are demonstration data.

The complete delegated agent prompt has a local 10,000-character budget. Tool
discovery advertises the resulting original-question limits and validates the
default `agent` route separately from an explicit `ontology` route:

| Route and profile | Maximum original question |
| --- | ---: |
| Agent, verified demo profile | 8,397 characters |
| Agent, neutral profile | 8,748 characters |
| Ontology, either profile | 10,000 characters |

The agent limit reserves space for policy and the marker. Oversize questions
are rejected before a job or delegated query starts; the service never silently
truncates them. These are application bounds, not a statement of Fabric's
undocumented maximum. Connector metadata must be refreshed after policy changes.
Offline request/persistence checks establish this behavior, not faithful model
synthesis or live client compatibility. A fresh ordinary client question and
independent answer review remain required before claiming demonstration success.

### Literal evidence view

An MCP Apps resource is attached to `get_query_result` for compatible hosts.
The host supplies that caller's existing, owner-bound result to the view; the
view makes no tool calls or external requests. CSV field labels and values are
rendered as text nodes, without model-generated labels, inferred dates or
business conclusions. Returned explanations remain separately labeled generated
text and require review, as does Claude's accompanying prose. Deterministic
display of a returned value does not validate its source or interpretation.

At response time, successful polls copy embedded resource blocks into the
versioned `company-brain/evidence-v1` result metadata key for hosts that flatten
the content array. Original content, structured data, metadata keys and stored
jobs remain unchanged. The view prefers original typed blocks, then a valid
metadata copy; it never reconstructs attachments from plain text. Only exact
attachment-text duplicates are omitted from the explanation section.

Each CSV previews at most 20 rows and retains a separate literal text view up to
one MiB per attachment. Malformed or larger inputs produce a fallback notice;
the original tool response remains unchanged. The display's demo notice is
enabled only by the deployment profile. Neutral deployments make no assertion
that their source data is simulated.

The [evidence-view build](../integrations/remote-mcp/ui/README.md) bundles scripts,
styles and dependency license notices. The resource requests no browser
permissions or external CSP domains, and SDK console logging is removed from
the generated asset. Local browser checks with a mock host establish the bridge
and literal rendering only. The revision 16 Claude pilot recovered display
after a host Retry following four initial failures, but the view received CSV
as plain text and displayed no attachment cards. Historical backend output
contains typed CSV resources; the revision-16 job's stored shape could not be
verified. That failure remains historical evidence.

Revision 17's native Claude Desktop rehearsal displayed two CSV cards, with
40 visible field labels and selected source values independently checked.
No native Retry, Refresh or corrective prompt was used. The accessibility
capture clipped text nodes at 500 characters, leaving full CSV-cell fidelity
unverified. A separate Edge readback of that saved chat retained two host
display errors after one Retry. The [bounded E2E record](../evidence/2026-11-07/cleanup-recovery-e2e/README.md)
separates native display, generated-answer review and this cross-client limit;
it does not establish universal host support or release readiness.

```mermaid
sequenceDiagram
    actor User
    participant Client as Claude / remote MCP client
    participant Entra as Microsoft Entra ID
    participant API as Company Brain on Container Apps
    participant Jobs as Private Blob job store
    participant Fabric as Fabric ontology / data agent
    User->>Client: Ask a business question
    Client->>Entra: Sign in with API resource /.default for combined consent
    Entra-->>Client: API access token
    Client->>API: HTTPS MCP request + API token
    API->>API: Validate caller, scope, audience, and allowed client
    API->>Entra: On-behalf-of token exchange
    Entra-->>API: Delegated Fabric access token
    API->>Jobs: Create owner-bound job; acquire lease
    API-->>Client: Job handle
    API->>Fabric: Read-only tool call as the user
    Fabric-->>API: Source-backed answer and resources
    API->>Jobs: Store result with expiry
    Client->>API: Poll using fresh authenticated request
    API->>Jobs: Check owner; read completed result
    API-->>Client: Answer, evidence, and provenance
```

## Data plane

The target has one consumer Lakehouse with two semantic schemas and a separate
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
| Fabric data agent | One selected Lakehouse datasource plus ontology context | All seventeen schema-qualified tables and required columns must pass discovery/readback before publication |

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

## Azure control and runtime boundaries

| Component | What it does | What it must not do |
| --- | --- | --- |
| Container Apps | Hosts the remote Streamable HTTP MCP service and health endpoints | Depend on a developer's Mac, Azure CLI token cache, or local stdio process |
| Entra app registrations | Separate the Claude OAuth client from the protected API; an optional third native client supports operator validation | Accept arbitrary tenants, audiences, clients, or app-only tokens as user delegation |
| User-assigned managed identity | Authorizes the container to use its Azure infrastructure dependencies | Replace the user's Fabric permissions or become a universal Fabric reader |
| Azure Key Vault | Holds the backend credential needed for delegated OBO | Place that credential in an image, Terraform output, release archive, or log |
| Private Blob storage | Persists owner-bound job state/results with renewable leases and expiry | Store bearer tokens or expose anonymous blobs |
| Network Security Perimeter | Enforced Key Vault/Storage associations; subscription-based admission; Log Analytics association in Transition mode for diagnostics | Treat subscription-wide admission as a single-identity allowlist, or claim Log Analytics is perimeter-enforced |
| Azure Container Registry | Stores the deployable immutable application image | Make a mutable tag the sole release identity |
| Log Analytics | Stores operational events, timings, status codes, and safe correlation IDs | Log question text, returned business records, tokens, or secret values |

Blob access uses an explicit managed-identity credential; the hosted application
does not fall back to a developer CLI or interactive login. Environment-specific
runtime configuration can be supplied separately from the container image. The
public readiness check performs a bounded storage probe and caches its outcome
for ten seconds to avoid a storage request for every health call.

### Network boundary under inherited policy

The selected design preserves the policy-required `publicNetworkAccess=Disabled`
settings on Key Vault and Storage. Both services join an enforced Network
Security Perimeter (NSP). A subscription-based inbound rule admits managed
identity traffic from the deployment subscription; resource-scoped RBAC then
limits what the runtime identity can read or write. This network rule is broader
than a single identity. Another managed identity in the subscription can pass
the network check but must still have the required resource permissions.

The Log Analytics workspace is associated with the same perimeter in
Transition/Learning mode so diagnostics can use the selected logging route.
**Log Analytics is not perimeter-enforced.** It retains its existing public
ingestion/query network behavior, with normal Azure authentication and RBAC.
This association does not introduce a new public endpoint or make logs anonymous.
The 6 November validation observed application, system, Azure diagnostic, and
NSP access events at this workspace, including allowed and denied requests.

NSP governs the service HTTPS endpoints; this design does not create private
endpoints or a VNet. Enforced NSP rules can govern resources whose public network
access setting remains disabled. See [Microsoft's access-mode matrix](https://learn.microsoft.com/en-us/azure/private-link/network-security-perimeter-transition)
and [Storage subscription-rule scope](https://learn.microsoft.com/en-us/azure/storage/common/storage-network-security-perimeter).

There is no operator public-IP exception. Secret bootstrap uses an authorized
ARM control-plane deployment with `secureString` parameters outside Terraform;
the Claude credential handoff stays in an owner-only local file. This does not
grant the operator routine data-plane network access. The 6 November validation
confirmed the deployed network settings, successful runtime storage readiness,
and an operator vault-metadata request denied by NSP. Credentials were bootstrapped
through ARM, and the app's Key Vault references resolved during deployment.
Authenticated job writes and delegated Fabric queries remain separate acceptance
checks. Each new deployment must repeat the relevant live checks. If they fail,
review a private-endpoint design without weakening inherited policy.

The deployment helper includes the native validation client by default. It is
used for operator acceptance tests and can be omitted when validation uses an
approved alternative. The runtime needs the backend API and Claude client; the
native test client is not a shared Fabric identity. There is no built-in per-user
application allowlist: the API enforces tenant/client/scope boundaries, and
Fabric enforces the admitted caller's item/data permissions.

The distinction between the sign-in scope and the issued token's permission is
documented in [the OAuth deployment guidance](../infra/azure/README.md#connect-claude).

The selected Azure runtime target is West US. Fabric capacity and workspace
location are configured separately and must be checked for each client. Do not
infer data residency from the Container Apps region alone.

## Failure and recovery

Long-running calls use short polling requests. A query is not complete merely
because a handle was returned. The client must inspect its terminal status and
read the actual result. Duplicate submission and retry behavior need explicit
limits so timeouts do not multiply expensive upstream queries.

Persistent job state is protected by ownership checks and renewable leases.
Tokens stay in process memory. If a worker is interrupted and cannot safely
continue its delegated call, the job must fail explicitly instead of appearing
to run forever or being silently replayed under another identity. Clients can
then reauthenticate or submit a new request as required by the failure reason.

The application stops admitting new jobs during shutdown and waits for active
jobs within the configured query deadline plus 30 seconds for cleanup. Query
execution defaults to 480 seconds and cannot exceed 500 seconds; Uvicorn's
request-drain allowance is 10 seconds. Transient lease and result-storage retries
are bounded and never replay the Fabric query. The
intended Container Apps termination grace and scale-down cooldown are 600
seconds; their deployment wiring and observed drain behavior remain release
gates. A forced kill, expired lease or exceeded deadline still returns explicit
interruption/failure. HTTP scaling alone does not prove safe draining of
background work.

Release rollback changes the application revision or immutable image. It does
not undo source changes, table writes, grants, or incompatible schema changes.
Exercise those recovery paths before accepting a client production handoff.

## Deployment and delivery

Infrastructure provisioning, Fabric definition publication, data ingestion,
and client connection are distinct stages. Terraform state must identify the
resources it owns. REST publication must wait for asynchronous completion and
verify the read-back definition. Source credentials are configured outside Git.

The existing environment was originally adopted. A client-ready deployment
must also create all required items in a clean target, populate or connect its
data, bind the ontology, select/publish the data agent, and prove an ordinary
question through the deployed remote endpoint. See
[release acceptance criteria](RELEASING.md) and the
[infrastructure guide](../infra/README.md).

Fabric IQ ontology and data-agent capabilities may include preview features.
Verify their current availability, regional support, identity requirements,
licensing, limits, and support terms in the target tenant. A validated reference
deployment does not turn an upstream preview into a generally available
product or supply an operational SLA.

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

- [Azure Container Apps overview](https://learn.microsoft.com/azure/container-apps/overview)
- [Microsoft identity platform on-behalf-of flow](https://learn.microsoft.com/entra/identity-platform/v2-oauth2-on-behalf-of-flow)
- [Azure Container Apps managed identities](https://learn.microsoft.com/azure/container-apps/managed-identity)
- [Azure architecture icons](https://learn.microsoft.com/azure/architecture/icons/)
- [Microsoft Fabric architecture icons](https://learn.microsoft.com/fabric/fundamentals/icons)
