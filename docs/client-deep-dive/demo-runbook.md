# Single-Lakehouse technical demonstration runbook

**Session:** 19 slides, 60 minutes. **Technical demo:** 43:00–54:00.
**Prepared:** 7 November 2026. [Slides](slides.json), [presenter paper](presenter-paper.md).

This is an operator document. The client talk track explains the data path,
semantic bindings and ownership. Keep environment IDs, credentials, source
values, acceptance receipts and recovery notes in the private session card.
The demonstration inspects a prepared version. It does not provision, grant,
publish, refresh or delete resources during the customer hour.

## Current preparation status

The consolidation data path has fresh read-only checks: the native Snowflake
mirror is running with six replicating tables; all ten internal shortcut
bindings match; the six Snowflake source/shortcut tables match across 287 rows
and 61 business columns, with live key/reference checks; and all eleven
engineering tables pass source/target verification. Full physical-schema
receipts retain the six provider row-ID fields while excluding them from
business comparisons and semantic selection.

**Consumer cutover, authentication and the complete consolidated-client
rehearsal remain pending until a later dated receipt confirms them.** Ontology and combined-refresh definitions have been updated, and the reviewed
Fabric adoption reached no-change. Strict published-agent selection readback
and consumer acceptance remain separate unfinished checks. The
historical native ontology MCP initialization returned HTTP 401. No data-path
change proves that route fixed. Use [live status](../LIVE_STATUS.md) to resolve
the current result before the session. The target is eight authored items.
Four legacy authored items are retirement candidates; final observed inventory
and retirement are not established by this runbook.

The [earlier technical rehearsal](../../evidence/2026-11-07/fabric-technical-rehearsal/README.md)
did not pass acceptance. Preserve that history. Do not promote a fresh source
comparison, an old successful native query or a green service health check into
a new end-to-end pass.

## Session clock

| Slide | Time | Subject |
| --- | --- | --- |
| 1 | 00–02 | One Lakehouse with ontology |
| 2 | 02–04 | A focused Fabric workspace |
| 3 | 04–07 | One semantic table surface |
| 4 | 07–10 | Independent refresh clocks |
| 5 | 10–13 | Table contracts and provenance |
| 6 | 13–16 | Readiness across boundaries |
| 7 | 16–19 | Snowflake mirroring and shortcuts |
| 8 | 19–22 | Entities and relationships |
| 9 | 22–25 | Lakehouse and ontology bindings |
| 10 | 25–28 | Data, context and graph lifecycles |
| 11 | 28–31 | The published query path |
| 12 | 31–34 | Customer ownership |
| 13 | 34–38 | Six migration phases |
| 14 | 38–41 | Publication and Terraform ownership |
| 15 | 41–43 | Access by operation |
| 16 | 43–49 | Inside the single Lakehouse |
| 17 | 49–54 | Bindings and the consumer |
| 18 | 54–57 | Day 2 operations |
| 19 | 57–60 | The customer operating model |

## Preparation outside the client hour

1. Resolve the exact workspace, capacity, Lakehouse, mirror, combined pipeline,
   ontology, published agent and intended consumer privately. Confirm the
   actual current publication and serving configuration.
2. Check the mirror's six selected tables, four KQL exports, ten exact shortcut
   targets and all seventeen semantic table contracts. Distinguish the
   five-minute raw export target from a schedule or SLA.
3. Retain the dated completed batch run and current source/target verification.
   If refresh is necessary, perform and verify it before the session. No
   consumer question should implicitly start ingestion.
4. Confirm one published Lakehouse source, the seventeen schema-qualified
   table selections and the fifteen selected ontology entities. Require
   `METADATA$ROW_ID` to stay unselected. Check its physical proof rather than
   silently ignoring an unknown extra field.
5. Rehearse one ordinary combined question in a fresh chat with the intended
   Company Brain connector. Supply no answer key, expected figures or join
   guidance. Review returned source fields and generated prose independently.
   Record the exact client, route, time, failures and any automatic retries.
6. Use ordinary tool text and source attachments as the primary result surface.
   Optional interactive rendering or an HTML artifact is not a prerequisite.
   If an optional view fails, distinguish display failure from tool completion.
7. Preload narrowly scoped source/schema views and a sanitized repository view.
   Close unrelated records and notifications. Keep populated variables,
   Terraform state, credentials and private answer records off the display.
8. Prepare clearly dated saved views as fallback. They explain the system but
   cannot establish a successful current request. An unrehearsed auth route
   remains outside the live demonstration.

No new identity, consent, source grant, live fault exercise, source write or
retirement belongs in this preparation runbook. Use the owning operational
procedures and reviewed scope for those actions.

## Preloaded screens

| Screen | Prepared view |
| --- | --- |
| A: Consumer | Fresh chat with the verified connector and ordinary question ready |
| B: Workspace | Filtered inventory showing retained roles and the separate mirror |
| C: Common Lakehouse | `Tables/dbo`, `Tables/snowflake`, one shortcut target and `Files/raw` |
| D: Native mirror | Replication monitor for the exact six selected tables |
| E: KQL availability | Prepared four-table export status with actual observation time |
| F: Batch pipeline | Five-activity combined definition and a dated completed run |
| G: Notebook | Target guard, source/key normalization and Delta write/readback bookmarks |
| H: Ontology | Entity/key/property and relationship binding, or matching versioned definition |
| I: Published agent | One Lakehouse source, seventeen table selections and ontology context |
| J: Repository | Placeholder configuration, cutover phases and Terraform ownership map |

The optional graph experience is not a required screen. A backing GraphModel
item does not prove materialization. If ontology authoring stays on Loading,
show the matching definition and label that view accurately.

## 43:00–49:00 — Inside the single Lakehouse

| Time | Screen and action | Explain |
| --- | --- | --- |
| 43:00–43:20 | A: submit the approved ordinary question once, only after the current route passes rehearsal | The request reads the published system and does not run ingestion |
| 43:20–44:00 | B: show retained item roles | Seven foundation items plus one mirror form the authored target; actual backing items are inventoried separately |
| 44:00–44:50 | C: expand `dbo` and `snowflake`, then open one shortcut target | Eleven managed tables and six table shortcuts share one semantic Lakehouse surface |
| 44:50–45:35 | D: show six-table mirror progress and its actual time | Native replication moves data into OneLake; the Lakehouse shortcut references that output |
| 45:35–46:15 | C then E: show four `Files/raw` shortcuts and the prepared export observation | Raw export targets five minutes and has its own clock; these paths are outside the semantic table selection |
| 46:15–47:00 | F: inspect the combined pipeline and dated completed run | One Jira activity, three generated-GitHub activities and one notebook are inlined; no child pipelines or Snowflake Copy branch |
| 47:00–49:00 | G: show the three notebook bookmarks, then return to the schema | Target guard, exact keys, typed normalization and independent Delta writes own only the eleven `dbo` tables |

Do not press Run, Publish or edit connections. A saved pipeline execution or
query result must carry its actual date. Show source timestamps with their
literal meaning. `UpdatedAt` does not establish case closure, and a dated
snapshot cannot prove that no later activity occurred.

## 49:00–54:00 — Bindings and the consumer

| Time | Screen and action | Explain |
| --- | --- | --- |
| 49:00–50:30 | H: trace a key/property and one relationship to their original columns | One Lakehouse expression, explicit schemas and stable semantic identities |
| 50:30–51:30 | I: inspect the current published source and context | One physical Lakehouse, seventeen semantic selections, fifteen ontology entities; provider row metadata stays unselected |
| 51:30–52:30 | J: show the reviewed phase sequence and ownership | REST publication, Terraform adoption and retirement each have their own gate |
| 52:30–54:00 | A: return to the original request and inspect completion plus source attachments | Literal source fields and provenance remain separate from generated explanation |

Use the exact generated agent tool binding for the current environment.
Do not infer identity from a similar display name. Do not supply a corrective
prompt or a second answer-key question during the demonstration. If the client
autonomously retries or splits a request, preserve that fact in the private
rehearsal record rather than claiming a single successful tool execution.

The table-backed agent path does not prove native ontology MCP or graph
execution. Keep any failed route explicit. A standard-text answer with intact
source attachments is sufficient for the tool-result demonstration; an optional
app card or generated artifact must not become the sole evidence surface.

## Failure handling within eleven minutes

Allow at most one minute for a read-only navigation issue. Recover the time by
shortening the repository explanation, not by removing the operating discussion.

| Condition | Action |
| --- | --- |
| Consumer is still running at 52:30 | Keep the same request and state that this execution has not completed |
| Tool result succeeded but an optional app/artifact fails | Inspect standard tool text and attachments; do not infer missing data or resubmit solely for display |
| Fabric designer or authoring view stays on Loading | Use the matching versioned definition and label it as a definition view |
| Shortcut target, schema or selection differs | Stop claiming that the consumer matches the prepared configuration |
| Native ontology MCP fails | Preserve the failure and exact route distinction; use only a separately rehearsed data-agent path, without calling it native ontology execution |
| Generated prose contradicts literal source fields | Record the discrepancy and do not claim semantic acceptance |
| Sign-in or source permission fails | Stop the affected step; no ad hoc grants, new consent or administrative bypass |

The [ontology investigation](../../evidence/2026-11-07/ontology-route-investigation/README.md)
records prior authenticated failures separately from metadata access and consent
checks. It does not establish a fix. A saved result is useful explanation but
must never be presented as a current live execution.

## 54:00–60:00 — Operations and client decisions

Return to the operating slide at 54:00. Discuss source/schema change, partial
refresh and interrupted deployment as separate recovery cases. Native mirror,
raw export, batch normalization, publication and serving need their own owners
and freshness checks. Portal-only alerts do not provide paging. Image rollback
does not undo source data or model changes.

At 57:00, agree the next customer engineering step: source connectivity,
authoritative keys, freshness objectives, permitted consumers, ownership and a
reviewed migration window. This discussion does not itself authorize broad
permissions or production publication.

After the session, retain the actual outcomes and unresolved questions privately.
Do not suspend shared capacity, delete backing items or retire resources as
presentation cleanup. Four authored retirement candidates remain subject to
verified dependencies and state ownership. The [deployment guide](../client-deployment.md),
[operations guide](../cloud-operations.md) and [release criteria](../RELEASING.md)
remain the owning procedures.
