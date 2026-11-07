# Arvelis infrastructure with Terraform

For a separately named client reference deployment, start with the
[complete deployment runbook](../docs/client-deployment.md). Prefer its explicit
single-Lakehouse example when the native mirror and optional RTI OneLake sources
are already prepared: one consumer Lakehouse holds eleven engineering/CRM tables
and six mirrored Snowflake shortcuts. The REST workflow verifies source/target
data, publishes the agent and generates adoption variables. The older
two-Lakehouse workflow and demonstration defaults remain available. Keep the
states separate; never apply demonstration defaults to a client environment.

The two independent Terraform roots use the official providers pinned to
`microsoft/fabric = 1.14.0` and `snowflakedb/snowflake = 2.23.0`. Provider versions
and schemas were checked on 6 November 2026. Commit their dependency lock files.
The five-item Fabric and 20-resource Snowflake adoption results recorded below
describe the original 6 November two-Lakehouse demonstration, not proof for a new
single-layout deployment.

| Root | Managed resources | Preserved dependencies |
| --- | --- | --- |
| `snowflake/` | Demo database, schema, six table schemas, read-only account role, temporary service user, exact SELECT/USAGE grants | Existing Snowflake account and warehouse; authentication is external |
| `fabric/` | Snowflake landing and engineering lakehouse metadata; runtime-tested Snowflake pipeline definition; existing ontology and data-agent metadata | Shared workspace and capacity; existing lakehouse data; connection credentials; Gen2 ontology and agent definitions |

## Single-Lakehouse ownership

The [single-layout example](../config/client-deployment.single-lakehouse.example.json)
requires an existing capacity-backed workspace, an existing six-table native
Snowflake mirror in that workspace and its reviewed `mirroring.json`. Optional
raw RTI shortcuts require explicitly identified, already enabled OneLake source
tables. The REST bootstrap does not create/start that mirror or enable RTI
availability; those are separate reviewed source operations. It creates or
reuses seven authored consumer/ingestion items and emits the actual adoption
variables, including the existing mirror and six or ten internal shortcuts.

For this layout, `manage_landing_lakehouse=false` and
`manage_snowflake_pipeline=false` omit the legacy landing/Copy items in a new
environment. `snowflake_mirror` imports the selected existing mirror with
definition updates disabled. `onelake_shortcuts` imports the exact pointers;
their source targets remain tracked. The shortcut request-only conflict policy
is ignored on update because GET/import does not return it, while creation uses
`Abort`. `prevent_destroy` remains enabled. Terraform does not start mirroring,
schedule ingestion, publish the data agent, or guarantee source freshness.

On the Snowflake root, `enable_fabric_mirroring=true` enables change tracking on
the six contracted tables and grants CREATE STREAM only in their schema. Exact
SELECT/USAGE grants, the reader's existing expiry and the external private key
remain unchanged. This supports native mirroring's stream lifecycle; it does not
grant table ownership, data writes or access to future tables. Review and apply
this prerequisite separately before creating/enabling the mirror. Existing
defaults retain the prior read-only Copy configuration.

For an already adopted dual layout, first use the reviewed cutover and
retirement workflow in the runbook. Disabling the legacy flags while those
resources still exist in state is deliberately blocked by `prevent_destroy`.
After explicitly reviewed external retirement, refresh and inspect provider
404 reconciliation with the final variables. Never drop state preemptively or
remove destruction guards to force an adoption plan through. The `moved` block
preserves the prior landing resource address when adding its optional count.

## Adopt the existing demonstration

Run these commands from the repository root. Use separate state for the two
roots. The local backend stores state outside the repository at the explicit path passed
to `init` below. Before multi-user use, configure an encrypted, access-controlled
remote backend with locking. Do not commit state,
plan files, credentials, private keys, or populated local variable files.

The curated bundle supplies generated placeholder examples for both roots.
Replace every placeholder with reviewed values; the copied files are not ready
to apply. For a new Fabric bootstrap, use its generated `fabric.auto.tfvars.json`
as described above instead of the manual-adoption example. The development
repository's original examples retain demonstration values.

1. Authenticate a Snowflake **administrator/deployment identity**, using
   `SNOWFLAKE_PROFILE` or the documented provider `SNOWFLAKE_*` environment
   variables. Do not use the read-only Fabric reader for Terraform administration.
   The deployment identity requires the necessary database/schema ownership and
   ability to manage the dedicated role, user and grants. The application reader
   receives only warehouse/database/schema USAGE and SELECT on the six tables.
   This account's existing `SNOWFLAKE$LOCAL_APPLICATION` integration supports
   browser OAuth. The following settings successfully authenticated `roey.zalta`
   with `ACCOUNTADMIN`, without creating credentials or changing account security
   settings. Choose a free local port for the redirect:

   ```sh
   export SNOWFLAKE_USER='roey.zalta'
   export SNOWFLAKE_ROLE='ACCOUNTADMIN'
   export SNOWFLAKE_AUTHENTICATOR='OAUTH_AUTHORIZATION_CODE'
   export SNOWFLAKE_OAUTH_CLIENT_ID='LOCAL_APPLICATION'
   export SNOWFLAKE_OAUTH_CLIENT_SECRET='LOCAL_APPLICATION'
   export SNOWFLAKE_OAUTH_REDIRECT_URI='http://127.0.0.1:8765'
   export SNOWFLAKE_CLIENT_STORE_TEMPORARY_CREDENTIAL='false'
   export SNOWFLAKE_EXTERNAL_BROWSER_TIMEOUT='600'
   ```

   Both `LOCAL_APPLICATION` values are public constants for Snowflake's built-in
   local client, not account secrets. The driver implements PKCE and opens the
   browser; complete any sign-in prompt there. Do not copy tokens into Terraform
   configuration, state, logs or Git. Leave custom OAuth authorization/token URLs
   unset so the provider derives this account's endpoints. For other accounts,
   verify that the existing integration and role permit the login; do not weaken
   security policies to force it. `EXTERNALBROWSER` is a separate SAML-based flow.
   Use `-parallelism=1` for Snowflake plan and apply: with credential caching
   disabled, concurrent provider connections can compete for the callback port.
2. Copy `infra/snowflake/terraform.tfvars.example` to
   `infra/snowflake/terraform.tfvars`. Set the path of the actual **public** key
   corresponding to the Fabric connection. Set `adopt_existing_reader = true`
   if the live integration already created its user and role.
3. Initialize and review adoption:

   ```sh
   mkdir -p "$HOME/.config/arvelis-company-brain/terraform"
   chmod 700 "$HOME/.config/arvelis-company-brain/terraform"
   terraform -chdir=infra/snowflake init -backend-config="path=$HOME/.config/arvelis-company-brain/terraform/snowflake.tfstate"
   terraform -chdir=infra/snowflake plan -parallelism=1 -out=adoption.tfplan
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
   terraform -chdir=infra/snowflake apply -parallelism=1 adoption.tfplan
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

The reader's existing login name, display name, comment and enabled status are
explicit. `mins_to_unlock` is ignored because the provider does not refresh this
countdown and its default sentinel could otherwise issue `UNSET MINS_TO_UNLOCK`
during adoption. Temporary login locks remain under Snowflake's control.

The current Fabric provider's ontology definition contract still lists the
Generation 1 JSON paths. This project uses Generation 2 TMDL. Its data-agent
contract also lacks this project's ontology context definition path. Therefore
the two resources are imported for **metadata only**, with definition updates
disabled. The original exports remain in `fabric/ArvelisEngineeringOntology`
and `fabric/ArvelisEngineeringAgent`. Dated reviewed and live-readback exports
are preserved under `fabric/deployed/`, with their status and exact hashes in
the corresponding evidence files. The Fabric REST workflow deploys and publishes
these definitions. Terraform does not claim to recreate or publish them.
The original adoption stack preserves the engineering tables and upstream
ingestion. The new bootstrap creates those components in a separate target,
including a Fabric notebook that materializes the eleven engineering tables
without a local runtime dependency. Optional `bootstrap_items` variables adopt
the Eventhouse, KQL database, notebook and three additional pipelines; its empty
default leaves the original five-item adoption scope unchanged.

A fresh tenant still needs an existing permitted Fabric capacity and usable
source connections. The supported profile explicitly combines Jira ingestion,
synthetic GitHub generation, a committed CRM demonstration snapshot and the six
synthetic Snowflake tables. Review the runbook's prerequisites and evidence gates;
offline validation alone is not a claim of a successful client deployment.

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

Snowflake adoption completed on 6 November 2026 at 11:28:08 UTC using
`roey.zalta` with `ACCOUNTADMIN` through the existing local-application browser
OAuth integration. All 20 existing resources were imported: the database,
schema, six tables, reader role, service user, role membership and nine exact
SELECT/USAGE grants. Terraform reported **20 imported, 0 added, 1 changed,
0 destroyed**. The single reported change refreshed the reader's computed
`SHOW` metadata; all 88 configurable reader fields were identical and fully
known in the reviewed plan. No editable resource settings were changed.

The subsequent full plan covered all 20 managed resources and returned exit
code 0 with **no changes**. Independent before/after checks confirmed unchanged
reader settings, public-key fingerprints, nine grants, role membership and all
287 synthetic source rows with matching full-content hashes. The reader's exact
approved expiration remains **2026-12-06T09:38:03.536Z**. State is stored outside
the repository with owner-only access; authentication credentials were not
persisted. See the [Snowflake adoption evidence](../evidence/2026-11-06/snowflake-terraform-adoption.json).

Earlier diagnostic plans using the application reader could not inspect the
user type and proposed a replacement, which `prevent_destroy` blocked. The
administrator adoption resolved that visibility issue. The configuration also
explicitly preserves the permanent schema's `is_transient = "false"` and the
reader's observed identity settings. All 61 table columns were independently
checked against live `INFORMATION_SCHEMA`, including primary-key nullability
and canonical types; see `snowflake/observed-columns.json`. Continue to use an
authorized deployment identity for Terraform and keep the destruction guards
enabled. Terraform adoption and live source-to-target data verification remain
separate checks, both recorded for this demonstration.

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
The curated bundle includes both mock test runs and this public-key fixture.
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
- [Snowflake OAuth for local applications](https://docs.snowflake.com/en/user-guide/oauth-local-applications)
