# Nuvei Company Brain | Which renewals need attention?

**Presenter outline · 14 December 2026 · 12 minutes including a 3-minute Fabric demo**

Audience: business sponsors, data owners, architects and security leads. All business records and portfolios in the demonstration are synthetic.

## 1. Which renewals need attention?

- Which of my EMEA accounts renew next quarter and show declining product usage?
- How much annual recurring revenue (ARR) is associated with those contracts?
- Which accounts should I call first, and what evidence should I bring?

**Opening line** — “An account manager wants to make a call today. To decide who to call, they need ownership, contract value and product usage in one answer.”

## 2. One question spans three business systems

- Salesforce would identify the account owner, region and renewal date.
- SAP would provide annual recurring revenue for each contract.
- Snowflake would provide daily active users for each account.
- A common account key connects the evidence. Keep contract IDs separate so daily activity cannot multiply revenue.

**Visual** — Show the renewal scenario on the Flow tab. Label the system assignments as proposed. Use the pilot amounts on slide 6.

## 3. The target architecture starts with the user

- Identify the caller and business domain through Microsoft Entra ID.
- Load the relevant business rules and use Fabric IQ to map terms to sources.
- Retrieve authorized structured data through the MCP gateway in Azure API Management. Use Work IQ for Microsoft 365 evidence when needed.
- Have the Foundry agent compose a cited answer and record the access decisions.

**Visual** — Use HLD-MSFT. Trace one request from the user to the answer. Explain that MCP stands for Model Context Protocol.

## 4. We tested two separate paths in Arvelis

- **Fabric chat** — The draft NuveiRenewalAgent uses the ontology as context and generates SQL against one synthetic Lakehouse.
- **Foundry and local MCP** — A local client handles a Foundry tool call. The gateway checks Eventhouse metadata, validates the ontology and reads OneLake files.
- Both paths reproduced the renewal amounts. Only the local gateway used the Eventhouse access simulation.

![The two tested renewal paths](Nuvei-Fabric-Architecture.png)

**Presenter cue** — Pause on the two columns. The deployed engineering reference, the draft renewal agent and the Foundry experiment are separate.

## 5. What the ontology and metadata contribute

- Fabric IQ describes eight entity types, five relationships and three rules.
- Four entities answer the renewal question — sales owner, customer account, contract and daily usage observation.
- Eventhouse holds 45 simulated metadata events, including duplicates and negative tests.
- All seven term mappings match across Eventhouse and OneLake. Live connections to the intended external sources remain open.

**Presenter cue** — In the ontology, start with CustomerAccount and show OwnedBy, ContractForCustomer and HealthForCustomer. The ontology supplies context. The Lakehouse SQL endpoint executes the native query.

## 6. Live demo | Ask the question in Fabric

- Open **NuveiRenewalAgent → Draft → Test data agent** in Arvelis Company Brain.
- Ask the renewal question below. Point out the simulated owner, renewal date, usage change and exposure.
- Expand **steps completed → Generated SQL** and show the ontology citation.
- Repeat for Noam and compare the results.

**First prompt**

> Which of my EMEA accounts renewing next quarter show declining product usage, and how much ARR is at risk?

**Follow-up**

> Run the same renewal check for Noam’s simulated EMEA portfolio only. Show the customer, renewal date, first and last active users, days checked and exposed ARR in a compact table.

| Simulated owner | Customer | Renewal | Active users | Exposed ARR |
| --- | --- | --- | --- | ---: |
| Maya, the default for “my” | Pravora Financial | 3 Jan 2027 | 90 → 52 | $114,000 |
| Noam | Beacon Systems | 2 Feb 2027 | 82 → 44 | $42,000 |

**Talk track** — “One operator can select either fictional portfolio. That demonstrates the owner filter. We still need two real users to prove access isolation.”

**Demo fallback** — If the draft, data or operator access has changed, show this dated table as prior evidence. Avoid presenting a saved result as a fresh run.

## 7. What the $156,000 means

- Seven EMEA contracts renew in Q1 2027. Two accounts ended the comparison period with fewer active users.
- Combined exposed ARR is $156,000 out of $510,000 renewing across both simulated portfolios, or 30.6%.
- The snapshot covers 7 August through 4 November 2026. It includes 83 generated days and seven original synthetic days.
- The amount prioritizes customer outreach. It does not estimate expected revenue loss or churn probability.

**How to verify** — Require 90 distinct dates and an active-user count for each day. Compare the last day with the first. Group observations by account before joining contracts. Count ARR once per contract. The combined percentage is an independent calculation across the two portfolios.

## 8. Two further scenarios tested through the local gateway

- Q3 bookings finished $148,000 below target. EMEA was $322,000 above target and AMER was $470,000 below.
- Three open deals worth $4.017 million moved from Q3 to Q4. Evidence about the reasons was supported, conflicting or unavailable.
- The partner test exposed four permitted deal values and withheld margin before any SAP call.
- After a simulated revocation, the follow-up returned three P1 cases across two eligible accounts.

**Presenter cue** — The document and service evidence came from synthetic fixtures. The slipped deals do not establish the cause of the bookings shortfall. These two scenarios were outside the native Fabric chat test.

## 9. How closely does the metadata match the drawing?

| HLD-MSFT category | Pilot evidence | Remaining work |
| --- | --- | --- |
| Tables and fields | Eight Lakehouse bindings and pilot field pointers | Confirm physical source keys, types, coverage and schema changes |
| Terms to values | Seven terms mapped to fields | Govern synonyms, permitted values and ambiguous terms |
| Freshness and lineage | Versions, disposition, expiry and file digests | Capture source and ingestion times, source links and acceptable lag |
| Access tags | Simulated owners, regions and groups | Enforce delegated access, discovery restrictions and revocation |

**Main takeaway** — All four categories are partially implemented. The pilot seeded both stores from one mapping. Agreement at one point in time does not prove continuous synchronization.

## 10. Decision requested | Approve a bounded live validation

- Keep the current pilot available for supervised synthetic demonstrations.
- Confirm the business definitions with Sales and Finance, including quarter boundaries, contract currency and the decline threshold.
- Nominate accountable service, data, security and support owners. Roey coordinates the pilot.
- Authorize a scoped test of delegated access and freshness before considering production.

**Closing line** — “We can already ask the question and inspect the calculation in Fabric. The next proof is whether two real people receive only the current records they are entitled to see.”

## Appendix A. Technical acceptance criteria

- Confirm source ownership and cross-system keys. Resolve the differences between the HLD-MSFT source cards and the SAP and Jira paths elsewhere in the drawing.
- Capture metadata changes through Eventstream. Test delayed events, duplicates, deletions, revoked access and schema changes.
- Verify two non-admin Entra identities across chat, SQL, OneLake, metadata discovery and each source. Repeat after revoking access.
- Reconcile scoped Salesforce, SAP and Snowflake results against source-owner totals, timestamps and record links.
- For the later scenarios, validate permission-trimmed Microsoft 365 retrieval through Work IQ and prove denied margin requests cause zero downstream SAP calls.
- Define retention, cost limits, monitoring and rollback. Route proposed rule or skill changes through evaluation and human approval.
- The sales graph returned GraphNotQueryable. Native SQL worked independently. Require a separate graph test before claiming graph traversal.

## Appendix B. Seven proposed source mappings

| Business term | Intended source | Pilot field | Simulated group |
| --- | --- | --- | --- |
| My accounts | Salesforce | accounts.AccountId | Sales-EMEA |
| Renewal | Salesforce | contracts.RenewalDate | Sales-EMEA |
| ARR | SAP | contracts.ArrUsd | Sales-EMEA |
| Usage | Snowflake | usage_daily.ActiveUsers | Sales-EMEA |
| Slipped deals | Salesforce | opportunities.CurrentClose | SalesOps |
| Bookings | SAP | bookings.BookedUsd | Finance-Read |
| Target | Snowflake | targets.TargetUsd | SalesOps |

## Presenter links

- [Arvelis workspace](https://app.fabric.microsoft.com/groups/e8c45168-db2c-4a66-abd3-1f30d20dd138/list)
- [NuveiRenewalAgent](https://app.fabric.microsoft.com/groups/e8c45168-db2c-4a66-abd3-1f30d20dd138/aiskills/ea918106-8f32-4a80-9af3-d02baa1da54a?ctid=6727d7bc-8242-4a79-84c9-3822e01d2d4b)
- [Fabric IQ ontology](https://app.fabric.microsoft.com/groups/e8c45168-db2c-4a66-abd3-1f30d20dd138/ontologies/7c4fd7f4-3787-431d-8e55-025953970842?experience=fabric-developer)
- [Contract preview](https://app.fabric.microsoft.com/groups/e8c45168-db2c-4a66-abd3-1f30d20dd138/lakehouses/286e332f-4172-4bf8-b591-a354dda26138?experience=fabric-developer&selectedPath=dbo%2Fcontracts)
- [Eventhouse metadata](https://app.fabric.microsoft.com/groups/e8c45168-db2c-4a66-abd3-1f30d20dd138/databases/c575f8ac-beff-4790-8f08-c040567fc33b?experience=fabric-developer)
- [Architecture and five-tab review](https://github.com/roy2392/arvelis-company-brain/blob/8164d44fc1dd311fb715c7f6e834841993a479fc/docs/nuvei-stage8/architecture.md)
- [Delivery plan and issues](https://github.com/roy2392/arvelis-company-brain/issues/13)

These links require the appropriate access. Keep them in presenter notes when presenting outside the pilot team.
