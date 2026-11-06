# Snowflake ontology and agent extension

`scripts/extend_snowflake_ontology.py` prepares a separate Generation 2 TMDL definition tree. It preserves the nine engineering entities and adds six Snowflake entities, eight relationships, and three evidence rules. The committed original ontology and data-agent definitions are never rewritten by this workflow.

| Entity | Source table | Key | Relationships |
| --- | --- | --- | --- |
| CustomerContract | CUSTOMER_CONTRACTS | CONTRACT_ID | ACCOUNT_ID → CustomerAccount.AccountId |
| CustomerHealthObservation | CUSTOMER_HEALTH_DAILY | HEALTH_ID | ACCOUNT_ID → CustomerAccount.AccountId |
| RetentionSignal | RETENTION_SIGNALS | SIGNAL_ID | ACCOUNT_ID → CustomerAccount.AccountId |
| ProductFeature | PRODUCT_FEATURES | FEATURE_ID | Target for feature links and demands |
| IssueFeatureLink | ISSUE_FEATURE_LINKS | LINK_ID | ISSUE_KEY → JiraIssue.IssueKey; FEATURE_ID → ProductFeature.FEATURE_ID |
| FeatureDemand | FEATURE_DEMAND | DEMAND_ID | ACCOUNT_ID → CustomerAccount.AccountId; FEATURE_ID → ProductFeature.FEATURE_ID; ISSUE_KEY → JiraIssue.IssueKey |

`ProductFeature` is distinct from Jira `Epic`. The feature mappings, ARR, renewal dates, health scores, and risk tiers remain explicitly synthetic. The agent must aggregate unique customer/issue keys before joining one-to-many facts and must not multiply ARR by daily health rows or issue counts.

## Prepare and review

First complete live ingestion and run `scripts/snowflake_fabric.py verify`. Its evidence must show matching Snowflake and Fabric content, all 287 rows, unique keys, synthetic flags, feature links, and live engineering customer/Jira references. It also captures the destination's physical column types from the SQL endpoint or independently read live OneLake Delta metadata. The report records which method was used.

```sh
.venv/bin/python scripts/extend_snowflake_ontology.py prepare \
  --capture-live \
  --verification evidence/2026-11-06/snowflake-fabric-verification.json \
  --output work/snowflake-ontology-review
```

The command resolves the configured workspace/items, retrieves current definitions and lakehouse metadata, then writes a review directory:

- `baseline-ontology/` and `baseline-agent/` preserve pre-change definitions.
- `ontology/` contains the enriched definition with native `tables/`, `entities/`, `rules/`, relationships, and a separate DirectLake source expression.
- `agent-preview/` shows the additional ontology selections and instructions.
- `plan.json` records the change set, target IDs, verification hash, and baseline hashes.

Use a new empty output directory for each review. An offline preview can use `--landing-item` with a captured lakehouse JSON response instead of `--capture-live`; without verified live schema evidence it cannot be deployed.

## Deploy and publish

After reviewing the concrete change set, the existing task authorization can be carried out with:

```sh
.venv/bin/python scripts/extend_snowflake_ontology.py deploy \
  --verification evidence/2026-11-06/snowflake-fabric-verification.json \
  --output work/snowflake-ontology-review \
  --apply-reviewed-plan --publish
```

The script refuses incomplete, local-only, wrong-target, or older-than-24-hour evidence. `physicalSchemasVerified:true` is mandatory: declared Delta types alone are insufficient if the underlying Parquet columns use different types. It rejects a modified plan or a concurrently changed live baseline. It updates the ontology, reads it back, mounts the existing landing lakehouse as a data-agent source, discovers actual schema element IDs, and selects the six tables and their columns. It then updates only the agent's draft ontology selections/instructions while preserving the fresh service-generated source definition. Readback must confirm all six source tables and all six new entities before publication.

The Fabric update/publish operations are not one transaction. If a later step fails, prior successful steps can remain saved. The review directory retains the original definitions, successful readbacks, and `operation-phase.json`. If the ontology readback succeeded but datasource discovery, agent configuration or publication failed, inspect that phase file and use the guarded continuation:

```sh
.venv/bin/python scripts/extend_snowflake_ontology.py resume-agent \
  --verification evidence/2026-11-06/snowflake-fabric-verification.json \
  --output work/snowflake-ontology-review \
  --apply-reviewed-plan --publish
```

Resume never adds the ontology entities again. It requires the exact saved live ontology digest, matching plan and verification hashes, and unchanged unrelated agent parts. It permits only the workflow's exact instruction/context changes and its scoped landing-source selection changes. If another edit occurred, or a publish succeeded but its readback was interrupted before recording the successful phase, stop and inspect the actual published state; do not bypass the gate or overwrite unrelated edits. A failure before the ontology-success journal exists requires inspecting the live definition before a new plan can be prepared.

Successful publication is reported separately from query verification. The command leaves `queryVerified:false` until an actual combined query is checked against source evidence.

### Recover a datasource creation service error

On 2026-11-06 the staging Create Datasource API repeatedly returned HTTP 503/UnknownError: its operation status was temporarily unavailable. The SQL endpoint and all six table metadata refreshes had succeeded. A read-only source list confirmed that the landing datasource had not appeared. The supported full-definition import path mounted the same existing lakehouse successfully.

For this specific failure, prepare a separate minimal source reference using the documented Data Agent definition contract:

```sh
.venv/bin/python scripts/extend_snowflake_ontology.py prepare-source-mount \
  --verification evidence/2026-11-06/snowflake-fabric-verification.json \
  --output work/snowflake-ontology-review-20261106
```

Review `agent-mount-plan.json` and `agent-mount-preview/`: the only added part must be the landing draft `datasource.json`, with the observed lakehouse/workspace IDs and an empty `elements` array. Existing parts remain byte-identical. The contract makes elements optional; this step supplies no invented schema IDs and does not select or publish any tables.

```sh
.venv/bin/python scripts/extend_snowflake_ontology.py mount-source \
  --verification evidence/2026-11-06/snowflake-fabric-verification.json \
  --output work/snowflake-ontology-review-20261106 --apply-reviewed-plan
.venv/bin/python scripts/extend_snowflake_ontology.py resume-agent \
  --verification evidence/2026-11-06/snowflake-fabric-verification.json \
  --output work/snowflake-ontology-review-20261106 --apply-reviewed-plan --publish
```

The mount command checks the current definition hashes, records the safe operation ID/status URL before waiting, and reads the source back. After an interrupted mutation, inspect `agent-mount-operation.json` and the current source list before any retry. Resume discovers the real source element IDs, selects the six tables and 61 columns, and checks their names, types and selected flags in the draft and published readbacks. If discovery is incomplete, publication remains blocked.

## Preserve the deployed state and recover safely

After the run succeeds, archive the review's baseline trees, `saved-ontology/`, and `published-agent/` under `fabric/deployed/2026-11-06/`, and its `plan.json`, `operation-phase.json`, and sanitized result/proof files under `evidence/2026-11-06/`. Retain the original `fabric/ArvelisEngineeringOntology/` and `fabric/ArvelisEngineeringAgent/` snapshots separately.

Restoration is a separate reviewed operation, not an automatic response to a failed query:

1. Fetch both current definitions. Their digests must equal the last successful readbacks recorded in the operation journal. If either changed, stop: compare the unrelated edits and prepare a merged restoration rather than overwriting them.
2. Validate that the baseline hashes still match the original reviewed plan. Restore the complete captured ontology baseline through `POST /v1/workspaces/{workspaceId}/items/{ontologyId}/updateDefinition`, poll the operation, and read it back. Do not omit unrelated definition parts.
3. Restore the agent's original published configuration from the **captured published stage**, not from an old draft that might contain unpublished edits. Copy that captured published stage to draft paths in a reviewed full definition, update the data agent, and publish it. Then restore the separately captured original draft while preserving the just-restored published stage. If the baseline had no published stage, do not invent one or publish a draft as a substitute.
4. Read back both the published and draft agent definitions and compare them with their respective captured baselines. Re-run the original engineering query before declaring restoration complete. This process restores definitions and selections only; it does not delete the Snowflake source, landing tables, or shared workspace resources.

## Combined question and expected seed values

Ask the published data agent:

> For Ainsley Financial, show the contract ARR and renewal date, the latest dated health score, the synthetic product features linked to its open Jira issues, and whether the related support cases remain open. Cite account, contract, issue and feature keys. Separate authored synthetic scenarios from observed ingestion facts; do not infer churn probability or a production fix.

The committed seed scenario expects account `acct-278`, contract `demo-contract-acct-278`, ARR **60,000 USD**, renewal **2027-05-03**, and health score **85** on **2026-11-04**. CA-2495 maps to `demo-feature-kyc` (KYC and identity checks); LS-1697 maps to `demo-feature-merchant` (Merchant experience). Both corresponding support cases were Closed in the engineering snapshot. The retention scenario is FeatureRequest/Review and explicitly does not assert nonrenewal.

On 2026-11-06 the independent live OneLake join and the published agent's actual answer matched these values exactly across two rows and all 14 comparison columns. [The evaluation](../evidence/2026-11-06/snowflake-agent-evaluation.json) preserves the question, source snapshot versions, raw response, component query resources and exact comparison. [The answer](../evidence/2026-11-06/snowflake-agent-answer.md) explicitly labels the Snowflake facts synthetic and distinguishes closed support cases from open Jira work. The combined CSV is in the answer's code fence; the backend returned separate supporting query resources. Only this one combined question has been validated. `sql/fabric-snowflake-ainsley.sql` also supplies a repeatable SQL comparison.

A later repeat on the same day exposed inconsistent answer planning: the original prompt refused the combined result despite retrieving correct component rows. A diagnostic variant explicitly permitting exact-key reconciliation across separate source queries passed the same two-row, 14-column check. Neither ontology nor agent configuration was changed. The original failure is retained alongside the guided pass in [the repeat-test record](../evidence/2026-11-06/e2e-jira-snowflake-1143/README.md); do not treat the earlier successful run as proof of repeatability.

The automated evaluation reads the live landing and engineering Delta tables independently, then asks the published agent without putting expected values in its question:

```sh
.venv/bin/python scripts/evaluate_snowflake_agent.py \
  --verification evidence/2026-11-06/snowflake-fabric-verification.json \
  --output evidence/2026-11-06/snowflake-agent-evaluation.json
```

Use `--expected-only` to capture the independent live join before asking the agent. A pass requires a complete CSV resource or an explicit CSV code fence with exact record keys, ARR, dates, latest health score, feature mappings, Jira/support-case statuses, and synthetic flags, plus a synthetic disclosure. The evidence identifies the candidate's origin; an answer assembled into a CSV fence is not described as a single backend joint-query resource. An incomplete answer or prose without a comparable CSV remains `needs-review`; it is not counted as a verified pass. Inspect the actual narrative to confirm affirmative disclosure without contradictory claims.

## References

- [Generation 2 TMDL ontology definition](https://learn.microsoft.com/en-us/rest/api/fabric/articles/item-management/definitions/ontology-definition)
- [Data-agent definition structure](https://learn.microsoft.com/en-us/rest/api/fabric/articles/item-management/definitions/data-agent-definition)
- [Create staging datasource](https://learn.microsoft.com/en-us/rest/api/fabric/dataagent/staging/create-datasource)
- [Discover source schema elements](https://learn.microsoft.com/en-us/rest/api/fabric/dataagent/staging/list-datasource-elements)
- [Select source elements](https://learn.microsoft.com/en-us/rest/api/fabric/dataagent/staging/update-datasource-element)
- [Publish data-agent staging configuration](https://learn.microsoft.com/en-us/rest/api/fabric/dataagent/items/publish-data-agent)
