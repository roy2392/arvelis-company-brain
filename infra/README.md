# Arvelis infrastructure with Terraform

The two independent Terraform roots use the official providers pinned to
`microsoft/fabric = 1.14.0` and `snowflakedb/snowflake = 2.23.0`. Provider versions
and schemas were checked on 6 November 2026. Commit their dependency lock files.
The existing five Fabric items have been adopted successfully; the post-apply
plan reports no changes. Snowflake source adoption remains plan-only.

| Root | Managed resources | Preserved dependencies |
| --- | --- | --- |
| `snowflake/` | Demo database, schema, six table schemas, read-only account role, temporary service user, exact SELECT/USAGE grants | Existing Snowflake account and warehouse; authentication is external |
| `fabric/` | Snowflake landing and engineering lakehouse metadata; runtime-tested Snowflake pipeline definition; existing ontology and data-agent metadata | Shared workspace and capacity; existing lakehouse data; connection credentials; Gen2 ontology and agent definitions |

## Adopt the existing demonstration

Run these commands from the repository root. Use separate state for the two
roots. The local backend stores state outside the repository at the explicit path passed
to `init` below. Before multi-user use, configure an encrypted, access-controlled
remote backend with locking. Do not commit state,
plan files, credentials, private keys, or populated local variable files.

1. Authenticate a Snowflake **administrator/deployment identity**, using
   `SNOWFLAKE_PROFILE` or the documented provider `SNOWFLAKE_*` environment
   variables. Do not use the read-only Fabric reader for Terraform administration.
   The deployment identity requires the necessary database/schema ownership and
   ability to manage the dedicated role, user and grants. The application reader
   receives only warehouse/database/schema USAGE and SELECT on the six tables.
   `SNOWFLAKE_AUTHENTICATOR=EXTERNALBROWSER` requires configured SAML 2.0 SSO;
   signing into Snowsight with a password does not establish provider credentials.
   OIDC-based sign-in instead requires `OAUTH_AUTHORIZATION_CODE` and its configured
   integration. The provider supports these authenticator settings, but account
   setup and successful administrator authentication must be verified separately.
2. Copy `infra/snowflake/terraform.tfvars.example` to
   `infra/snowflake/terraform.tfvars`. Set the path of the actual **public** key
   corresponding to the Fabric connection. Set `adopt_existing_reader = true`
   if the live integration already created its user and role.
3. Initialize and review adoption:

   ```sh
   mkdir -p "$HOME/.config/arvelis-company-brain/terraform"
   chmod 700 "$HOME/.config/arvelis-company-brain/terraform"
   terraform -chdir=infra/snowflake init -backend-config="path=$HOME/.config/arvelis-company-brain/terraform/snowflake.tfstate"
   terraform -chdir=infra/snowflake plan -out=adoption.tfplan
   ```

   `adopt_existing_data = true` imports the already seeded database, schema and
   all six tables. Existing identities are imported when the reader adoption
   flag is enabled, including the role membership and every exact grant. Grants
   are scoped to these objects; no
   ownership, account-wide privilege, future-table access or grant option is
   requested. Review any changes before applying the saved plan.
4. Authenticate Fabric with the existing Azure CLI session or supported
   `FABRIC_*` environment settings. The tenant defaults to the verified demo
   tenant. The provider checks that the shared workspace capacity is active.
   This stack never resumes, resizes, pauses, creates or deletes that capacity.
5. Copy `infra/fabric/terraform.tfvars.example` to
   `infra/fabric/terraform.tfvars` if overrides are needed. Defaults adopt the
   runtime-tested Snowflake pipeline and its existing item ID. For a different
   environment, first generate a verified definition referencing its connection,
   workspace and lakehouse. If the definition uses `{{ .TokenName }}` substitutions,
   populate the non-secret tokens map.

   ```sh
   terraform -chdir=infra/fabric init -backend-config="path=$HOME/.config/arvelis-company-brain/terraform/fabric.tfstate"
   terraform -chdir=infra/fabric plan -out=adoption.tfplan
   ```

   The import blocks adopt the verified lakehouses, ontology and data agent.
   Import does not create replacement copies. Pipeline management now adopts the runtime-tested six-table definition and its
   existing item ID by default.
6. Apply a reviewed saved plan only against the intended environment:

   ```sh
   terraform -chdir=infra/snowflake apply adoption.tfplan
   terraform -chdir=infra/fabric apply adoption.tfplan
   ```

`prevent_destroy` protects the database, schema, tables, reader identity, role,
lakehouses, ontology, data agent and pipeline while their resource blocks remain
in configuration. It is a Terraform guard, not a service-level deletion lock.
Do not remove resource blocks or disable pipeline management after adoption
without checking the resulting destroy plan.

## What Terraform does and does not reproduce

The six table schemas are versioned in `snowflake/tables.json`; they match the
source setup SQL. The informational primary keys are retained through adoption.
They do not enforce uniqueness on Snowflake standard tables, so the data
validation must still check unique keys. Data rows are loaded by the idempotent
seed SQL in `sql/snowflake/01-create-and-seed-snowflake.sql`; Terraform does not
own individual rows. The seed SQL names the existing demo database and schema;
update its target deliberately before using different names.

The Snowflake reader receives a 30-day initial lifetime. `ignore_changes` preserves
`days_to_expiry` on adoption and later applies, so Terraform does not silently
extend its approved expiration. Changing the initial-lifetime variable does not
renew an existing identity. The provider does not detect this countdown, so
Terraform is not an expiry monitor. Renew access through a separate, explicitly
authorized Snowflake change and rotate the key when needed. Supply only
the public key to Terraform. Create/test the Fabric connection through the
project's connection workflow with the private key kept outside the repository
and Terraform variables/state. An authenticated connection ID is not a credential.

The current Fabric provider's ontology definition contract still lists the
Generation 1 JSON paths. This project uses Generation 2 TMDL. Its data-agent
contract also lacks this project's ontology context definition path. Therefore
the two resources are imported for **metadata only**, with definition updates
disabled. The original exports remain in `fabric/ArvelisEngineeringOntology`
and `fabric/ArvelisEngineeringAgent`. Dated reviewed and live-readback exports
are preserved under `fabric/deployed/`, with their status and exact hashes in
the corresponding evidence files. The Fabric REST workflow deploys and publishes
these definitions. Terraform does not claim to recreate or publish them.
The engineering lakehouse's eleven tables and upstream Jira/GitHub ingestion
are likewise preserved rather than recreated by this Snowflake stack.

A fresh tenant is not a one-command deployment: it needs a permitted shared
workspace/capacity, the engineering snapshot and Gen2 ontology/agent REST
bootstrap, and a connection credential before running the Snowflake pipeline.
The verified deployment is an adoption target, not an invented greenfield claim.

## Recorded validation

See `validation.json` for the latest check. On 6 November 2026, the reviewed
Fabric plan successfully adopted five existing items: two lakehouses, the
ontology, the data agent and the Snowflake pipeline. It created and destroyed
nothing. The four metadata resources initialized definition-management flags;
the pipeline adopted the same definition verified by a fresh live readback.
Ontology and agent definitions were not supplied or overwritten. Existing
descriptions were preserved.

The subsequent full plan covered all five managed resources and returned exit
code 0 with **no changes**. After independent row verification exposed a physical Parquet type mismatch in
the first Copy definition, explicit typed mappings were tested successfully and
adopted through a pipeline-only update. The final full plan again returned no
changes, and a fresh live definition readback matches the corrected versioned
file. Independent verification covers 287 rows, full-content hashes, synthetic
flags, references and physical column types; see
`evidence/2026-11-06/snowflake-fabric-verification.json`. State is stored outside
the repository with owner-only access.

A Snowflake plan authenticated successfully with the application reader's JWT,
but was blocked by `prevent_destroy`. Review found a provider-default mismatch
for the permanent schema; the configuration now explicitly preserves
`is_transient = "false"`. The reader's `SHOW USERS` result hides user type, which
still causes a service-user replacement proposal. The 61 table columns were
independently checked against live `INFORMATION_SCHEMA`; primary-key nullability
and canonical types now match. See `snowflake/observed-columns.json`. **Do not apply with the
application reader or disable these guards.** Run adoption with an authorized
deployment identity that can inspect and manage these objects. The source-only read plan succeeded for the database, schema and six tables with
eight imports, no creates or destroys, and no changes to any of the six
tables. One schema in-place update is proposed with no public attribute
difference in the plan JSON. This targeted diagnostic is not a
full deployment plan. A successful administrator plan and live data-copy proof
are separate checks.

## Validation without cloud changes

```sh
terraform -chdir=infra/snowflake fmt -check
terraform -chdir=infra/snowflake init -backend=false
terraform -chdir=infra/snowflake validate
terraform -chdir=infra/snowflake test
terraform -chdir=infra/fabric fmt -check
terraform -chdir=infra/fabric init -backend=false
terraform -chdir=infra/fabric validate
```

The mock-provider policy test verifies the six exact SELECT grants, USAGE-only
parent access, 30-day initial expiry, preservation of that expiry on later plans,
disabled secondary roles and synthetic columns. All apply operations in these
tests use a mocked provider; they never contact Snowflake.
The committed test fixture is a public key only; it is never used to authenticate.
The table resource currently retains the provider's deprecated informational
primary-key block to match the existing tables without replacing constraints.

These checks validate syntax and provider contracts. They do not authenticate,
apply resources, execute a pipeline, verify row counts or establish a successful
Terraform adoption. A successful live plan/apply and source-to-target data checks
must be recorded separately.

## Official references

- [Fabric provider 1.14.0](https://registry.terraform.io/providers/microsoft/fabric/1.14.0/docs)
- [Snowflake provider 2.23.0](https://registry.terraform.io/providers/snowflakedb/snowflake/2.23.0/docs)
- [Fabric pipeline resource](https://github.com/microsoft/terraform-provider-fabric/blob/v1.14.0/docs/resources/data_pipeline.md)
- [Fabric ontology resource contract](https://github.com/microsoft/terraform-provider-fabric/blob/v1.14.0/docs/resources/ontology.md)
- [Fabric data-agent resource contract](https://github.com/microsoft/terraform-provider-fabric/blob/v1.14.0/docs/resources/data_agent.md)
- [Snowflake service user](https://github.com/snowflakedb/terraform-provider-snowflake/blob/v2.23.0/docs/resources/service_user.md)
- [Snowflake table preview resource](https://github.com/snowflakedb/terraform-provider-snowflake/blob/v2.23.0/docs/resources/table.md)
