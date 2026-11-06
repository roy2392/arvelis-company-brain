> Historical report from November 2026. Original screenshot and raw diagnostic filenames below refer to the archived local project; selected sanitized evidence is preserved in `evidence/2026-11-01/`. See `docs/LIVE_STATUS.md` for the latest integration state.

# Product prioritization and retention investigation

Three questions tested through Claude Desktop and the Arvelis ontology MCP:

1. With capacity to investigate five issues, which customer-linked work should come first?
2. Which features or epics have the largest customer footprint through open child issues?
3. Which accounts warrant a retention review, and can we quantify churn or revenue at risk?

## Five-issue investigation policy

This is an illustrative policy, not an optimal delivery plan or a churn prediction: non-Closed linked support case first; then Jira priority (Highest to Lowest); then case priority (High to Low); finally IssueKey alphabetically for ties. All 27 candidate issues each link to one customer and one case, so customer reach does not separate them. Effort and dependencies are not estimated.

| Rank | Issue | Customer | Jira priority / status | Linked case priority / status | Work |
| --- | --- | --- | --- | --- | --- |
| 1 | FR-2 | Hartwell Partners | High / In Progress | ticket-6654: High / Working | [400] Reconciliation report on the EU region (Bug) |
| 2 | MD-3 | Fieldcrest Technologies | High / In Progress | ticket-7173: Medium / Working | The board reporting pack blocked by reconciliation report (Task) |
| 3 | SE-1544 | Lucida Software | Highest / Blocked | ticket-14951: High / Closed | Activity feed unavailable for our whole support team since your status page cleared the last incident (Bug) |
| 4 | CA-2496 | Mosswood Capital | Highest / To Do | ticket-854: Medium / Closed | API key rotation rejecting valid credentials in us-west-2 since we enabled SSO (Task) |
| 5 | LS-1710 | Lumaris Bank | Highest / Blocked | ticket-2444: Medium / Closed | Performance regression in KYC check - not saving changes (Task) |

The first two rows are active-case investigations. The remaining rows are candidates for validating whether a closed support case masks a continuing problem. CA-2496 and LS-1710 tie with other Highest/Medium candidates on the chosen substantive criteria; alphabetic order is only a deterministic tie-break.

Across all 27 issues: 25 linked cases are Closed and only 2 are Working. There are 16 Bugs, 8 Tasks and 3 Subtasks; not every investigation is a bug fix.

## Feature investment

The ontology query found 171 epics, but zero customer-linked open issues with an EpicKey or explicit Epic parent. All 27 candidate issues lack that association. There is therefore no evidence-backed top-five feature/epic ranking for this customer-impact subset. Projects and similar issue titles were not used as invented feature relationships. This is missing coverage, not evidence that features have no customer value.

## Retention review

Two different review queues answer different questions:

| Customer | Open linked Jira issues | All support cases | Currently open support cases | Historical High-priority cases |
| --- | ---: | ---: | ---: | ---: |
| Ainsley Financial | 2 | 165 | 13 | 60 |
| Seraphis Holdings | 2 | 159 | 6 | 44 |
| Allerton Worldwide | 1 | 235 | 19 | 85 |
| Basaltpeak Holdings | 1 | 235 | 9 | 95 |
| Cortara Brands | 1 | 225 | 0 | 74 |

Ainsley and Seraphis lead on linked open Jira count. Allerton has greater current support burden than either. Cortara has substantial historical case volume but no currently open support cases. Historical High-priority totals must not be presented as current severity, and all account-wide open cases must not be attributed to the specific linked Jira issue.

Hartwell Partners and Fieldcrest Technologies are the only accounts in the 27-issue subset with a still-Working case directly linked to an open Jira issue. This narrower queue identifies active issue follow-up, not the overall retention-risk ranking.

Churn probability and contract revenue at risk cannot be estimated from this model. Company AnnualRevenue is not our ARR. Required evidence includes contract ARR and currency, renewal dates, customer-health and usage trends, dated cancellation or nonrenewal intent, and historical churn outcomes. A keyword screen of all 15,000 stored case subjects/descriptions found no renewal/cancellation/churn terms; that does not rule out intent in unconnected sources.

## Data limits and next decisions

- Snapshot: 1 November 2026, approximately 16:19 UTC; no live synchronization.
- All GitHub records are synthetic. The verified candidate set has one PR and two commits per issue. These demonstrate linkage, not shipping progress; merge/deployment readiness remains unknown.
- Exact AccountId → CaseId → IssueKey joins are used. `case_issues` is the physical relationship bridge.
- Do not interpret missing case/issue mappings as unaffected customers.
- Next product step: validate ongoing impact for the two active linked cases, reconcile closed-case/open-Jira mismatches, and add verified issue-to-feature/epic links plus contract/renewal evidence before making retention or feature-ROI claims.

## Independent validation

The underlying figures were checked against the uploaded Delta snapshot. See `product-priorities-independent-verification.json` and `product-priorities-issue-evidence.csv`.

## Claude verification

All three investigations produced successful ontology MCP results in [Claude Desktop](https://claude.ai/chat/4c7c36fc-e665-4b80-b935-c29ad2653a0f). The initial broad fix query was too slow; the focused five-issue query succeeded. Its ordered issue/customer/case rows match the independent check. The epic and retention queries also completed successfully.

Issue types alone cannot rule out feature work; the supported finding is missing explicit feature/epic relationships for this customer-linked subset.

See `claude-product-prioritization.png`, `claude-product-prioritization-evidence.txt`, and `claude-product-investigation-verification.json`.
