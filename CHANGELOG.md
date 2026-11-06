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

### Cloud delivery in progress

The remote MCP deployment and repeatable client provisioning are being
implemented and verified. They are not a released or production-qualified
capability until the corresponding live evidence and release notes exist.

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
