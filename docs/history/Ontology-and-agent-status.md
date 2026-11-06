> Historical report from November 2026. Original screenshot and raw diagnostic filenames below refer to the archived local project; selected sanitized evidence is preserved in `evidence/2026-11-01/`. See `docs/LIVE_STATUS.md` for the latest integration state.

# Arvelis engineering ontology and data agent

Created in **Fabric Team Brain - Roey**, 1 November 2026.

## Completed

- **ArvelisEngineeringOntology**: saved and read back successfully. Fabric reports `generation: 2`. The definition contains 9 entity types, 11 entity relationships, 4 business rules, and 11 bound tables.
- **ArvelisEngineeringData**: managed lakehouse containing a normalized snapshot of TeamBrainEvents Jira and synthetic GitHub data, plus the existing EraCompanyBrain customer-account and support-case snapshot. Fabric recognizes all 11 Delta tables. SQL metadata refresh succeeded for every table.
- **ArvelisEngineeringAgent**: created with query instructions and preview runtime enabled. Its backing lakehouse is mounted; all 11 table selections are saved and verified. **ArvelisEngineeringOntology is now connected as ontology context**, with all nine entities selected. Its saved definition includes `draft/ontologies/ArvelisEngineeringOntology/ontology.json` referencing the correct Generation 2 item. The agent was subsequently published for Claude Desktop MCP access.
- Used the official Fabric ontology skill's authoring workflow, with Microsoft's current Generation 2 TMDL contract where the installed skill still described the older JSON format.

## Live items

- [Ontology](https://app.fabric.microsoft.com/groups/1e8e1b3b-3d46-4c5d-83fb-1a53ac180fb8/ontologies/c4c11c74-682a-450b-aede-97d63961ee34?ctid=6727d7bc-8242-4a79-84c9-3822e01d2d4b)
- [Data agent](https://app.fabric.microsoft.com/groups/1e8e1b3b-3d46-4c5d-83fb-1a53ac180fb8/aiskills/0c1f61fb-7547-475e-9f29-71152887ed7d?ctid=6727d7bc-8242-4a79-84c9-3822e01d2d4b)

## Model

| Entity | Rows | Meaning |
| --- | ---: | --- |
| Project | 21 | Jira projects |
| JiraIssue | 17,973 | Deduplicated ingested Jira issues |
| Epic | 171 | Subset of JiraIssue, not additional issues |
| Release | 100 | Jira fixVersions |
| Repository | 21 | Synthetic GitHub repositories |
| PullRequest | 17,973 | Synthetic GitHub pull requests |
| Commit | 35,946 | Synthetic GitHub commits |
| CustomerAccount | 7,015 | Existing Era Salesforce account snapshot |
| SupportCase | 15,000 | Existing Era Salesforce case snapshot |

```mermaid
flowchart LR
  Case[SupportCase] -->|CaseForCustomer| Customer[CustomerAccount]
  Case -->|CaseEscalatesToIssue| Issue[JiraIssue]
  PR[PullRequest · synthetic] -->|PullRequestImplementsIssue| Issue
  Commit[Commit · synthetic] -->|CommitInPullRequest| PR
  PR -->|PullRequestInRepository| Repo[Repository · synthetic]
  Commit -->|CommitInRepository| Repo
  Repo -->|RepositoryForProject| Project
  Issue -->|IssueInProject| Project
  Issue -->|IssueInEpic| Epic
  Issue -->|IssueTargetsRelease| Release
  Release -->|ReleaseForProject| Project
```

All entity keys are unique and nonempty. All populated relationship foreign keys resolve. There are 888 exact support-case-to-Jira links; another 1,465 source Jira references have no match in the ingested Jira snapshot and were not converted into invented relationships.

The attached sketch informed the model. Merchant priority/XXL size, a separate Q1 roadmap, app/platform feature classification, and verified production fixes are not present in the source evidence. Those facts were not invented. Jira fixVersions model releases; Epic and Story issue types represent engineering planning and feature work.

## Connection and test completed

The stalled browser dialog was recovered through an existing working Fabric session. Fabric's **Match schema selections to ontology bindings?** dialog identified ArvelisEngineeringData. After confirming **Add ontology**, Fabric reported **ArvelisEngineeringOntology added to data agent**. The Explorer shows all nine entity types, and a REST definition read-back verifies the persisted ontology reference.

A fresh question asked which open Jira issues for **Ainsley Financial** are explicitly linked through support cases, including pull requests and commit counts. The agent completed five steps in 26 seconds, generated and executed SQL against the connected lakehouse, and returned:

| Support case | Jira issue | Jira status | Pull request | PR state | Distinct commits |
| --- | --- | --- | --- | --- | ---: |
| ticket-8446 | CA-2495 | To Do | synthetic-pr-CA-2495 | open | 2 |
| ticket-8502 | LS-1697 | Blocked | synthetic-pr-LS-1697 | open | 2 |

The returned identifiers, summaries, statuses, and counts exactly match independent joins over the uploaded Delta snapshot. A second compact validation completed 11 steps in 32 seconds and returned the same two issues, two PRs and four commits, while correctly identifying `case_issues` as a physical junction table rather than an ontology entity. The agent explicitly states that GitHub records are synthetic and do not establish a production fix or deployment.

The five-customer ranking also matches independent expected results: Ainsley Financial and Seraphis Holdings each have 2 linked cases, 2 open issues, 2 PRs and 4 commits; Allerton Worldwide, Basaltpeak Holdings and Beacon Systems each have 1, 1, 1 and 2 respectively.

The earlier `OntologyAddAsDataSourceBlocked` error came from the obsolete data-source attachment flow. It is retained only as historical diagnostic evidence. The ontology now uses the current context-source flow. The earlier API test's “No tables are selected” failure is superseded by successful UI query execution. No sharing permissions changed. The agent was subsequently published through the official staging/publish API for MCP consumption.

## Snapshot and refresh limits

The normalized lakehouse snapshot was built at **2026-11-01 16:19 UTC**. CRM rows retain their original collection timestamps, which can be older. This is not a scheduled live synchronization. Original Eventhouse tables and ingestion pipelines were preserved.

GitHub entities are explicitly synthetic throughout the model and agent instructions. A synthetic merge or commit must not be interpreted as a real customer fix or deployment.

## Evidence and recovery

- `ontology-saved-definition.json`: full definition read back from Fabric.
- `ArvelisEngineeringOntology/`: readable TMDL model files.
- `ArvelisEngineeringAgent/`: saved draft agent configuration.
- `ontology-data-validation.json`: row counts, keys, and relationship checks.
- `ontology-agent-connection-result.json`: exact failed ontology attachment operation.
- `data-agent-table-selection.json`: all 11 saved table selections.
- `data-agent-verification.json`: earlier failed API test, retained as historical evidence.
- `agent-connected-definition.json`: saved ontology connection read back from Fabric.
- `ainsley-query-independent-verification.json`: independent verification of the fresh query.
- `customer-jira-github-expected.json`: independent expected five-customer ranking.
- `fabric-ontology-agent-tested.png`: final connected agent and test response.

Connection and customer/Jira/GitHub testing are complete. The agent is published and accessible through its authenticated MCP endpoint.

Official references: [Generation 2 ontology definition](https://learn.microsoft.com/en-us/rest/api/fabric/articles/item-management/definitions/ontology-definition), [ontology context in data agents](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-ontology-sources), [official Fabric skills](https://github.com/microsoft/skills-for-fabric).
