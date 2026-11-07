# Fabric engineering deep dive: operator runbook

**Session:** 60 minutes. **Slides:** 19. **Live technical block:** 43:00–54:00
(11 minutes: six engineering minutes and five ontology/deployment minutes).
**Prepared:** 7 November 2026.

This runbook accompanies the [presenter paper](presenter-paper.md) and
[slide source](slides.json). It controls a walkthrough of an already deployed
system, not a live provisioning exercise. The audience should see how Fabric
items ingest, transform, bind, publish and serve data. The demonstration
scenario supplies inspectable records; business-case analysis is not the aim.

Read [current live status](../LIVE_STATUS.md) before presenting. The latest
bounded native-client result does not establish universal browser rendering,
all authorization routes or production readiness. Keep that operational check
out of the main presentation; use it to choose a reliable demonstration path.

## The exact session clock

| Slide | Session clock | Subject |
| --- | --- | --- |
| 1 | 00–02 | The system we will build and operate |
| 2 | 02–04 | Deployed Fabric item inventory |
| 3 | 04–07 | Data refresh and query topology |
| 4 | 07–10 | Ingestion and connection contracts |
| 5 | 10–13 | Notebook normalization |
| 6 | 13–16 | Verification and refresh boundaries |
| 7 | 16–19 | Snowflake Copy, mirroring and shortcuts |
| 8 | 19–22 | Ontology concepts |
| 9 | 22–25 | Binding the model to actual data |
| 10 | 25–28 | Ontology lifecycle and change management |
| 11 | 28–31 | Data agent, ontology context and optional graph |
| 12 | 31–34 | Prerequisites and ownership |
| 13 | 34–38 | Deployment phases |
| 14 | 38–41 | Publish and adopt |
| 15 | 41–43 | User access and query serving |
| 16 | 43–49 | Engineering walkthrough |
| 17 | 49–54 | Ontology, publication and deployment walkthrough |
| 18 | 54–57 | Day-two operations and recovery |
| 19 | 57–60 | Client decisions and questions |

Finish each section at its boundary. Use the paper for technical depth; do not
turn the lecture into a sequence of test logs, deployment hashes or acceptance
receipts. Detailed customer questions can be parked for the last three minutes
or the follow-up discussion.

## Opening and demonstration purpose

Use this opening:

> We will trace source data into Fabric, inspect the transformation and model
> bindings, and follow the published query path. We will also show which parts
> the deployment creates and which remain the customer's responsibility.

Give the demonstration-data disclosure once: Jira/CRM records are simulated,
GitHub activity is generated, and Snowflake contains synthetic scenario data.
Keep source labels visible where appropriate. Do not spend a slide interpreting
customer health, revenue, release readiness or issue chronology.

The demo's technical questions are: where did the rows land, which code shaped
them, which contract validates them, how does the ontology bind to them, what
version is published, and how does the consumer reach it? One familiar sample
account and issue can connect the screens without becoming the story.

## Preparation outside the client hour

Assign a presenter and an operator if possible. One person can do both after
rehearsing the window transitions. The operator keeps environment details and
source values in a private session card; the portable runbook contains neither.

Record privately the intended workspace/capacity, configured item names,
published agent, native MCP connector and approved ordinary question. Include
the source projections needed for that question, the latest completed refresh,
model/publication baseline, relevant schema contracts, and a dated fallback.
Do not paste an answer key, expected numbers, join instructions or credentials
into the fresh client chat.

Prepare in this order:

1. **Resolve the environment.** Confirm active capacity, the intended workspace,
   expected items, source connections and the published data-agent selections.
   Separate application health from downstream Fabric readiness.
2. **Complete refresh work in advance.** If refresh is needed, submit the reviewed
   job once, wait for its terminal state and run the prescribed source/target
   checks. Do not manufacture freshness from a green activity icon alone.
3. **Freeze the displayed configuration.** Retain the intended source/model/runtime
   version privately. A changed source contract, binding or image requires a new
   rehearsal of the affected path.
4. **Prepare narrow source views.** Use schemas, keys, source timestamps and a few
   approved rows or aggregates. Restrict the projection to the chosen example;
   do not open unrelated customers or full source exports.
5. **Rehearse the native consumer.** Use the approved ordinary question in a fresh
   native Claude chat. Confirm the intended connector is invoked and the final
   evidence cards display. Use the existing rehearsed prompt from the session
   card; changing its wording requires another rehearsal.
6. **Prepare the read-only deployment view.** Show placeholder specification
   fields, the staged command names and resource ownership. Exclude populated
   variables, state, saved plans with sensitive values and credential handoffs.
7. **Arrange a clearly dated fallback.** Prepare approved screenshots of the
   pipeline, notebook, model and completed native result. Label them as saved
   examples if used. They do not replace an uncompleted live request.
8. **Check display and time.** Preload tabs, enlarge text, close notifications,
   verify the Mac remains unlocked and rehearse the full eleven-minute route.

Use [client deployment](../client-deployment.md) for actual bootstrap/refresh/
publication commands and [cloud operations](../cloud-operations.md) for serving
checks. Source grants, consent, credential rotation, policy tests, infrastructure
changes and fault injection belong outside the client demonstration.

## Preloaded screens in presentation order

Keep these tabs/windows ready. The labels below describe item roles; use the
actual configured names from the private session card.

| Order | Screen | What must already be open |
| --- | --- | --- |
| A | Native Claude | Fresh chat with the intended Company Brain connector; approved question ready |
| B | Fabric workspace | Item list filtered to the reference deployment |
| C | Combined refresh pipeline | Designer showing Copy/normalization dependencies; recent completed run in a second tab |
| D | Eventhouse / KQL queryset | Narrow prepared query showing staging versus latest-per-key projection |
| E | Normalization notebook | Code sections for target guard, key/schema normalization and Delta write/readback; saved completed-run view |
| F | Engineering lakehouse | A relevant table's schema and approved narrow projection; prepared snapshot/version context |
| G | Snowflake landing lakehouse | A representative landing table's schema and source mapping |
| H | Ontology | Entity/key/property binding and one relationship, with the backing table reference |
| I | Published data agent | Selected data sources/tables and ontology context; publication state visible |
| J | Repository/editor | Sanitized deployment specification, staged workflow and Terraform ownership map |

The optional materialized-graph experience is not a required demo screen.
This repository does not demonstrate graph materialization or its refresh.
If a Fabric authoring view cannot be opened, show the matching versioned TMDL
source and explicitly call it a definition view, not live authoring verification.

## 43:00–49:00 — Engineering walkthrough

| Session clock | Screen and exact action | Explain | Exit condition |
| --- | --- | --- | --- |
| 43:00–43:20 | A: submit the approved ordinary question once in native Claude | This starts the consumer path; it does not run the ingestion pipeline | Tool activity begins; leave the same query running |
| 43:20–44:00 | B: show the filtered Fabric workspace | Point out staging, two lakehouses, pipelines, notebook, ontology and agent by responsibility | Audience can place each item on the architecture |
| 44:00–45:00 | C: open the combined refresh designer, then its completed-run view | Jira precedes generated engineering work; required copies precede normalization. These are inlined activities, not child-pipeline invocations | Dependencies and the distinction between execution and verification are visible |
| 45:00–46:00 | D: show or execute the prepared narrow read-only KQL query | Raw staging can contain repeated snapshots; the transformation takes the latest source update per stable key | Show field names, source timestamps and a compact projection, not business interpretation |
| 46:00–47:30 | E: scroll through the three bookmarked notebook regions | Target guard; exact-key transformations and explicit schema; Delta overwrite and readback. Fabric runs the code | Each region is tied to its input and output |
| 47:30–49:00 | F then G: show the engineering and Snowflake landing table schemas | The outputs are typed Delta tables in separate lakehouse boundaries; source refresh and Delta snapshot are distinct clocks | Locate the key and type needed by the upcoming ontology binding |

Do not press pipeline Run, publish a notebook, edit a connection or write a table.
The completed pipeline/notebook screens show a recorded execution, not one
started during this presentation. An existing prepared query result must also
be labeled as such if it is not rerun.

For the KQL view, reuse the exact reviewed latest-per-key projection from the
normalization source. Explain source-update time as source-update time, not an
invented ingestion or closure timestamp. The code and schema demonstrate the
contract without requiring the customer to care about the sample records.

## 49:00–54:00 — Ontology, publication and deployment walkthrough

| Session clock | Screen and exact action | Explain | Exit condition |
| --- | --- | --- | --- |
| 49:00–50:30 | H: select one entity, its key property and one relationship; locate the backing column | Semantic identity, property mapping and relationship keys bind to actual tables. A visual relationship diagram is not proof of a materialized graph | The audience can trace one property from model to table |
| 50:30–51:30 | I: show the published data agent's sources/table selection and ontology context | Draft, published binding and context refresh are distinct. The agent queries underlying sources under user permissions | The actual consumer source selection is visible |
| 51:30–52:30 | J: show the sanitized deployment sequence and ownership map | Inventory/plan, create, seed, refresh, verify, publish, adopt, bind. Terraform metadata ownership differs from REST definition publication | Customer-owned prerequisites and deployed items are distinguishable |
| 52:30–54:00 | A: return to the original native chat and inspect its completed evidence card | One submission plus polling; literal source field labels remain separate from generated explanation. Show the returned source attachments | A bounded native query/result path is visible, or the fallback is explicitly declared |

The repository screen should contain ordinary source files or placeholder
examples only. Do not open a populated environment configuration, credential
file, Terraform state or a private answer record. Explain the exact generated
agent tool name as part of the binding; do not copy an identifier from a different
workspace merely because its display name looks similar.

At the final native view, inspect the completed state and the returned field
labels. A few checked values are enough to explain transport and binding. Do
not turn the ending into an analyst's assessment of the example customer's risk.
Generated prose remains separate from literal fields. The current reference's
accessibility capture bounds and separate browser-host limitation mean the
presentation must not claim every CSV cell or every client has been verified.

## 54:00–57:00 — Connect the demo to day-two ownership

Return to the operating slide. Use three practical situations:

- **Refresh or schema failure:** inspect the existing activity/job, check the
  source connection and contract, then refresh and verify deliberately. Do not
  publish an incomplete result or silently loosen types and keys.
- **Query interruption:** poll the original job, distinguish running from failed
  or expired, and avoid duplicate submission. Worker state and temporary result
  retention are separate from lakehouse data.
- **Deployment change:** retain the compatible previous image/configuration,
  review the plan, apply deliberately and check the consumer path. An image
  rollback does not reverse a source write or schema change.

Assign named owners for capacity, source refresh, models/publication, credentials,
serving health, incident response and cost. The current alert configuration is
portal-only; it is not a paging service. State protection and credential rotation
need an operational procedure. Atomic journals help resume known local progress;
ambiguous remote creation still requires reconciliation.

## 57:00–60:00 — Client decisions and questions

Use the final discussion to identify source connectivity, freshness targets,
incremental versus full-refresh needs, stable key/schema ownership, entity/graph
requirements, permitted consumers and operating responsibility. Keep cost and
preview eligibility questions grounded in the customer's selected region,
capacity and agreements rather than quoting an unsupported generic price.

The next outcome is a scoped engineering plan: which existing services and
connections the client supplies, which items this workflow will create, and
which contracts/bindings need adaptation. This discussion is not approval to
create new identities, broaden permissions or publish a production service.

## Failure handling within the eleven-minute demonstration

Use a maximum of one minute for a read-only navigation or display problem;
recover that minute by shortening the repository explanation, not by removing
the final operating discussion. Do not spend the session debugging an
unrehearsed browser, renewing credentials or changing policy.

| Condition | Presenter action |
| --- | --- |
| Consumer request is still running at 52:30 | Keep the existing query; show the prepared pipeline/model explanation and state that this execution has not completed |
| Native evidence card does not render | Do not infer missing source data. Show a dated saved native example and label it as a fallback; no universal host claim |
| Fabric authoring screen is unavailable | Use the matching source-controlled definition; distinguish source explanation from a live portal observation |
| Source schema/binding differs from the prepared baseline | Stop claiming that the shown consumer matches the baseline; explain the contract boundary and use the dated prepared view |
| Ontology MCP route fails | State that native ontology initialization remains unresolved; its exact authorization cause is unconfirmed. Preserve the failure and use only the separately rehearsed table-backed agent path, without calling it native ontology/graph execution. No new grants or silent fallback; see the [dated investigation](../../evidence/2026-11-07/ontology-route-investigation/README.md) |
| Credential or source permission fails | Stop the affected live step. No ad hoc grants, secret display or administrative bypass |

A fallback is useful technical explanation, not a successful fresh execution.
Never present a saved answer as live. Do not supply corrective answer content
to make the demo appear successful. Record the actual outcome privately after
the session, including any retries or host differences.

## After the session

Retain the agreed client requirements and unresolved engineering questions.
Keep approved evidence and operational notes in their private destination;
share only the intended presentation material. Close unnecessary display tabs
and remove temporary local credential material through the documented process.
Do not suspend a shared Fabric capacity as presentation cleanup, delete data,
remove adopted resources or destroy the serving environment.

The [deployment guide](../client-deployment.md), [operations guide](../cloud-operations.md)
and [release criteria](../RELEASING.md) remain the authoritative procedures.
This runbook explains the demonstration; it does not replace those controls or
claim that the complete client release is finished.
