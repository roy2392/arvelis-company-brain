# Building and operating a Fabric company brain

## A sixty-minute engineering deep dive

**Audience:** Fabric engineers, data-platform leads and solution architects.
**Session:** 60 minutes, including an 11-minute technical walkthrough.
**Prepared:** 7 November 2026. Companion material: [slides](slides.json),
[operator runbook](demo-runbook.md) and [source map](source-map.md).

The hour explains how a set of Fabric items becomes a deployed, queryable data
product. Follow the implementation from connections and pipelines through
Eventhouse, Delta tables, notebook transformations, ontology bindings and a
published data agent. Then explain deployment ownership and routine operations.
The demonstration data is simulated or synthetic; it exists to exercise these
platform paths. Customer-impact analysis is not the subject of this session.

This is an independent reference implementation, not an official Microsoft
reference architecture. Describe implemented behavior separately from optional
platform capabilities. Consult [current live status](../LIVE_STATUS.md) before
presenting; a working example does not establish production readiness or every
client's permissions and product eligibility.

The companion slides use Segoe UI and unchanged official Microsoft Fabric icons.
The artwork identifies Microsoft services; it does not imply Microsoft endorsement.

## The sixty-minute agenda

| Slide | Time | Engineering subject |
| --- | --- | --- |
| 1 | 00–02 | The system we will build and operate |
| 2 | 02–04 | Deployed Fabric item inventory |
| 3 | 04–07 | Data refresh and query topology |
| 4 | 07–10 | Ingestion and connection contracts |
| 5 | 10–13 | Notebook normalization |
| 6 | 13–16 | Verification and refresh boundaries |
| 7 | 16–19 | Snowflake Copy, mirroring and shortcuts |
| 8 | 19–22 | Ontology concepts |
| 9 | 22–25 | Binding the model to actual data |
| 10 | 25–28 | Ontology lifecycle and change management |
| 11 | 28–31 | Data agent, ontology context and optional graph |
| 12 | 31–34 | Prerequisites and ownership |
| 13 | 34–38 | Deployment phases |
| 14 | 38–41 | Publish and adopt |
| 15 | 41–43 | User access and query serving |
| 16 | 43–49 | Engineering walkthrough |
| 17 | 49–54 | Ontology, publication and deployment walkthrough |
| 18 | 54–57 | Day-two operations and recovery |
| 19 | 57–60 | Client decisions and questions |

## 00–02 — The system we will build and operate

Open with a concrete engineering objective:

> We will trace how source data becomes typed Fabric tables, how a model binds
> to those tables, and how a published agent queries them. You will see what
> we deploy, what the customer must supply, and how the system is operated.

Keep one architecture diagram visible throughout the explanation. The essential
sequence is connection, ingestion, materialization, verification, binding,
publication and consumption. Each step has an input, an output and an owner.
The model and agent do not replace the ingestion or data-quality work.

The example contains engineering and Snowflake records so that the paths are
real and inspectable. Spend only a sentence on their demonstration provenance.
Use the remaining time to establish what the audience will be able to explain
at the end: which component to change, how that change reaches a published
consumer, and where to look when a stage fails.

## 02–04 — Read the deployed Fabric inventory

Show the workspace as an inventory of responsibilities rather than a list of
product names. The bootstrap authors an Eventhouse and KQL database, two
lakehouses, Jira/GitHub/Snowflake ingestion pipelines, a combined refresh
pipeline, a normalization notebook, a Generation 2 ontology and a data agent.
These are eleven authored items. The observed workspace contains seventeen items,
including six additional backing items and SQL endpoints. These include an
Eventhouse, KQL databases and a Graph Model. The Graph Model
origin is unverified; its presence does not prove materialization or query readiness.

| Item | Responsibility | Output used by the next stage |
| --- | --- | --- |
| Eventhouse / KQL database | Hold queryable engineering staging records | KQL projections for normalization |
| Engineering lakehouse | Hold normalized engineering and staged customer context | Typed Delta tables |
| Snowflake landing lakehouse | Hold explicitly materialized Snowflake data | Typed Delta tables in a separate source boundary |
| Ingestion and refresh pipelines | Execute copies and order dependent work | Completed activities and updated source datasets |
| Normalization notebook | Apply explicit transformations and schemas | Engineering tables and a completion report |
| Ontology | Describe entity identities, properties, relationships and bindings | Reusable semantic context |
| Published data agent | Select authorized sources and answer requests | Source queries and returned evidence |

Use the configured item names in the live workspace, not original demonstration
IDs copied from another environment. The bootstrap discovers the actual IDs and
carries them into its generated configuration.

## 04–07 — Separate refresh from query execution

Draw two paths. The refresh path reads source systems, stages data, runs the
notebook and materializes tables. The query path starts with an authenticated
request and reads the sources selected by the published agent. Asking another
question does not refresh Jira or copy Snowflake again.

Jira arrives through a REST Copy activity into Eventhouse. The example's GitHub
records are generated there from Jira; this is not a deployed GitHub connector.
The engineering notebook reads those staging tables and the approved staged
CRM inputs. Snowflake Copy activities write a separate landing lakehouse.
The normalization activity waits for the required ingestion dependencies.
The combined refresh embeds these activity definitions; it does not invoke
the separately authored ingestion pipelines as child jobs.

OneLake is the storage layer for the lakehouse tables. Delta table metadata
identifies the active files and schema for a snapshot. The SQL analytics endpoint
is another access surface over supported lakehouse tables; it is not a separate
copy job in this design. Eventhouse/KQL is the staging and query workload used
here; do not describe it as a folder inside the engineering lakehouse.

End on the consumer path: published source selections and ontology context lead
to a data-agent query. The Azure MCP service handles client transport, delegated
identity and temporary result jobs. It does not transform the Fabric datasets.

## 07–10 — Explain ingestion as a contract

Start with the inputs to a Copy activity: an approved connection, an explicit
source query or table, a destination, type mapping and failure policy. A
connection ID identifies an existing authorized connection; it is not a secret
and does not establish that the current caller can use it.

For Jira, show the REST source and pagination rule. The configured activity
advances through pages and writes source records into the KQL staging table.
The normalization query selects the latest source update per issue key, so raw
staging row counts and distinct entity counts have different meanings.

For generated GitHub activity, explain the dependency order and stable IDs.
Anti-joins skip already ingested generated IDs. This makes repeated generation
append-only for those identities; it is not an update mechanism that rewrites
old generated PR states when Jira later changes.

For Snowflake, show one representative activity rather than reading every
column. Its explicit mappings and destination schema are part of the deployed
contract. The pipeline uses the approved reader connection. Administrator
credentials used for infrastructure adoption are separate from the runtime
reader. Runtime source credentials are supplied through the approved connection
or ephemeral input mechanism, never pasted into the presentation or a stored
pipeline default.

## 10–13 — Walk through the normalization notebook

The notebook is source-controlled Python rendered into a Fabric notebook with
non-secret deployment configuration. Fabric supplies the Spark session and
runtime credentials. Execution does not depend on a developer's Mac, local
checkout or local Azure CLI process.

Explain four code regions in order. First, it checks the current workspace and
deployment marker so a configuration error cannot silently target another
lakehouse. Second, it reads KQL projections and staged CRM Delta inputs. Third,
it normalizes stable identities, derives explicit relationship tables and
preserves source fields. Duplicate or conflicting identities fail validation;
unmatched references remain unmatched rather than being invented.

Fourth, the notebook creates each Spark DataFrame using the declared schema,
writes the table with Delta overwrite, and rereads its count and schema. The
schema contract includes field names and types, not just a table name. A source
field called `UpdatedAt` keeps that meaning; a transformation must not rename
it into a different business event without source evidence.

The writes are atomic at each Delta table, not one transaction across all
engineering tables. A failure can leave an incomplete refresh across tables.
The final notebook report appears after the loop completes; the wider workflow
still requires independent verification before publication. The current
reference uses full-table materialization and in-memory preparation of its
bounded inputs. A production-scale change needs a deliberate incremental or
distributed design rather than assuming this notebook is already that design.

## 13–16 — Make refresh and verification separate stages

Open the refresh graph. Jira success allows generated engineering activities to
continue. Snowflake copies have their own activity states. The notebook depends
on the required preceding activities. A pipeline run can finish in a terminal
state without establishing that its output is fit for the model.

The independent engineering check compares active Delta rows and physical
schemas with Eventhouse projections and the approved staged CRM contract.
The Snowflake check separately authenticates the source and compares its rows,
keys, references and column types with the landing tables. These are data
contracts, not model-answer tests. A row count alone misses changed values,
wrong types and broken relationships.

The publisher accepts verification only when it is complete, fresh and bound
to the intended workspace and lakehouses. An upstream change during comparison
can invalidate the result; the remedy is a deliberate refresh and new check,
not relaxing the contract.

Describe freshness using three clocks: source event time, completed refresh
and verification time, and agent/context publication or refresh time. They are
not interchangeable. This reference does not ship a credential-bearing refresh
schedule. The client chooses an approved connection-authenticated schedule or
scheduler, an acceptable freshness target and an owner for failures.

## 16–19 — Choose the Snowflake access path deliberately

The implemented path copies ordinary Snowflake tables into Delta tables in the
landing lakehouse. It gives this reference explicit materialization, type
mapping and source/target comparison boundaries. It is not evidence that Copy
is cheapest or the best long-term path for every client.

| Path | What happens | Engineering question |
| --- | --- | --- |
| Implemented Copy | A scheduled or manual operation materializes a refreshed copy | What refresh window, mapping and recovery process do we need? |
| Native Snowflake mirroring | Ordinary tables replicate into a Fabric mirrored database | Are source eligibility, permissions, types and update/delete behavior suitable? |
| Shortcut to mirrored tables | A lakehouse references data already replicated into OneLake | Which consumer needs the lakehouse access surface and how will it bind? |
| Direct Iceberg shortcut | Fabric accesses compatible table files and metadata in supported storage | Are the table format, storage access and features supported? |

A shortcut does not make arbitrary Snowflake SQL tables a zero-copy file
source. Native mirroring plus a shortcut still includes the replication step.
For this project's current ordinary tables, evaluate mirroring as the first
alternative; validate it in an isolated target with the same data contracts.
The existing reader's grants do not automatically authorize a new mirroring
configuration. No mirroring, Iceberg migration or Project Osmos execution is
implemented by this reference. See [the integration comparison](../data-integration-options.md)
and the current [Snowflake mirroring](https://learn.microsoft.com/en-us/fabric/mirroring/snowflake)
and [OneLake Iceberg](https://learn.microsoft.com/en-us/fabric/onelake/onelake-iceberg-tables)
documentation.

## 19–22 — Explain ontology concepts without starting with a graph

An entity type gives a stable semantic identity to a class of records. Its key
identifies an instance; properties describe that instance. A relationship type
states how instances relate. A data binding connects that model to concrete
source fields. These concepts are useful before choosing a graph execution
surface or drawing a large network visualization.

Use one entity from the deployed model. Show its name, key property, one typed
property and backing column. Then show one relationship with its source and
target keys. The audience should be able to follow the model back to an actual
table column rather than treating the ontology as generated prose.

The repository authors a Generation 2 TMDL ontology. Its definitions separate
logical entities and relationships from physical table and source expressions.
The rules and descriptions carry domain meaning, but the model does not ingest
source rows, fix bad keys or confer new data permissions. Missing source
relationships remain a data-quality decision.

Keep the platform and this reference distinct. This model uses explicit keys;
current ontology modeling also permits keyless entities, while graph projection
requires keys. Ontology/context and graph capabilities discussed here have
preview boundaries that the client must check for its environment.

## 22–25 — Bind the model to actual data

A portable ontology template contains logical structure. Deployment must rebind
its physical source locations to the target environment. This reference uses
engineering and Snowflake landing lakehouses, actual workspace/item identities
and their reviewed schemas. A friendly item name by itself is not sufficient.

The publisher waits for required table metadata, checks SQL metadata discovery,
and reads the service's source descriptions. Table and column identifiers come
from that discovery; identifiers from the original demonstration are not copied
into a new agent. Property backing columns and relationship keys must remain
consistent with the transformed data.

Distinguish three views during the demonstration: the ontology's semantic
entity/property mapping, the physical table schema, and the data agent's
selected source/table/column context. A graph drawing alone does not establish
that all three match. Conversely, a source table existing in OneLake does not
mean a draft or published agent has selected it.

For a new client, begin with a small explicit binding and read it back. Expand
after keys, types and references are understood. Treat schema drift as a model
change requiring an updated transformation contract, binding review and
published-consumer check. The current binding paths are implementation choices;
consult the current platform binding documentation before selecting a different
source type. The current [binding documentation](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-bind-data)
lists Eventhouse, KQL database, lakehouse, mirrored database, semantic model,
SQL database and Warehouse sources. Semantic-model binding requires Read and
Build permission. Those platform options do not mean this deployment has
implemented each one; its model is bound to the two reviewed lakehouses.

## 25–28 — Give the ontology an explicit lifecycle

Describe the lifecycle as model definition, physical binding, metadata discovery,
validation, publication and consumer verification. These stages need their own
state because a saved draft can differ from the version a consumer uses.

The bootstrap records owned item IDs and refuses ambiguous collisions. During
publication, the REST workflow rebinds definitions, verifies their readback,
discovers real source elements, selects required tables and columns, publishes
the agent, and checks the published bindings. A completed create call is only
an item-creation result; it is not successful publication or query execution.

Plan changes by their impact. A new descriptive property may need an ontology
and context update. A changed key can affect relationships, transformation
contracts and downstream query behavior. A source move requires new bindings.
Changing the serving image is a separate lifecycle from all of these.

Keep the reviewed definition and the target configuration together. Use
controlled updates and readback rather than portal edits that silently diverge
from source. Recovery means resuming a known stage or restoring compatible
configuration; it does not mean blindly recreating an item after a timeout.

## 28–31 — Distinguish agent context from graph materialization

The implemented data-agent path is table-backed and includes ontology context.
The ontology supplies semantic meaning; the data agent selects an underlying
data source and generates the relevant query. Microsoft documents SQL, KQL and
DAX execution against underlying sources under the requesting user's permissions.
It does not describe ontology context as a separate ontology query execution
endpoint. See [ontology sources for data agents](https://learn.microsoft.com/fabric/data-science/data-agent-ontology-sources).

Platform context refresh, source-data refresh and this project's definition
publication are separate operations. A table change, a model change and an
agent-context update need not become visible at the same instant. The documented
context refresh can be automatic or manual; it does not run this project's
source-ingestion pipeline.

Optional ontology graph materialization is another path. It explicitly projects
eligible entity and relationship data into a graph and has its own source
requirements, selected subset and refresh schedule. Current documentation
requires keys and eligible Delta-backed lakehouse or mirrored-database data,
with one backing table per projected entity. Those are graph-projection
constraints, not universal ontology-binding limits. A backing Graph Model is
observed in the workspace, with creation origin unverified. This workflow does not explicitly
configure or validate graph materialization, graph queries or graph refresh.
An item or semantic relationship diagram alone does not establish those outcomes. See
[ontology graph materialization](https://learn.microsoft.com/fabric/iq/ontology/how-to-use-ontology-graph).

The remote service also exposes a separate ontology MCP route. Its current
unresolved delegated authorization outcome is distinct from the working
published data-agent route. Use the latter for the live request; show ontology
model and bindings in Fabric without pretending a failed execution route works.

## 31–34 — Assign prerequisites and ownership

Start from a customer-owned environment, not an empty subscription. The operator
needs an eligible active Fabric capacity, an intended tenant/workspace boundary,
approved source connections and data, and the permissions required to create
and administer the selected items. The application user separately needs access
to the sources it queries. Administrative access is not a substitute for a
proper consumer authorization design.

| Surface | What this implementation creates or manages | What remains customer/operator-owned |
| --- | --- | --- |
| Fabric workspace / capacity | Resolves the reviewed workspace or creates a separately named workspace when configured | Capacity provisioning, eligibility, sizing and lifecycle; authorization of the target workspace |
| Fabric items | Eventhouse/KQL database, two lakehouses, ingestion/refresh pipelines, normalization notebook, ontology and agent | Approved input data, connection credentials, refresh policy and source contracts |
| Snowflake | Configured database/schema/table definitions and scoped reader role/user/grants through its Terraform root | Existing account and warehouse, administrative authentication, approved row loading and credential renewal |
| Azure runtime | Container Apps, registry, identity, vault/storage references, logging/network and optional monitoring resources | Subscription policy, deployment permissions, operational owners and cost decisions |
| Entra registration | Separate reviewed registration workflow supplies application identities and configured consent relationships | Administrator authorization, user consent/access, credential custody and rotation |
| Published definitions | REST workflow owns Generation 2 ontology and data-agent publication | Model-change review and independent consumer acceptance |

Source rows, tokens, private keys and Terraform state are not portable
presentation artifacts. The curated code package needs separately authorized
inputs. Official Fabric skills can assist authoring and operations; they are not
all of this runtime. Project Osmos is a separate optional engineering capability,
not a deployed component of this workflow.

## 34–38 — Deploy in reviewable phases

Walk through the [client deployment guide](../client-deployment.md) as a sequence
of changing system states. Avoid presenting a wall of shell commands.

1. **Supply and validate inputs.** Choose target names, tenant/workspace or
   capacity, source connections, schemas and approved staged CRM inputs. Check
   prerequisites before asking a provisioning command to create anything.
2. **Inventory and plan.** Resolve the target workspace and items, distinguish
   known IDs from new resources, and freeze the reviewed specification and
   definition versions. A matching name is not permission to adopt an unknown item.
3. **Create the data path.** Create or verify staging, lakehouses, pipelines and
   notebook. Record actual item IDs. Wait for dependent endpoints and verify
   saved definitions. This phase does not publish the ontology/agent.
4. **Seed and initialize.** Stage the approved immutable CRM inputs and their
   deployment marker; initialize the required Eventhouse schemas. Publishing
   Delta logs follows their referenced data files.
5. **Run the Fabric refresh.** Submit once, retain the job handle and inspect
   its terminal state. The work runs in Fabric after submission; the operator's
   shell does not need to remain the execution engine.
6. **Verify the outputs.** Compare live engineering and Snowflake source/target
   contracts. Stop on stale, incomplete or differently scoped verification.
7. **Publish, adopt and bind the consumer.** Publish the model/agent, adopt
   infrastructure into its intended Terraform state, and bind the Azure runtime
   to the exact generated Fabric IDs and agent tool name.

The Azure side is staged as well: reviewed foundation, authorized application
registration and credential references, committed image build, reviewed service
plan, apply, then authenticated verification. The customer can understand and
approve a concrete change at each boundary. No deployment shortcut should
silently grant wider access or replace an unexpected existing resource.

## 38–41 — Publish definitions and adopt infrastructure

Terraform and the REST publisher have complementary responsibilities in this
repository. Terraform manages the infrastructure resources represented by the
pinned providers. The Generation 2 ontology/data-agent definition paths are
owned by the versioned REST publication workflow; the current Fabric Terraform
module adopts their metadata without attempting to overwrite those definitions.

The Fabric adoption inputs include the created item IDs and definition paths.
Import associates existing resources with the intended state; it does not mean
creating another copy. Pipeline and notebook definitions are represented where
the module supports them. KQL database adoption checks its actual parent
Eventhouse and database type while respecting the provider's create-only
configuration behavior.

Keep Azure, Fabric and Snowflake state boundaries explicit. Review a plan
before apply and confirm the next plan is unchanged. This protects the
infrastructure workflow; it does not prove fresh data, selected source columns
or correct generated answers. `prevent_destroy` is a Terraform configuration
guard, not a universal Fabric portal deletion lock.

The final handoff copies the generated workspace/item IDs and exact published
agent tool name into the Azure configuration. Correct IDs with an old tool
name still produce a broken integration. A fresh authenticated request confirms
that the deployed runtime reaches the intended published consumer.

## 41–43 — Preserve user access through the query path

The remote MCP service validates the caller's token and approved client, then
uses delegated access to reach Fabric as that user. Managed identity accesses
Azure dependencies such as the job store and vault; it is not the user's
Fabric data authority. The caller still needs the relevant downstream rights.

A long-running question becomes a bounded owner-scoped job. The client receives
a handle and polls that handle, rather than submitting another copy of the
question. Temporary results are stored with an expiry. Worker leases support
interruption detection, and cleanup releases admission slots. The service does
not persist the user's token for later replay.

The MCP Apps view renders the existing returned evidence without issuing new
source queries. The model's explanation and the literal source fields are
different outputs. For this session, use the rehearsed native Claude client;
a separate browser-host rendering limitation remains open. Keep access testing,
policy changes and credential work outside the demonstration window.

## 43–49 — Show the engineering path

Launch the approved ordinary question in native Claude at the beginning of the
walkthrough, then let it run while explaining Fabric. The question is only the
consumer trigger; do not spend the session analyzing its commercial conclusion.

Move through the preloaded workspace inventory, refresh pipeline designer,
Eventhouse query, normalization notebook and lakehouse table schema. For each
screen answer three questions: what is its input, what work happens here, and
what does the next component consume? Show existing definitions and a completed
run; do not launch a refresh or edit source data in this short window.

In Eventhouse, use a narrow, prepared read-only query to contrast staging rows
with the latest entity projection. In the notebook, show the workspace guard,
exact-key transformation, explicit schema and Delta write/readback. In the
lakehouses, show the resulting fields and types, plus recorded snapshot/version
context. Avoid a grid of every source row. The deployed source binding and
schema are the point of the demonstration.

The [operator runbook](demo-runbook.md) assigns exact screen times and fallback
rules. A prepared screenshot or completed run can explain a stage, but must not
be described as a newly executed refresh.

## 49–54 — Show ontology, publication and deployment

In the ontology authoring view, select one entity, its key, one backing property
and one relationship. Locate the corresponding lakehouse column. Then open the
published data agent's source selection and distinguish it from a saved draft.
This connects the logical model to the actual query surface.

Use a sanitized repository view for the deployment boundary: the specification
shape, the create/verify/publish stages, and the Terraform ownership map. Do not
open populated runtime variables or Terraform state. Explain how generated IDs
and the exact agent tool name cross the handoff. No apply or publication action
is required to demonstrate an already deployed system.

Return to the native client's completed result. Show the one question's tool
submission/polling sequence and the evidence card's literal field labels. State
that the agent used the published sources; it did not refresh the upstream
systems at question time. Keep generated prose separate from the returned
fields. If the result is not complete at the scheduled return, follow the
bounded fallback rather than adding a second query or a corrective answer prompt.

## 54–57 — Operate the data product on day two

Organize operations by failing layer. A healthy MCP endpoint with a paused
Fabric capacity is an upstream-dependency problem. A failed Copy activity is
an ingestion problem. A schema mismatch is a contract problem. An unpublished
source selection is a consumer-binding problem. An expired connection credential
is an identity problem. Diagnose the layer before retrying or changing access.

Assign an owner to refresh cadence and freshness, model/publication changes,
query-serving health, credentials, capacity and cost. The current monitoring
rules are portal-only, with no notification recipients configured. Local
Terraform state needs protected backups; collaborative operation needs a
secured backend with locking. Credential rotation is an explicit operating
procedure, not a side effect of rerunning bootstrap.

For a source refresh, inspect the existing job before resubmission. For an
interrupted query, retrieve its terminal state rather than silently replaying
it. For a service rollout, retain the prior compatible image/configuration,
review the exact plan, verify serving health and run the intended query. An
image rollback does not undo source writes or reverse a schema migration.
Atomic local checkpoints protect a complete previous journal; an uncertain
remote create before its first checkpoint still requires reconciliation.

Use [cloud operations](../cloud-operations.md) for the procedures and
[credential rotation](../credential-rotation.md) for the separate identity work.
Keep receipt inventories and test counts in operator material, not on the
customer's main architecture slides.

## 57–60 — Make the client's next decisions concrete

Close with the decisions that change the architecture: which source systems
and approved connections will supply data; Copy versus replication/shortcut
requirements; acceptable refresh latency; model/key/schema ownership; consumer
users and data permissions; and who operates capacity, credentials and recovery.

Use questions to locate the next engineering task. Does a source require an
incremental model? Does the client need an entity graph, table-backed querying,
or both? Which transformations are shared data products rather than agent-only
preparation? Which definitions can the chosen provider own, and which require
a versioned API workflow? The answers shape a deployment plan; they are not an
implicit agreement to create new access or a production service.

The demonstrated reference has a working bounded native data-agent path.
Optional graph materialization, the separate ontology MCP authorization route,
remaining independent access cases and complete client release acceptance are
separate matters. Keep those boundaries in the handoff while making the
implemented Fabric engineering path clear and useful.

## References for the presenter

Use the [source map](source-map.md) for implementation pointers and current
platform documentation. The main technical references are the
[architecture](../architecture.md), [deployment sequence](../client-deployment.md),
[Fabric/Snowflake ownership](../../infra/README.md), [Azure deployment](../../infra/azure/README.md),
[normalization source](../../scripts/fabric_normalize_engineering.py),
[ontology template](../../fabric/templates/CompanyBrainOntology), and
[operating guide](../cloud-operations.md). The current live result and unresolved
limits belong in [live status](../LIVE_STATUS.md), not in a timeless claim that
all routes or clients work. The client paper contains no private environment
configuration, credentials or source-record values.
