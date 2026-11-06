# Repository artifact inventory

Consolidated from the November 1–4 Arvelis Company Brain project. Historical evidence is preserved with dates; it is not a claim of current service state.

| Path | Contents |
| --- | --- |
| `fabric/` | Generation 2 ontology, data-agent configuration, sanitized Jira and synthetic GitHub pipelines |
| `data/engineering/` | Eleven normalized Delta demo snapshots and their manifest |
| `data/snowflake/` | Six labeled synthetic CSV tables and checksums |
| `sql/` | Snowflake seed/analysis SQL and synthetic GitHub KQL |
| `scripts/` | Portable data preparation, validation and integration utilities |
| `integrations/claude-fabric-mcp/` | Scoped read-only local MCP bridge |
| `evidence/` | Dated ingestion, query and source-count evidence |
| `docs/history/` | November investigation and demonstration writeups |
| `infra/` | Terraform infrastructure configuration and adoption guidance |

## Deliberately excluded

Azure sign-in directories, access-token caches, private keys, credentials, raw pipeline envelopes that may contain token defaults, environment files, virtual environments, downloaded dependencies, login/registration screenshots, browser dumps, temporary debugging artifacts, and duplicate ZIP bundles are not repository assets. The original November folder remains untouched.

The Jira pipeline has no `EraAccessToken` default. Supply the SecureString at runtime or use an approved Fabric connection. Secure input and output logging are enabled for its Copy activity.
