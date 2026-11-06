> Historical report from November 2026. Original screenshot and raw diagnostic filenames below refer to the archived local project; selected sanitized evidence is preserved in `evidence/2026-11-01/`. See `docs/LIVE_STATUS.md` for the latest integration state.

# GitHub demo in TeamBrainEvents

Workspace: **Fabric Team Brain - Roey**
Eventhouse / KQL database: **TeamBrainEvents**
Pipeline: **github_pipeline** (`d14b762b-2e07-4781-8057-0c871fede74b`)

## Source and provenance

On November 1, 2026, the Arvelis Group environment had Salesforce and Jira/Confluence enabled. Its **Add connectors** picker offered Gong, HubSpot, Slack, Zendesk, AWS, Box, Deel, Dropbox, Eon, Google Drive and Sharepoint; GitHub was absent. The authorized synthetic fallback was used. No GitHub endpoint or credential was invented.

This pipeline generates GitHub-shaped demo records from the JiraIssues table already in this database. It does **not** read a live GitHub service or create real GitHub repositories. Every generated row has `IsSynthetic=true`, `SourceSystem=SyntheticGitHubFromEraJira`, `GeneratorVersion=v1`, and `GeneratedAt`.

## Tables and relationships

| Table | Verified loaded rows | Relationship |
| --- | ---: | --- |
| GitHubRepositories | 21 | One per Jira project; `ProjectKey` matches `fields.project.key` |
| GitHubPullRequests | 17,973 | One per Jira issue; `JiraIssueKey` matches `JiraIssues.key` |
| GitHubCommits | 35,946 | Two per generated PR; `PullRequestId` and `JiraIssueKey` link to the other tables |

Repository names derive from Jira project names. PR titles and commit messages include the Jira key and issue summary. Authors, languages, change sizes, commit hashes and GitHub activity are synthetic. PR merged/open state is generated from the Jira status category and is not evidence of an actual merge. Dates derive from Jira issue dates, with synthetic offsets and consistent ordering.

## Pipeline behavior

Three sequential Copy activities use KQL queries as sources and these three KQL tables as destinations. Every field has an explicit source-to-destination mapping. No new credential is required because both sides use the existing Fabric database and organizational identity.

Stable IDs and source anti-joins skip already ingested records. Wait for a run to finish and data to become queryable before rerunning. Automatic retries are disabled, pipeline concurrency is set to one, and no schedule was created. This is a demo seed loader: newly seen Jira keys can add records, but existing generated PR states are not refreshed when a Jira issue changes. It is not an ongoing GitHub synchronization service or a transactional exactly-once ingestion system.

## Verification and usage

`github-ingestion-verification.json` records the observed run status, copy outputs, exact counts, unique IDs, provenance checks, missing links, and remaining rows selected by the next-run source queries.

Run `cc6a18ce-2edc-411f-9e6c-7507a9082de4` completed successfully on November 1, 2026, at 13:25:39 UTC. All three Copy activities succeeded. Read-back validation confirmed the counts above, no duplicate IDs, no missing Jira/repository/PR links, no missing provenance, and zero records selected by the next-run source queries. The Jira table still contains 17,973 rows. A second pipeline run was not needed for this read-only rerun-selection check.

Open `github-jira-traceability.kql` in TeamBrainEvents to view Jira issue → pull request → commits. The existing embedded queryset also contains a **GitHub + Jira — synthetic demo** tab with ingestion counts.

`github-pipeline-definition.json` contains the saved pipeline definition without secrets; `github-synthetic-queries.kql` contains its source queries. The existing Jira pipeline and table are separate from this demo loader.
