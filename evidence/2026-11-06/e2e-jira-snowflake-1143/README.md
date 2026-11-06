# Jira + Snowflake end-to-end test — 6 November 2026

**Result: the first combined-answer attempt failed; one diagnostic variant passed.** No deployment definitions or agent instructions were changed. This verifies one guided question, not general agent reliability.

Business question:

> For Ainsley Financial, which open Jira issues relate to requested features, what are the customer’s ARR, renewal date and latest health score, and are the linked support cases still open?

The exact machine-checkable prompts and complete responses are retained in the evaluation JSON files. Neither prompt supplied expected numeric values, issue keys or case keys.

## Verified answer from the guided agent run

Ainsley Financial (`acct-278`, contract `demo-contract-acct-278`) has synthetic **ARR of 60,000 USD**, renewal **2027-05-03**, and latest synthetic health score **85 on 2026-11-04**. ARR is one contract value, not a sum across the two issue rows.

| Jira issue | Requested synthetic feature | Jira status | Linked support case | Case status |
| --- | --- | --- | --- | --- |
| CA-2495 | KYC and identity checks | To Do | ticket-8446 | Closed |
| LS-1697 | Merchant experience | Blocked | ticket-8502 | Closed |

The Jira work remains open while the related support cases are closed. These are separate lifecycle states. The Snowflake contract, health, demand and feature values are explicitly synthetic; they do not establish churn probability, a real contract value, or a production fix.

## What was tested

- Fresh authenticated Snowflake reads matched all **287 rows across six Fabric landing tables**, including complete-content hashes, keys, references, synthetic flags and physical column types.
- Independent authenticated OneLake reads joined the current engineering and landing Delta snapshots. The agent never received these expected values in its prompt.
- The published Company Brain endpoint was called twice. The initial prompt returned the correct two component datasets but refused to combine them, citing an unverified relationship path. The checker correctly did not pass it.
- A diagnostic variant explicitly permitted separate queries followed by exact-key reconciliation, and used the correct health entity name. It produced **two combined rows matching all 14 checked columns**, with no extra, missing or duplicate rows and an explicit synthetic disclosure.
- Live agent selection includes six Snowflake tables and 61 columns. Live ontology and agent definition hashes match the earlier deployment. The runtime entity listing exposes all 15 entities; the saved ontology includes all 19 entity relationships. These checks do not establish the internal planner's exact cause of failure.

## Limits and follow-up

The source check is fresh, but no ingestion pipeline was rerun. Jira is the ingested engineering snapshot created on **1 November 2026**, not a new upstream Jira request. Customer/support records retain their **23 September 2026** collection timestamp. Snowflake scenario and latest health observations are dated **4 November 2026**.

The diagnostic prompt changed both reconciliation guidance and the explicit health entity name, so the test does not isolate which change caused the different outcome. The first failure remains part of the result. Do not present the guided pass as a permanent fix. A follow-up should make cross-source behavior consistent and rerun a broader set of ordinary business questions before claiming reliability.

## Evidence

- [Initial prompt and response — did not pass](agent-evaluation.json)
- [Guided prompt and response — passed](agent-evaluation-explicit-reconciliation.json)
- [Readable guided agent answer](explicit-reconciliation-answer.md)
- [Independent expected rows](independent-expected.csv)
- [Fresh Snowflake-to-Fabric comparison](source-verification.json)
- [Published agent check](published-agent-check.json)
- [Live ontology check](ontology-check.json)
- [Runtime ontology entities](runtime-ontology-summary.json)
- [Machine-readable test summary](summary.json)
