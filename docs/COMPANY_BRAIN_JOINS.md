# Company Brain: Jira and Snowflake joins

This runbook describes the scoped repair and its verification workflow. It does
not establish an end-to-end pass. See [live status](LIVE_STATUS.md) and the dated
evidence for the result of a particular deployment and test run.

## Selected repair

The previous `CustomerImpactEvidence` rule allowed only support-case escalation
links between customers and Jira work. That excluded the already declared
synthetic feature-demand path. The mounted lakehouse sources also lacked query
instructions explaining how to supply and reconcile their evidence.

[`repair_company_brain_joins.py`](../scripts/repair_company_brain_joins.py) changes
the rule to distinguish the two paths, adds `CrossSourceJoinEvidence`, and
persists three instruction blocks:

| Definition field | Versioned instructions | Purpose |
| --- | --- | --- |
| Agent draft `aiInstructions` | [Company Brain joins](../fabric/instructions/company-brain-joins.md) | Query both sources and produce one reconciled business answer. |
| Engineering source `dataSourceInstructions` | [Engineering source joins](../fabric/instructions/engineering-source-joins.md) | Return exact customer, issue and case evidence with separate statuses. |
| Snowflake landing source `dataSourceInstructions` | [Snowflake source joins](../fabric/instructions/snowflake-source-joins.md) | Return contract, latest health and explicit feature-demand evidence. |

The marker `ARVELIS_CROSS_SOURCE_JOIN_CONTRACT_V1` makes repeated preparation
idempotent while preserving unrelated instructions. The repair contains no
expected customer answers. Its only ontology changes are the two rules and the
new rule's reference in `model.tmdl`; agent changes are limited to the three
draft instruction fields before publication.

The agent may query the mounted sources independently and reconcile rows using
their declared keys. A single cross-lakehouse SQL statement or automatic
relationship traversal is not required. This repair introduces no SQL view,
source-data changes, physical relationship changes, access changes, or new
source selections.

## Evidence and row contracts

| Concern | Required behavior |
| --- | --- |
| Customer identity | Resolve the customer to `customer_accounts.AccountId`; match Snowflake `ACCOUNT_ID` exactly. Names may corroborate identity but are not cross-source join keys. |
| Observed escalation | Follow `customer_accounts.AccountId = support_cases.AccountId`, then `support_cases.CaseId = case_issues.CaseId`, then `case_issues.IssueKey = jira_issues.IssueKey`. These are ingested snapshots, not a fresh upstream Jira or CRM query. |
| Synthetic demand | `FEATURE_DEMAND` explicitly links `ACCOUNT_ID`, `ISSUE_KEY` and `FEATURE_ID` to customer, Jira issue and `PRODUCT_FEATURES`. A demand does not require a support case and does not establish an observed escalation. `ISSUE_FEATURE_LINKS` alone does not establish customer demand. |
| Cases attached to demand | Join `case_issues` to `support_cases` by `CaseId` first, retaining account and issue. Attach that result on **both account and issue**. Preserve distinct cases; a missing case is unknown. |
| Open work | `jira_issues.StatusGroup = 'Open'` identifies open Jira work. Return actual Jira `Status` separately from support-case `Status`; a closed case may link to an open Jira issue. |
| Latest health | Select one row per `ACCOUNT_ID` by `OBSERVATION_DATE DESC, HEALTH_ID DESC` before expanding other facts. Report the observation date with the score. |
| Grain and ARR | Check keys at their declared grain. Keep contract ARR at `CONTRACT_ID` grain and count each contract once in totals. Repeated display values across issue/feature/case rows are not additional ARR. Do not hide conflicting demands with `DISTINCT`. |
| Answer precision | Select `CURRENCY` and display its ISO code with ARR. Cite source names and record keys directly; do not predict generated attachment filenames. |
| Disclosure | Label Snowflake scenario facts synthetic and retain relevant source dates and record keys. Report missing or ambiguous links explicitly. Do not infer churn probability, nonrenewal, production fixes or roadmap commitments. |

## Fresh verification, preparation and deployment

Run from the repository root with the existing environment and authorized Azure
CLI sign-in. The external reader key remains outside Git and Terraform state.
For an encrypted key, supply its passphrase through the existing
`SNOWFLAKE_PRIVATE_KEY_PASSPHRASE` mechanism described in the [runbook](RUNBOOK.md).

Use a new run directory. Verification reads Snowflake and active OneLake Delta
files directly; it does not ingest, regenerate or replace data.

```sh
join_run="work/company-brain-joins-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$join_run"

.venv/bin/python scripts/snowflake_fabric.py verify \
  --server asjbpbu-ow16151.snowflakecomputing.com \
  --private-key-file "$HOME/.config/arvelis-company-brain/arvelis_fabric_reader.p8" \
  --destination-reader onelake \
  --output "$join_run/source-verification.json"

.venv/bin/python scripts/repair_company_brain_joins.py prepare \
  --verification "$join_run/source-verification.json" \
  --output "$join_run/review"
```

The gate requires proof no more than 24 hours old for the configured Snowflake
source, landing lakehouse and engineering reference lakehouse. It requires all
six tables and 287 synthetic rows, matching full contents, unique primary keys,
customer/Jira/feature references and verified physical column schemas.

Preparation fetches current definitions and requires draft and published agent
configurations to match, so it cannot publish an unrelated pending draft. It
also checks the existing ontology identity, entities, relationships, source
identities, and published table/column selections. An unfamiliar rule or
ambiguous instruction marker stops preparation.

Review `review/plan.json` and `review/review.diff`. The directory contains exact
`baseline-ontology/` and `baseline-agent/` captures, plus desired `ontology/` and
`agent/` trees. The plan binds these trees to target IDs and the verification
report using hashes. After reviewing that concrete change set, deploy it:

```sh
.venv/bin/python scripts/repair_company_brain_joins.py deploy \
  --verification "$join_run/source-verification.json" \
  --output "$join_run/review" \
  --apply-reviewed-plan
```

Deployment updates and reads back the ontology, updates and reads back the
agent draft, and publishes that draft. It verifies all six landing tables and
61 columns remain selected with their verified types and checks that unrelated
definition content is preserved. `deployment-result.json` records publication
separately from answer quality: `queryVerified` remains `false`.

Already-correct ontology and agent parts retain their exact saved bytes. An
instruction-only refinement skips the ontology write when its reviewed baseline
and desired hashes match. Readback accepts Fabric's ordering of a rule's
`statement` and `lineageTag`, while still requiring their exact values and all
entity references.

Before retesting a recent ontology update, open the ontology's more-options menu
in the data agent, inspect **Download ontology context**, and select **Refresh**
if the expected context is absent. Microsoft documents a ten-minute automatic
context refresh interval and this manual refresh path. The repair script does
not call an undocumented refresh endpoint. [Ontology context documentation](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-ontology-sources)

## Ordinary-question end-to-end test

Run the published agent through the fresh-session evaluator:

```sh
.venv/bin/python scripts/evaluate_company_brain_e2e.py \
  --verification "$join_run/source-verification.json" \
  --output "$join_run/ordinary-e2e.json"
```

The evaluator independently rereads four landing tables and three engineering
tables from their active Delta snapshots, then constructs expected rows by exact
keys. It records snapshot versions, timestamps and the source-verification hash.
Each question uses a fresh published MCP session. The prompts contain neither
technical join guidance, expected numeric values nor a required output schema.

The three cases are an Ainsley Financial question, a paraphrase, and a second
eligible customer selected from the live facts, preferring one with a nonclosed
linked support case. `--case ainsley`, `--case ainsley-paraphrase`, or
`--case second-account` limits a diagnostic rerun; retain all three outcomes
before claiming coverage of this suite. `--expected-only` reads independent
facts without calling the agent and is not an end-to-end test. Output paths must
be new so previous evidence is not overwritten.

### Automatic comparison and explicit business review

An automatic `passed` result requires a complete combined table containing all
14 fields defined by `evaluate_snowflake_agent.COLUMNS`. CSV, JSON and Markdown
tables can qualify. Every complete candidate must match the independently read
rows after normalization, including duplicate counts and missing values. The
narrative must disclose synthetic data and must not contain a detected join
refusal or contradictory synthetic disclosure. Separate source resources do
not constitute a combined answer. A tool error fails its case; incomplete or
conflicting answers remain `needs-review`. The command exits nonzero unless
every selected case passes automatically.

A normal business answer can be useful without displaying all internal IDs.
It still remains `needs-review` automatically. For an explicit review, preserve
the original response and record a separate review using
`review_business_answer(case, review)` in
[`evaluate_company_brain_e2e.py`](../scripts/evaluate_company_brain_e2e.py).
This helper has no separate command-line mode. Its review record requires:

- An identified reviewer, substantive summary and `observedRows` transcribed
  from the actual combined answer, not copied from expected rows or assembled
  from separate component resources.
- All ten requested business fields: ARR, currency, renewal date, health date,
  health score, issue key, Jira status, feature name, case ID and case status.
  The helper compares these facts exactly, preserving duplicate counts, and
  checks issue/feature/case anchors appear in the narrative.
- An affirmative check with specific response evidence for each member of
  `REVIEW_CHECKS`: combined-answer transcription, account scope, latest health
  date, ARR without multiplication, synthetic disclosure, distinct Jira/case
  statuses, no unsupported risk/fix claims, and no contradictory claims.

Record the helper's result as `passed-manual-review`, retaining its method,
reviewer, evidence and timestamp in a separate artifact linked to the original
case and response. Do not relabel the original automatic result as `passed`.
Refused, errored or contradictory answers cannot pass this review. Automated
text checks do not replace reading the narrative for unsupported claims.

## Recovery and evidence archive

The ontology update, agent update and publication are separate operations. A
later failure does not undo a completed earlier step. Keep the review directory
and `operation-phase.json`; inspect the journal and live definitions before
retrying. Reusing the same `deploy` command resumes only states matching the
exact reviewed baseline or desired definitions. Recorded submitted operations
with an operation ID are polled before another write is considered.

A phase ending in `-started` has an unknown write outcome and stops the script.
A submitted operation without a usable operation ID or recorded terminal
response also stops. Hash changes, stale proof, concurrent edits or unexpected
definition changes stop deployment. Do not delete or edit the journal to force
a retry, replace its verification file, or overwrite live edits. Resolve the
actual operation outcome and reconcile the current state before preparing a
new reviewed plan. There is no automatic rollback; restoration is a separate
reviewed operation using captured baselines, as described in the
[ontology recovery runbook](SNOWFLAKE_ONTOLOGY.md#preserve-the-deployed-state-and-recover-safely).

After inspecting artifacts for credentials, archive baseline, desired and saved
definition trees under a new `fabric/deployed/<date>/<run>/` directory. Archive
the plan, review diff, journal, deployment result, source verification, complete
ordinary-question responses/comparisons and any separate business reviews under
`evidence/<date>/<run>/`. Preserve the exact readback files and record their
hashes; do not substitute a locally generated preview for a service readback.
Retain historical evidence and partial/failed outcomes without overwriting
them. Do not archive keys, tokens, session caches or Terraform state.

## Terraform boundary

The existing Fabric Terraform stack manages the ontology and agent's item
metadata with `definition_update_enabled = false`. Provider 1.14.0 does not
represent this project's Gen2 TMDL and ontology-context definition paths; the
versioned REST workflow and captured definitions remain their source of truth.
The repair does not alter Terraform ownership, source data, access grants,
relationship topology, workspace/capacity settings or the ingestion pipeline.
See [infrastructure scope](../infra/README.md) for the existing Fabric and
Snowflake adoption boundaries.
