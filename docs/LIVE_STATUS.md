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

The Jira–Snowflake join repair is published. The final ordinary-question test
completed at **12:27:06 UTC**: **all three questions produced correct combined
business facts**, verified by direct answer transcription against fresh OneLake
reads. The original Ainsley question, its paraphrase and a second customer
(Fieldcrest Technologies) contained no technical join instructions or expected
values. This is a bounded business-field correctness pass with presentation
caveats, not a general accuracy claim.

A conflicting rule previously allowed customer/Jira evidence only through
support cases, excluding the declared synthetic feature-demand path. The repair
corrects that rule, adds explicit cross-source reconciliation guidance, and
persists instructions in the agent and both mounted sources. Cases match both
account and issue; latest health is selected before row expansion; ARR remains
at contract grain. An instruction-only refinement requires explicit ISO currency.

The saved and published definitions were verified at **12:23:42 UTC**. All 15
entities and the six Snowflake tables/61 selected columns remain available.
Source data, access, physical relationship topology and Terraform ownership
were preserved. Fresh Snowflake/Fabric verification at **12:10:05 UTC** matched
all 287 rows, full contents, references and physical column types.

Ainsley's answers state **60,000 USD**, renewal **2027-05-03**, health **85** on
**2026-11-04**, and correctly pair open CA-2495/LS-1697 work with closed
support cases. Fieldcrest's answer states **132,000 USD**, renewal **2026-12-04**,
the same dated health score, and MD-3 In Progress with case ticket-7173 Working.
The Snowflake values are synthetic scenario data; Jira/CRM are ingested snapshots.

The automatic 14-column-table checker retains `needs-review` because the prompts
ask for ordinary answers, not a technical schema. Separate AI-assisted reviews
compare the ten business fields exactly without assembling missing facts from
component files. All three answers still misname returned CSV attachments as
JSON. One Ainsley answer labels contract/health synthetic without explicitly
labeling its feature-demand values; the other two make that scope explicit.
These limitations are retained rather than converted into a perfect-answer claim.

See [the complete repair and retest record](../evidence/2026-11-06/join-repair-e2e/README.md),
[final published readback](../evidence/2026-11-06/join-repair-e2e/final-deployment-result.json),
and [the repair/recovery runbook](COMPANY_BRAIN_JOINS.md). All 76 local tests pass.
The [earlier join refusal and guided pass](../evidence/2026-11-06/e2e-jira-snowflake-1143/README.md)
remain available as historical evidence.

The original Snowflake ontology extension and supported source-mount recovery
are documented in [the ontology runbook](SNOWFLAKE_ONTOLOGY.md). Terraform manages
item metadata; the versioned REST workflow owns these Gen2 definitions.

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
