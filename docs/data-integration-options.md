# Data integration choices

Reviewed on **7 November 2026**. The current deployment uses Fabric Copy
pipelines and notebooks. Mirroring, Iceberg shortcuts, and Project Osmos below
are alternatives to evaluate; no migration has been performed.

## What is implemented

Microsoft's [Fabric skills](https://github.com/microsoft/skills-for-fabric) are
reusable instructions for AI assistants working with Fabric. This project's
historical ontology work used the official ontology authoring workflow, adapting
its older JSON guidance to the current Generation 2 TMDL contract. That does not
mean every component is an official skill implementation. Deployment, source
verification, Terraform adoption, and the remote MCP service include custom
project code. Skills guide the assistant; they are not the deployed data plane.

The [refresh workflow](../scripts/deploy_fabric_solution.py) reads Jira through
a REST connection into Eventhouse, generates explicitly synthetic GitHub
activity, copies Snowflake tables, and runs a Fabric normalization notebook.
CRM accounts and support cases are supplied demonstration snapshots. **Project
Osmos is not deployed or invoked by this workflow.**

The six Snowflake sources are ordinary managed tables, defined by
[`snowflake_table` resources](../infra/snowflake/main.tf), rather than Iceberg
tables. They contain 287 explicitly synthetic rows covering contracts, health,
retention, features, issue-feature links, and demand. The
[Snowflake integration](../scripts/snowflake_fabric.py) uses six native Copy
activities with workspace staging and explicit type conversion into a separate
OneLake landing lakehouse. Independent checks compare complete source contents,
keys, references, and physical column types. Refresh is manual.

This verified Copy path was implemented without a recorded comparison against
mirroring and shortcuts. That comparison was missed. The record does not show
that shortcuts were unavailable, that Copy was cheaper, or that Copy is the
preferred long-term design.

## Snowflake paths to compare

| Path | Data movement and access | Fit for this project |
| --- | --- | --- |
| Current Copy pipeline | Reads the six Snowflake tables and materializes a refreshed copy in the landing lakehouse. | Implemented and verified; freshness depends on running the refresh. |
| Native Snowflake mirroring, then lakehouse shortcuts | Replicates ordinary Snowflake table data into a Fabric mirrored database in OneLake. A lakehouse shortcut can reference the mirrored tables for downstream bindings. The shortcut does not eliminate the Snowflake-to-OneLake replication. | Evaluate first for the existing ordinary tables; validate the shortcut, ontology, and agent bindings in an isolated target. |
| Direct Iceberg table shortcuts | References compatible Iceberg table files in supported storage; OneLake virtualizes their metadata for Fabric workloads. | Requires Iceberg tables and authorized access to their underlying compatible storage. The current ordinary tables do not supply those files. |

Microsoft documents continuous replication of managed Snowflake tables through
[Snowflake mirroring](https://learn.microsoft.com/en-us/fabric/mirroring/snowflake).
Its Iceberg support uses underlying storage access instead; mirroring ordinary
tables and accessing existing Iceberg files are different paths. Direct
[Iceberg shortcuts](https://learn.microsoft.com/en-us/fabric/onelake/onelake-iceberg-tables)
require compatible table metadata, Parquet files, storage access, and supported
table features. Neither path has been validated for this deployment.

## Recommended evaluation

Evaluate native mirroring first because it addresses the existing ordinary
tables without requiring an Iceberg conversion. Compare freshness, source and
Fabric permissions, supported types, update/delete behavior, operating costs,
and recovery with the verified Copy baseline. Mirroring has additional source
requirements, including stream creation; the current reader's six SELECT grants
and parent USAGE grants must not be assumed sufficient. Source security also
needs deliberate configuration in Fabric. These are evaluation findings from
the [mirroring documentation](https://learn.microsoft.com/en-us/fabric/mirroring/snowflake),
not permission changes made by this project.

Preserve exact customer/Jira keys, synthetic labels, source fidelity checks,
ontology relationships, and the combined-answer test when evaluating either
path. Confirm deployment API and Terraform provider coverage before promising
automated adoption. Cost savings, migration completion, and provider support
have not been established.

[Fabric data engineering agent (Project Osmos)](https://learn.microsoft.com/en-us/fabric/data-engineering/data-engineering-agent-overview)
can be evaluated separately for curation, normalization, and validation after
data is available in Fabric. It can run persistent tasks, create/test Spark
notebooks, and validate results. It is a preview capability, not a substitute
for choosing the source ingestion path or verifying its access boundary. Its use
here remains optional and unimplemented.
