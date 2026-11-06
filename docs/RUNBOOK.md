# Operations runbook

## Existing resources

`config/demo.json` identifies the existing Fabric Team Brain workspace, TeamBrainEvents KQL database, engineering and Snowflake lakehouses, ontology, data agent, and pipelines. IDs and service endpoints are configuration, not credentials. Historical source counts are under `evidence/2026-11-01` and `evidence/2026-11-04`.

Read `LIVE_STATUS.md` before continuing a live operation. It records the most recent integration result. Keep manual run evidence separate from historical snapshots and promote only sanitized results into `evidence/`.

For combined customer/Jira/Snowflake questions, use the [join repair and ordinary-question testing runbook](COMPANY_BRAIN_JOINS.md). It covers the published evidence rules, exact source keys, deployment recovery, and independent review of answers without prompt-level join guidance.

For attachment filenames and source disclosure, run the [complete MCP delivery test](../integrations/claude-fabric-mcp/README.md#verify-delivery-end-to-end). Preserve raw Fabric responses separately from delivered answers, verify source-resource preservation, and review business facts independently. A direct Fabric request bypasses the local presentation fix.

## Snowflake source and landing

1. Adopt existing resources using the Terraform import instructions before applying infrastructure changes.
2. Configure Snowflake authentication externally. The Fabric reader requires USAGE on the selected warehouse/database/schema and SELECT on the six demo tables. It does not need account administration.
3. If rebuilding the scenario, run `sql/snowflake/01-create-and-seed-snowflake.sql` with an authorized administrative role. The existing warehouse is reused; no separate warehouse is provisioned by this SQL.
4. Run `sql/snowflake/02-verify-and-query-snowflake.sql`. Expected source counts are 25 contracts, 175 daily-health rows, 25 retention signals, 8 features, 27 issue-feature links, and 27 feature demands.
5. Configure and run the Snowflake-to-Fabric copy using the live integration utility and Terraform instructions. A completed upload of bootstrap SQL/CSV files is not proof of Snowflake ingestion.
6. Compare all six destination counts, primary keys, synthetic flags, and values against Snowflake. Validate customer and Jira identifiers against the engineering lakehouse before extending the ontology or making a combined-answer claim.

### Manual Snowflake refresh and verification

The committed `fabric/pipelines/snowflake_pipeline.json` is the definition read back from the successful November 6 run. Workspace staging and all 61 typed mappings were verified by execution through the Fabric API; setup did not rely on a working pipeline editor. The utility checks the saved definition before each run. Each refresh overwrites only the six configured demo landing tables and creates no schedule.

Run these commands from the repository root with the project virtual environment installed and Azure CLI signed into the configured tenant. The existing Snowflake connection already stores its key; running the pipeline does not need a local private key. If intentionally deploying a reviewed definition change, first inspect its diff, then update the existing item:

```sh
.venv/bin/python scripts/snowflake_fabric.py deploy-pipeline \
  --definition fabric/pipelines/snowflake_pipeline.json \
  --pipeline-id 27bb2eb1-ea61-4456-9b73-42edc5dc9cc5
```

Start the manual refresh and retain the returned `jobId`:

```sh
.venv/bin/python scripts/snowflake_fabric.py run \
  --pipeline-id 27bb2eb1-ea61-4456-9b73-42edc5dc9cc5

.venv/bin/python scripts/snowflake_fabric.py status \
  --pipeline-id 27bb2eb1-ea61-4456-9b73-42edc5dc9cc5 \
  --job-id '<jobId returned by run>'
```

After that job reports `Completed`, independently compare the source with the live destination and engineering references. The following path is the local external key location used for this environment; keep the file owner-readable only. Do not put the key or an encrypted-key passphrase in arguments, source files or Terraform state. For an encrypted key, supply the passphrase through `SNOWFLAKE_PRIVATE_KEY_PASSPHRASE` from an approved secret store.

```sh
.venv/bin/python scripts/snowflake_fabric.py verify \
  --server asjbpbu-ow16151.snowflakecomputing.com \
  --private-key-file "$HOME/.config/arvelis-company-brain/arvelis_fabric_reader.p8" \
  --destination-reader onelake \
  --output work/snowflake-fabric-verification.json
```

Require `status: passed`, `totalRows: 287`, `sourceTargetMatch: true`, `referencesVerified: true`, `featureReferencesVerified: true` and `physicalSchemasVerified: true`. This reads Snowflake directly and the active OneLake Delta files, checks their physical Parquet types, and compares complete row content. It does not substitute committed CSVs or bootstrap uploads for live evidence. Review the sanitized output before retaining a new dated copy under `evidence/`; preserve historical reports. The ontology extension accepts proof no more than 24 hours old.

## Jira ingestion

`fabric/pipelines/jira_pipeline.json` preserves the verified Era Jira contract: `/rest/api/3/search`, `startAt`, `maxResults=100`, and the `issues` collection. Pagination continues until that collection is empty. The REST connection ID is environment-specific; replace it when deploying elsewhere.

Supply `EraAccessToken` as a runtime SecureString or move authentication to an approved Fabric-managed connection. Never add a token default to the JSON or commit a decoded live definition without inspecting it. The original pipeline appends snapshots; downstream normalization chooses the latest issue by update time. Running it again can increase raw row counts.

## Engineering snapshot regeneration

The committed `data/engineering/` snapshot is independently testable offline. To prepare a new snapshot from the configured environment:

```sh
.venv/bin/python scripts/read_era_lake.py brain_account brain_case
.venv/bin/python scripts/prepare_ontology_data.py
```

Preparation reads Jira and synthetic GitHub data from Eventhouse and CRM data from the authorized source lakehouse. It writes new Delta tables to ignored `work/arvelis-tables` and refuses to overwrite an existing prepared table. Inspect its relationship report before replacing a committed snapshot. Source-generation scripts are manual tools and do not start schedules.

The source lakehouse reader handles a transaction log beginning at version zero. It deliberately refuses a checkpoint-only history rather than silently return partial data.

`scripts/upload_ontology_tables.py` uploads the committed snapshot with create-only writes and verifies object checksums. If a destination file already exists, its checksum must match. It is not a general-purpose Delta merge or replacement operation. The default existing lakehouse is reused; do not point it at unrelated data.

`scripts/build_arvelis_ontology.py` regenerates the nine-entity TMDL model from the committed manifest and configured engineering lakehouse. It writes to `fabric/ArvelisEngineeringOntology` and produces an ignored API envelope. Review a diff before deploying regenerated definitions. The binding metadata and SQL endpoint depend on the destination environment.

## Synthetic GitHub

`scripts/github_setup.py preview` reads candidate counts without creating tables. `create` creates the three synthetic KQL tables and a pipeline, and refuses when target tables already exist. Use the committed definition for adoption of the existing pipeline. The generation query uses stable IDs and anti-joins; sequential manual runs only, no ongoing synchronization guarantee.

## Customer prioritization

```sh
.venv/bin/python scripts/check_product_priorities.py
```

This recomputes customer/case/Jira/PR facts from the committed Delta snapshot into ignored `outputs/`. It does not query current customer systems. Historical findings are in `docs/history/Product-prioritization-and-retention.md`.

## Credentials and publication

No command in CI deploys cloud resources or receives deployment secrets. Do not commit `.env`, private keys, Terraform state or plans, Azure/Snowflake caches, or credential-bearing connection payloads. After live work, inspect the Git diff, run offline tests and the security review, then commit the source and sanitized evidence.

## Cloud operator handoff

The Azure deployment is currently operated manually from the deploying user's
private workspace. Before a client handoff, name the primary operator and
backup, record their escalation route, and agree who owns source refresh,
capacity, credentials, cost review, and incident response. Tool discovery or a
working example does not supply an operational SLA.

The current Terraform backend is local, with owner-only state and plan files.
Azure state can contain provider-computed storage keys and connection strings.
Keep secure recoverable backups and record the state location privately.
Before concurrent operation, migrate to a separately secured remote backend
with locking and Entra authentication. GitHub deployment identity is disabled;
the validation/build workflows do not deploy the live service.

Application, system, and perimeter logs are flowing to Log Analytics. The
deployment has **no automated alert rules, notification action groups, or cost
budget**. An operator must review authentication failures, readiness failures,
query interruption, log ingestion, Fabric capacity, and Azure charges. Configure
and exercise client-approved alerts and cost controls before relying on
unattended operations. The logging workspace uses 30-day retention and a
1 GB daily quota; a quota is not a total-service spending cap.

Azure backend and Claude OAuth credentials have **180-day lifetimes**. Record
their actual expiration dates in the private operational inventory and rotate
before expiry. Use the reviewed ARM secret-bootstrap path, validate delegated
Fabric access, update Claude's credential, then retire the old credential.
Do not open the vault network boundary to recover a lost handoff. The separate
Snowflake reader retains its original expiry, documented in
[live status](LIVE_STATUS.md); routine Terraform applies do not renew it.

Source runs remain manual. Schedule refresh only after choosing an approved
connection or secure runtime-secret injection mechanism. Retain source-fidelity
and relationship checks, including unmatched Jira references. The bundled demo
does not supply live GitHub or CRM ingestion.

Rollback means deploying a previously verified immutable image with its
compatible configuration, while retaining identities and job storage. It does
not mean destroying infrastructure or undoing source writes. Exercise rollback
and interrupted-job/revision behavior before a production handoff; these checks
remain pending in the current acceptance record. Follow the
[Azure operations guide](../infra/azure/README.md#validation-and-operations) and
preserve sanitized results separately from private logs and state.

Use a fresh reviewed Terraform plan to restore the complete configuration.
The 6 November configuration-recovery drill found that `az containerapp revision
copy` omitted the scale cooldown and reset it from 600 to 300 seconds. A revision
copy alone therefore does not establish an exact rollback. Compare the restored
template, including cooldown and termination grace, as well as the image digest
and health probes. This drill used the same image and no active queries; it does
not qualify rollback between different application versions or in-flight jobs.
