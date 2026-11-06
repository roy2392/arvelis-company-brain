# Live integration status

Checked on **6 November 2026**. Historical evidence under `evidence/2026-11-01`
and `evidence/2026-11-04` is dated evidence, not a claim about current availability.

## Verified in this session

- Microsoft Azure sign-in was refreshed for the existing demo tenant.
- Fabric REST lists the existing `ArvelisEngineeringData`,
  `ArvelisEngineeringOntology`, `ArvelisEngineeringAgent`, and
  `ArvelisSnowflakeLanding` items in **Fabric Team Brain - Roey**.
- The existing `fabricteambrainrz260920` capacity was resumed at **F8** for
  integration testing. It is **Active**, with normal billing resumed.
- `ArvelisSnowflakeReadOnly` was created with connection testing enabled.
  Connection ID: `f409d017-789b-4aaa-8f6b-9df28c80fc63`.
- `ArvelisSnowflakeIngestion` was created. Its first Copy definition is being
  tested; pipeline ID: `27bb2eb1-ea61-4456-9b73-42edc5dc9cc5`.
- The private repository is <https://github.com/roy2392/arvelis-company-brain>.

## Snowflake handoff

The user completed sign-in to account **ASJBPBU.OW16151** (locator **JX29533**,
AWS EU Central 2). Fresh authenticated SQL on 6 November verified **287 explicitly
synthetic rows across six tables** in `ARVELIS_FABRIC_DEMO.V20261104`. The
independent service-user check also verifies unique keys and records content hashes
in `evidence/2026-11-06/snowflake-source-verification.json`.

After explicit approval, `ARVELIS_FABRIC_READER` was created with a fresh public
key, a 30-day expiry, no default secondary roles, and only six SELECT plus three
parent USAGE grants. Its private key is stored outside this repository and is
not part of Terraform state. The old temporary key has not been reused.

## Completion gates

1. Complete and validate the six-table Copy run. The first attempt exposed that
   Fabric's optional `validateDataConsistency` flag is incompatible with staging;
   independent full-row verification remains required.
2. Compare source/target contents, counts, synthetic flags, account IDs, and issue keys.
3. Add the verified Snowflake facts to the ontology and data-agent context and
   test one customer/renewal/feature query before claiming an integrated demo.

## Terraform

Separate Fabric and Snowflake roots validate successfully. A live Fabric adoption
plan has no creates or destroys. A source-only Snowflake plan has no table changes.
Full Snowflake identity adoption needs a deployment identity able to inspect user
metadata; the read-only application user deliberately lacks that access. No
Terraform apply has been performed at this checkpoint. See `infra/validation.json`.

Terraform validation and local tests alone do not establish a successful cloud
deployment, Snowflake ingestion, or an updated ontology.
