# Credential and data handling review

Reviewed on 6 November 2026 during consolidation of the November Arvelis demo. This is a scoped repository review, not a penetration test or proof that no secret can ever be present.

## Repository boundary

The repository contains the demo implementation, synthetic source data, deployment definitions and dated evidence. Account, tenant, workspace, connection and item identifiers are configuration; they do not grant access by themselves. The repository is intended to be private.

The original project's Azure sign-in cache, token cache, command logs, key-location file, browser registration artifacts, virtual environments and temporary API request bodies are excluded. A high-confidence token scan found an Azure token cache in the original working directory; that directory must never be imported into Git. The source directory remains outside this repository.

The consolidated Jira definition removes the original persisted `EraAccessToken` default and enables secure input/output on its Copy activity. Supply the token at execution time. Do not restore the original `finish_pipeline.py` behavior, which wrote that token into a saved pipeline definition.

## Runtime credentials

- Snowflake's dedicated service user receives read access to the six demo tables and usage of the selected database, schema and existing warehouse. It does not need account administration.
- Use PKCS #8 key-pair authentication. Read the private key from an external file or secret store only when creating the Fabric connection; do not place the key in pipeline JSON, a Git-tracked file, Terraform variables or Terraform state.
- Terraform manages the public key and uses the existing Fabric connection identifier. Local Terraform state and plans still contain infrastructure details and must remain excluded from Git.
- The Claude bridge obtains short-lived access tokens through Azure CLI, retains them in memory, sends them only to the configured Microsoft Fabric API host, disables redirects and allows only the selected query tools. It reports exception types without returning raw remote error details.
- Logs and published evidence must omit credentials, authorization headers, private keys and signed access URLs. A connection identifier or successful connection test is safe to record; the connection request body is not.

## Source and destination checks

Every Snowflake row is explicitly synthetic. Customer identifiers and Jira issue keys model demo links, not observed contract values, real churn outcomes or validated engineering delivery. Preserve `IS_SYNTHETIC` and source attribution when loading and querying the tables.

Use isolated demo destination tables. Validate all six row counts, synthetic labels and customer/Jira references after ingestion. Do not treat successful pipeline creation or a successful connection test as evidence of a completed data copy.

The November 6 live verification passed for all 287 rows. It independently compared complete Snowflake query results with the active Fabric Delta snapshots, checked all 61 physical Parquet column types against Delta declarations, and resolved customer, Jira and feature references. The [verification evidence](../evidence/2026-11-06/snowflake-fabric-verification.json) contains counts, hashes, schemas and provenance without credentials or source rows.

The OneLake reader checks the physical types of active files selected by one Delta snapshot. For tables with deletion vectors, returned rows come from delta-rs's supported logical scan on that same snapshot, so logically deleted rows stay excluded. A failed logical scan never falls back to raw Parquet rows. Column mapping, partitioned tables and unsupported reader features remain rejected. The reader never casts string-encoded booleans, dates or numbers to make a malformed physical table pass. The Copy pipeline performs those conversions explicitly using the observed per-table schema and materializes the typed output. See the [delta-rs reader API](https://delta-io.github.io/delta-rs/latest/api/delta_table/) for its supported logical scan.

## Fabric connector findings

Fabric's Snowflake KeyPair credential contract uses `identifier`, `privateKey` and an optional `passphrase` for encrypted keys. Use the tenant's supported connection metadata for its Snowflake creation method; the generic REST example currently shows unrelated SQL connection details. See [Create Connection](https://learn.microsoft.com/en-us/rest/api/fabric/core/connections/create-connection).

The current connector documentation permits AWS Snowflake as a source and supports built-in workspace staging without a storage integration. The exact saved pipeline definition must still be validated against a tenant run. See [Snowflake copy activity](https://learn.microsoft.com/en-us/fabric/data-factory/connector-snowflake-copy-activity).

Workspace staging requires the last modifying pipeline user to have Contributor or greater workspace access and has a 60-minute limit. See [Copy activity settings](https://learn.microsoft.com/en-us/fabric/data-factory/copy-data-activity#configure-your-other-settings-under-the-settings-tab).

## Review limits

The initial consolidated package was scanned for common JWT, GitHub token, private-key, signed-URL and literal bearer-token formats, including decoded JSON definition payloads. No high-confidence matches were found. Such pattern checks do not establish that all possible credentials, encoded secrets or personal data are absent. Final publication must also honor the repository ignore rules and inspect the staged file inventory, since later live-integration work may create local artifacts.
