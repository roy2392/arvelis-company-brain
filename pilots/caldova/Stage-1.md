# Renewal-risk evidence and open decisions

14 December 2026 · [Roadmap #13](https://github.com/roy2392/arvelis-company-brain/issues/13) · [Replay #24](https://github.com/roy2392/arvelis-company-brain/issues/24) · [Flow 1 #40](https://github.com/roy2392/arvelis-company-brain/issues/40)

## Reconciliation

The earlier read-only Fabric inspection covered the Arvelis Company Brain workspace. The workspace describes simulated data. Its OneLake Delta version 20 Snowflake sample returned 25 contracts, 175 observations, 25 signals and ten Q1 account matches. Independent aggregation returned two declines and USD 156,000. The offline calculation reproduced these controls. This check establishes aggregate agreement only.

The local inputs come from the Arvelis repository's data/snowflake directory. All three file checksums match its manifest. The fourth CSV contains only the 25 matching account keys projected from data/engineering/customer_accounts after checking both ID and account name against the contracts. All 25 matched exactly once. Source file digests are in data/manifest.json. The cohort is fixed at 4 November 2026.

| Quarter | Accounts | Declining | Associated ARR | Total ARR |
|---|---:|---:|---:|---:|
| Q4 2026 from 4 November | 10 | 3 | $216,000 | $744,000 |
| Q1 2027 | 10 | 2 | $156,000 | $726,000 |
| Q2 2027 | 5 | 2 | $174,000 | $372,000 |

| Q1 account | Active users | Change | Renewal | ARR |
|---|---:|---:|---|---:|
| Pravora Financial | 94 to 52 | −44.7% | 3 Jan 2027 | $114,000 |
| Beacon Systems | 86 to 44 | −48.8% | 2 Feb 2027 | $42,000 |

Use active USD contracts in a half-open calendar quarter. Group by account before combining usage and revenue. Count each contract ID once. Require every day from 29 October to 4 November. Compare last-day ACTIVE_USERS with first-day ACTIVE_USERS. The exposure measure is a screening rule for retention follow-up. No cancellation or revenue loss is established. Retention notes are independent synthetic context.

## Five-view source decisions for review

The Overview inventory supplies scope. HLD raises index permissions. HLD-LEONID supplies the interaction sequence. HLD-MSFT supplies proposed service boundaries. Flow determines required fields. The owners below are proposed roles. No source owner has approved a new connection.

| Source | Proposed steward and authority | Access and freshness decision |
|---|---|---|
| Salesforce | Sales operations owns account, owner, region, opportunity and renewal history. Service operations owns cases. | User-scoped live read with source timestamp. Recheck ownership on every request. Local accounts only prove join keys. |
| SAP | Finance owns contract ARR, currency, booking and margin. | Scope live reads by authorized contract IDs. Withhold the total if values cannot be reconciled. No margin calls for denied users. |
| Snowflake CPDWH | Product analytics owns daily usage and sales planning owns regional targets. | Require a complete approved window and an as-of watermark. Arvelis supplies seven days and substitute contract values. |
| SharePoint, Teams and email | Content owners govern communications and policies. | Delegate retrieval to Work IQ after identifying authorized deals. Keep private text out of a shared index. |
| Azure DevOps, Jira and Confluence | Engineering owns issue, page and code references. | Index approved pointers, freshness and access metadata only. Suppress unresolved or stale permissions. Validate on-premises extraction before use. |
| Nuvei Docs API | Product documentation owns public contracts. | Retain approved versions, public URLs and retirement dates. Verify publication status before indexing. |

Prioritize sales and CRM, product and customer, and approved finance measures. Collaboration and engineering supply evidence for later stages. Defer HR, marketing, FinOps, manual spreadsheets and third-party sources. Exclude payments and merchant records. Source owners must agree retention and freshness thresholds before live ingestion. The local package stays on disk until removed and has no scheduled refresh.

## Remaining gates

- Confirm the owner's identity, EMEA membership, fiscal calendar, currency policy and business definition of declining usage. Obtain 90 daily points per account or explicitly approve a different rule.
- Validate delegated Salesforce, SAP and Snowflake access under two non-admin identities. Verify revocation, denied fields, partial results and backend audit before disclosing a user-scoped answer.
- Review the Lakehouse DefaultReader wildcard grant and graph visibility. The 19 Fabric items and schema inventory are in the [plan](Nuvei-Brain-Plan.md). Graph refresh, effective permissions and published-agent execution remain unverified.
- The other flows still require opportunity history, targets, bookings, permission-trimmed communications, partner links and an approved P1 definition. The local replay covers the renewal question only.
