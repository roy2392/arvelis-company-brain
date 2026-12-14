# Nuvei renewal architecture and metadata review

**14 December 2026 · Arvelis Company Brain · supervised synthetic pilot**

The renewal calculation matches the business question in **Flow**. Fabric chat
uses one Lakehouse for the answer. The proposed design calls Salesforce, SAP
and Snowflake separately as the user. **The source mappings agree, but the
live retrieval and access controls are incomplete.**

![Two tested paths. Fabric chat uses ontology context and Lakehouse SQL. The separate local gateway checks Eventhouse metadata and reads OneLake.](architecture.svg)

[Full-size diagram](architecture.svg) · [Engineering reference](../architecture.md) ·
[Operating limits](README.md) · [Stage 8 evidence](verification.md) ·
[Delivery plan #13](https://github.com/roy2392/arvelis-company-brain/issues/13)

## Reproduce the Fabric chat result

1. In **Arvelis Company Brain**, open **NuveiRenewalAgent** in **Draft** and
   select **Test data agent**. The verified run used the Preview runtime.
2. Check **Sources** for **NuveiBrainPilotOntology** and its associated
   **NuveiBrainPilotData** Lakehouse. The ontology has eight entity types.
   The agent's explicit table selection covers four renewal tables.
3. Ask **“Which of my EMEA accounts renewing next quarter show declining product usage, and how much ARR is at risk?”**
4. Follow up with **“Run the same renewal check for Noam’s simulated EMEA portfolio only. Show the customer, renewal date, first and last active users, days checked and exposed ARR in a compact table.”**
5. Expand **steps completed → Generated SQL** for each answer. Check the
   owner, region, quarter, usage endpoints and returned row. Both answers
   cited the pilot ontology. Compare with the independent OneLake calculation below.

| Simulated portfolio | Eligible Q1 contracts | Contracts with a decline | Renewal date | Active users | Exposed ARR |
| --- | ---: | ---: | --- | ---: | ---: |
| Maya, default for “my” | 4 | 1 | 3 Jan 2027 | 90 → 52 | USD 114,000 |
| Noam, requested explicitly | 3 | 1 | 2 Feb 2027 | 82 → 44 | USD 42,000 |

The snapshot date is **4 November 2026**. The 90 dates include 83 generated
days and seven original synthetic days. Count a decline only when all 90
distinct dates have observations and active users on 4 November are lower
than on 7 August. Group usage by account before joining contracts. Include
EMEA contracts renewing from 1 January through 31 March 2027 and sum each
contract once. The calculation measures exposed ARR. It does not predict churn. The 42
accounts, 11 declines and USD 4.2 million in the drawing illustrate the flow.

**Identity boundary.** The operator could request either portfolio in the
same session. “My” defaults to Maya in the draft instructions. The SQL owner
filter simulates a business rule. It cannot prove Entra isolation. We ran the test as an authorized editor without publishing or changing permissions. Stop on a missing filter, incomplete dates or a mismatched total.

The native chat disclosed the 83 backfilled days in both answers. The
[proposed skill change](proposal.md) addresses an earlier omission in the
separate Foundry and gateway exercise. The draft agent has its own instructions.

## What connects to what

**Native Fabric.** The agent uses [ontology context](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-ontology-sources)
to interpret the question. The Lakehouse SQL endpoint executes the query.
The observed steps used neither the Eventhouse lookup nor a graph traversal.
The pilot graph returned `GraphNotQueryable` with no refresh in the returned
job history. The engineering graph's 36 verified paths belong to a different model.

**Local gateway and Foundry.** The separate Foundry agent `nuvei-brain-pilot-s6`
requests a client function. The local client invokes a read-only MCP gateway.
For renewals the gateway calls `PilotLookupSimulated`, checks the ontology
definition, reads pinned Delta v0 files with operator credentials, applies the
simulated scope and checks it again before releasing an answer. The application
calculates the amount. The local gateway can run without Foundry. Its denials,
traces and rollback tests do not apply to native Fabric chat.

### Ontology bindings

| Entity | Lakehouse table | Relationship or use |
| --- | --- | --- |
| SalesOwner | `dbo.owners` | Simulated name keyed by `OwnerId` |
| CustomerAccount | `dbo.accounts` | `OwnedBy` → SalesOwner on `OwnerId`. Region and account key |
| CustomerContract | `dbo.contracts` | `ContractForCustomer` → CustomerAccount on `AccountId`. One ARR amount per `ContractId` |
| CustomerHealthObservation | `dbo.usage_daily` | `HealthForCustomer` → CustomerAccount on `AccountId`. One observation per account and day |
| Opportunity | `dbo.opportunities` | `OpportunityForCustomer` → CustomerAccount on `AccountId` |
| Booking | `dbo.bookings` | `BookingForOpportunity` → Opportunity on `OpportunityId` |
| SalesTarget | `dbo.targets` | Region and quarter comparison in application logic |
| SourceRoute | `dbo.routes` | Business term, intended system, entity, table, field and group |

The first four tables form the native renewal query. The three ontology rules
are `RenewalEvidence`, `SourceRouting` and `SimulatedAccess`. They describe
how to interpret the data. Source permissions must enforce access independently.

## Does the metadata match HLD-MSFT?

**Partial alignment in all four categories.** The drawing specifies categories and leaves the schema open. The field names below describe this pilot. In
`ArvelisBrainEventhouse` the `NuveiBrainPilot` KQL database holds **45**
`PilotMetadata` events, including 38 account events and seven route events.
The account events include duplicates and negative tests. They do not represent
38 customers. The Lakehouse has 25 synthetic accounts.

| HLD-MSFT “What is indexed” | Verified in the pilot | Missing for the proposed design |
| --- | --- | --- |
| Tables & fields | `SourceSystem` and `TargetField` identify a proposed system and pilot field. Ontology bindings resolve the physical Lakehouse columns. | Source-owned schema identifiers, types, keys, drift checks and coverage across the source estate. |
| Terms → values | `Kind` separates account and route events. `RecordKey` holds the account key or term. Seven terms map to fields. Values are read from data tables. | Governed aliases and value resolution, including partner, margin, support priority and reason. A field pointer alone cannot resolve every value. |
| Freshness & lineage | `Version`, `Disposition` and `ExpiresOn` support latest-state and expiry checks. The local reader verifies pinned Delta files by digest. | Source change and ingest times, source record links, end-to-end lineage, maximum lag and reconciliation after replay. Expiry is not a freshness measurement. |
| Access tags | `OwnerKey` holds a simulated owner for accounts or a group label for routes. `Area` scopes account region. An unknown profile returned zero KQL rows. | Verified Entra principals, group membership, delegated source policies, discovery controls and revocation across every read path. |

### Seven routes checked against both stores

For every `Kind=route` event, the KQL tuple
`(RecordKey, SourceSystem, TargetField, OwnerKey)` matched the Lakehouse tuple
`(Term, TargetSystem, TableName + '.' + FieldName, RequiredGroup)`. Each
`EntityName` matched the table binding. These are intended destinations.
The pilot did not query those external systems.

| Term | Intended system | Pilot field | Simulated group |
| --- | --- | --- | --- |
| my accounts | Salesforce | `accounts.AccountId` | Sales-EMEA |
| renewal | Salesforce | `contracts.RenewalDate` | Sales-EMEA |
| ARR | SAP | `contracts.ArrUsd` | Sales-EMEA |
| usage | Snowflake | `usage_daily.ActiveUsers` | Sales-EMEA |
| slipped | Salesforce | `opportunities.CurrentClose` | SalesOps |
| bookings | SAP | `bookings.BookedUsd` | Finance-Read |
| target | Snowflake | `targets.TargetUsd` | SalesOps |

The two stores were seeded from the same synthetic mapping. Agreement verifies
consistency at inspection time. No Eventstream continuously synchronizes them.
The lookup evaluates expiry at **4 November 2026**. The route grants expired
on **5 November** and cannot authorize a current user. Do not feed these
simulated decisions into production access control.

## Cross-check against the five draw.io tabs

Source reviewed on 14 December 2026 · `Diagram - nuevei drawio.drawio` ·
SHA-256 `17568e9f6fe57c1359f33a85efb224e3526e8d856c942c7e1006777ef61f4633`.
The original file and its embedded images stay outside the repository.

| Tab | Match | Remaining gap |
| --- | --- | --- |
| Overview | The pilot demonstrates an assistant over selected analytical data. | The ten system groups, Snowflake CPDWH and direct source routes exceed this pilot. Agree which content may be copied before extending the metadata index. |
| HLD | Entities, properties, relationships, rules and an index exist. | The diagram's index visibility question remains open. Prove that unauthorized users cannot discover names, fields, records or links. |
| HLD-LEONID | The local tests exercise domain selection, instructions, lookup, retrieval and answer checks. | The per-user catalog, live tool gateway and overnight feedback loop remain proposed. Stage 8 ran an isolated evaluation. |
| HLD-MSFT | Fabric IQ and Eventhouse exist. A separate Foundry pilot used a client function. | No continuous per-source ingestion, index-to-ontology synchronization, delegated API Management calls, Work IQ, API Center skill discovery or central trace export. Customer and usage are represented. Order and Jira issue are absent from this pilot ontology. |
| Flow | Scenario 1 ran in Fabric chat. The separate gateway tests also cover Q3 bookings, slippage, margin denial and the P1 follow-up. | Scenario 1 used SQL instead of three delegated calls. Scenarios 2 and 3 rely on synthetic evidence and access tests. Native chat has no verified margin denial or P1 workflow. |

## What to close next

1. [Reconcile the source inventory](https://github.com/roy2392/arvelis-company-brain/issues/22).
   HLD-MSFT names Nuvei Docs API, Azure DevOps and Confluence on source cards
   while its index or gateway also names SAP and Jira. Flow assigns renewal
   to Salesforce, ARR to SAP and usage to Snowflake. Confirm ownership and
   cross-system keys before connecting sources.
2. [Define the metadata contract](https://github.com/roy2392/arvelis-company-brain/issues/28)
   and test ingestion, deletion, delayed events, freshness and binding drift
   under [the metadata epic](https://github.com/roy2392/arvelis-company-brain/issues/16).
3. [Test two non-admin identities](https://github.com/roy2392/arvelis-company-brain/issues/26)
   across SQL, OneLake, index discovery and chat. Repeat after revocation.
   Withhold sensitive data until enforcement works independently of prompts.
4. [Validate live retrieval](https://github.com/roy2392/arvelis-company-brain/issues/18)
   with delegated identities, source citations and audit evidence. Repeat
   [all three scenarios](https://github.com/roy2392/arvelis-company-brain/issues/20)
   before [release review](README.md#accountability).

The [Microsoft service icons](../assets/icons/NOTICE.md) in the diagram retain
their original terms. This document describes the observed pilot. Merging it
does not deploy the agent or authorize a rollout.
