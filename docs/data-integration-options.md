# Data integration choices

Reviewed on **7 November 2026**. The chosen target is one consumer Lakehouse,
with eleven curated `dbo` Delta tables and six native Snowflake mirror shortcuts
in `snowflake`. Four raw KQL shortcuts live separately under `Files/raw`.
The data path has passed fresh source/target and shortcut-binding checks.
Ontology and combined-refresh definitions are updated; agent draft selection
readback and publication are still pending. The legacy items have not been
retired, and native ontology MCP authorization remains unresolved.

## The chosen paths

| Path | Data movement and access | Current implementation boundary |
| --- | --- | --- |
| Jira/generated GitHub → KQL → notebook → `dbo` | Batch REST Copy and generated engineering records feed KQL; the notebook normalizes eleven tables in the existing Lakehouse. | A five-activity combined refresh embeds the work directly. No new streaming producer, real GitHub connector or live CRM connector is introduced. |
| Snowflake → native mirror → `snowflake` shortcuts | Six ordinary managed tables replicate into a Fabric mirrored database; six internal OneLake shortcuts expose them in the same consumer Lakehouse. | All 287 synthetic rows and 61 business columns matched the source through the shortcuts. This is replication followed by a pointer, not zero-copy end to end or direct SQL federation. |
| KQL OneLake availability → `Files/raw` | Four internal shortcuts expose raw Jira/generated-GitHub export paths for inspection. | Availability and retention are independent of source ingestion. These are not additional ontology/agent tables and do not make a batch source real time. |
| Legacy Snowflake Copy → landing Lakehouse | Six Copy activities materialized typed rows in a second Lakehouse. | Retained compatibility and historical verified baseline; the old landing item and standalone Copy pipeline remain pending explicit retirement review. |
| Direct Iceberg shortcut | Access compatible Iceberg metadata and table files in authorized supported storage. | An alternative for eligible Iceberg sources. The current ordinary Snowflake tables do not expose that storage contract. |

Microsoft documents native replication of managed Snowflake tables through
[Snowflake mirroring](https://learn.microsoft.com/en-us/fabric/mirroring/snowflake).
The source still needs the documented connection, access, change-tracking and
stream prerequisites. Freshness, warehouse activity, recovery and operating
costs require deliberate ownership; this project makes no general real-time or
cost-saving claim. See the [limitations](https://learn.microsoft.com/en-us/fabric/mirroring/snowflake-limitations)
and [operating FAQ](https://learn.microsoft.com/en-us/fabric/mirroring/snowflake-mirroring-faq).

[Direct Iceberg access](https://learn.microsoft.com/en-us/fabric/onelake/onelake-iceberg-tables)
requires compatible metadata, Parquet files, storage access and supported table
features. A Lakehouse shortcut to an already replicated Fabric mirror is a
different access pattern. Do not call the former Copy pipeline a shortcut or
present native mirroring as direct access to ordinary Snowflake table files.

[KQL OneLake availability](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/event-house-onelake-availability)
exposes a separate Delta representation governed by its availability policy and
retention. A readable raw shortcut is not evidence of a continuous Jira or CRM
event producer. In this reference, the combined pipeline remains batch and the
CRM inputs remain staged Era snapshots.

## Contracts survive consolidation

The [explicit table-location manifest](../scripts/table_locations.py) maps the
seventeen semantic tables to their exact item, schema and storage mode. It is
shared by deployment, source validation, ontology binding and agent selection.
The mirror's observed string `METADATA$ROW_ID` is retained in physical-schema
proof and excluded from the business contract; unknown extra fields, missing
fields and type mismatches do not receive that exception.

The Generation 2 model retains fifteen entities and its semantic identities.
The agent target is one Lakehouse datasource with seventeen selected tables,
plus ontology context. The raw Files shortcuts are outside that surface.
Data checks, definition updates, schema discovery, publication, consumer testing
and resource retirement remain distinct transitions. A data-plane pass is not
permission to skip the later checks. See the [deployment/cutover workflow](client-deployment.md).

The initial Copy path was implemented without a recorded comparison against
mirroring and shortcuts. That comparison was missed; it does not show that
shortcuts were unavailable or Copy was cheaper. The current consolidation now
uses the native-mirror path suited to these ordinary source tables, while
preserving the earlier baseline and explicit recovery/retirement boundaries.
The cutover completed on 7 November 2026 and a combined Jira + Snowflake + CRM
question was answered end to end through the Fabric IQ data-agent MCP endpoint.

## Official skills and Project Osmos

Microsoft's [Fabric skills](https://github.com/microsoft/skills-for-fabric) are
instructions for AI assistants working with Fabric. Historical ontology work
used the official authoring workflow, adapting its older JSON guidance to the
current Generation 2 TMDL contract. Skills guide the assistant; they are not a
deployed runtime, and not every component here is an official skill
implementation. Deployment, verification, Terraform adoption and the Claude bridge
include custom project code.

[Fabric data engineering agent (Project Osmos)](https://learn.microsoft.com/en-us/fabric/data-engineering/data-engineering-agent-overview)
can be evaluated separately for curation, notebook work and validation once data
is available in Fabric. It remains optional and unimplemented in this workflow.
It does not replace source-path selection, scoped access, data contracts or
independent verification.
