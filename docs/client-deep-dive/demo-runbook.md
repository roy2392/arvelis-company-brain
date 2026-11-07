# Company Brain: client-demo operator runbook

**Audience:** presenter and demo operator. **Session:** 60 minutes, including an
18-minute live demonstration. **Prepared:** 7 November 2026.

This runbook is an executable presentation plan, not evidence that a rehearsal
has passed. At authoring, the combined data-agent route has dated successful
evidence, while delegated ontology execution and several access checks remain
unfinished. The complete client handoff remains subject to the
[release requirements](../RELEASING.md#verification-before-tagging). Record a
fresh rehearsal against the intended environment before labeling the demo ready.

## 1. The promise to the audience

Show how one ordinary customer-impact question becomes an answer backed by
engineering and commercial evidence. Then trace that answer through Fabric,
the authenticated Azure service, and the deployment records. Explain both the
result and its limits.

Use this opening:

> We will follow one customer question from the source records to the answer.
> This demonstration uses simulated business records. The GitHub activity and
> Snowflake planning figures are generated examples, and we will identify them
> explicitly. A cited result can still be incomplete or wrong, so we will check
> its source records before drawing a conclusion.

The sample profile reads Jira through a real integration, but those enterprise
records are simulated. Its GitHub rows are generated from Jira; there is no live
GitHub connector in this profile. Its CRM account and support-case inputs are
dated snapshots. Its six Snowflake tables contain synthetic scenarios copied
into OneLake. Calling a cloud tool live does not make these source records live
production facts.

## 2. Where the demonstration fits in the hour

| Session time | Minutes | Presenter purpose |
| --- | ---: | --- |
| 00–05 | 5 | State the customer decision and explain the demonstration data |
| 05–15 | 10 | Explain ingestion, normalization, OneLake tables, and relationships |
| 15–25 | 10 | Trace sign-in, the remote MCP service, delegated access, and result polling |
| 25–43 | 18 | Run the live sequence below and inspect its evidence |
| 43–52 | 9 | Explain Terraform ownership, deployment verification, and operations |
| 52–60 | 8 | Answer technical questions and identify client adoption decisions |

The [presenter paper](presenter-paper.md) supplies the longer explanation.
The live sequence demonstrates an already deployed system. Provisioning,
ingestion, consent changes, credential rotation, and fault injection belong in
the preparation window, rather than the eighteen-minute client demonstration.

Assign a presenter and an operator when possible. The presenter keeps the
business narrative and timing. The operator watches the existing query,
captures private evidence, and checks source records. One person can do both,
but must rehearse the window transitions and evidence capture.

## 3. Prepare one private session card

Create a private session card for the actual engagement. The portable runbook
intentionally supplies no customer records, account identifiers, tenant IDs,
credentials, or environment-specific addresses.

| Field | What the operator records before rehearsal |
| --- | --- |
| Session identity | Date, audience, presenter, operator, and approved demonstration scope |
| Environment | Intended tenant, workspace, capacity, cloud endpoint, and published agent |
| Deployed version | Repository commit, immutable image digest, and ready serving revision |
| Scenario | One approved customer and Jira issue with verified links across the three evidence families |
| Source baseline | Refresh time, relevant source observation dates, verification receipts, and input versions |
| Independent answer key | Actual identifiers, statuses, linked PR/commits, contract grain, renewal, dated health, and release evidence |
| Safe display set | Approved tabs and source projections containing only the scenario's necessary fields |
| Fallback | Approved, dated recording or saved answer; its source version and known limitations |
| Recovery | Named operator, incident contact, and the last verified compatible image/configuration |
| Evidence destination | Approved private directory or evidence store, separate from the client package |

Choose the scenario from verified sources. A plausible customer name or issue
number is insufficient. Confirm the account-to-case-to-Jira link, the exact
Jira-to-PR/commit references, and the account-to-contract/health references.
Keep the answer key out of the fresh Claude chat. It is for the independent
reviewer, not prompt guidance.

## 4. Preparation: the day before

1. **Review readiness and audience scope.** Read the current release decision
   and unresolved findings. Confirm that the selected data and any screenshots
   are approved for this audience. The curated implementation archive excludes
   historical source records, raw answers, and screenshots.
2. **Freeze the presentation baseline.** Record the reviewed source commit,
   image digest, Fabric bindings, agent publication, and current revision.
   Identify any later change that requires a new rehearsal. Avoid unrelated
   deployment or data changes during the final rehearsal window.
3. **Check the real dependencies.** Verify capacity is active, the expected
   workspace and items exist, source connections work, credentials have not
   expired, and the published agent has the intended selections. A healthy
   Azure endpoint does not establish that Fabric queries can run.
4. **Refresh deliberately when needed.** Use the approved refresh workflow and
   its existing job receipt. Wait for terminal completion and verify the source
   contents, schemas, keys, dates, and synthetic flags. A pipeline's green status
   is not a source-fidelity check. Do not launch duplicate refreshes to resolve
   an observation delay.
5. **Review deployment ownership.** Retain reviewed no-change plans for the
   applicable Azure, Fabric, and Snowflake roots. Investigate differences before
   applying anything. Item counts must distinguish authored resources from
   service-created dependents.
6. **Complete the access gates.** Use the existing approved test identities and
   the procedures in [access validation](../access-validation.md). An offline
   mock, a malformed token, or two logins by the same user cannot substitute for
   the required live checks. Exercise denial and restoration outside the client
   session. Never broaden access to make a failed check pass.
7. **Rehearse the exact display sequence.** Start a new Claude chat, ask the
   ordinary combined question, inspect actual tool activity, and independently
   review the final answer. Run the entire eighteen-minute walkthrough with a
   timer, including navigation and explanation. Preserve failed attempts too.
8. **Prepare a dated fallback.** Capture only an approved completed example and
   its source references. Review the asset for readability, synthetic labels,
   sensitive content, and visible dates. A static architecture diagram can
   support explanation, but it does not substitute for an executed answer.

The deployment, refresh, source-verification, and publication commands live in
the [client deployment guide](../client-deployment.md). Use that guide's private
configuration and input contracts; do not copy secrets into presentation notes.

### Reuse the existing preflight tooling

From the repository root, with the existing environment and dependencies:

```sh
python scripts/deploy_remote_mcp.py --workdir .local/azure verify
```

Replace the working directory with the private deployment directory selected
for this engagement. This command reads the configured endpoint from Terraform
outputs and checks service health, storage readiness, anonymous rejection, and
OAuth resource discovery. Its result explicitly says that the business query
has not been tested. Review its output privately before sharing a screen.

The full authenticated validator has a default offline-plan mode:

```sh
python scripts/validate_remote_mcp.py \
  --public-url "https://YOUR-SERVICE/mcp" \
  --tenant-id "YOUR-TENANT-GUID" \
  --backend-client-id "YOUR-BACKEND-APP-GUID" \
  --validation-client-id "YOUR-APPROVED-NATIVE-CLIENT-GUID"
```

This command does not sign in or call the cloud unless `--execute` is supplied.
Its execution sequence queries ontology entities and rules **before** the
combined agent question. An ontology failure stops the sequence; it must remain
a failed full check. The built-in business profile is the repository's specific
reviewed reference scenario. Adapt and review the scenario and assertions for
another dataset rather than treating arbitrary placeholder substitutions as a
tested case. The fresh Claude sequence below separately exercises ordinary
client use and never waives a failed ontology or access gate.

There is no additional demo-specific deployment helper. The existing tools,
read-back evidence, and a recorded rehearsal provide the necessary controls.

## 5. Preparation: thirty minutes before the session

Use the same deployed version and source baseline that passed rehearsal. If
either changed, determine which acceptance checks must be repeated before the
session. An unchanged file on the presenter's laptop is not evidence that the
cloud environment is unchanged.

- Confirm the intended capacity is active and the reviewed serving revision is
  ready. Check service/storage readiness and the permitted client configuration.
- Confirm the latest source verification, published bindings, and observation
  dates. Record stale inputs explicitly; do not describe a manual copy as a
  continuously refreshed source.
- Finish ordinary sign-in before projection. Confirm the Company Brain cloud
  connector is connected under the intended user. Keep authentication screens,
  password managers, credentials, private state, and raw diagnostic logs off the
  projected display.
- Prepare the six views below and zoom them for readability. Close unrelated
  customer tabs and notifications. Keep the independent answer key private.
- Open the fallback asset locally and verify that it plays or renders. Keep its
  recorded date and simulated-data notice visible.
- Confirm the operator can preserve evidence and follow a pending query after
  the live segment. Preserve the original job handle; do not treat a tool-call
  timeout as proof that server execution stopped.

### The six views to have ready

| View | Show | What it establishes |
| --- | --- | --- |
| Claude | Fresh chat and the intended connected cloud tool | The actual client entry point and tool activity for this question |
| Scenario evidence | Approved source projections and, when verified in this client, the read-only returned-CSV view | The exact returned fields and the independent evidence used to check their interpretation |
| Fabric pipeline history | The intended refresh pipeline and its reviewed terminal run | When ingestion ran; source verification is a separate receipt |
| Fabric source bindings | Lakehouse tables and the published data-agent selections | Which source tables are available to the agent |
| Architecture / ontology definition | Component map and the relevant defined relationships | The configured model; a definition view alone does not prove ontology MCP execution |
| Azure service | Ready revision, immutable image, safe health/status and bounded operation metrics | The cloud hosting and request lifecycle; no bearer tokens or raw answers in logs |

## 6. The eighteen-minute live sequence

### Demo minute 00–02: establish the question and evidence boundary

Show the architecture with the three evidence families highlighted. Name the
customer decision: what the recorded engineering issue means for the customer's
commercial context, and what must be verified before claiming delivery.

Say:

> Jira supplies the recorded issue state. The generated GitHub sample supplies
> explicitly linked engineering examples. Snowflake supplies synthetic contract
> and dated health observations. Fabric holds and connects the prepared data.
> We will check whether the evidence actually proves a released fix.

Use the precise source labels from section 8. Mention the CRM snapshots as
supporting account/case context when showing that join. Do not describe them as
an additional live connector.

### Demo minute 02–04: establish the current client and service

Show the connected Company Brain tool in Claude and the current Azure service
view. Identify the ready cloud revision and the completed preflight at a useful
level; keep administrative details private. The app runs in Azure Container
Apps. Closing the developer's terminal is not its hosting mechanism.

Explain that the user signs in through Entra, the service checks the request,
and Fabric receives delegated user authority. The managed identity handles
Azure infrastructure dependencies; it does not replace the person's Fabric
permissions. Tool discovery establishes available tool names, not access to
every source or correctness of an answer.

### Demo minute 04–07: ask the ordinary combined question

Start a fresh chat with the intended Company Brain connector enabled. Use the
approved values from the session card in this prompt:

> How does Jira issue [ISSUE KEY] affect [CUSTOMER NAME]? Combine its recorded
> Jira status, related GitHub pull request and commits, and Snowflake ARR,
> renewal date, and latest dated health score in one answer. Does the available
> evidence establish that a fix was released? Cite the source record identifiers
> and clearly distinguish simulated data.

Do not include expected statuses, amounts, dates, join instructions, a sample
answer, or corrective hints. The placeholder prompt is a template, not a claim
that any arbitrary issue/customer pair has a supported join.

Expand the actual tool activity enough to show that a cloud query was submitted
and its result retrieved. A pending job is not an answer. During the wait,
explain that the client receives a job handle and polls while the server performs
the Fabric query. Preserve the same handle; do not submit the question again
because a single tool-call wait ended.

The previously reviewed example's roughly one-minute response was one observed
run, not a latency promise. If there is no completed answer by demo minute 07,
move into the prepared component explanation while the operator follows the
same query. If the live-answer segment cannot complete within its allotted
time, use the explicitly labeled fallback in section 9 and record the live
attempt's actual outcome.

### Demo minute 07–11: inspect the answer against its records

Show the final answer beside approved source projections. If the deployed view
has been rehearsed in this client, open a returned CSV record and compare its
literal field names and values with the independent source. Check the
attachment name, observation date, source version, and deployment-profile
notice. Follow the exact identifiers and criteria in section 7. Review the
returned explanation and Claude's accompanying prose separately.

The preview shows at most 20 records per CSV; inspect the exact returned text
for the rest, within the view limit. Malformed or oversized content falls back
to the unchanged original tool result. Blank fields do not establish absence,
and update timestamps do not establish closure or release. The view invokes no
tools or source fetches and grants no additional access. Its demonstration
notice is configured by deployment profile; it does not infer provenance from
the rows. Before presenting, verify this view in the target client and consult
[current live status](../LIVE_STATUS.md).

Separate support-case status from Jira status. Explain that a generated commit
is an example record, and that its existence does not establish a merged PR,
deployment, or release. An absent release record means the available evidence
does not establish release; it does not prove that no release happened.

If the answer is wrong or mislabels a source, record that as a failed first
answer. A transparent correction may be educational, but it cannot turn this
attempt into a successful unguided rehearsal. Preserve both versions and repeat
the ordinary-question test after a reviewed fix.

### Demo minute 11–14: trace the answer into Fabric

Show the relevant source tables and published data-agent selections. Trace the
customer-to-case-to-issue link, the issue-to-PR/commit link, and the customer-to-
contract/health link using the actual identifiers from the approved scenario.
Show the last completed refresh and its separate verification receipt.

Explain that normalization preserves types, keys, and provenance. In this
implementation, Snowflake Copy activities materialize the six source tables
into the landing lakehouse. Mirroring, direct Iceberg shortcuts, and Project
Osmos are separate designs discussed in the
[integration comparison](../data-integration-options.md); they are not running
in this workflow.

Show the ontology's relationship definition as configuration when useful. Only
show an ontology MCP call as a working live capability after that route has
passed its own current acceptance check. Success through the data-agent route
does not establish ontology-endpoint success.

### Demo minute 14–16: show why the request remains controlled

Return to the architecture and the safe Azure service view. Trace the user
token validation, delegated Fabric exchange, private result store, and result
polling. Show bounded success/failure timing or counters rather than raw request
bodies, account identifiers, token claims, or business answers.

Explain the two separate access questions: may this client call the API, and may
this user read this Fabric data? Explain that saved answers belong to their
authenticated owner. Present dated negative-test evidence only for checks that
actually passed. A mocked owner check or one-user demo does not prove live
two-user separation.

### Demo minute 16–18: state what was proved and transition

Use this closing, filling in only observed facts:

> This run submitted one ordinary question through the cloud connection and
> checked the returned facts against the selected source records. It used the
> stated source dates and demonstration labels. Its release conclusion is
> limited to the available evidence. The broader deployment and access checks
> have their own acceptance records.

If a fallback was used, replace “this run” with the recording's actual date and
state that today's live attempt did not complete as demonstrated. Transition to
the nine-minute Terraform and operations discussion. Keep detailed incident
diagnosis outside the client's timed walkthrough.

## 7. Observable rehearsal success criteria

Complete every row against the same scenario and deployed version. Record
“not established” when the evidence cannot support a check. Do not calculate
correctness from keyword coverage or the presence of citations alone.

| Check | Required observation |
| --- | --- |
| Ordinary invocation | A fresh chat uses the natural question without expected values, join coaching, or a supplied answer |
| Actual execution | Visible client tool activity and bounded service evidence show the current query reached a terminal completed result |
| Exact customer and issue | Returned identities match the approved scenario; no name-only or guessed cross-source join |
| Jira state | The recorded status and source date match Jira; support-case status is not substituted |
| GitHub links | PR and commit identities match the exact issue references and source rows; generated activity remains explicitly synthetic |
| Contract grain | ARR and renewal match the correct contract/account record; joins do not multiply ARR across issues or commits |
| Dated health | The selected observation is the latest applicable observation in the verified source; the date accompanies the score |
| Source distinctions | Simulated Jira/CRM snapshots, generated GitHub activity, and the synthetic Snowflake scenario retain their own labels |
| Release conclusion | The answer uses actual release evidence or clearly states that the supplied evidence does not establish release |
| Presentation integrity | Captions, returned resource filenames, downloaded artifacts, and screen labels preserve provenance and do not suggest a real production release |
| Timed delivery | The operator performs all eighteen minutes of the sequence, including evidence inspection and window transitions, within the booked slot |
| Client handoff | The complete release gate record is current; any missing check still prevents declaring the full solution ready |

A result may be technically returned yet fail business review. A good-looking
artifact may also contain misleading labels. Inspect both the tool response and
the final rendered answer, and open any generated download before accepting it.

## 8. Source labels to use consistently

| Evidence family | Presenter wording | What it cannot establish |
| --- | --- | --- |
| Jira | “Recorded Jira state from the simulated enterprise dataset, as of the shown source date” | Today's production issue state without a current source check |
| CRM account and support case | “Dated demonstration snapshots used for account and case context” | A live CRM integration or a current customer-impact assertion |
| GitHub sample | “Generated GitHub demonstration records linked to the Jira issue” | Observed engineering work, a real PR merge, or a deployed fix |
| Snowflake sample | “Synthetic commercial and planning records copied into Fabric” | Actual revenue, a validated churn probability, or continuously refreshed values |
| Health observation | “Authored illustrative score on the shown observation date” | A model prediction or a claim that the customer has this health today |
| Ontology definition | “Configured entities, relationships, and interpretation rules” | Successful live ontology MCP execution by itself |

Keep a Snowflake scenario identifier attached to Snowflake records only. Do not
extend that label to generated GitHub records unless their actual source
metadata establishes the same identifier. Preserve every source's own
generation and observation timestamps.

## 9. Failure handling and the recorded fallback

| Observation | Operator action | What to say |
| --- | --- | --- |
| Sign-in expired or client disconnected | Stop projection of authentication UI; complete normal sign-in privately; retry only after the failure is understood | “The client needs to sign in again before it can call the service.” |
| Public health or storage readiness fails | Follow the operator runbook; retain the failed check; avoid repeated business submissions | “The cloud service is not ready for a live query. I will show the dated rehearsal and explain the failure separately.” |
| Azure health passes but Fabric fails | Check capacity, publication, bindings, and the actual upstream failure; preserve the existing query's terminal result | “Service health and business-query health are separate checks.” |
| Query remains pending | Follow the same job; continue the component explanation; use the dated fallback when the slot expires | “The current query is still pending. This next example is from the recorded rehearsal.” |
| Ontology initialization returns 401 | Preserve the failure and existing diagnostic context; use the approved investigation route outside the session | “This ontology execution route has not passed authorization. Its definition view is configuration evidence only.” |
| Answer contains a wrong field, guessed relationship, or missing label | Preserve the first answer; mark business review failed; correct transparently if useful; repeat acceptance after a fix | “This field does not match the source, so we cannot accept this answer as correct.” |
| Source and verification dates do not agree | Stop claims of source fidelity; refresh and verify in an approved preparation window | “These records are from different baselines, so this comparison is not valid yet.” |
| Another user can retrieve the owner's answer or query data without rights | Stop the demonstration, preserve private evidence, restrict use through the established incident process | “The required access boundary has not passed. Client release is on hold.” |

The fallback must begin with a visible label such as:

> **RECORDED DEMONSTRATION — captured [DATE AND TIME ZONE].** This is an earlier
> completed run using simulated data, source snapshot [VERSION/DATE], and service
> version [REVIEWED VERSION]. It is not today's live query.

Keep the label visible during playback or while displaying a saved answer.
Do not edit a recording to make a failed first attempt appear successful.
Retain the unedited authorized original privately and record any permitted
presentation edits. A recording maintains the explanatory sequence; it does
not satisfy an unfinished live acceptance gate or change the release decision.

## 10. Reset and recovery after rehearsal

1. Follow each submitted query to a terminal outcome where possible and retain
   the actual result. Do not delete a journal or active job handle to force a
   new run.
2. Save needed evidence before its configured retention expires. Do not assume
   that reopening yesterday's chat retrieves a still-existing server-side job.
3. Start a clean Claude chat for the next unguided test. Keep the connection and
   intended user explicit, and keep the independent expected answer private.
4. Check that any approved test-only policy change has been restored. A stopped
   test runner is not proof of restoration. Verify actual cloud configuration,
   serving revision, and the appropriate no-change plan.
5. Use the reviewed previous immutable image and compatible configuration when
   a rollback is required. A code rollback does not reverse source writes,
   schema changes, grants, or credentials. Follow the
   [cloud operator guide](../cloud-operations.md).
6. Leave shared capacity in its approved operating state. Do not pause it,
   rotate credentials, or remove resources as an informal demo reset.

## 11. Evidence packet and final sign-off

Retain the session card, source verification, exact prompt, private raw answer,
independent review, actual query timing and tool activity, safe runtime state,
and the rehearsal recording or screenshots in the approved private store.
Preserve the first attempt and every material correction. Public or client
handoff records contain reviewed assertions, dates, version references, and
hashes; they exclude credentials, Terraform state, raw customer records, and
unapproved screenshots.

Use this sign-off table for each rehearsal. The fields are intentionally blank;
writing this runbook did not execute the checks.

| Item | Recorded result |
| --- | --- |
| Rehearsal date and time zone | To be recorded |
| Presenter / operator / independent reviewer | To be recorded |
| Approved scenario and audience scope | To be recorded privately |
| Source commit / image / ready revision | To be recorded |
| Source refresh and verification baseline | To be recorded |
| Fresh ordinary question and completed result | To be recorded |
| Independent business and provenance review | To be recorded |
| Returned filenames and rendered/downloaded artifacts checked | To be recorded |
| Full eighteen-minute sequence elapsed time | To be recorded |
| Live / recorded-fallback mode used | To be recorded |
| Ontology and all required access gates | To be recorded; unfinished checks keep release on hold |
| No-change infrastructure checks and recovery state | To be recorded |
| Outstanding findings and their owners | To be recorded |
| Final demo and client-handoff decision | To be recorded after all applicable gates pass |

## 12. Remaining execution work at authoring

The operator must still close the known ontology authorization failure and the
unfinished access gates, then perform a fresh combined-answer rehearsal on the
current intended revision. The old successful answer and later restored-service
check are separate observations; they do not form a new live rehearsal.

Next, independently verify that answer's current source facts and labels, inspect
any rendered or downloaded artifacts, run the complete timed walkthrough, and
prepare an audience-approved dated fallback. Review the final packaged commands,
links, documentation, and release evidence against the exact deliverable version.
Only then fill in the sign-off and declare the full client session ready.
