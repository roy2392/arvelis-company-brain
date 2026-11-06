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

The filename and synthetic-labeling defects are fixed in the **Company Brain
MCP delivery path**. The actual stdio end-to-end test completed at **15:42:14
UTC**: all three ordinary questions passed filename, complete six-domain
provenance, source-resource preservation and transport checks. Separate direct
answer reviews matched all ten business fields against independently read
OneLake rows. The questions contained no expected values or join guidance.

The published agent/source instructions were strengthened and verified at
**15:38:02 UTC**. The local bridge deterministically corrects a generated JSON
reference only when the corresponding unambiguous CSV resource exists. It adds
a standard source notice only for the explicitly bound Arvelis demo profile.
All Snowflake contracts/ARR/renewals, health, retention, feature catalog,
issue-feature links and feature demand are labeled synthetic, while Jira and
support cases are identified as dated snapshots. Resources, metadata, code,
structured data and business facts are preserved.

Microsoft's raw endpoint still misnames filenames in these responses; the
retained raw-versus-delivered evidence shows where the correction occurs.
Clients that bypass this bridge do not receive its deterministic presentation
fix. The stronger cloud instructions also produced complete provenance in this
run; duplicate disclosure is possible. Neither the raw service nor arbitrary
future downstream paraphrases are claimed fixed by a local delivery check.

Ainsley's answers state **60,000 USD**, renewal **2027-05-03**, health **85** on
**2026-11-04**, and correctly pair open CA-2495/LS-1697 work with closed support
cases. Fieldcrest states **132,000 USD**, renewal **2026-12-04**, the same dated
health score, and MD-3 In Progress with case ticket-7173 Working. Source
verification at **15:32:05 UTC** matched all **287 rows, six tables and 61
physical columns** between Snowflake and Fabric. No fixture fallback was used.

The automatic 14-column-table checker remains `needs-review` for readable
prose/table answers. Its original output is retained; it is not relabeled as an
automatic pass. Independent AI-assisted direct-answer transcription supplies
the bounded business-field review. Three questions do not prove general answer
accuracy, aggregate-ARR correctness or query efficiency. All **107 local tests**
and compilation pass.

Claude's saved data-agent command/path now points to this repository rather
than the November 1 copy. Other settings and MCP registrations were preserved.
After the user unlocked the Mac, Claude was restarted and its Extensions
settings confirmed **arvelis-fabric-data-agent — Running** with this repository's
command and arguments at **17:26:59 UTC**. No further restart is pending. See
[client routing and activation](../evidence/2026-11-06/response-presentation-e2e/client-configuration.json)
and [the screenshot](../evidence/2026-11-06/response-presentation-e2e/claude-connection-running.jpg).
The earlier live question tests remain separately dated; activation was a UI
verification, not a new business-data query.

See [the complete delivery evidence](../evidence/2026-11-06/response-presentation-e2e/README.md),
[actual upstream and delivered answers](../evidence/2026-11-06/response-presentation-e2e/ordinary-delivery.json),
[direct answer reviews](../evidence/2026-11-06/response-presentation-e2e/answer-reviews.json),
and [the bridge test runbook](../integrations/claude-fabric-mcp/README.md).
The [earlier join repair](../evidence/2026-11-06/join-repair-e2e/README.md) remains
historical evidence. Ontology bytes, relationship topology, source data, access,
selections, capacity and Terraform ownership were unchanged in this repair.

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
