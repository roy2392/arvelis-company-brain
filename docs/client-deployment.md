# Deploy a Company Brain reference environment

Use the single-Lakehouse option below for one consumer surface: eleven normalized engineering/CRM tables in `dbo`, six native-mirror shortcuts in `snowflake`, and optional raw RTI shortcuts under `Files/raw`. The ontology and published data agent use the same seventeen semantic tables. The workflow discovers real item IDs and keeps source services separate from that consumer Lakehouse.

The existing two-Lakehouse example remains supported and is the default when `lakehouse_layout` is omitted. It creates eleven authored items, including a separate Snowflake landing Lakehouse and Copy pipeline. Single layout creates or reuses seven authored items: Eventhouse, KQL database, one Lakehouse, normalization notebook, combined refresh pipeline, ontology and data agent; the native mirror is an existing eighth source item. Neither route silently overwrites unrelated items.

The supported `bundled-demo` profile has a deliberate boundary. Jira is read through a supplied REST connection. GitHub activity is generated from Jira with `IsSynthetic=true`. CRM accounts and cases are a dated, committed demonstration snapshot. The six Snowflake tables contain explicitly synthetic scenarios joined to those exact CRM/Jira identifiers. Supplying unrelated production Jira or Snowflake data is not a supported shortcut: its schema, join identities, business rules, labeling and verification contract must be adapted and reviewed first. There is no live GitHub or CRM connector in this profile.

## Prerequisites

- An existing supported Fabric capacity, with permission to assign a new workspace; Fabric tenant settings and licensing must permit Eventhouse, notebooks, ontology and data agents. The bootstrap does not create, resize or resume capacity.
- A deployment identity with workspace/item creation permissions, connection use permission, Eventhouse management/query access and OneLake read/write access. Authenticate Azure CLI to the intended tenant. A client can run the same commands in an authorized deployment runner; no specific Mac or local project path is required.
- A Fabric REST connection whose base URL exposes the Jira `/rest/api/3/search` response contract. The reference Era proxy uses `jira_auth_mode: runtime-bearer` and an ephemeral `ERA_ACCESS_TOKEN`. The token has no definition default and is never saved by this workflow. For a client connection that securely manages its own authentication, set `jira_auth_mode: connection`; the explicit Authorization header and token parameter are omitted. The connector's pagination and schema must match the committed Jira pipeline.
- A tested Fabric Snowflake connection with SELECT on the six demo tables. The native-mirror option also requires the scoped stream/change-tracking setup below. Supply the connection ID; the bootstrap does not manufacture or recover credentials. The separate [Snowflake Terraform root](../infra/README.md) provisions/adopts the database, table schemas, reader and scoped grants. Seed the target deliberately with separately authorized data. Private keys stay outside Git and Terraform state.
- Python and the pinned repository dependencies. Install `requirements.txt` into a virtual environment. Terraform is required for the final adoption stage, not for running a refresh.

The curated client archive excludes customer records and historical exports. It
includes schema/instruction-only `fabric/templates` with placeholder source IDs
and no discovery trees or publication history, and neutral `config/contracts`
for the engineering/Snowflake schemas and Snowflake row counts. It still requires
a separately approved private CRM input bundle. Set `engineering_snapshot_path`
to its absolute directory path in the specification (the directory
containing the `customer_accounts` and `support_cases` Delta tables). These must
describe the reviewed reference contract and the identifiers present in the
supplied Jira/Snowflake data. The private repository defaults to its existing
reviewed inputs; a missing bundle fails before any cloud mutation. The release
archive alone is an implementation package, not a claim that customer data is
licensed for redistribution or that arbitrary input schemas are compatible.
Advanced deployments may also set `ontology_template_path`,
`agent_template_path` and `engineering_manifest_path` to separately reviewed
definition directories and a compatible schema manifest.

## Single-Lakehouse source prerequisites

Start from [the single-Lakehouse specification](../config/client-deployment.single-lakehouse.example.json). Replace every placeholder, including absolute private input paths. This example requires an **existing workspace already assigned to a supported capacity**, with its exact name and ID. It does not promise a single command that creates a new workspace, native mirror and RTI source together.

1. Provision or select the native Snowflake mirror separately in that workspace. Its connection must have warehouse/database/schema USAGE, SELECT on exactly the six reference tables and CREATE STREAM in their one schema. A deployment administrator enables change tracking on those six tables. The Snowflake Terraform option `enable_fabric_mirroring=true` adds that scoped privilege and tracking without renewing the existing reader or granting table ownership, data writes or future-table SELECT. Review its plan before apply.
2. Review the mirror definition's exact connection, database, schema and six-table selection. Retain its `mirroring.json` outside Git and set `snowflake_mirror.definition_path` to that file. Set the matching mirror ID/name and actual schema-qualified OneLake paths in `shortcut_sources.snowflake`. Start/enable the mirror separately and verify that all six Delta tables are readable and current. The included `fabric_source_shortcuts.py create-mirror` is a separate scoped create/adopt helper; it does not start the mirror and is not called by bootstrap.
3. If using the four optional raw RTI shortcuts, supply an existing KQL database/Eventhouse source whose OneLake availability is already enabled and readable for `JiraIssues`, `GitHubRepositories`, `GitHubPullRequests` and `GitHubCommits`. [The scoped KQL statements](../sql/enable-rti-onelake.kql) are an explicit operator step, not an automatic bootstrap action. Read back the mirroring policy and table availability before proceeding. The requested latency is not a freshness guarantee.

The `rti` section is optional; remove it if these raw source pointers are not needed. It must name the actual existing source. The script does not redirect those pointers automatically when it creates a new KQL database. To point at this deployment's own batch-fed database, pre-provision the Eventhouse/database with the exact planned names (`<prefix>Eventhouse`, `<prefix>Events`) and review their reuse and IDs in the plan. A separately supplied RTI source remains a separate provenance source.

The Lakehouse owns eleven normalized Delta tables. The six Snowflake table shortcuts point into the existing native mirror, which replicates source changes independently. Raw RTI shortcuts are not agent-selected semantic tables. Normalization still reads KQL and materializes the engineering tables; the pointers do not turn the batch Jira feed into streaming ingestion or create a cross-source transaction.

## Plan and create

Copy the chosen specification into an ignored working directory: [single Lakehouse](../config/client-deployment.single-lakehouse.example.json) with the prerequisites above, or [legacy two Lakehouses](../config/client-deployment.example.json). Replace the tenant, workspace/capacity and connection UUIDs, choose the item prefix, and confirm the Snowflake identifiers. Use a separate output directory for each deployment. For the legacy route, an existing empty workspace can be selected by its `workspace_id` and exact `workspace_name`.

```sh
python scripts/deploy_fabric_solution.py plan \
  --spec work/client/spec.json --output work/client
```

Review `work/client/plan.json`: intended tenant/capacity, exact target name, seven single-layout or eleven legacy item actions, zero deletes, source connections and every supplied shortcut source. Creation checks the specification and template hashes again. Unexpected name collisions fail instead of silently adopting somebody else's item. A journal captures each successful creation so a retry resumes known IDs. Do not remove the journal to bypass a collision or a partially completed operation.

```sh
python scripts/deploy_fabric_solution.py create \
  --output work/client --apply-reviewed-plan
python scripts/deploy_fabric_solution.py seed-engineering \
  --output work/client --apply-reviewed-plan
python scripts/deploy_fabric_solution.py initialize-events \
  --output work/client --apply-reviewed-plan
```

`seed-engineering` stages only the two CRM Delta snapshots under `Files/bootstrap`, using create-only uploads and full SHA-256 readback. It refuses conflicting files and targets not created by this deployment. `initialize-events` creates missing Jira/GitHub tables and checks exact existing schemas without destructive schema alteration. Source data and credentials in the original environment remain external dependencies.

In single layout, `create` also creates or verifies the reviewed internal shortcuts, so their source prerequisites must be ready before that command. The following commands provide explicit idempotent reconciliation and read-only verification afterward:

```sh
python scripts/deploy_fabric_solution.py create-shortcuts \
  --output work/client --apply-reviewed-plan
python scripts/deploy_fabric_solution.py verify-shortcuts --output work/client
```

This stage checks the saved specification/journal, source item types and every target path. Existing matching shortcuts are reused; conflicting targets stop before any creation. It creates six Snowflake shortcuts and, when configured, four RTI shortcuts. Binding readback is not row-content verification; the fresh source/target checks below remain mandatory.

## Run the cloud refresh

For `runtime-bearer`, provide `ERA_ACCESS_TOKEN` through your existing secure shell/runner secret injection or enter the SecureString input in Fabric's pipeline UI. Do not paste the value into a command, specification, notebook, pipeline default or Terraform. The `connection` mode requires no bearer input.

```sh
python scripts/deploy_fabric_solution.py start-refresh \
  --output work/client --apply-reviewed-plan
python scripts/deploy_fabric_solution.py status --output work/client
```

The first command submits once and immediately saves `refresh-job.json`. Subsequent calls return that same job; they do not launch duplicate work. Poll `status` until `Completed`. The combined pipeline copies Jira into Eventhouse, generates labeled GitHub rows and runs the Fabric normalization notebook after its dependencies succeed. In legacy layout it also copies Snowflake; in single layout it never writes into the Snowflake shortcut tables, and the native mirror runs independently. Batch ingestion and normalization execute in Fabric after submission, with pipeline concurrency limited to one. The notebook obtains its KQL credential from Fabric NotebookUtils and writes only the marked target lakehouse.

The runner uses Data Factory's `executionData.parameters` dictionary for runtime
inputs. The generic scheduler's top-level `parameters` list is a different
contract and returned `FeatureNotAvailable` in the validated tenant. This does
not require broader permissions or persisting a token default.

For an explicitly authorized migration from a legacy Jira pipeline that already
stores the SecureString default, `start-refresh` also accepts the pair
`--jira-credential-source-workspace-id` and `--jira-credential-source-pipeline-id`.
The helper verifies the source connection binding, reads the value only in
memory and sends it as a runtime input. It never exports that definition,
persists the value, or updates the source. Errors are sanitized. This migration
option does not add a default to any new pipeline; new client deployments should
use a secured connection or normal runtime secret injection.

For a subsequent refresh, use the deployed `RefreshCompanyBrain` pipeline in Fabric, supplying the runtime input when needed. Schedule only a connection-authenticated pipeline or an approved external scheduler that injects the ephemeral input securely. The repository intentionally ships no schedule containing a stored bearer token. For another CLI-tracked run, archive the completed job record first; never remove an active/unknown job record to force a second run.

## Verify, publish and test

The engineering verifier reads every live target Delta row and its physical schema, and compares it with current Eventhouse query results plus the immutable CRM contract. An upstream change during verification fails the check; refresh again and rerun it. No local table fixture is accepted as evidence of a live target.

```sh
python scripts/deploy_fabric_solution.py verify-engineering --output work/client
python scripts/snowflake_fabric.py --config work/client/runtime-config.json verify \
  --server YOUR_ACCOUNT.snowflakecomputing.com \
  --private-key-file /secure/outside-repository/reader.p8 \
  --output work/client/snowflake-verification.json
python scripts/deploy_fabric_solution.py publish --output work/client \
  --verification work/client/snowflake-verification.json --apply-reviewed-plan
python scripts/deploy_fabric_solution.py verify --output work/client \
  --verification work/client/snowflake-verification.json
```

Both verification reports must be fresh, complete and scoped to the intended workspace/table locations. Snowflake verification independently authenticates the source, checks all 287 demo rows, exact keys, references, synthetic flags, physical schemas and content hashes. In single layout, it reads the six shortcuts and compares all 61 business fields; only the specifically verified string `METADATA$ROW_ID` is excluded, with its physical column definition retained in the report. Publication cannot bypass these gates. The ontology is rebound to the resolved table locations. The agent discovers table/column IDs, selects the seventeen semantic tables and required columns, publishes, then checks definition and binding readback. Single layout uses one datasource; raw RTI pointers and mirror row metadata are not selected business evidence.

Finally bind the remote MCP deployment to this environment's generated
`runtime-config.json` using the offline `bind-fabric` step in the
[Azure deployment guide](../infra/azure/README.md#deploy-in-reviewable-stages).
That step copies the exact generated agent tool name together with the four
Fabric item/workspace IDs and rejects a different tenant. Do not retain a tool
name from another deployment just because the new IDs are correct. Then ensure
the querying user has the required Fabric access and run the cross-source smoke
prompts through an authenticated MCP client. `published-bindings-verified` alone
is not a successful business-answer test. Preserve the successful job,
verification and MCP evidence with the release; sanitize it before committing.

Complete the [cloud operator handoff](cloud-operations.md) before delivery,
including named ownership, credential rotation, source freshness, monitoring,
and an exercised recovery procedure. The curated package includes this guide.

## Adopt the reviewed topology with Terraform

Publication generates `fabric.auto.tfvars.json` with the actual item IDs and exact pipeline/notebook paths. Single layout disables the separate landing/Copy resources, includes the seven authored items, the explicitly configured existing mirror and the six or ten shortcuts. Legacy layout includes its eleven authored items. The workspace/capacity remain external, read-only dependencies. Ontology/data-agent metadata are adopted; their Generation 2 definitions and publication remain owned by the REST workflow because the pinned provider cannot represent those definition paths.

Initialize a separate state location for this new environment. Do not reuse the original demonstration's state. Use an encrypted remote backend with locking for a shared deployment.

```sh
terraform -chdir=infra/fabric init \
  -backend-config="path=/secure/state/client-fabric.tfstate"
terraform -chdir=infra/fabric plan \
  -var-file="/absolute/path/to/work/client/fabric.auto.tfvars.json" \
  -out=client-adoption.tfplan
terraform -chdir=infra/fabric apply client-adoption.tfplan
terraform -chdir=infra/fabric plan \
  -var-file="/absolute/path/to/work/client/fabric.auto.tfvars.json" \
  -detailed-exitcode
```

Review the saved plan before apply. Expected adoption has no replacement or deletion. A subsequent exit code 0 is the no-change check. Provider definition normalization may require reviewing a difference; do not disable protections or accept a replacement to force a clean plan. State, variables containing environment IDs, plans, runtime inputs and private keys stay outside Git. Every managed item has `prevent_destroy`; this protects configured Terraform operations, not deletion through the Fabric portal.

The pinned provider does not reconstruct KQL database creation configuration on
import. The module preserves that create-only field and checks the actual
database type and parent Eventhouse with a Terraform postcondition. A mismatched
parent or type fails the adoption check. This avoids recreating an existing
database merely to populate provider state. See the
[provider's create-only configuration contract](https://microsoft.github.io/terraform-provider-fabric/resources/kql_database/).

## Cut over an existing two-Lakehouse deployment

Use `cutover_single_lakehouse.py` for an existing reviewed environment, not `create` to overwrite its consumers. Prepare the single-layout runtime mapping offline, establish the mirror/shortcut prerequisites and collect fresh complete engineering and Snowflake source/target reports. `capture` saves an immutable baseline; `plan` produces a hash-bound offline definition change; `apply` requires that exact reviewed hash. It preserves the published agent until table selection is verified, journals mutation intent and operation handles, and stops on ambiguous submission or unrelated drift. It does not launch a refresh, rebind Azure or delete resources.

After publication, rebind Azure from the verified runtime configuration and run a fresh authenticated business query. Then `plan_single_lakehouse_retirement.py` can prepare a private review for exactly the old landing Lakehouse and three redundant standalone pipelines. It backs up definitions, checks scoped references and active jobs, and has no delete command. Its retained-item scan is not an external-consumer inventory. Retire only explicitly reviewed items after the end-to-end check; keep generated backing items and SQL endpoints with their parents. Reconcile provider 404s and the final single-layout variables with a fresh Terraform plan afterward. Do not remove state preemptively or disable `prevent_destroy` to force a clean plan.

## API references

- [Fabric item creation](https://learn.microsoft.com/rest/api/fabric/core/items/create-item)
- [Eventhouse and KQL database provisioning](https://learn.microsoft.com/fabric/real-time-intelligence/eventhouse-deploy-with-fabric-api)
- [Pipeline definition and notebook activity contract](https://learn.microsoft.com/rest/api/fabric/articles/item-management/definitions/datapipeline-definition)
- [Job submission and parameters](https://learn.microsoft.com/rest/api/fabric/core/job-scheduler/run-on-demand-item-job)
- [Microsoft Data Factory pipeline execution-data example](https://github.com/microsoft/DataFactory.MCP/blob/main/docs/pipeline-management.md#run_pipeline)
- [Notebook creation](https://learn.microsoft.com/rest/api/fabric/notebook/items/create-notebook)
- [Data-agent source discovery](https://learn.microsoft.com/rest/api/fabric/dataagent/staging/list-datasource-elements)
