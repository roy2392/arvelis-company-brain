# Live integration status

Checked on **6 November 2026**. This is the November Arvelis demonstration in
**Fabric Team Brain - Roey**. Historical evidence is dated and does not establish
current service availability.

## Snowflake to Fabric: verified

`ArvelisSnowflakeIngestion` copied **287 explicitly synthetic rows across six
tables** from `ARVELIS_FABRIC_DEMO.V20261104` into
`ArvelisSnowflakeLanding.dbo`. Run `a6f43140-156b-4b77-bb1b-dbe58cfd3d4e`
completed at **10:03:44 UTC**. The native pipeline uses workspace staging,
explicit per-table type conversions, and typed materialization. Runs are manual;
no recurring schedule was created.

Independent authenticated reads compared complete Snowflake contents with the
active Fabric Delta snapshots. All row counts, content hashes, unique keys,
synthetic flags, customer/Jira/feature references, and **61 physical column
types** passed. This proof reads live sources; it does not use the committed
CSV or engineering snapshots as substitutes.

| Table | Verified rows |
| --- | ---: |
| CUSTOMER_CONTRACTS | 25 |
| CUSTOMER_HEALTH_DAILY | 175 |
| RETENTION_SIGNALS | 25 |
| PRODUCT_FEATURES | 8 |
| ISSUE_FEATURE_LINKS | 27 |
| FEATURE_DEMAND | 27 |

Evidence: [pipeline run](../evidence/2026-11-06/snowflake-pipeline-run.json)
and [independent data verification](../evidence/2026-11-06/snowflake-fabric-verification.json).

Earlier trial runs revealed two connector requirements. Staged copy rejects the
optional `validateDataConsistency` flag. It can also report success while storing
strings under numeric/date/boolean declarations without explicit conversion and
materialization. The saved pipeline fixes this, and regression tests reject
physical/declared type mismatches. A successful run status alone is insufficient.

## Company Brain

The latest repeat test returned **mixed results**: the original combined
question retrieved both sources but refused the join; a diagnostic variant
with explicit exact-key reconciliation guidance passed all 14 fields across two
rows. Fresh source verification still matched all 287 Snowflake rows. No
configuration was changed, so this is a guided pass with a reproducibility gap,
not a permanent fix. See [the complete repeat-test record](../evidence/2026-11-06/e2e-jira-snowflake-1143/README.md).

The ontology preserves the original nine entities and adds six Snowflake
entities, eight relationships and three evidence rules. The enriched data agent
was published at **10:31:46 UTC**. Its published readback confirms all six new
entities, six tables and 61 selected columns with matching types.

The actual published agent answered the Ainsley Financial combined question
with the same two rows produced by independent live OneLake reads. Its returned
keys, synthetic ARR of **60,000 USD**, renewal **2027-05-03**, latest health
score **85** dated **2026-11-04**, feature links, Jira statuses and closed support
cases all match. The response explicitly discloses the synthetic business facts
and makes no churn-probability or production-fix claim. The complete combined CSV
appears in a CSV code block; separate returned CSV resources contain the
component query results. The checker compares the complete returned rows,
including duplicate and missing-value checks, regardless of that packaging.

Evidence: [published configuration](../evidence/2026-11-06/snowflake-ontology-deployment.json),
[actual answer and independent comparison](../evidence/2026-11-06/snowflake-agent-evaluation.json),
and [byte-exact definition archive](../evidence/2026-11-06/snowflake-ontology-archive.json).
This checks one combined demonstration question, not general answer accuracy.

Fabric's staging Create Datasource API repeatedly returned a temporary
operation-status error. After confirming SQL metadata readiness, a reviewed
full-definition update mounted the same existing landing source. Real schema
element discovery and complete draft/published selection checks then succeeded.
The supported recovery workflow and exact captured baselines are retained in
[the ontology runbook](SNOWFLAKE_ONTOLOGY.md).

## Access and operating state

The user completed sign-in to Snowflake account **ASJBPBU.OW16151** (locator
**JX29533**, AWS EU Central 2) and approved the scoped identity and Fabric
connection. `ARVELIS_FABRIC_READER` has a fresh key, an initial **30-day expiry**,
no default secondary roles, and exactly six SELECT plus three parent USAGE
grants. Its private key is outside the repository and Terraform state. Terraform
preserves the original expiry instead of renewing it on routine applies.

The connection was created with a successful live connection test:
`ArvelisSnowflakeReadOnly`, ID `f409d017-789b-4aaa-8f6b-9df28c80fc63`.
The pipeline ID is `27bb2eb1-ea61-4456-9b73-42edc5dc9cc5`.

The existing `fabricteambrainrz260920` capacity was resumed at **F8** for this
integration. It remains **Active**, with normal billing. The stack preserves
the shared workspace and capacity. Other resources and their IDs are in
[`config/demo.json`](../config/demo.json).

## Terraform and repository

The private repository is [roy2392/arvelis-company-brain](https://github.com/roy2392/arvelis-company-brain).
The project includes the source data, scripts, definitions, runbooks, dated
evidence, provider locks and separate Fabric/Snowflake Terraform roots.

The Fabric stack was **applied**, adopting five existing items without creating
or destroying resources. Its final plan reports **no changes**, and the live
pipeline definition matches the tested version. State is outside the repository
with owner-only access. The Gen2 ontology and agent definitions use the versioned
REST workflow; Terraform manages their metadata because the current provider
does not support these definition paths.

The Snowflake stack was **adopted with `roey.zalta / ACCOUNTADMIN`** at
**11:28:08 UTC**, using temporary browser OAuth without storing an admin
credential or changing account security settings. Terraform imported **20
existing resources**, created and destroyed none, and reported one reader
update limited to computed SHOW metadata. All 88 configurable reader fields
were unchanged in the reviewed plan. The final full plan returned exit code 0
with **no changes**.

Fresh authenticated before/after reads confirm all **287 source rows and their
full-content hashes**, the reader key, role membership, and exact nine grants
remain unchanged. The original reader expiry is preserved at
**6 December 2026, 09:38:03.536 UTC**. State is outside Git with owner-only access.
Both mocked policy tests pass. The earlier reader-only metadata limitation is
resolved by using the authorized administrator; the reader's access was not
expanded. See [Snowflake adoption evidence](../evidence/2026-11-06/snowflake-terraform-adoption.json).

See [Terraform instructions](../infra/README.md) and
[validation evidence](../infra/validation.json). This is an adoption of the
existing demo, not a one-command deployment into an empty tenant.
