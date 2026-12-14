# Live integration status

## Nuvei renewal pilot · 14 December 2026

In the Arvelis workspace the **draft** Fabric data agent returned two verified
synthetic renewal answers. Both cited the pilot ontology and ran Lakehouse SQL.
The sales graph returned `GraphNotQueryable`. The engineering graph and its
published agent have separate evidence. See the [pilot verification steps and
metadata gaps](nuvei-stage8/architecture.md). Production approval is open.

## Engineering deployment history

Recorded on **7 November 2026**. The cloud deployment and isolated validation
environment below are separate from the original **Fabric Team Brain - Roey**
demonstration. These are dated observations, not continuous availability or
production-readiness guarantees.

### Engineering status — 7 November 2026, 19:35 UTC

**Consumer path: Claude → Claude bridge → Fabric IQ MCP endpoints.** The Azure
remote MCP service was retired on request: resource group
`rg-arvelis-brain-prod-westus` (Container App, registry, Key Vault, storage,
Log Analytics, alerts, identities) was deleted, and its code, Terraform and
tests were removed from the repository. Everything below this section that
mentions revisions, Container Apps, OBO or Key Vault is a historical record of
that retired route.

| Check | Result |
| --- | --- |
| Single-Lakehouse cutover | Ontology and combined refresh rebound; agent published with one datasource and 17 schema-qualified tables. The publish step's strict readback differed only in the new `publish_info` description; with that accounted for, the live agent matched the selected draft, `deploy.verify` passed and the drift guard passed (`consumer-bindings-verified`, 19:21:27 UTC) |
| Data-agent MCP, direct | Combined top-three renewal-risk question completed in 69 s with Snowflake ARR/renewal/signal, Jira status, feature and support case per account, a CSV resource and the synthetic-data notice |
| Data-agent MCP via the Claude bridge | Stdio bridge run exactly as Claude Desktop starts it: combined renewal question completed in 61 s (17 accounts) |
| Ontology MCP | With the user's own token, `initialize`, `tools/list` and `list_ontology_entities` (15 entities, 8 s) succeed. The earlier HTTP 401 was on the retired OBO route. `ask_ontology` now returns an empty response body and does not complete |
| Claude Desktop | Both connectors point at the client-reference workspace through a private `ARVELIS_CONFIG`; takes effect after a full restart of Claude Desktop |
| Legacy items | The landing Lakehouse and three standalone pipelines remain pending retirement review |

Record: [Fabric IQ MCP end-to-end check](../evidence/2026-11-07/fabric-iq-mcp-e2e/README.md).

## Historical observations (retired Azure remote MCP route)

**7 November 2026 investigation:** [Ontology MCP authorization findings](../evidence/2026-11-07/ontology-route-investigation/README.md)
record current consent/endpoint checks, historical controls and fresh 17:42 UTC
failures; no fix or permission expansion was established. The separate
[technical rehearsal](../evidence/2026-11-07/fabric-technical-rehearsal/README.md)
did not pass overall; its combined-agent execution, answer review and browser
display outcomes remain distinct from the ontology failure.

## 7 November current cloud status

At **16:43:20 UTC**, revision `0000017` was the sole healthy serving revision,
with one replica and earlier revisions inactive at zero replicas. It uses source
`180535dfeae8c2e7315f531723aaede0c710b010` and image digest
`sha256:732780adde35554e2cccf97cc5bbf6ca4eba065903c4ff655212eb6dc99a6751`.
The independently reviewed update changed only the image. Identity, client
policy, audience/scopes, secret references, network, scaling and both disabled
ontology diagnostics were preserved. Service/storage checks passed; anonymous
MCP returned 401 and OAuth metadata matched. The **16:44:28 UTC** Terraform plan
had zero resource changes, output changes and drift after synchronizing only
the computed revision output from 16 to 17.

The exact-source [CI run](https://github.com/roy2392/arvelis-company-brain/actions/runs/42391829982)
passed both jobs. The source passes **375 Python and 19 Node tests**, including
owner-counter cleanup and atomic Fabric checkpoint recovery. Fault injection
and fake-API resume tests cover already journaled resources; no live cloud
crash was induced, and unknown remote-write outcomes still need reconciliation.
The 182-file curated implementation payload passed source/hash/license/link
checks and **70 extracted Python plus 19 Node tests**. It remains a review
artifact, separate from the presenter materials and any release.

Fresh read-only projections from **13 landed OneLake tables** completed at
**16:35:42 UTC**, without a refresh, new sign-in or local-data fallback. These
recorded Delta snapshots supplied the comparison facts. They do not constitute
a fresh direct Snowflake comparison, a complete 17-table ingestion audit or a
cross-service transactional snapshot.

A fresh **native Claude Desktop** question used five result polls: four pending
cards and one completed evidence view. No corrective prompt, host Retry or
artifact Refresh was used, and no native host-display error was observed.
Independent review matched **62 fact, schema, context and status comparisons**
after documented display-format normalization, with no material discrepancy.
The chat and generated artifact passed within that snapshot scope. The chat
called unavailable assignee information “empty”; the artifact correctly treated
it as unavailable, and neither claimed the issue was unassigned.

The completed native view showed **two CSV cards and 40 exact visible field
labels**. Checked values included 11 contract fields and nine account attributes.
This is visible-preview fidelity, not a check of every CSV cell: accessibility
capture clipped individual text nodes at 500 characters. A separate Edge readback
of the saved chat showed two host errors that remained after one host Retry;
it submitted no new question. Cross-client reliability is not established.
Runtime logs show a successful agent result and a completed job in **79.667
seconds**; attribution uses the revision/time window, not a logged query ID.

**This E2E case passed within the stated native-client and source-snapshot
bounds; release acceptance remains incomplete.** Delegated ontology still has
its unresolved 401 outcome, a second user has not been supplied, and remaining
independent token-boundary checks are open. Full CSV-cell verification and
browser-host rendering remain separate limitations. See the
[sanitized cleanup/recovery record](../evidence/2026-11-07/cleanup-recovery-e2e/README.md).
Earlier failures, guided corrections and source-read failures remain dated
history below; the new pass does not erase them or guarantee future answers.

## Earlier 7 November revision 16 rehearsal

At **15:48:22 UTC**, revision `arvelis-brain-mcp--0000016` was the sole healthy
serving revision. It uses source
`2e26406775850c676eba0e2ee0e62edaff69c613` and image digest
`sha256:e1b0f61b55a5941c74bf7059c89dfd7e66a4554b2390f527df98aa9eab66dd9a`.
Independent plan review found only an application-image change; identity,
client policy, scopes, secret references, network settings and both disabled
ontology diagnostics were preserved. Service/storage health passed and
anonymous MCP returned 401. After computed-revision-output synchronization,
the **15:49:53 UTC** plan showed zero resource changes, output changes or drift.
The exact-source [CI run](https://github.com/roy2392/arvelis-company-brain/actions/runs/42387457071)
passed both jobs. Its Python validation accounts for 359 tests: the retained
358-test full suite plus the added container-boundary check.

This revision adds a read-only MCP Apps evidence view intended to show literal
returned CSV fields separately from generated explanation. It adds no source
queries, permissions or actions. In a fresh Claude web rehearsal, the host
showed four initial app-display errors. Host Retry recovered the final card,
including the deployment-profile demonstration notice and labeled generated
explanation, but all visible CSV evidence remained plain text: zero source
resource cards or tables were observed. This is not a passing field-view test.
The separate generated artifact recovered through its own Refresh control.
No corrective prompt or answer edit was supplied.

Independent review separates the three surfaces. The **main chat passed bounded
semantic review** against selected retained records and schemas. The
**generated artifact needs revision** because it claims an exclusive recorded
connection without restricting that claim to the returned relationship type
and evidence; a separate authored planning relationship exists. The
**MCP Apps field view remains incomplete**. Selected retained rows and source
schemas support this review; no fresh full OneLake audit or complete raw host
notification inspection was established. Neither the bounded chat result nor
the visible plain text closes source freshness or general answer acceptance.

Local cleanup, atomic-checkpoint and metadata-fallback corrections pass
**375 Python tests and 19 Node tests**. It is work in progress and **is not deployed**; it does not change the
revision-16 observation. Native Mac access is restored, but fresh native
authentication has not yet completed. The earlier CLI source-operator mismatch
and failed source reread remain unresolved. Delegated ontology initialization
still returns 401; distinct-user validation, remaining independent token-boundary
cases and final delivery gates remain open. No new authentication or source
freshness acceptance is established by this rehearsal.

See the [sanitized revision-16 record](../evidence/2026-11-07/cloud-evidence-view/README.md)
for separate outcomes and limitations. The [one-hour presenter materials](client-deep-dive/README.md)
include a reviewed 19-page paper, editable document/PDF, timed demo runbook and
15-slide source. They explain the new view and retain the live verification
gate; their preparation does not establish a completed client release.

## Earlier 7 November revision 15 rehearsal

At **14:49:58 UTC**, ready revision `arvelis-brain-mcp--0000015` was the sole
serving revision, healthy with the previous revisions at zero replicas. It uses
source `6996877401d4f9d580fd3729de8161090985eab3` and image digest
`sha256:59cdb9a19fec49e68513a32f8b70d36cb224997d9ec82464b7dd3aa63caed447`.
The independently reviewed Terraform update changed only the application image.
Original identities, client policy, scopes, secret references, network settings
and both disabled ontology diagnostics were preserved. Service/storage health
passed and anonymous MCP returned 401. After synchronizing only the computed
revision output, the final plan had no resource changes, output changes or drift.

This update strengthens evidence interpretation and demonstration labels in
both Fabric-agent requests and client-facing instructions/results. Its exact
commit passed **334 Python tests** and both CI jobs. The original user question
is preserved verbatim; these instructions do not guarantee model compliance.
Claude's web connector tools were refreshed and a fresh ordinary-question
rehearsal completed. The first query returned an upstream failure; Claude
automatically split it into two smaller queries, both of which returned evidence.
The revision-15 log window contains one Fabric tool HTTP 500 failure after
101.906 seconds and two successful completions after 29.181 and 23.137 seconds.
Logs omit query identifiers, so their association with the visible requests is
temporal inference. No corrective guidance was supplied in the chat.

The final chat and rendered artifact still failed semantic review: the page
called a case update a closure, inferred later inactivity from dated records,
and used unqualified impact wording. Explicit Era/generated/synthetic labels,
unavailable assignee handling and the seeded-health caveat improved. The page
initially stalled; its own Refresh control recovered the preview without
changing the answer. Native Desktop remained inaccessible while the Mac was
locked. Current business-answer acceptance remains open.

The preceding revision-13 and revision-14 rehearsals both returned answers but
failed independent semantic review. The latter improved release uncertainty,
currency and timestamp meaning, but still inferred unassigned work from a
missing field, omitted Era simulation labels, and made unsupported health/trend
and comparative-risk claims. Earlier bounded positive reviews remain historical;
they do not override these failures. See the [answer-policy evidence](../evidence/2026-11-07/cloud-answer-policy/README.md).

A fresh OneLake source reread returned no rows or schemas. The capacity was
Active, and direct metadata requests returned 403. A subsequent token-context
check found the expected tenant but a different user from the established source
operator. Only the current user was selectable in the CLI account list. This
identifies session-principal drift; it does not establish the exact reason for
the 403 or any current business fact. No grants or account settings were changed.

A single native validation sign-in retry selected the established operator but
waited for user passkey verification. Its 300-second callback expired without a
token or positive control. No Entra error code was returned; this is not evidence
of another application-disabled error. Zero credential reads and app-token
requests occurred, and no audience-policy change was applied. The new absent-scope
helper remains prepared but unexecuted; it also requires the existing credential
handoff, which was not present at the known creation-time path. No replacement
credential or new secret export was attempted.

The [one-hour client preparation materials](client-deep-dive/README.md) are
available, including the component paper, document/PDF, timed runbook and slide
source. They retain the open acceptance gates. Delegated ontology, independent
token cases and distinct-user validation still prevent a completed release.

## Earlier 7 November cloud baseline

Ready revision `arvelis-brain-mcp--0000013` uses source
`bfa12998b1934263d57c501b80b467b500833217` and image digest
`sha256:b32998e117547d1e9a33f13bd8994566b978950dbe3f46be7fba9051a8e4bd33`.
At **09:20:22 UTC**, service/storage health passed, unauthenticated MCP returned
401, and both temporary ontology diagnostics were off. The final Terraform
plan at **09:20:56 UTC** had no resource changes, output changes or drift.
Only the computed latest-revision output was synchronized before that final
check; the synchronization changed no cloud resource.

A genuine-token client-policy check passed at approximately **09:18:49 UTC**.
Authenticated discovery worked on revision `0000011`. After Terraform removed
only the existing native validator, the same still-valid token received 401
on revision `0000012`. Restoring the exact original client list produced
revision `0000013`, where that same token completed discovery again. Claude
remained allowed and all other configuration was preserved. This test added
no identity, consent, scope or credential. Validator source `b14753f` passed
309 tests and both CI jobs; its 165-file curated review payload passed hash,
exclusion, link and extracted offline-command checks. See the
[access-boundary record](../evidence/2026-11-07/cloud-access-boundaries/README.md)
for exact evidence and remaining limitations.

A fresh **native Claude Desktop** chat completed one combined agent query on
revision `0000011` at **08:06:48.563 UTC**, in **60.143 seconds**, with one ask and
four result polls. Independent review matched the requested Jira/GitHub/Snowflake
fields, source identifiers and dated observations against retained baselines
and targeted local row rereads. A subsequent fresh live read at **08:21:51 UTC**
verified the added generation timestamps for only the exact PR and two commits,
projecting keys and timestamps. The displayed page separated simulated
snapshots from generated GitHub and Snowflake data. Its added original-reporter
reference was present in Jira's description, and it explicitly treated the
older support-case dates as uncertainty about current impact. The release
conclusion remained unknown. No expected values, join instructions or
corrective feedback were supplied in that chat. This is one bounded case,
not a fresh full source audit or a general answer-accuracy guarantee. The
historical GitHub whole-table comparison caveat remains.

On diagnostic revision `0000010`, ontology initialization returned **401** at
**07:58:39 UTC**. A forced refresh using the same backend, user and unchanged
scope set succeeded in obtaining a token, but initialization with that token
also returned **401**. No business call used the refreshed token and the
original failure was preserved. Refresh retains the OBO authorization lineage;
this does not isolate the endpoint's underlying authorization policy or
establish that OBO is unsupported. A corrected, read-only sign-in-audit query
subsequently returned two successful non-interactive events for the same backend,
user and test window, both with Conditional Access success. The earlier failed
reads remain recorded. Selected fields omit resource and token correlation;
these events do not establish Fabric ontology execution authorization or its
policy failure's cause. No permissions or sign-in changes were made.
The earlier same-token metadata GET 200 / MCP 401 comparison is retained in
[the earlier record](../evidence/2026-11-07/cloud-monitoring-diagnostics/README.md).

Both scoped monitoring rules remain enabled with **zero notification actions**.
The original query-failure alert fired at **07:22:56 UTC** and resolved at
**07:38:56 UTC**, confirmed at **07:54 UTC**. That establishes observed firing
and resolution for that event, not notification delivery or a zero-replica
outage test. No outage was induced.

Source `bfa1299` passed **289 Python tests**, and both exact-commit CI jobs
passed. Its curated review ZIP has **163 payload files plus a manifest**.
Hash/exclusion checks, setup copies, fixture references and the extracted
Fabric-to-Azure binding command passed. Extracted mock tests passed **12 Azure
and two Snowflake** checks. The binding command preserves the generated agent
tool name and atomically refuses an existing destination. All eight required
Azure provider namespaces were registered in this subscription. The manual
credential-rotation procedure was tested only with fake local input; no live
rotation or new customer deployment is claimed.

The genuine-token expiry check passed; its private receipt was saved at
**09:07:07 UTC**. The same original token first initialized MCP, then received
401 after its real expiry plus the clock margin. A fresh sign-in by the same
user initialized MCP successfully. Tokens remained only in memory. This
check does not establish the other independent token boundaries. A suitable second user has
**not yet been provided**, so distinct-user ownership and downstream denial
checks have **not run**. Delegated ontology, remaining independent token cases,
and the unchanged release gates remain open. Operator ownership, protected
local state, manual source refresh and the absence of a cost budget remain
operational limits. No tag or release was published. See the
[sanitized current record](../evidence/2026-11-07/cloud-handoff-refresh/README.md)
for receipt hashes and evidence limits.

## Earlier 7 November: capacity recovery and guided correction

The [sanitized follow-up record](../evidence/2026-11-07/cloud-followup/README.md)
retains these observations and private-receipt hashes.

The first native Claude Desktop three-source attempt submitted four cloud-agent
queries, all of which failed during Fabric initialization with MCP error
`-32601`. The Azure service and private-storage readiness remained healthy on
revision `0000007`, and delegated token exchange succeeded. Fabric reported its
F8 capacity inactive; Azure confirmed it was paused. The activity log showed an
application caller suspended it at **22:37:04 UTC on 6 November**. That identifies
the caller type, not whether a schedule or a person initiated the suspension.

The existing capacity was resumed under the approved live-validation scope and
returned **Active / Succeeded**. Normal capacity billing resumed. The paused
capacity is the leading explanation for the fast agent failures. After renewed
sign-in, a fresh **native Claude Desktop** query completed at **06:17:51 UTC**
on revision `0000007`, in **57.33 seconds**. The UI showed one new submission
and four result polls; filtered service logs independently confirmed completion.
This establishes recovery of the combined agent route for this scenario, not
the exact cause of the earlier failure or continuous availability.

Independent comparison confirmed the user-requested customer/Jira identifiers,
Jira status, PR/commit facts, ARR, renewal, dated health and bounded release
conclusion. Synthetic labels were present. The initial Claude paraphrase wrongly
extended Snowflake's scenario identifier to generated GitHub data. Inspection of
the visible tool response showed the Snowflake notice and scenario field scoped
to Snowflake records. Claude corrected its summary after explicit feedback,
without a new query. That is a **guided presentation correction**, not proof
that future unguided paraphrases always preserve provenance. The retained review
also limits GitHub comparison to expected business fields from the unchanged
generator and prior verified records, not full identity with current tables.

A separate native Desktop ontology-list attempt at **06:19:20 UTC** still failed
with **HTTP 401 during Fabric initialization** after successful delegated token
exchange. Expected scope flags were present. The agent recovery does not resolve
this separate route, so full cloud acceptance remains incomplete.

The approved Claude Code review found no confirmed authentication defect and
recommended comparing token paths through the same client implementation. At
**02:44:08 UTC**, the existing operator CLI token initialized the fresh ontology
using the current `FabricUpstream` class, header and pinned SDK in **2.953 seconds**.
The harness intercepted the next tool call locally; no data queries ran. This
weakens a request-code/header explanation, but does not isolate differences in
cloud runtime, app identity or token. The delegated ontology failure remains
unresolved. No permission changes or backend credential exports were made.

The [data integration comparison](data-integration-options.md) now distinguishes
the implemented Copy path from unevaluated mirroring, Iceberg shortcut and
Project Osmos alternatives. No ingestion migration was performed.

## 6 November cloud and isolated-deployment baseline

The remote service is deployed in Azure Container Apps in **West US**, in
resource group `rg-arvelis-brain-prod-westus`. Its endpoint is
[`/mcp`](https://arvelis-brain-mcp.yellowglacier-f44b5ce6.westus.azurecontainerapps.io/mcp).
At the end of 6 November, the ready revision was `arvelis-brain-mcp--0000007`, from source
commit `4f71fadc626a0af523d136986df5f463bcb887cd`, with image digest
`sha256:ae0a7e0324192d79287c318a274c9811c33702ad39de79bacf53f8a7aeb8d858`.
A fresh three-source question in **Claude web** passed bounded source review
on this revision at **21:04:05 UTC**. The earlier stored result retained its
content hash through the revision change. The delegated ontology route still
fails at initialization with HTTP 401. The
[sanitized acceptance summary](../evidence/2026-11-06/cloud-acceptance/README.md)
therefore remains **incomplete**.

### Checks completed

| Area | Dated observation |
| --- | --- |
| Azure service | Provisioning succeeded and the revision was running. `/healthz` and `/readyz` returned 200; an unauthenticated `/mcp` request returned 401. OAuth resource metadata matched the configured endpoint |
| Azure access | The app uses its managed identity and Key Vault references, with no direct secret values in the app configuration. Readiness confirmed access to the private job-container metadata |
| Network boundary | Key Vault and Storage public access remained Disabled; their NSP associations were Enforced. Storage shared-key access was disabled. The subscription-scoped admission rule had no operator-IP exception |
| Diagnostics | Application, system, Azure diagnostic, and NSP access events reached Log Analytics. NSP allow and deny events were observed. An operator request to the vault's data-plane metadata was denied with `ForbiddenByNsp` |
| Claude connection | Claude web completed OAuth connection and listed four read-only tools. Native Desktop subsequently executed the agent route on 7 November; its separate ontology query still failed |
| Isolated refresh | The full refresh in **Company Brain Client Validation 20261106** completed at **19:29:40 UTC**, including Jira, synthetic GitHub, six Snowflake copies, and normalization |
| Snowflake fidelity | All six tables and **287 synthetic rows** matched the source, including physical schemas, keys, references, and full-content comparison |
| Engineering fidelity | All **11 engineering tables** matched their source records and physical schemas |
| Publication | All 15 ontology entities and 17 source-table/column selections passed read-back checks; published and draft agent definitions matched |
| Fabric adoption | 11 authored items imported with no additions or deletions; the provider reported 11 changed items during adoption. The subsequent Terraform plan exited 0 with no changes |
| Repeat provisioning | A second create preserved the entire runtime configuration, journal, 11 managed IDs, and 17-item inventory; ingestion was not rerun |
| Azure binding | The service targets the fresh Fabric workspace with the restored 600-second cooldown. The final revision-7 plan at **21:04:32 UTC** exited **0**, with no resource/output changes or drift, after computed-output-only state synchronization |
| Claude business answer | Claude web's 6 November answer passed bounded review. Native Desktop's 7 November query completed with correct core facts; a scenario-attribution error in its paraphrase required explicit correction. Artifact preview was not verified |
| In-flight restart | A remote-agent query was pending when a rolling restart was requested on revision `0000003`. The query completed, a new ready replica appeared, and the persisted result remained unchanged after replacement |
| Previous-code rollback | Rollback to `8e01fb7` on ready revision `0000005`, then restoration of `9a28387` on ready revision `0000006`, passed authenticated discovery, public boundary checks, and stored-answer hash checks |
| Source checks | On **6 November**, **235 offline tests** passed for `4f71fad`; [CI run 42292486301](https://github.com/roy2392/arvelis-company-brain/actions/runs/42292486301) succeeded. Source tests are separate from live acceptance |

Log Analytics remains in **Transition/Learning**, not Enforced mode. Its public
ingestion/query network behavior retains Azure authentication and RBAC. The
perimeter's subscription rule is broader than the runtime identity; scoped
resource permissions remain the identity boundary.

The isolated workspace ID is `8ea25cfd-e360-4a84-9b1c-a6bedd0597ef`. It uses a
separately created engineering lakehouse and Snowflake landing lakehouse, while
reusing the approved capacity and source connections. The completed refresh job
is `3a3aebfb-6ba4-4e81-9967-8061b8432f9c`. The earlier failed normalization run
and its repair are retained separately, rather than relabeled as successful.

The source snapshot contains **1,465 support-case Jira references with no
matching ingested issue**. Those references are reported and excluded from
relationships. The **888 matched case/issue links** use exact keys. Passing
table fidelity does not mean every source reference resolves or the records
represent current production activity.

### Remaining acceptance work

The separate native cloud validator authenticates and discovers all four tools,
but its ontology-entity query fails with **HTTP 401 during Fabric initialization**.
OBO completed, the token tenant matched, and all expected delegated permissions
were present. The controlled token-resource comparison used the Power BI
audience on revision `0000006` and Fabric API on revision `0000007`; both failed
at the same stage. The resource-alias change did not resolve the failure. The
cause remains unestablished, and the evidence does not justify broader grants.

The direct Fabric three-source question succeeded in 74.78 seconds and matched
the independently verified source facts. Claude's 6 November web answer passed a
comparison with full-fidelity source snapshots and a renewed schema/release-link
check. The earlier direct remote-agent query also passed field-by-field review,
including attachment filenames and source disclosure. These are bounded checks
of one simulated reference scenario. Neither operator-CLI success nor agent-route success proves the
delegated ontology route.

The remaining [release gates](RELEASING.md#verification-before-tagging) include
the ontology route, live downstream-permission and query-owner isolation with a
distinct user, the remaining independent token-boundary cases, and final curated
package/release review. The pending-query rolling restart and separate
compatible-image rollback passed within their stated scope. They do not prove
forced-crash recovery, zero downtime, or data/schema migration rollback. The
earlier same-image configuration rollback exposed a cooldown reset, which the
reviewed Terraform update restored. Raw answers, credentials, Terraform state,
and saved plans remain private; only reviewed operational summaries belong in
published evidence.

This remains a manually operated reference deployment using private local state.
At this 6 November baseline, no automated alert rules, cost budget or scheduled
refresh had been deployed. The current 7 November monitoring observations above
supersede that earlier absence of alert rules; no budget or refresh schedule was added.
GitHub deployment identity remains disabled. Azure application credentials have
180-day lifetimes and require operator-led rotation. The historical cloud operator handoff has been retired.
See the [operations runbook](RUNBOOK.md) for current procedures.

## Original demonstration: historical baseline

The following sections describe the earlier local integration in **Fabric Team
Brain - Roey**. Their item IDs, test counts, and no-change plans apply to that
environment, not to the fresh cloud validation above.

## Snowflake to Fabric: verified

`ArvelisSnowflakeIngestion` copied **287 explicitly synthetic rows across six
tables** from `ARVELIS_FABRIC_DEMO.V20261104` into
`ArvelisSnowflakeLanding.dbo`. Run `a6f43140-156b-4b77-bb1b-dbe58cfd3d4e`
completed at **10:03:44 UTC**. The native pipeline uses workspace staging,
explicit per-table type conversions, and typed materialization. Runs are manual;
no recurring schedule was created.

Independent authenticated reads compared complete Snowflake contents with the
active Fabric Delta snapshots. All row counts, content hashes, unique keys,
synthetic flags, customer/Jira/feature references, and **61 physical column
types** passed. This proof reads live sources; it does not use the committed
CSV or engineering snapshots as substitutes.

| Table | Verified rows |
| --- | ---: |
| CUSTOMER_CONTRACTS | 25 |
| CUSTOMER_HEALTH_DAILY | 175 |
| RETENTION_SIGNALS | 25 |
| PRODUCT_FEATURES | 8 |
| ISSUE_FEATURE_LINKS | 27 |
| FEATURE_DEMAND | 27 |

Evidence: [pipeline run](../evidence/2026-11-06/snowflake-pipeline-run.json)
and [independent data verification](../evidence/2026-11-06/snowflake-fabric-verification.json).

Earlier trial runs revealed two connector requirements. Staged copy rejects the
optional `validateDataConsistency` flag. It can also report success while storing
strings under numeric/date/boolean declarations without explicit conversion and
materialization. The saved pipeline fixes this, and regression tests reject
physical/declared type mismatches. A successful run status alone is insufficient.

## Company Brain

The filename and synthetic-labeling defects are fixed in the **Company Brain
MCP delivery path**. The actual stdio end-to-end test completed at **15:42:14
UTC**: all three ordinary questions passed filename, complete six-domain
provenance, source-resource preservation and transport checks. Separate direct
answer reviews matched all ten business fields against independently read
OneLake rows. The questions contained no expected values or join guidance.

The published agent/source instructions were strengthened and verified at
**15:38:02 UTC**. The local bridge deterministically corrects a generated JSON
reference only when the corresponding unambiguous CSV resource exists. It adds
a standard source notice only for the explicitly bound Arvelis demo profile.
All Snowflake contracts/ARR/renewals, health, retention, feature catalog,
issue-feature links and feature demand are labeled synthetic, while Jira and
support cases are identified as dated snapshots. Resources, metadata, code,
structured data and business facts are preserved.

Microsoft's raw endpoint still misnames filenames in these responses; the
retained raw-versus-delivered evidence shows where the correction occurs.
Clients that bypass this bridge do not receive its deterministic presentation
fix. The stronger cloud instructions also produced complete provenance in this
run; duplicate disclosure is possible. Neither the raw service nor arbitrary
future downstream paraphrases are claimed fixed by a local delivery check.

Ainsley's answers state **60,000 USD**, renewal **2027-05-03**, health **85** on
**2026-11-04**, and correctly pair open CA-2495/LS-1697 work with closed support
cases. Fieldcrest states **132,000 USD**, renewal **2026-12-04**, the same dated
health score, and MD-3 In Progress with case ticket-7173 Working. Source
verification at **15:32:05 UTC** matched all **287 rows, six tables and 61
physical columns** between Snowflake and Fabric. No fixture fallback was used.

The automatic 14-column-table checker remains `needs-review` for readable
prose/table answers. Its original output is retained; it is not relabeled as an
automatic pass. Independent AI-assisted direct-answer transcription supplies
the bounded business-field review. Three questions do not prove general answer
accuracy, aggregate-ARR correctness or query efficiency. All **107 local tests**
and compilation pass.

Claude's saved data-agent command/path now points to this repository rather
than the November 1 copy. Other settings and MCP registrations were preserved.
After the user unlocked the Mac, Claude was restarted and its Extensions
settings confirmed **arvelis-fabric-data-agent — Running** with this repository's
command and arguments at **17:26:59 UTC**. No further restart is pending. See
[client routing and activation](../evidence/2026-11-06/response-presentation-e2e/client-configuration.json)
and [the screenshot](../evidence/2026-11-06/response-presentation-e2e/claude-connection-running.jpg).
The earlier live question tests remain separately dated; activation was a UI
verification, not a new business-data query.

See [the complete delivery evidence](../evidence/2026-11-06/response-presentation-e2e/README.md),
[actual upstream and delivered answers](../evidence/2026-11-06/response-presentation-e2e/ordinary-delivery.json),
[direct answer reviews](../evidence/2026-11-06/response-presentation-e2e/answer-reviews.json),
and [the bridge test runbook](../integrations/claude-fabric-mcp/README.md).
The [earlier join repair](../evidence/2026-11-06/join-repair-e2e/README.md) remains
historical evidence. Ontology bytes, relationship topology, source data, access,
selections, capacity and Terraform ownership were unchanged in this repair.

## Access and operating state

The user completed sign-in to Snowflake account **ASJBPBU.OW16151** (locator
**JX29533**, AWS EU Central 2) and approved the scoped identity and Fabric
connection. `ARVELIS_FABRIC_READER` has a fresh key, an initial **30-day expiry**,
no default secondary roles, and exactly six SELECT plus three parent USAGE
grants. Its private key is outside the repository and Terraform state. Terraform
preserves the original expiry instead of renewing it on routine applies.

The connection was created with a successful live connection test:
`ArvelisSnowflakeReadOnly`, ID `f409d017-789b-4aaa-8f6b-9df28c80fc63`.
The pipeline ID is `27bb2eb1-ea61-4456-9b73-42edc5dc9cc5`.

The existing `fabricteambrainrz260920` capacity was resumed at **F8** for this
integration. It remains **Active**, with normal billing. The stack preserves
the shared workspace and capacity. Other resources and their IDs are in
[`config/demo.json`](../config/demo.json).

## Terraform and repository

The private repository is [roy2392/arvelis-company-brain](https://github.com/roy2392/arvelis-company-brain).
The project includes the source data, scripts, definitions, runbooks, dated
evidence, provider locks and separate Fabric/Snowflake Terraform roots.

The Fabric stack was **applied**, adopting five existing items without creating
or destroying resources. Its final plan reports **no changes**, and the live
pipeline definition matches the tested version. State is outside the repository
with owner-only access. The Gen2 ontology and agent definitions use the versioned
REST workflow; Terraform manages their metadata because the current provider
does not support these definition paths.

The Snowflake stack was **adopted with `roey.zalta / ACCOUNTADMIN`** at
**11:28:08 UTC**, using temporary browser OAuth without storing an admin
credential or changing account security settings. Terraform imported **20
existing resources**, created and destroyed none, and reported one reader
update limited to computed SHOW metadata. All 88 configurable reader fields
were unchanged in the reviewed plan. The final full plan returned exit code 0
with **no changes**.

Fresh authenticated before/after reads confirm all **287 source rows and their
full-content hashes**, the reader key, role membership, and exact nine grants
remain unchanged. The original reader expiry is preserved at
**6 December 2026, 09:38:03.536 UTC**. State is outside Git with owner-only access.
Both mocked policy tests pass. The earlier reader-only metadata limitation is
resolved by using the authorized administrator; the reader's access was not
expanded. See [Snowflake adoption evidence](../evidence/2026-11-06/snowflake-terraform-adoption.json).

See [Terraform instructions](../infra/README.md) and
[validation evidence](../infra/validation.json). This is an adoption of the
existing demo, not a one-command deployment into an empty tenant.
