> Historical report from November 2026. Original screenshot and raw diagnostic filenames below refer to the archived local project; selected sanitized evidence is preserved in `evidence/2026-11-01/`. See `docs/LIVE_STATUS.md` for the latest integration state.

# Customers affected by open Jira issues

The stored Arvelis snapshot contains **25 customers** linked through explicit support cases to **27 distinct open Jira issues** and **27 associated open pull requests**. All 25 customers have at least one associated open PR.

**Merge readiness is unknown for all 27 PRs.** The source has State and IsMerged, but no draft status, required review approvals, CI/check outcomes, mergeability/conflicts, or branch-protection requirements. Open PRs cannot be labelled ready to merge from this evidence.

GitHub records are synthetic demo data. They do not prove a real fix or deployment. This is a snapshot, and unresolved support-case references are excluded; it is not a complete live customer-impact assessment.

## Customer list

| Customer | Open Jira issues | Jira status | Associated PRs | Readiness |
| --- | --- | --- | --- | --- |
| Ainsley Financial | CA-2495, LS-1697 | CA-2495: To Do; LS-1697: Blocked | synthetic-pr-CA-2495, synthetic-pr-LS-1697 | Unknown |
| Seraphis Holdings | MD-391, MD-398 | MD-391: Blocked; MD-398: To Do | synthetic-pr-MD-391, synthetic-pr-MD-398 | Unknown |
| Allerton Worldwide | CA-2389 | CA-2389: In Progress | synthetic-pr-CA-2389 | Unknown |
| Basaltpeak Holdings | MD-396 | MD-396: To Do | synthetic-pr-MD-396 | Unknown |
| Beacon Systems | RW-683 | RW-683: Blocked | synthetic-pr-RW-683 | Unknown |
| Bright Health | CA-2497 | CA-2497: To Do | synthetic-pr-CA-2497 | Unknown |
| Cairn Group | PA-577 | PA-577: Blocked | synthetic-pr-PA-577 | Unknown |
| Cortara Brands | MD-393 | MD-393: To Do | synthetic-pr-MD-393 | Unknown |
| Fieldcrest Technologies | MD-3 | MD-3: In Progress | synthetic-pr-MD-3 | Unknown |
| Hartwell Partners | FR-2 | FR-2: In Progress | synthetic-pr-FR-2 | Unknown |
| Luceris Logistics | CA-2432 | CA-2432: In Progress | synthetic-pr-CA-2432 | Unknown |
| Lucida Software | SE-1544 | SE-1544: Blocked | synthetic-pr-SE-1544 | Unknown |
| Lumaris Bank | LS-1710 | LS-1710: Blocked | synthetic-pr-LS-1710 | Unknown |
| Modulon Systems | PA-584 | PA-584: In Progress | synthetic-pr-PA-584 | Unknown |
| Mosswood Capital | CA-2496 | CA-2496: To Do | synthetic-pr-CA-2496 | Unknown |
| Pebblewood Technologies | MD-337 | MD-337: Blocked | synthetic-pr-MD-337 | Unknown |
| Pravora Financial | MD-395 | MD-395: To Do | synthetic-pr-MD-395 | Unknown |
| Reedglen Credit Union | MD-397 | MD-397: To Do | synthetic-pr-MD-397 | Unknown |
| Renshaw Market | MD-394 | MD-394: To Do | synthetic-pr-MD-394 | Unknown |
| Snowfall Distribution | PA-593 | PA-593: To Do | synthetic-pr-PA-593 | Unknown |
| Summit Payments | MD-386 | MD-386: In Progress | synthetic-pr-MD-386 | Unknown |
| Sunbeam Health System | CA-2425 | CA-2425: In Progress | synthetic-pr-CA-2425 | Unknown |
| Trefoil Technologies | SC-228 | SC-228: In Progress | synthetic-pr-SC-228 | Unknown |
| Weathered Cloud | MD-387 | MD-387: In Progress | synthetic-pr-MD-387 | Unknown |
| Windward Financial | MD-385 | MD-385: In Progress | synthetic-pr-MD-385 | Unknown |

## Validation

Counts and identifiers were independently calculated using exact AccountId → CaseId → IssueKey → JiraIssueKey joins over the Delta snapshot uploaded to Fabric. Counts are distinct and restricted to Jira StatusGroup other than Closed. The case_issues table supplies the explicit support-case/Jira link.

See customer-open-jira-pr-readiness.csv for all 27 case/issue/PR rows.

## Claude ontology MCP verification

Claude Desktop successfully called the ontology MCP `ask_ontology` and retrieved its result through the local background-query helper. The returned totals, all 25 customer names, and all 27 Jira keys match the independently checked snapshot. The initial broad query failed; a narrower query succeeded. [Open the Claude conversation](https://claude.ai/chat/4c7c36fc-e665-4b80-b935-c29ad2653a0f).

Claude initially could not confirm the physical relationship table from entity discovery. The deployed TMDL confirms `case_issues` backs `CaseEscalatesToIssue`; Claude acknowledged this correction. The customer totals did not change.

Screenshot: `claude-ontology-customer-impact.png`. Verification: `claude-ontology-customer-verification.json`.
