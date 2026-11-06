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

First complete live ingestion and run `scripts/snowflake_fabric.py verify`. Its evidence must show matching Snowflake and Fabric content, all 287 rows, unique keys, synthetic flags, feature links, and live engineering customer/Jira references. It also captures the destination's physical column types from `INFORMATION_SCHEMA.COLUMNS`.

```sh
.venv/bin/python scripts/extend_snowflake_ontology.py prepare \
  --capture-live \
  --verification evidence/2026-11-06/snowflake-verification.json \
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
  --verification evidence/2026-11-06/snowflake-verification.json \
  --output work/snowflake-ontology-review \
  --apply-reviewed-plan --publish
```

The script refuses incomplete, local-only, wrong-target, or older-than-24-hour evidence. It rejects a modified plan or a concurrently changed live baseline. It updates the ontology, reads it back, mounts the existing landing lakehouse as a data-agent source, discovers actual schema element IDs, and selects the six tables and their columns. It then updates only the agent's draft ontology selections/instructions while preserving the fresh service-generated source definition. Readback must confirm all six source tables and all six new entities before publication.

The Fabric update/publish operations are not one transaction. If a later step fails, prior successful steps can remain saved. The review directory retains the original definitions and successful readbacks. Inspect live state and prepare another review before recovery; do not blindly repeat a deployment or restore an older definition over unrelated edits.

Successful publication is reported separately from query verification. The command leaves `queryVerified:false` until an actual combined query is checked against source evidence.

## Combined question and expected seed values

Ask the published data agent:

> For Ainsley Financial, show the contract ARR and renewal date, the latest dated health score, the synthetic product features linked to its open Jira issues, and whether the related support cases remain open. Cite account, contract, issue and feature keys. Separate authored synthetic scenarios from observed ingestion facts; do not infer churn probability or a production fix.

The committed seed scenario expects account `acct-278`, contract `demo-contract-acct-278`, ARR **60,000 USD**, renewal **2027-05-03**, and health score **85** on **2026-11-04**. CA-2495 maps to `demo-feature-kyc` (KYC and identity checks); LS-1697 maps to `demo-feature-merchant` (Merchant experience). Both corresponding support cases were Closed in the engineering snapshot. The retention scenario is FeatureRequest/Review and explicitly does not assert nonrenewal.

These expected values are computed from the committed demo CSVs and historical engineering evidence, not a fresh live answer. Run `sql/fabric-snowflake-ainsley.sql` against the landing SQL endpoint as an independent comparison, then save the actual agent output and comparison evidence.

## References

- [Generation 2 TMDL ontology definition](https://learn.microsoft.com/en-us/rest/api/fabric/articles/item-management/definitions/ontology-definition)
- [Data-agent definition structure](https://learn.microsoft.com/en-us/rest/api/fabric/articles/item-management/definitions/data-agent-definition)
- [Create staging datasource](https://learn.microsoft.com/en-us/rest/api/fabric/dataagent/staging/create-datasource)
- [Discover source schema elements](https://learn.microsoft.com/en-us/rest/api/fabric/dataagent/staging/list-datasource-elements)
- [Select source elements](https://learn.microsoft.com/en-us/rest/api/fabric/dataagent/staging/update-datasource-element)
- [Publish data-agent staging configuration](https://learn.microsoft.com/en-us/rest/api/fabric/dataagent/items/publish-data-agent)
