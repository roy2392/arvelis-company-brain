# Demo provenance

This repository contains the Arvelis Company Brain demonstration built from Era-generated enterprise data and explicitly authored synthetic scenarios.

The Jira and Salesforce records are simulated enterprise records collected through real service integrations. GitHub repositories, pull requests, and commits were generated from Jira identifiers and carry `IsSynthetic=true`. They are not observed GitHub activity. Snowflake contracts, health scores, renewal signals, and feature mappings are authored synthetic scenarios and carry `IS_SYNTHETIC=true`.

Neither generated customer-health scores nor synthetic pull-request states establish churn likelihood, a production fix, merge readiness, or a customer delivery commitment. Dated evidence records what was verified at that time. Current service state requires a fresh check.

Microsoft, Fabric, Snowflake, Jira, GitHub, Claude, and other product names belong to their respective owners. This project is a demonstration, not an official product integration package.
