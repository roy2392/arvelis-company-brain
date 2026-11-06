# Jira–Snowflake join repair and ordinary-question retest

The published Company Brain now answers the three tested ordinary business
questions with the correct combined Jira and Snowflake facts, without join
guidance in the questions. This is a **business-field correctness pass with
presentation caveats**, not an assertion of general answer accuracy or perfect
citations/disclosure. All Snowflake business facts are synthetic scenarios.

## What changed

The previous `CustomerImpactEvidence` rule allowed customer/Jira connections
only through support-case escalations. The existing Snowflake extension also
declared synthetic feature demand, creating conflicting guidance. Both mounted
sources lacked their own query instructions.

The repair distinguishes observed support-case links from synthetic feature
demand, adds `CrossSourceJoinEvidence`, and saves source-specific and agent-level
instructions. The agent can retrieve each source independently and reconcile
exact account, issue and feature keys into one answer. Cases must match both
account and issue. Latest health is selected before row expansion; ARR remains
at contract grain. The questions do not need to explain these operations.

The first publication was verified at **12:13:36 UTC**. Its three ordinary
answers joined correctly, but two omitted an explicit currency code. A second,
instruction-only publication at **12:23:42 UTC** requires ISO currency and direct
record-key citations. No source data, access, physical relationship topology,
table/column selections, Terraform resources or capacity settings changed.

## Final live test

Fresh sessions called the actual published agent between **12:24:35 and
12:27:06 UTC**. The same three prompts were used before and after the presentation
refinement, with no expected values, technical join instructions or forced
output schema. For example:

> For Ainsley Financial, which open Jira issues relate to requested features, what are the customer's ARR, renewal date and latest health score, and are the linked support cases still open?

| Ordinary question | Combined answer rows | Business-field result |
| --- | ---: | --- |
| Ainsley Financial | 2 | Correct ARR/currency, renewal, latest dated health, features, Jira and case statuses |
| Ainsley Financial paraphrase | 2 | Same facts and links, correctly reproduced |
| Fieldcrest Technologies, selected from live facts | 1 | Correct different ARR/renewal and a still-open support case |

| Customer | Synthetic ARR | Renewal | Latest health | Jira / feature / support case |
| --- | ---: | --- | --- | --- |
| Ainsley Financial | 60,000 USD | 2027-05-03 | 85 on 2026-11-04 | CA-2495 / KYC and identity checks / ticket-8446 Closed; Jira To Do |
| Ainsley Financial | Same contract; do not add again | Same contract | Same observation | LS-1697 / Merchant experience / ticket-8502 Closed; Jira Blocked |
| Fieldcrest Technologies | 132,000 USD | 2026-12-04 | 85 on 2026-11-04 | MD-3 / Reconciliation and reporting / ticket-7173 Working; Jira In Progress |

Independent active OneLake reads at **12:24:35 UTC** supplied the expected rows.
Separate Snowflake-to-Fabric verification at **12:10:05 UTC** matched all **287
rows, six tables and 61 physical columns**, complete contents and references.
No committed fixture was substituted for those live checks.

The strict automatic checker requires one 14-column table and correctly leaves
these normal prose/table answers as `needs-review`. That original result is
preserved. A separate AI-assisted review transcribes the actual combined answers
and compares all ten requested business fields exactly against independent
rows, including duplicate counts. It does not fill missing answer facts from
component attachments. See [final responses](ordinary-questions-final.json) and
[the separate review](final-answer-reviews.json).

## Limits retained in the result

- All three final answers still name `result_*.json` artifacts although the MCP
  service returns CSV resources. Record keys and business facts are correct;
  generated attachment labels are not reliable. The instruction refinement did
  not eliminate this service response behavior.
- The first final Ainsley answer explicitly labels contract and health values
  synthetic but does not explicitly label its feature-demand values. The
  paraphrase and Fieldcrest answer make that synthetic demand scope explicit.
  Fieldcrest does not separately label its catalog feature name. Demo-key
  prefixes alone are not counted as disclosure.
- The engineering lakehouse is an ingested snapshot, not a fresh upstream Jira
  query. Its collection is dated November 1; account/case snapshots retain
  September 23 timestamps. The answers do not establish current production work.
- Three questions across two customers test this join behavior; they do not
  establish general accuracy, aggregate-ARR accuracy, missing-case coverage,
  churn prediction, delivery commitments, or production fixes.
- Fieldcrest retrieved 1,879 engineering rows initially and 1,873 on the final
  run before correctly selecting MD-3. Those reads were broader than necessary;
  correctness does not imply efficient query planning.

## Reproducibility and evidence

- [Fresh source verification](source-verification.json)
- [Initial ordinary responses](ordinary-questions.json) and [qualified review](ordinary-answer-reviews.json)
- [Final ordinary responses](ordinary-questions-final.json) and [bounded business review](final-answer-reviews.json)
- [Initial reviewed plan](plan.json), [diff](review.diff), [publication](deployment-result.json), and [archive hashes](definition-archive.json)
- [Final reviewed plan](final-plan.json), [diff](final-review.diff), [publication](final-deployment-result.json), and [archive hashes](final-definition-archive.json)
- [Local validation: 76 tests and compilation](local-validation.json)
- [Earlier guided-only test and join refusal](../e2e-jira-snowflake-1143/README.md)
- [Repair, recovery and test runbook](../../../docs/COMPANY_BRAIN_JOINS.md)

The first ontology readback paused because Fabric moved `statement` before
`lineageTag` and used CRLF. Inspection confirmed all values/references were
unchanged. The narrow normalization regression test accepts that serialization
only. Deployment resumed from the recorded completed operation without
resubmitting the ontology update. The final instruction-only deployment skipped
the ontology write entirely. Exact baseline, desired and service-readback trees
are retained under `fabric/deployed/2026-11-06/join-repair*`.

The browser editor did not render its context-refresh controls. No manual
refresh is claimed. The final test began more than ten minutes after the
ontology update, and the published endpoint supplied the recorded answers.
