# One Lakehouse with ontology

## A sixty-minute Fabric engineering deep dive

**Audience:** Fabric engineers, data-platform leads and solution architects.
**Session:** 19 slides, 60 minutes, with an eleven-minute technical walkthrough.
**Prepared:** 7 November 2026. [Slides](slides.json), [operator runbook](demo-runbook.md), [source map](source-map.md).

This paper follows the data path into one Lakehouse, then follows the bindings
that make its tables usable by an ontology and a published data agent. It also
explains which component owns each change and how a customer operates the result.
The example uses Era simulation data for Jira/CRM, generated GitHub activity and
synthetic Snowflake scenarios. Those labels remain part of the data contract.

This is an independent reference implementation. Its Segoe UI typography and
unchanged official Microsoft Fabric icons identify the underlying services.
They do not imply Microsoft authorship or endorsement. The architecture below
is the consolidation target. The operator must check the current publication,
authentication and rehearsal state in the [runbook](demo-runbook.md) before
claiming that every consumer step has completed. Data validation, consumer
cutover and retirement are separate results.

## The exact hour

| Slide | Time | Subject |
| --- | --- | --- |
| 1 | 00–02 | One Lakehouse with ontology |
| 2 | 02–04 | A focused Fabric workspace |
| 3 | 04–07 | One semantic table surface |
| 4 | 07–10 | Independent refresh clocks |
| 5 | 10–13 | Table contracts and provenance |
| 6 | 13–16 | Readiness across boundaries |
| 7 | 16–19 | Snowflake mirroring and shortcuts |
| 8 | 19–22 | Entities and relationships |
| 9 | 22–25 | Lakehouse and ontology bindings |
| 10 | 25–28 | Data, context and graph lifecycles |
| 11 | 28–31 | The published query path |
| 12 | 31–34 | Customer ownership |
| 13 | 34–38 | Six migration phases |
| 14 | 38–41 | Publication and Terraform ownership |
| 15 | 41–43 | Access by operation |
| 16 | 43–49 | Inside the single Lakehouse |
| 17 | 49–54 | Bindings and the consumer |
| 18 | 54–57 | Day 2 operations |
| 19 | 57–60 | The customer operating model |

## 00–02 — One Lakehouse with ontology

The engineering objective is to make the system inspectable. A presenter should
be able to point at a source, follow its physical data path, identify the table
contract and trace a property back from the model to an original column. An
operator should know which component changes when a source schema, identity or
refresh requirement changes.

The common Lakehouse makes the table surface simpler to explain. It does not
merge source ownership or erase different refresh clocks. Eleven tables belong
to the engineering normalization process. Six other tables are internal
shortcuts to a native Snowflake mirror. Their provenance, storage ownership and
update mechanisms remain distinct.

The model supplies semantic names, keys and relationships. The published agent
selects the permitted tables and ontology context. These components depend on
data engineering and access controls rather than replacing them.

## 02–04 — A focused Fabric workspace

The target contains seven foundation items plus a separately managed native
Snowflake mirror. The workspace and capacity are external prerequisites. Ten
shortcut paths live inside the Lakehouse and do not add ten workspace items.

| Authored item | Responsibility |
| --- | --- |
| Eventhouse | Host the engineering staging workload |
| KQL database | Hold the four raw engineering tables and serve normalization reads |
| Lakehouse | Expose eleven `dbo` tables and six `snowflake` table shortcuts |
| Notebook | Normalize the engineering/CRM inputs and write the eleven managed tables |
| Combined refresh pipeline | Order the five batch activities |
| Ontology | Define entities, keys, properties, relationships and backing bindings |
| Data agent | Publish selected table access with ontology context |
| Native Snowflake mirror | Replicate the six explicitly selected source tables into OneLake |

Eight is an authored target count, not a claim about the final workspace total.
SQL endpoints and other backing items require a fresh inventory and ownership
review. A previously observed GraphModel item has an unverified creation origin.
Its presence does not establish graph materialization or query readiness.

Four legacy authored items are retirement candidates: the old Snowflake landing
Lakehouse and the standalone Snowflake Copy, Jira and generated-GitHub pipelines.
The combined pipeline embeds source activities directly. Retaining its source
templates does not require retaining separate pipeline items. No retirement is
implied by a smaller target diagram.

## 04–07 — One semantic table surface

Draw the common Lakehouse prominently and distinguish its Tables and Files areas.

| Source path | Destination in the common Lakehouse | Semantic use |
| --- | --- | --- |
| Jira REST Copy and generated GitHub, staged in KQL, then notebook normalization with approved CRM inputs | Eleven managed Delta tables in `Tables/dbo` | Selected engineering/CRM tables |
| Native Snowflake replication into OneLake, then internal shortcuts | Six table shortcuts in `Tables/snowflake` | Selected synthetic Snowflake tables |
| KQL OneLake availability, then internal shortcuts | Four raw paths in `Files/raw` | Inspection only, outside the seventeen semantic tables |

The notebook continues to read the owning KQL database. Raw Files shortcuts make
exported data inspectable but are not a new dependency for normalization. The
ontology binds the seventeen Tables entries. The target agent mounts one
physical Lakehouse source and retains ontology context.

A question reads the prepared system. It does not start Jira ingestion, rerun
normalization or force a Snowflake replication cycle. Show the query arrow back
to the Lakehouse separately from the data movement arrows.

## 07–10 — Independent refresh clocks

The consolidated batch pipeline has five inlined activities: one Jira Copy,
three sequential generated-GitHub activities and one normalization notebook.
There is no Snowflake Copy branch in this definition. Normalization waits for
the engineering branch. The pipeline does not invoke standalone child pipelines.

The native Snowflake mirror has its own snapshot and change-replication state.
Observe its table progress independently of the batch job. The four KQL OneLake
availability policies target five minutes. That target describes export
latency, not a five-minute source-ingestion schedule or an availability SLA.
Actual progress and source timestamps still matter. Microsoft documents the
separate [Eventhouse OneLake availability lifecycle](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/event-house-onelake-availability).

This consolidation introduces no continuous Jira/GitHub producer, Eventstream
or recurring schedule. The generated GitHub path remains a demonstration
transformation. It uses stable identifiers and does not represent a deployed
GitHub connector. A client must separately choose the source ingestion strategy
and refresh schedule it needs.

## 10–13 — Table contracts and provenance

The notebook validates its deployment target, reads the latest relevant Jira
records by stable key, incorporates approved CRM inputs and builds explicit
engineering entities and bridges. It writes eleven declared Delta tables under
`dbo`, then checks their outputs. Each table has its own transaction. There is
no single transaction across all seventeen semantic tables.

The six `snowflake` tables are read-only shortcut targets. The notebook and
legacy Copy helper must not overwrite them. A generated location manifest
records source family, workspace, item, schema, table and storage mode. Both
publication and independent readers use that manifest, avoiding table-name
casing as a location heuristic.

Native mirroring adds `METADATA$ROW_ID`, which Snowflake describes as a stream
row identifier for change tracking. The verifier checks its observed string
type, retains it in the full physical-schema receipt and excludes it from the
61 business columns. It rejects missing business fields, other unexpected
columns and incompatible types. The agent leaves that metadata unselected.
This is a narrowly checked provider field, not permission to discard arbitrary
columns. See [Snowflake stream metadata](https://docs.snowflake.com/en/user-guide/streams-intro).

Literal field meanings survive every step. `UpdatedAt` remains an update field,
not a closure event. A source snapshot does not establish that no subsequent
activity occurred. A relationship row proves that recorded path, not that it
is the only possible relationship. Era, generated and synthetic labels remain
visible even though the physical table surface is shared.

## 13–16 — Readiness across boundaries

Readiness has several independent checks. First establish the intended source
items and replication/export state. Then check the exact shortcut targets.
Read the data through the intended consumer locations and compare complete
contracts and content. Only then change model bindings and publish a consumer.

Engineering verification compares all eleven live Delta tables with current
Eventhouse projections and the approved CRM inputs. Snowflake verification
reads the actual source and the Lakehouse shortcuts, compares all business
columns and rows, checks synthetic flags and unique keys, and validates live
customer/Jira and feature references. A matching row count alone is insufficient.

SQL endpoint table visibility is another boundary. Refresh metadata without
recreating tables, discover the current table/column identifiers, and require
the exact schema-qualified selections. Publication checks the saved model,
agent sources, selected entities and draft/published agreement. A successful
request under the intended user is the final consumer check.

The current migration has fresh data-plane evidence for the eleven engineering
tables and six Snowflake tables, including 287 matching Snowflake rows across
61 business columns. That observation does not close pending authentication,
consumer rehearsal or retirement work. The [operator runbook](demo-runbook.md)
keeps the dated acceptance state separate from the architectural explanation.

## 16–19 — Snowflake mirroring and shortcuts

The source comprises ordinary Snowflake managed tables. Native mirroring
replicates the selected data into OneLake and maintains changes. Internal
shortcuts expose that replicated output in the existing Lakehouse. The shortcut
itself is a reference; the upstream mirror is data movement. This architecture
does not provide arbitrary Snowflake SQL federation or zero-copy ingestion.

Direct Iceberg access is a different arrangement. It requires compatible table
metadata, eligible storage and appropriate access. A table's presence in a
Snowflake database does not by itself make direct Iceberg access possible.
Source type and storage ownership determine the available path. See
[Snowflake mirroring](https://learn.microsoft.com/en-us/fabric/mirroring/snowflake)
and [OneLake Iceberg tables](https://learn.microsoft.com/en-us/fabric/onelake/onelake-iceberg-tables).

The source owner must provide the documented permissions and change-tracking
prerequisites. The implementation scopes selection to six tables and adds
stream creation only in their reviewed schema. Source compute, network access,
replication behavior and downstream Fabric permissions remain operating
responsibilities. Review the current [limitations](https://learn.microsoft.com/en-us/fabric/mirroring/snowflake-limitations)
and [cost considerations](https://learn.microsoft.com/en-us/fabric/mirroring/snowflake-mirroring-faq)
for the customer's source and capacity. Do not infer a cost saving from the
smaller workspace diagram.

## 19–22 — Entities and relationships

The Generation 2 template contains fifteen entities and nineteen semantic
relationships over seventeen backing tables. An entity is a business concept
with a stable identity and typed properties. The backing table remains the
physical source. Properties and relationships need explicit descriptions and
key mappings that match the actual data.

Use a small structural example such as CustomerAccount, SupportCase and
JiraIssue. Trace AccountId and CaseId, then show a bridge that links a case to an
issue. This explains why entity and table counts differ. A diagram of a
relationship does not repair missing source rows, enforce every foreign-key
constraint or establish an exclusive relationship.

Current ontology preview supports broader source bindings than this reference
uses. The single-Lakehouse design is an implementation choice. Keep current
platform capabilities distinct from the exact Generation 2 definitions in the
repository. See [entity types](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-create-entity-types)
and [relationship types](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-create-relationship-types).

## 22–25 — Lakehouse and ontology bindings

Start with the original column, then show the table partition, entity property
and key. In the consolidated model, all seventeen table partitions use the same
Lakehouse expression. Eleven explicitly use `dbo`; six use `snowflake`.
The cutover changes physical source fields while preserving entity, relationship
and model identities.

Inspect one property mapping and one relationship mapping separately. A bound
column that disappears or changes type must stop publication for review.
Selecting a similarly named field would change the model contract. The
location manifest, physical schema proof and source-controlled definitions let
the reviewer check this without relying on a visual diagram alone.

Current [binding documentation](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-bind-data)
describes a broader preview surface. Restrictions for graph projection must not
be presented as restrictions on every ordinary semantic binding.

## 25–28 — Data, context and graph lifecycles

Data freshness, semantic publication and optional graph materialization are
separate operations. A source update does not publish a changed model. A model
publication does not rerun the source pipeline. The data-agent preview documents
ontology-context refresh every ten minutes or manually. That context clock does
not refresh the underlying rows. See [ontology sources for data agents](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-ontology-sources).

Graph projection has additional eligibility requirements for bound, keyed
entities and supported backing tables. Creation, materialization and refresh
are explicit lifecycle concerns. The workflow here does not prove graph
materialization, graph execution or its refresh. An observed GraphModel item
alone cannot establish any of them. See the current
[ontology graph lifecycle](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-ontology-graph).

Assign a change owner to each lifecycle. A model rollout should retain compatible
source definitions and a clear recovery procedure. Graph recovery, image
rollback and data recovery solve different problems.

## 28–31 — The published query path

The target data agent mounts one Lakehouse datasource with seventeen semantic
tables and an ontology context. Context supplies entity names, relationships,
synonyms and bindings. The underlying supported source executes the query under
the requesting user's permissions. The Lakehouse path uses SQL. Other supported
source types can use KQL or DAX.

The remote MCP service validates access, submits a data-agent job and polls the
same job for completion. It preserves source evidence separately from generated
explanation. Standard tool text and source attachments provide the primary
consumer surface. Optional app rendering and generated HTML artifacts are not
required to prove that the tool returned evidence.

The data-agent route and native ontology MCP route are separate interfaces.
Success on one does not establish the other's authorization. Neither route
should be described as mandatory graph traversal. The current implementation
has no guarantee that every question becomes one federated query. See the
[data-agent concept](https://learn.microsoft.com/en-us/fabric/data-science/concept-data-agent).

## 31–34 — Customer ownership

The customer supplies eligible capacity, a workspace, approved connections and
identities, network access and a source profile. The reference workflow consumes
reviewed inputs. It does not create credentials on demand, adapt arbitrary
schemas or supply live GitHub/CRM producers automatically.

| Owner | Decisions and ongoing work |
| --- | --- |
| Source owner | Source access, authoritative keys, change tracking, schema changes and source compute |
| Fabric platform owner | Capacity, mirror progress, raw availability, batch refresh, table contracts and monitoring |
| Semantic owner | Entity meanings, relationships, selected columns, publication and context changes |
| Consumer/service owner | Permitted users, MCP client access, serving health, credential rotation and incident response |

These can be different people or one team, but the responsibilities remain
explicit. Skills can assist with authoring. Project Osmos is not deployed in
this implementation. Tool availability does not create autonomous operations.

## 34–38 — Six migration phases

1. **Capture:** retain current definitions, source contracts, resource identities
   and ownership. Resolve ambiguity before making changes.
2. **Prepare sources:** establish the exact six-table mirror and four KQL
   OneLake exports. Observe their independent progress.
3. **Create references:** add six `Tables/snowflake` shortcuts and four
   `Files/raw` shortcuts. Reject conflicting targets rather than overwriting them.
4. **Verify data:** check all seventeen contracts, source contents, keys and
   references. Preserve full physical-schema evidence.
5. **Switch consumers:** rebind the ontology, select one data source, publish
   the agent, update the intended runtime binding and rehearse the consumer.
6. **Adopt and review retirement:** reconcile Terraform ownership, obtain the
   intended no-change result, and separately review removal of legacy items.

The cutover plan records the baseline, desired definitions, configuration and
implementation hashes. Applying it requires the exact reviewed plan hash and
fresh source gates. The recovery journal saves intent and remote operation
handles. An ambiguous submission requires inspection before another POST.
Atomic local writes protect local progress but do not make a remote mutation
and a local checkpoint one transaction.

The client walkthrough performs none of these mutations. It explains an already
prepared version, with clearly dated fallback views when necessary.

## 38–41 — Publication and Terraform ownership

Fabric REST owns Generation 2 ontology/agent definitions and publication. The
pinned Terraform provider adopts supported metadata and supported resource
configuration. Disabling definition updates in a provider leaves the REST
workflow responsible for those definitions; it does not remove that ownership.

Fabric Terraform covers the retained items, native mirror and internal shortcut
bindings. Snowflake Terraform covers the scoped source prerequisites. Azure
Terraform covers hosting, access configuration and runtime binding. Data rows,
source credentials and user consent have separate lifecycles.

Review plans for replacements and deletions. Reconcile old resource addresses
before disabling a managed item. `prevent_destroy` protects the configured
Terraform operation, not an arbitrary portal action. A no-change plan is useful
configuration evidence, not proof of source freshness or answer correctness.
The four legacy authored items remain candidates until dependencies and current
consumer use are verified. Backing items and generated SQL endpoints are not
retired by guessed count.

## 41–43 — Access by operation

Ingestion uses an approved source connection. Deployment uses the operator's
scoped authority. Query serving uses the requesting user's delegated Fabric
access. Azure managed identity serves the hosting dependencies. These boundaries
should remain visible in the architecture.

A successful metadata GET does not prove permission to execute an ontology
MCP request. Native ontology initialization has returned HTTP 401 in this
reference and remains pending controlled diagnosis. Data consolidation alone
does not establish an authentication repair. Current consolidated-client
rehearsal and remaining access gates must have their own dated results.

Do not widen permissions or conduct sign-in experiments during the customer
session. Demonstrate the exact user, connector and route that has passed the
pre-session check. The [OBO flow documentation](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-on-behalf-of-flow)
explains the delegated boundary; it is not evidence that every downstream
preview endpoint accepts a particular token.

## 43–49 — Inside the single Lakehouse

Use the first six demo minutes to make the physical path visible. Submit one
ordinary consumer question only after the current route has passed rehearsal,
then leave that same request running. Show the workspace's retained item roles,
expand `dbo` and `snowflake`, and inspect one shortcut's actual target.

Next show the six-table mirror's progress and the four `Files/raw` paths. Explain
the five-minute raw export target separately from the mirror and batch clocks.
Finish with the five-activity combined pipeline and the notebook's target guard,
key normalization, explicit schemas and write/readback logic.

Show a dated completed run. Do not press Run, Publish, grant access or write a
table during the walkthrough. Keep source values incidental. The exact timing,
screen sequence and failure handling are in the [runbook](demo-runbook.md).

## 49–54 — Bindings and the consumer

Trace a key/property and a relationship back to their schema-qualified columns.
Then show the intended published agent's one Lakehouse source, seventeen table
selections and ontology context. A matching source-controlled definition can
explain the model if the authoring portal is unavailable, but it must be labeled
as a definition view.

Use a sanitized repository view to explain publication and Terraform ownership.
At 52:30, return to the original request and inspect its completion state,
literal source fields, attachments and provenance. Keep generated prose
separate. Do not submit an answer key or corrective prompt to make the
presentation appear successful.

A request that is still pending or failed retains that status. A dated saved
example is a fallback, not a completed live execution. The separate native
ontology route must retain its actual observed result.

## 54–57 — Day 2 operations

Monitor mirror progress, KQL exports, batch refresh, semantic publication and
serving independently. KQL retention affects exported raw contents. Snowflake
schema changes or pause/restart behavior can affect replication and source
cost. The notebook owns its eleven managed outputs and must never write the
six mirror-backed shortcuts.

For an interrupted deployment, inspect the existing operation and journal
before replaying. For an interrupted query, poll the existing job and distinguish
running, failed, interrupted and expired states. An image rollback does not
reverse data writes or a model publication. Recovery procedures need an owner
and a defined scope.

Assign freshness objectives, credential expiry/rotation, capacity and cost
ownership, alert recipients and response duties. Current portal-only alerts do
not provide a paging service. The reference does not claim a production SLA or
a deployed recurring source schedule.

## 57–60 — The customer operating model

Use the final three minutes to identify the client's source connectivity and
network requirements, authoritative entity keys, freshness expectations,
permitted users and operating team. Decide which aspects of the example's
source profile require replacement or adaptation.

The next deliverable is a scoped engineering plan with a reviewed migration
window, acceptance checks and ownership. The source records exist to make the
architecture inspectable. They do not prescribe the customer's business story
or establish production readiness.

## Implementation reading map

- [Table locations](../../scripts/table_locations.py) defines the seventeen-table physical contract.
- [Source setup](../../scripts/fabric_source_shortcuts.py) scopes the native mirror to six tables.
- [Bootstrap and publication](../../scripts/deploy_fabric_solution.py) owns item dependencies, source selection and verification.
- [Engineering normalization](../../scripts/fabric_normalize_engineering.py) owns the eleven curated tables.
- [Snowflake verification](../../scripts/snowflake_fabric.py) compares source and consumer content and preserves physical metadata proof.
- [Consumer cutover](../../scripts/cutover_single_lakehouse.py) preserves semantic identities and journals reviewed publication progress.
- [Fabric](../../infra/fabric), [Snowflake](../../infra/snowflake) and [Azure](../../infra/azure) Terraform roots have separate ownership boundaries.

The [source map](source-map.md) supplies the broader current platform references.
The [live status](../LIVE_STATUS.md) and operator runbook contain deployment
observations. Platform documentation and architectural diagrams alone do not
establish the state of a particular environment.
