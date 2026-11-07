# Demo provenance

This repository contains the Arvelis Company Brain demonstration built from Era-generated enterprise data and explicitly authored synthetic scenarios.

The Jira and Salesforce records are simulated enterprise records collected through real service integrations. GitHub repositories, pull requests, and commits were generated from Jira identifiers and carry `IsSynthetic=true`. They are not observed GitHub activity. Snowflake contracts, health scores, renewal signals, and feature mappings are authored synthetic scenarios and carry `IS_SYNTHETIC=true`.

Neither generated customer-health scores nor synthetic pull-request states establish churn likelihood, a production fix, merge readiness, or a customer delivery commitment. Dated evidence records what was verified at that time. Current service state requires a fresh check.

Microsoft, Fabric, Snowflake, Jira, GitHub, Claude, and other product names belong to their respective owners. This project is a demonstration, not an official product integration package.

## License scope and architecture artwork

The MIT license covers original project code, documentation, and the Arvelis
project mark. It does not relicense third-party data, dependencies, service
logos, or trademarks. Source-system data and services remain subject to their
applicable terms and permissions.

Microsoft service icons are included solely for architecture documentation,
under Microsoft's published icon terms. The original icon sources and hashes
are recorded in [the icon manifest](docs/assets/icons/sources.json), with
[attribution and terms](docs/assets/icons/NOTICE.md). The reference architecture
is authored by this project and is not an official Microsoft architecture.

## Bundled evidence-view dependencies

The optional MCP Apps evidence view bundles the official MCP Apps SDK and its
runtime dependencies. Their MIT and Apache-2.0 license texts are included in
[the generated third-party notices](integrations/remote-mcp/ui/third-party-licenses.txt).
The [locked build](integrations/remote-mcp/ui/README.md) records dependency
versions and regenerates those notices alongside the HTML asset. These
dependencies retain their own licenses; this project's MIT license does not
replace them.
