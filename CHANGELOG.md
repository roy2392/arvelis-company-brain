# Changelog

Release notes distinguish repository changes from dated live observations.
A release tag does not establish continuous service availability.

## Unreleased

### Added

- MIT license, contribution guidance, security policy, and release criteria.
- Original Arvelis project branding and architecture documentation using
  attributed Microsoft service icons.
- Curated implementation packaging with an exact file allowlist, neutral Fabric
  templates, placeholder runtime configuration, per-file hashes and an archive
  checksum. Historical data/evidence and private inputs remain excluded.
- A manual, read-only build workflow for reviewing the curated artifact before
  separately approved release publication.
- Azure Container Apps hosting for remote Streamable HTTP MCP, with Entra
  delegated authentication, protected-resource discovery, and private query
  jobs that support short submission/polling calls.
- Terraform for the Azure service, managed identity, private job storage,
  credential references, and governed network/logging configuration.
- A resumable isolated Fabric bootstrap covering source pipelines,
  normalization, ontology/data-agent publication, and eleven-item adoption.
- Independent live engineering and Snowflake verification, plus an interactive
  remote validator that keeps raw answers and authentication material private.

### Fixed

- Fabric runtime pipeline parameters use the supported execution-data contract
  without persisting the Jira bearer credential as a pipeline default.
- Normalization accepts the service's HTTPS OneLake endpoint and carries the
  new lakehouse's `dbo` schema through verification.
- Delta verification uses a logical scan for deletion-vector tables, retaining
  physical type checks and failing closed instead of returning deleted rows.
- Network deployment establishes the Log Analytics perimeter association before
  enforcing the credential vault association.
- The curated delivery archive includes portable source-fidelity tests.

### Cloud delivery in progress

Azure deployment, health/readiness, network/logging checks, and Claude OAuth
tool discovery have passed. The isolated full Fabric refresh and source-fidelity
checks passed for 11 engineering tables and six Snowflake tables. Fresh
publication/adoption, delegated remote business answers, and the remaining
release gates are still pending. These unreleased observations do not establish
a production-qualified capability; see [the dated status](docs/LIVE_STATUS.md).

## November 2026 integration baseline

This historical baseline predates a versioned release.

- Ingested the Jira/CRM demonstration snapshot and generated explicitly
  synthetic GitHub records.
- Added six Snowflake scenario tables, 287 rows, and source-to-Fabric content
  and physical-type verification.
- Adopted the existing Fabric and Snowflake resources with Terraform without
  recreating the shared workspace or capacity.
- Published the extended ontology and data agent with persistent exact-key
  reconciliation rules.
- Corrected attachment references and synthetic-data notices in the local MCP
  bridge; retained raw responses and bounded business-field reviews.
- Verified Claude Desktop activation against the repository command at
  commit `ec021c8`.

See [dated evidence](evidence/2026-11-06/response-presentation-e2e/README.md)
and [live status](docs/LIVE_STATUS.md) for the precise checks and limits.
