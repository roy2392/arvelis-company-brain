# Stage 5 · Sales review and gateway

Open [Sales-Review.html](../Sales-Review.html) offline. Select a region for its underlying booking records, then select each deal for the evidence decision. Switch to Noam to replay the regional denial. The HTML includes both test profiles and is safe only for synthetic demonstrations.

## Observations on 14 December 2026

A local Streamable HTTP MCP client exercised three read-only tools for each profile. The gateway used the operator's Azure CLI identity to read the [Arvelis workspace](https://app.fabric.microsoft.com/groups/e8c45168-db2c-4a66-abd3-1f30d20dd138/list). The [capture](results.json) includes the reviewed ontology digest, record keys, totals and redacted request decisions. No Azure resources, registrations, permissions or Fabric items were modified in Stage 5.

The simulation time is fixed at 4 November 2026. The pilot grants expire on 5 November in that simulation. They cannot establish current authorization. The sales review gives Maya a separate SalesOps and Finance-Read test role for full regional coverage. Noam keeps the Sales-EMEA test role. Both retain their original scoped renewal portfolios. Both are denied restricted margin before source access. No simulated user signed in to Entra.

| Region | Q3 bookings | Target | Difference | Booking count |
|---|---:|---:|---:|---:|
| EMEA | $11,322,000 | $11,000,000 | +$322,000 | 10 |
| AMER | $3,030,000 | $3,500,000 | −$470,000 | 3 |
| Total | $14,352,000 | $14,500,000 | −$148,000 | 13 |

Three open opportunities totaling $4,017,000 had a Q3 original close and a Q4 current close. Ainsley Financial has one supporting fictional email. Luceris Logistics has conflicting fictional Teams and note records. Pebblewood Technologies has no usable record after revocation. The dates describe the scheduled close, with no change-event timestamp. These deals cannot establish a cause for the bookings variance.

## Implementation and remaining validation

| Issue | What ran | What remains |
|---|---|---|
| [#34](https://github.com/roy2392/arvelis-company-brain/issues/34) | Ephemeral HTTP MCP on 127.0.0.1 and a local stdio entry point. Wrong audience, expiration, forged ticket, browser origin, persona override, body size and throttling checks. | Select an isolated API Management endpoint, validate issuer, audience, authorized client and scope, then demonstrate two non-admin identities at each downstream source. Neither existing APIM service in the inspected subscription was changed. |
| [#35](https://github.com/roy2392/arvelis-company-brain/issues/35) | Fixed KQL latest-state scope, live Fabric IQ definition validation and hash-pinned Delta v0 files. The review reconciles the complete cohort, compares totals with the offline calculation and rechecks scope before release. | Source owners must verify schemas, currency, date history, user-level delegation, row filters and totals, including Service Cloud and partner data. No external system was queried. |
| [#36](https://github.com/roy2392/arvelis-company-brain/issues/36) | [Directory metadata check](readiness.json) and local replay of the Work IQ retrieval response shape. Only the three approved opportunities enter the fixture lookup. | Establish tenant policy, billing, client grant and source access. Prove live discovery, query scoping, sensitivity handling, link access and revocation using the caller's identity. |

### Source contracts

| Intended owner | Pilot grain and join | Live authentication |
|---|---|---|
| Salesforce CRM | AccountId and OpportunityId. Open deals strictly over USD 1,000,000 with original close in [July 1, October 1) and current close in [October 1, January 1). | User OAuth audience and scopes unverified. Disabled. |
| SAP Finance | One BookingId per won OpportunityId in this fixture. Sum BookedUsd by BookingDate and joined account region. Margin is unavailable. | SAP user mapping and scopes unverified. Disabled. |
| Snowflake CPDWH | One TargetId for each Region and QuarterName. Reject partial regional coverage. | Warehouse audience, federation and user role unverified. Disabled. |
| Microsoft 365 | Match exact OpportunityId after selection. Allow email, Teams and files in the synthetic July 1 through November 4 window. Preserve labels. | Work IQ delegated WorkIQAgent.Ask absent on the four checked clients. Disabled. |

All dollar amounts are USD. The gateway reads whole pinned pilot files with operator rights and applies application-level checks. Real deployment requires source-side filtering. The two region totals are compared with complete regional targets. The reviewer role is defined in stage5/review.py and uses a separate fixed query over PilotMetadata. The renewal path still uses PilotLookupSimulated. The ontology supplies OpportunityForCustomer and BookingForOpportunity join keys. No graph traversal is assumed.

### Security boundaries

HTTP tests use 10-minute, in-memory random tickets scoped to the local audience. There is no HTTP ticket issuer. Only three fixed, argument-free tools are exposed. The HTTP harness permits 30 requests per persona in a rolling minute, 4 KiB per request, one active tool per persona, a 90-second response budget and zero tool retries. A timed-out worker can finish its read, but its answer is discarded and the slot stays occupied until completion. Traces omit headers, queries, account identifiers and content. The local stdio process binds one profile on launch and expires after 10 minutes. The HTTP body and rate guards apply only to HTTP.

The enabled Work IQ principal lists WorkIQAgent.Ask. The four Arvelis service principals inspected had no delegated grants for that resource. This observation is limited to those clients. No mailbox, Teams message or actual Work IQ endpoint was accessed. The fixture parser accepts only known synthetic IDs, approved labels and exact reviewed statements from completed structured results. It discards arbitrary text and does not provide a live document connector.

Follow [Microsoft Learn on Work IQ retrieval](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/retrieve) for client discovery at https://workiq.svc.cloud.microsoft/mcp and policy prerequisites. Discover the retrieve schema with tools/list before constructing any real request. A natural language date constraint alone cannot enforce scope. Revalidate references with the same user before presentation. Use [API Management MCP controls](https://learn.microsoft.com/en-us/azure/api-management/secure-mcp-servers) and [Entra on-behalf-of guidance](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-on-behalf-of-flow) for compatible destinations. Never forward the gateway ticket or operator credential to an external source.

## Run locally

From the extracted project root, use Python 3.12 with the dependencies in [pilot/requirements.txt](../pilot/requirements.txt). For a local MCP client set the project root as its working directory and launch Python with arguments `-m stage5.gateway --persona A` or `-m stage5.gateway --persona B`. Append `--live` only for authenticated read-only access to the pinned synthetic Fabric pilot. The sales evidence stays synthetic in both modes.

```sh
python3 -m unittest -q
python3 -m stage5.check_stdio
python3 -m stage5.check_mcp
python3 -m stage5.replay
node stage5/check_ui.cjs
```

The last check uses Playwright and Chromium with an optional CHROME executable path. Each HTTP check releases its port on exit. To refresh the two local JSON captures using the operator's Azure CLI session, run the following commands. The directory check only reads service principal and delegated grant metadata.

```sh
python3 -m stage5.readiness
python3 -m stage5.check_mcp --live
python3 -m stage5.replay
```
