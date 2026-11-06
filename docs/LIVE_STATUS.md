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

The Snowflake configuration validates and its two mocked access-policy tests
pass. A live source-only plan covers the database, schema and six tables with
eight imports, no creates or destroys, and no table changes. **Full Snowflake
adoption has not been applied:** it needs a deployment identity that can inspect
and manage the service user. The application reader's restricted metadata view
causes the provider to propose a user replacement, which `prevent_destroy`
blocks. Its permissions were not expanded to bypass this guard.

See [Terraform instructions](../infra/README.md) and
[validation evidence](../infra/validation.json). This is an adoption of the
existing demo, not a one-command deployment into an empty tenant.
