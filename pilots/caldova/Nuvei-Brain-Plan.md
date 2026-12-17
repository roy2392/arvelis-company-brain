# Nuvei Brain delivery plan

14 December 2026 · [GitHub roadmap and backlog](https://github.com/roy2392/arvelis-company-brain/issues/13) · [Original five-tab diagram](SDLC/Caldova-Architecture.drawio)

## What to deliver

An employee asks through an MCP client and receives an answer with source links, an evidence date and a clear explanation of anything withheld or missing. Prove this first with synthetic Arvelis data. Then validate the three Nuvei flows under real delegated identities. This is a planning backlog. No deployment, new source access or recurring compute is authorized by these tickets.

**Design input** — `Diagram - nuevei drawio.drawio`, five tabs, reviewed 14 December 2026. HLD-MSFT supplies the proposed deployment and Flow supplies the acceptance scenarios. Resolve discrepancies with HLD, HLD-LEONID and Overview before expanding scope.

**First milestone** — Replay Q1 2027 renewals as of 4 November 2026 on the seven available days. For the unfiltered synthetic cohort, two of ten renewing contracts have lower last-day active users than first-day active users, representing $156,000 ARR. The full question also requires ownership, EMEA and 90 days of usage.

**Delivery order** — Baseline → identity → metadata → ontology → live access → runtime → scenario acceptance → governed improvement. Stage issues carry acceptance criteria and dependencies. Existing backbone work remains under [#1](https://github.com/roy2392/arvelis-company-brain/issues/1).

## Stage plan

| Epic | Stage | Issues | Exit criteria |
|---|---|---|---|
| [#14](https://github.com/roy2392/arvelis-company-brain/issues/14) · Map Arvelis to the five design views | 1 | [#22](https://github.com/roy2392/arvelis-company-brain/issues/22) [#23](https://github.com/roy2392/arvelis-company-brain/issues/23) [#24](https://github.com/roy2392/arvelis-company-brain/issues/24) | Signed source matrix, dated inventory and an independent expected result for the first demo. |
| [#15](https://github.com/roy2392/arvelis-company-brain/issues/15) · Prove identity and access boundaries | 2 | [#25](https://github.com/roy2392/arvelis-company-brain/issues/25) [#26](https://github.com/roy2392/arvelis-company-brain/issues/26) [#27](https://github.com/roy2392/arvelis-company-brain/issues/27) | Two non-admin users see different authorized evidence. Revocation removes access and the margin denial emits zero SAP calls. |
| [#16](https://github.com/roy2392/arvelis-company-brain/issues/16) · Build a permission-aware metadata index | 3 | [#28](https://github.com/roy2392/arvelis-company-brain/issues/28) [#29](https://github.com/roy2392/arvelis-company-brain/issues/29) [#30](https://github.com/roy2392/arvelis-company-brain/issues/30) | Replay, delete, revoke, partial update and delayed delivery tests pass. Restricted metadata cannot be discovered by an unauthorized account. |
| [#17](https://github.com/roy2392/arvelis-company-brain/issues/17) · Extend the Fabric IQ ontology for routing | 4 | [#31](https://github.com/roy2392/arvelis-company-brain/issues/31) [#32](https://github.com/roy2392/arvelis-company-brain/issues/32) [#33](https://github.com/roy2392/arvelis-company-brain/issues/33) | All three prompts yield a reviewed source plan, including unavailable and denied terms. No new projection exposes restricted data. |
| [#18](https://github.com/roy2392/arvelis-company-brain/issues/18) · Validate structured and Microsoft 365 retrieval | 5 | [#34](https://github.com/roy2392/arvelis-company-brain/issues/34) [#35](https://github.com/roy2392/arvelis-company-brain/issues/35) [#36](https://github.com/roy2392/arvelis-company-brain/issues/36) | Each required route has an authenticated allow and deny test, trace ID, bounded query and source link. Missing routes block only the dependent live claims. |
| [#19](https://github.com/roy2392/arvelis-company-brain/issues/19) · Orchestrate and trace the five request steps | 6 | [#37](https://github.com/roy2392/arvelis-company-brain/issues/37) [#38](https://github.com/roy2392/arvelis-company-brain/issues/38) [#39](https://github.com/roy2392/arvelis-company-brain/issues/39) | A pilot client completes an allowed, denied and unavailable request. Each decision can be reconstructed without logging business content. |
| [#20](https://github.com/roy2392/arvelis-company-brain/issues/20) · Accept the three business flows | 7 | [#40](https://github.com/roy2392/arvelis-company-brain/issues/40) [#41](https://github.com/roy2392/arvelis-company-brain/issues/41) [#42](https://github.com/roy2392/arvelis-company-brain/issues/42) | Each scenario has separate replay and live verdicts, trace references and business-owner review. Missing inputs remain visible. |
| [#21](https://github.com/roy2392/arvelis-company-brain/issues/21) · Govern improvements and the pilot release | 8 | [#43](https://github.com/roy2392/arvelis-company-brain/issues/43) [#44](https://github.com/roy2392/arvelis-company-brain/issues/44) [#45](https://github.com/roy2392/arvelis-company-brain/issues/45) | A proposed change, a rejected regression and a rollback are demonstrated. Owners approve operational limits and remaining preview risks. |

**Start with [#22](https://github.com/roy2392/arvelis-company-brain/issues/22) and [#23](https://github.com/roy2392/arvelis-company-brain/issues/23) in parallel**, then freeze the replay in [#24](https://github.com/roy2392/arvelis-company-brain/issues/24). Identity design [#25](https://github.com/roy2392/arvelis-company-brain/issues/25) can begin once source ownership is agreed. Establish the metadata contract [#28](https://github.com/roy2392/arvelis-company-brain/issues/28) and the business glossary [#31](https://github.com/roy2392/arvelis-company-brain/issues/31) in parallel with access tests. Require the [#26](https://github.com/roy2392/arvelis-company-brain/issues/26) isolation test before releasing any indexed content.

**First end-to-end slice** — Take [#40](https://github.com/roy2392/arvelis-company-brain/issues/40) through the approved read path using the synthetic cohort, then repeat under an EMEA account manager with live delegated sources. Start Work IQ readiness [#36](https://github.com/roy2392/arvelis-company-brain/issues/36) in parallel with structured access [#34](https://github.com/roy2392/arvelis-company-brain/issues/34) and [#35](https://github.com/roy2392/arvelis-company-brain/issues/35). Run [#41](https://github.com/roy2392/arvelis-company-brain/issues/41) only once structured deals and delegated content are available. Test denial [#42](https://github.com/roy2392/arvelis-company-brain/issues/42) as soon as the structured path works. Use [#43](https://github.com/roy2392/arvelis-company-brain/issues/43)–[#45](https://github.com/roy2392/arvelis-company-brain/issues/45) for release review. No dates are committed.

## What Arvelis can support

Read on 14 December 2026 in [Arvelis Company Brain](https://app.fabric.microsoft.com/groups/e8c45168-db2c-4a66-abd3-1f30d20dd138/list). The workspace identifies its data as simulated. Live Fabric inspection included the item inventory, OneLake Delta data and metadata, ontology definition, agent configuration paths and Lakehouse role definitions. It did not exercise the published agent or authenticate to Nuvei systems.

| Observed | Decision |
|---|---|
| 19 workspace items. ArvelisBrainEngineeringData has 11 dbo tables and 10 Snowflake shortcuts. | Reuse the existing synthetic data and refresh assets for regression. Keep customer sources behind user-scoped tools. |
| 7,015 accounts, 15,000 support cases and 888 case-to-issue links. Priority values are High, Medium and Low. | Reuse the account and case keys. Require an agreed P1 mapping and case owner source for [#42](https://github.com/roy2392/arvelis-company-brain/issues/42). |
| At Delta version 20, 25 contracts, 25 signals and 175 daily health rows covering 29 October through 4 November 2026. | Compare first and last ACTIVE_USERS by account, sum ARR once per contract. No basis for EMEA ownership, a 90-day decline or churn probability from these rows alone. |
| ArvelisBrainEngineeringOntology has 19 entities, 26 relationships, ten rules and 21 table definitions. The agent has draft and published Lakehouse and ontology configuration paths. | Extend existing definitions selectively. Independently validate the graph and agent under each user. Do not assume the full ontology is safe for discovery. |
| DefaultReader has wildcard Read on Lakehouse paths. Effective membership and user access remain untested. | Resolve the HLD index-access question through [#26](https://github.com/roy2392/arvelis-company-brain/issues/26). Test restricted metadata, revocation and alternate read paths before exposing values. |

## How the views fit together

- **Overview** maps the ten system groups and direct, indexed and warehouse routes. Scope the pilot by business question. Defer other groups and avoid ungoverned direct access.
- **HLD** raises metadata visibility and distinguishes the index from live tools. Treat names, values and relationships as sensitive until approved.
- **HLD-LEONID** supplies the five interaction steps and overnight feedback pattern. Treat the organization name inside that image as a reference only.
- **HLD-MSFT** maps the steps to Entra, Fabric RTI, Fabric IQ, Foundry, API Management, Work IQ, API Center and Azure Monitor. Index approved metadata and pointers by default. Validate live delegation per connector.
- **Flow** governs acceptance. SAP and Jira remain explicit discovery items even where individual source cards omit them. Scenario totals are examples.

## Existing work

Reuse [#2](https://github.com/roy2392/arvelis-company-brain/issues/2) and [#3](https://github.com/roy2392/arvelis-company-brain/issues/3) under [#1](https://github.com/roy2392/arvelis-company-brain/issues/1). Align [#4](https://github.com/roy2392/arvelis-company-brain/issues/4) and [#7](https://github.com/roy2392/arvelis-company-brain/issues/7) with metadata ingestion. Review [#8](https://github.com/roy2392/arvelis-company-brain/issues/8) separately because copying file bodies exceeds this pilot. Coordinate [#5](https://github.com/roy2392/arvelis-company-brain/issues/5) and [#11](https://github.com/roy2392/arvelis-company-brain/issues/11) before any additional binding or shortcut. [#6](https://github.com/roy2392/arvelis-company-brain/issues/6), [#9](https://github.com/roy2392/arvelis-company-brain/issues/9) and [#10](https://github.com/roy2392/arvelis-company-brain/issues/10) do not establish scenario readiness.

## Microsoft Learn

[OneLake access model](https://learn.microsoft.com/fabric/onelake/security/data-access-control-model) · [Route Eventstream to Eventhouse](https://learn.microsoft.com/fabric/real-time-intelligence/event-streams/add-destination-kql-database) · [Ontology graph eligibility and refresh](https://learn.microsoft.com/fabric/iq/ontology/how-to-use-ontology-graph) · [Ontology version history](https://learn.microsoft.com/fabric/iq/ontology/how-to-use-version-history)

[Secure MCP servers in API Management](https://learn.microsoft.com/azure/api-management/secure-mcp-servers) · [Delegated access with Entra OBO](https://learn.microsoft.com/entra/identity-platform/v2-oauth2-on-behalf-of-flow) · [Work IQ delegated retrieval](https://learn.microsoft.com/microsoft-365/copilot/extensibility/work-iq/mcp/retrieve)

[Copilot harness in Foundry](https://learn.microsoft.com/azure/foundry/agents/how-to/use-tools-skills-copilot-harness) · [Register and discover skills](https://learn.microsoft.com/azure/api-center/register-discover-skills) · [Foundry tracing](https://learn.microsoft.com/azure/foundry/observability/concepts/trace-agent-concept)

## Issue register

These are proposed leads. No one has been assigned. Each GitHub issue includes acceptance criteria and supporting documentation.

### 1. Map Arvelis to the five design views

Architecture & data owners · [Epic 1](https://github.com/roy2392/arvelis-company-brain/issues/14)

| Work item | Depends on |
|---|---|
| [#22](https://github.com/roy2392/arvelis-company-brain/issues/22) Reconcile source ownership across all five tabs | Ready |
| [#23](https://github.com/roy2392/arvelis-company-brain/issues/23) Record a reproducible Fabric inventory and security baseline | Ready |
| [#24](https://github.com/roy2392/arvelis-company-brain/issues/24) Define the renewal replay and gap register | [#22](https://github.com/roy2392/arvelis-company-brain/issues/22), [#23](https://github.com/roy2392/arvelis-company-brain/issues/23) |

### 2. Prove identity and access boundaries

Identity & security · [Epic 2](https://github.com/roy2392/arvelis-company-brain/issues/15)

| Work item | Depends on |
|---|---|
| [#25](https://github.com/roy2392/arvelis-company-brain/issues/25) Specify Entra identities, scopes and client trust | [#22](https://github.com/roy2392/arvelis-company-brain/issues/22) |
| [#26](https://github.com/roy2392/arvelis-company-brain/issues/26) Prove metadata isolation and revocation in Arvelis | [#23](https://github.com/roy2392/arvelis-company-brain/issues/23), [#25](https://github.com/roy2392/arvelis-company-brain/issues/25) |
| [#27](https://github.com/roy2392/arvelis-company-brain/issues/27) Define pre-query denial and safe partial answers | [#25](https://github.com/roy2392/arvelis-company-brain/issues/25) |

### 3. Build a permission-aware metadata index

Fabric RTI & integration · [Epic 3](https://github.com/roy2392/arvelis-company-brain/issues/16)

| Work item | Depends on |
|---|---|
| [#28](https://github.com/roy2392/arvelis-company-brain/issues/28) Define RTI metadata events and batch reconciliation | [#22](https://github.com/roy2392/arvelis-company-brain/issues/22), [#25](https://github.com/roy2392/arvelis-company-brain/issues/25) |
| [#29](https://github.com/roy2392/arvelis-company-brain/issues/29) Validate on-premises and document metadata paths | [#28](https://github.com/roy2392/arvelis-company-brain/issues/28) |
| [#30](https://github.com/roy2392/arvelis-company-brain/issues/30) Validate current state and freshness under permission changes | [#26](https://github.com/roy2392/arvelis-company-brain/issues/26), [#28](https://github.com/roy2392/arvelis-company-brain/issues/28), [#29](https://github.com/roy2392/arvelis-company-brain/issues/29) |

### 4. Extend the Fabric IQ ontology for routing

Data modeling & governance · [Epic 4](https://github.com/roy2392/arvelis-company-brain/issues/17)

| Work item | Depends on |
|---|---|
| [#31](https://github.com/roy2392/arvelis-company-brain/issues/31) Map existing entities and evidence rules to business questions | [#24](https://github.com/roy2392/arvelis-company-brain/issues/24), [#27](https://github.com/roy2392/arvelis-company-brain/issues/27) |
| [#32](https://github.com/roy2392/arvelis-company-brain/issues/32) Define business terms and permission-aware source routing | [#30](https://github.com/roy2392/arvelis-company-brain/issues/30), [#31](https://github.com/roy2392/arvelis-company-brain/issues/31) |
| [#33](https://github.com/roy2392/arvelis-company-brain/issues/33) Select the smallest safe graph projection and prove rollback | [#32](https://github.com/roy2392/arvelis-company-brain/issues/32), [#26](https://github.com/roy2392/arvelis-company-brain/issues/26) |

### 5. Validate structured and Microsoft 365 retrieval

**Pilot update, 14 December 2026** — [Stage 5 verification](stage5/README.md) covers local MCP calls against live synthetic Fabric tables and a [saved sales review](Sales-Review.html). External source delegation, APIM and Microsoft 365 content access remain open.

Integration & source owners · [Epic 5](https://github.com/roy2392/arvelis-company-brain/issues/18)

| Work item | Depends on |
|---|---|
| [#34](https://github.com/roy2392/arvelis-company-brain/issues/34) Verify the MCP gateway and downstream delegation per source | [#25](https://github.com/roy2392/arvelis-company-brain/issues/25), [#27](https://github.com/roy2392/arvelis-company-brain/issues/27), [#32](https://github.com/roy2392/arvelis-company-brain/issues/32) |
| [#35](https://github.com/roy2392/arvelis-company-brain/issues/35) Prove Salesforce, SAP and Snowflake query contracts | [#34](https://github.com/roy2392/arvelis-company-brain/issues/34), [#24](https://github.com/roy2392/arvelis-company-brain/issues/24) |
| [#36](https://github.com/roy2392/arvelis-company-brain/issues/36) Ground deal explanations in delegated Work IQ evidence | [#26](https://github.com/roy2392/arvelis-company-brain/issues/26), [#29](https://github.com/roy2392/arvelis-company-brain/issues/29), [#32](https://github.com/roy2392/arvelis-company-brain/issues/32) |

### 6. Orchestrate and trace the five request steps

**Pilot update, 14 December 2026** — [Foundry verification](stage6/README.md) records three live answers in two stored conversations and two separate local gateway denials. [Open the replay](Foundry-Pilot.html). Live user delegation, external clients, skill publication and Azure Monitor remain open.

Agent platform & operations · [Epic 6](https://github.com/roy2392/arvelis-company-brain/issues/19)

| Work item | Depends on |
|---|---|
| [#37](https://github.com/roy2392/arvelis-company-brain/issues/37) Design the client-facing MCP endpoint and Foundry runtime | [#32](https://github.com/roy2392/arvelis-company-brain/issues/32), [#34](https://github.com/roy2392/arvelis-company-brain/issues/34) |
| [#38](https://github.com/roy2392/arvelis-company-brain/issues/38) Version domain skills and constrain execution plans | [#37](https://github.com/roy2392/arvelis-company-brain/issues/37), [#32](https://github.com/roy2392/arvelis-company-brain/issues/32) |
| [#39](https://github.com/roy2392/arvelis-company-brain/issues/39) Instrument each decision without recording private content | [#37](https://github.com/roy2392/arvelis-company-brain/issues/37), [#27](https://github.com/roy2392/arvelis-company-brain/issues/27) |

### 7. Accept the three business flows

**Pilot update, 14 December 2026** — [Three-flow acceptance](stage7/README.md) covers live synthetic Fabric reads, stored Foundry answers and local policy tests. [Replay the results](Stage-7-Acceptance.html). Real identities, source systems and policy sign-off remain pending.

Business analysts & QA · [Epic 7](https://github.com/roy2392/arvelis-company-brain/issues/20)

| Work item | Depends on |
|---|---|
| [#40](https://github.com/roy2392/arvelis-company-brain/issues/40) Flow 1 · Rank declining renewals and reconcile ARR | [#24](https://github.com/roy2392/arvelis-company-brain/issues/24), [#35](https://github.com/roy2392/arvelis-company-brain/issues/35), [#38](https://github.com/roy2392/arvelis-company-brain/issues/38), [#39](https://github.com/roy2392/arvelis-company-brain/issues/39) |
| [#41](https://github.com/roy2392/arvelis-company-brain/issues/41) Flow 2 · Explain Q3 bookings and deals slipping into Q4 | [#35](https://github.com/roy2392/arvelis-company-brain/issues/35), [#36](https://github.com/roy2392/arvelis-company-brain/issues/36), [#38](https://github.com/roy2392/arvelis-company-brain/issues/38), [#39](https://github.com/roy2392/arvelis-company-brain/issues/39) |
| [#42](https://github.com/roy2392/arvelis-company-brain/issues/42) Flow 3 · Deny margin and reauthorize the P1 follow-up | [#27](https://github.com/roy2392/arvelis-company-brain/issues/27), [#35](https://github.com/roy2392/arvelis-company-brain/issues/35), [#38](https://github.com/roy2392/arvelis-company-brain/issues/38), [#39](https://github.com/roy2392/arvelis-company-brain/issues/39) |

### 8. Govern improvements and the pilot release

**Pilot update, 14 December 2026** — [Release review](Release-Review.html) and [draft PR #46](https://github.com/roy2392/arvelis-company-brain/pull/46) document a synthetic-only recommendation. Local replay and restore passed. Human appointments, approvals, real-source proof and tenant recovery remain open.

Service owner & change reviewers · [Epic 8](https://github.com/roy2392/arvelis-company-brain/issues/21)

| Work item | Depends on |
|---|---|
| [#43](https://github.com/roy2392/arvelis-company-brain/issues/43) Turn redacted feedback into reviewable nightly proposals | [#40](https://github.com/roy2392/arvelis-company-brain/issues/40), [#41](https://github.com/roy2392/arvelis-company-brain/issues/41), [#42](https://github.com/roy2392/arvelis-company-brain/issues/42) |
| [#44](https://github.com/roy2392/arvelis-company-brain/issues/44) Gate releases on evaluation, approval and rollback | [#33](https://github.com/roy2392/arvelis-company-brain/issues/33), [#43](https://github.com/roy2392/arvelis-company-brain/issues/43) |
| [#45](https://github.com/roy2392/arvelis-company-brain/issues/45) Decide pilot readiness and publish the operating plan | [#44](https://github.com/roy2392/arvelis-company-brain/issues/44) |
