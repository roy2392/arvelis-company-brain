# Deploy a Company Brain reference environment

This workflow creates a separately named Fabric environment and discovers its real item IDs. It deploys the complete reference topology: Eventhouse, KQL database, engineering and Snowflake lakehouses, Jira ingestion, synthetic GitHub generation, Snowflake ingestion, a normalization notebook, a combined refresh pipeline, the Generation 2 ontology and its published data agent. It never overwrites the original demonstration workspace.

The supported `bundled-demo` profile has a deliberate boundary. Jira is read through a supplied REST connection. GitHub activity is generated from Jira with `IsSynthetic=true`. CRM accounts and cases are a dated, committed demonstration snapshot. The six Snowflake tables contain explicitly synthetic scenarios joined to those exact CRM/Jira identifiers. Supplying unrelated production Jira or Snowflake data is not a supported shortcut: its schema, join identities, business rules, labeling and verification contract must be adapted and reviewed first. There is no live GitHub or CRM connector in this profile.

## Prerequisites

- An existing supported Fabric capacity, with permission to assign a new workspace; Fabric tenant settings and licensing must permit Eventhouse, notebooks, ontology and data agents. The bootstrap does not create, resize or resume capacity.
- A deployment identity with workspace/item creation permissions, connection use permission, Eventhouse management/query access and OneLake read/write access. Authenticate Azure CLI to the intended tenant. A client can run the same commands in an authorized deployment runner; no specific Mac or local project path is required.
- A Fabric REST connection whose base URL exposes the Jira `/rest/api/3/search` response contract. The reference Era proxy uses `jira_auth_mode: runtime-bearer` and an ephemeral `ERA_ACCESS_TOKEN`. The token has no definition default and is never saved by this workflow. For a client connection that securely manages its own authentication, set `jira_auth_mode: connection`; the explicit Authorization header and token parameter are omitted. The connector's pagination and schema must match the committed Jira pipeline.
- A tested Fabric Snowflake connection with SELECT on the six demo tables. Supply its connection ID; the bootstrap does not manufacture or recover credentials. The separate [Snowflake Terraform root](../infra/README.md) provisions/adopts the database, table schemas, reader and scoped grants. Seed the target deliberately with the reviewed SQL. Private keys stay outside Git and Terraform state.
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

## Plan and create

Copy [the non-secret example specification](../config/client-deployment.example.json) into an ignored working directory. Replace the example tenant, capacity and connection UUIDs, choose a new workspace name and item prefix, and confirm the Snowflake identifiers. Use a separate output directory for each deployment. To use an existing empty workspace, provide its `workspace_id` and exact `workspace_name`.

```sh
python scripts/deploy_fabric_solution.py plan \
  --spec work/client/spec.json --output work/client
```

Review `work/client/plan.json`: intended tenant and capacity, exact target name, eleven item actions, zero deletes and source connections. Creation checks the specification and template hashes again. Unexpected name collisions fail instead of silently adopting somebody else's item. A journal captures each successful creation so a retry resumes known IDs. Do not remove the journal to bypass a collision or a partially completed operation.

```sh
python scripts/deploy_fabric_solution.py create \
  --output work/client --apply-reviewed-plan
python scripts/deploy_fabric_solution.py seed-engineering \
  --output work/client --apply-reviewed-plan
python scripts/deploy_fabric_solution.py initialize-events \
  --output work/client --apply-reviewed-plan
```

`seed-engineering` stages only the two CRM Delta snapshots under `Files/bootstrap`, using create-only uploads and full SHA-256 readback. It refuses conflicting files and targets not created by this deployment. `initialize-events` creates missing Jira/GitHub tables and checks exact existing schemas without destructive schema alteration. Source data and credentials in the original environment remain external dependencies.

## Run the cloud refresh

For `runtime-bearer`, provide `ERA_ACCESS_TOKEN` through your existing secure shell/runner secret injection or enter the SecureString input in Fabric's pipeline UI. Do not paste the value into a command, specification, notebook, pipeline default or Terraform. The `connection` mode requires no bearer input.

```sh
python scripts/deploy_fabric_solution.py start-refresh \
  --output work/client --apply-reviewed-plan
python scripts/deploy_fabric_solution.py status --output work/client
```

The first command submits once and immediately saves `refresh-job.json`. Subsequent calls return that same job; they do not launch duplicate work. Poll `status` until `Completed`. The combined pipeline copies Jira into Eventhouse, generates labeled GitHub rows, copies Snowflake, and runs the Fabric normalization notebook after its upstream dependencies succeed. All ingestion and materialization execute in Fabric after submission, with concurrency limited to one. The notebook obtains its KQL credential from Fabric NotebookUtils and writes only the marked target lakehouse.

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

Both verification reports must be fresh, complete and scoped to the new workspace/lakehouses. Snowflake verification independently authenticates the source, checks all 287 demo rows, exact keys, references, synthetic flags, physical schemas and content hashes. Publication cannot bypass these gates. The ontology is rebound to the new lakehouses. The agent discovers table/column IDs from the service, selects all required elements, publishes, then checks definition and binding readback. No schema IDs from the original agent are reused.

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

## Adopt every created item with Terraform

Publication generates `fabric.auto.tfvars.json` with all eleven item IDs and exact pipeline/notebook paths. The optional `bootstrap_items` map extends the original five-item module with Eventhouse, KQL database, Jira/GitHub/refresh pipelines and normalization notebook. The workspace/capacity remain external, read-only dependencies. Ontology/data-agent metadata are adopted; their Generation 2 definitions and publication remain owned by the REST workflow because the pinned provider cannot represent those definition paths.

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

## API references

- [Fabric item creation](https://learn.microsoft.com/rest/api/fabric/core/items/create-item)
- [Eventhouse and KQL database provisioning](https://learn.microsoft.com/fabric/real-time-intelligence/eventhouse-deploy-with-fabric-api)
- [Pipeline definition and notebook activity contract](https://learn.microsoft.com/rest/api/fabric/articles/item-management/definitions/datapipeline-definition)
- [Job submission and parameters](https://learn.microsoft.com/rest/api/fabric/core/job-scheduler/run-on-demand-item-job)
- [Microsoft Data Factory pipeline execution-data example](https://github.com/microsoft/DataFactory.MCP/blob/main/docs/pipeline-management.md#run_pipeline)
- [Notebook creation](https://learn.microsoft.com/rest/api/fabric/notebook/items/create-notebook)
- [Data-agent source discovery](https://learn.microsoft.com/rest/api/fabric/dataagent/staging/list-datasource-elements)
