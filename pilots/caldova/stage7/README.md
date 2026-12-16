# Stage 7 · Pilot acceptance

Open [the interactive replay](../Stage-7-Acceptance.html). Start with Renewals, revoke the test email in Q3 sales, then move to Partner access and revoke one account before the P1 follow-up. Every record and role is synthetic. This offline file contains both profiles and original evidence.

## What ran on 14 December 2026

The [Arvelis workspace](https://app.fabric.microsoft.com/groups/e8c45168-db2c-4a66-abd3-1f30d20dd138/list) was read with operator credentials. The local HTTP MCP gateway queried KQL, validated the pinned Fabric IQ definition and read version 0 OneLake files. A second read of six tables supported an independent calculation. The two calculations share the same pilot data. No external source owner has verified the amounts.

The existing Foundry agent nuvei-brain-pilot-s6, version 1, used two new stored conversations. Eight Responses API calls returned four answers, with 26,641 input tokens and 473 output tokens. The client verified each stored question, agent version, function name, argument set, call and output pairing, approved answer and final text. The agent selected a domain. Application code enforced the route and scope, calculated results and required the response to preserve the approved text. Two earlier renewal conversations were read back again without a new model invocation. The [Foundry receipt](foundry.json) and [renewal receipt](../stage6/verification.json) cover these separate runs.

The [MCP results](results.json), [acceptance traces](traces.json) and [agent traces](agent-traces.json) cover the local pilot. No permissions, existing agents, capacity settings or Fabric definitions changed. The external systems, Entra user delegation, APIM, live Work IQ content and Azure Monitor export remain outside this proof.

## Acceptance by issue

### [#40 · Renewals](https://github.com/roy2392/arvelis-company-brain/issues/40)

- Maya had four eligible renewals worth $312,000 and $114,000 in declining usage. Noam had three worth $198,000 and $42,000 in declining usage. The selected contracts renew from 1 January through 31 March 2027. Exposure uses endpoint decline and descending ARR. The simulation date is 4 November 2026.
- The original seven-day cohort separately reproduced $156,000 exposed out of $726,000. The original source cannot support a 90-day claim. The extended pilot has 83 generated days and seven original synthetic days. Individual renewal dates, amounts and observation keys are visible in the replay.
- Tests cover duplicate or absent observations, multiple contracts, missing inputs and unsupported coverage. Live owner verification, fiscal calendar, non-simulated history and Sales and Finance sign-off remain pending.

### [#41 · Bookings and slippage](https://github.com/roy2392/arvelis-company-brain/issues/41)

- Q3 2026 bookings totaled $14,352,000 against $14,500,000. EMEA was $322,000 above target and AMER was $470,000 below. Three open deals strictly over USD 1 million moved from Q3 to Q4, totaling $4,017,000. These values do not establish the cause of the bookings shortfall.
- Only the three matching opportunities entered the synthetic evidence lookup. One reason had synthetic email support, one had conflicting sources and one had no accessible support. Revoking mail-17 removed the supported explanation on a fresh gateway request. The regional totals and qualifying deals stayed identical. The revocation check ran separately from the model calls.
- The dates are synthetic original and current close fields. The independent test excludes a supplied reopened ID. Real Salesforce event history, accounting rules, target grain and delegated document retrieval remain unverified.

### [#42 · Margin and P1 follow-up](https://github.com/roy2392/arvelis-company-brain/issues/42)

- Noam used a separate simulated Channel Sales scenario restricted to his existing EMEA account set. Four H2 opportunity values came from the live pilot. Partner membership is a local fixture using an exact key. A similar name is excluded. The client showed the Finance requirement and omitted every margin. The Stage 6 restricted margin tool remains denial-only. Stage 7 adds two fixed, read-only tools to a separate gateway subclass.
- Access to Beacon Systems was revoked locally before the second turn. The service fixture received only the intersection of the earlier set and current access, with a second access check before return. Three permitted accounts yielded three P1 cases across two accounts. Ticket, persona, expiry, one-time context, cross-session denial, later grants and mid-call revocation were tested.
- Channel activity recorded an opportunity read and a local Service Cloud fixture call. Zero SAP calls were recorded in the simulated channel audit. A separate test-only Finance control exercised one mock SAP call. There is no live SAP or Salesforce audit.
- The explicit test values are P1 with Open or Working status. Every case has a fixture owner and a local source anchor. High is never mapped to P1. Without the test policy, case retrieval is unavailable. Production acceptance requires a signed priority and state definition plus verified source links and owner permissions.

These checks support the synthetic pilot. Keep [Epic 7](https://github.com/roy2392/arvelis-company-brain/issues/20) and its three issues open for the remaining acceptance criteria.

## Verification

Use Python 3.12 and [the dependencies](../stage6/requirements.txt) from the project root. The UI check needs Playwright and Chromium.

```sh
python3 -m unittest -q
python3 -m stage7.acceptance
python3 -m stage7.replay
node stage7/check_ui.cjs
```

The default acceptance command runs without Azure. Adding `--live` uses the signed-in operator and refreshes only the local Fabric evidence files. The billable Foundry test exhausted its eight-call budget. Conversation identifiers and the budget ledger remain under the local .venv directory and are excluded from the archive. The replay and automated tests make no model calls.
