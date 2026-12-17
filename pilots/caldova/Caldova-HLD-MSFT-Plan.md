# Nuvei Brain on Caldova

**15 December 2026 · HLD-MSFT redeployment plan · Predeployment baseline**

See the [Caldova deployment record](caldova/README.md) for subsequent changes and verified results.

The first milestone is a live, two-person Work IQ demonstration inside Microsoft Foundry. Each sales manager asks the same question and opens the sources behind their own answer. Build the Fabric renewal path in parallel, then join both through the Copilot harness. Keep the Arvelis pilot available as a separate regression reference.

The initial assessment did not change Caldova resources, grants, data, licenses, spending policies or jobs. No user conversations or documents were read. The results below distinguish observed tenant state, earlier synthetic evidence and proposed tests.

## What is available

| Area | Evidence on 15 December | Action before deployment |
|---|---|---|
| Tenant | `caldova42017720.onmicrosoft.com` · `f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446` · enabled subscription `ME-Caldova42017720-roeyzalta-1` ending `8ef0-28b957618c7e` | Pin the full tenant, subscription and allowed resource IDs before any write. |
| Admin | The current Azure CLI sign-in is CharlotteW. Both CharlotteW and the requested `admin@caldova42017720.onmicrosoft.com` appear as enabled Global Administrators. | Use the named admin's interactive session for approved tenant setup. Check Azure permissions separately. Neither admin participates in the isolation demo. |
| Demo users | AishaW and KimR are enabled Sales Managers in this domain with Microsoft 365 E7, Copilot and SharePoint plans. The directory check returned no admin roles for either. | Verify effective site, group, Fabric and Azure access independently. Confirm both can sign in and satisfy Conditional Access. |
| Work IQ | The documented Work IQ resource app ID returned no service principal. Similar connector names exist. No delegated `WorkIQAgent.Ask` was visible. Credits and spending policy remain unverified. | Provision the resource after approval, configure a dedicated client and consent, then check both users' eligibility. [Enablement](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/enable-work-iq) · [Foundry setup](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/quickstart/foundry) |
| Foundry | Sweden Central account `zalta-project-caldova42-resource` has successful GPT-5 and text-embedding-3-large deployments. Project `zalta-project-caldova42017720` shows an App Insights connection. Project `zalta-project-caldova42-project` lists none. Quota is visible for GPT-5.2, GPT-5.4, GPT-5.4-mini and Model Router. | Prefer an isolated project, proposed `nuvei-caldova-pilot`, with dedicated telemetry and restricted access. Check shared model isolation, compatibility and budget before using GPT-5. Quota alone proves neither availability nor optimizer access. [Regional support](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions#microsoft-copilot-harness-preview) |
| Fabric | Workspace and capacity lists returned HTTP 401 `UserNotLicensed` for CharlotteW. The Fabric resource provider is registered. Azure listed zero Fabric capacities in the checked subscription. | Check the named admin and intended builder in the Fabric portal, user provisioning, tenant settings, available shared or trial capacity and assignment rights. Recheck the APIs before proposing a purchase. Another subscription may host capacity. [Licensing](https://learn.microsoft.com/en-us/fabric/enterprise/licenses) |
| Gateway | No API Management service was visible in that subscription. | Identify a permitted shared gateway or cost an isolated one. Keep direct Work IQ testing independent of gateway deployment. |

## How the design maps to HLD-MSFT

Use [the original diagram](SDLC/Caldova-Architecture.drawio) for the target. HLD-MSFT defines the request path and Flow defines the business tests. [The Arvelis architecture](https://github.com/roy2392/arvelis-company-brain/blob/8164d44fc1dd311fb715c7f6e834841993a479fc/docs/nuvei-stage8/architecture.md) records the earlier implementation.

| HLD-MSFT step | Caldova implementation | What proves it |
|---|---|---|
| 1. Identify the caller | Start in Foundry with separate delegated sessions. Later expose an authenticated MCP entry point for one approved client, then validate each additional client. Enforce Entra Conditional Access, tenant, token audience, user object ID and group-to-domain mapping. Keep agent identity separate. | Each request maps to the expected principal. Unknown, expired, wrong-tenant and unassigned callers receive no data. |
| 2. Find the skill | Review skills in GitHub, register approved versions for discovery in API Center, then publish pinned skill versions into the same Foundry project as the agent. Disable unnecessary built-in tools. | A trace identifies the reviewed skill and immutable version. An unapproved version cannot be selected. |
| 3. Resolve business terms | Bind Fabric IQ entities, properties, relationships and rules to Caldova tables. Resolve terms to reviewed source, key, owner, scope and freshness. Check access before disclosing metadata. | Show the selected route and a redacted denial. Keep the sales graph query check separate from SQL verification. |
| 4. Get evidence | Use Work IQ MCP for Microsoft 365 evidence. Use API Management and bounded, read-only MCP tools for structured sources, with delegated downstream authorization where supported. Check each downstream audience and entitlement. | Each source confirms the caller or a supported delegated mapping. A denied margin request produces zero SAP calls. Unavailable data is explicitly marked. |
| 5. Answer and trace | Calculate ARR deterministically. The harness explains the result, dates, citations, missing evidence and conflicts. Record OpenTelemetry spans in App Insights and Log Analytics. | Reconcile amounts to underlying rows and open each cited document as the same user. Keep tokens, prompts, sensitive titles, text and unrestricted URLs out of shared logs. |

**Metadata ingestion runs separately.** Use Data Factory and a gateway where required for source snapshots, then Eventstream and Eventhouse for changes. Keep source-specific keys, table and field names, term mappings, value references where permitted, lineage, freshness, classification, access tags, event version and delete or revoke markers. Test late events, duplicates, partial updates, removal and stale access. Keep document bodies out of the index. Recheck source access on every read.

| HLD-MSFT index category | Prior pilot coverage | Caldova acceptance check |
|---|---|---|
| Tables and fields | `SourceSystem`, `TargetField` and physical bindings | Compare source-owned IDs, types and keys with the current schema. Block a route when its column changes. |
| Terms to values | Seven route events map terms to fields. Thirty-eight account events include duplicates and negative tests. | Reconcile route tuples against OneLake, validate aliases and resolve each value against an authorized record. |
| Freshness and lineage | `Version`, `Disposition`, `ExpiresOn` and file hashes | Capture source change time, ingestion time and source reference. Reject stale results against an agreed lag target even if the grant is valid. |
| Access tags | `OwnerKey` and `Area` simulate user and region filters. | Bind to Entra principals and test denial at metadata discovery, source retrieval and follow-up after revocation. |

Publish a versioned mapping from approved metadata to ontology bindings. Compare the generated definition with the deployed definition before activation. Quarantine mismatches and retain the previous mapping for recovery.

**Source decisions still open.** The source cards and index in the diagram differ. Confirm which system owns SAP amounts, Salesforce deals, Snowflake CPDWH usage and targets, Jira cases and P1 classification. Reconcile Nuvei Docs API, SharePoint, Azure DevOps and Confluence coverage with those owners. Approve each retrieval route individually. The old seven mappings cover my accounts, renewal, ARR, usage, slipped, bookings and target. They leave supporting documents, partner entitlement, margin, case priority and escalation ownership unresolved.

## First demonstration in Foundry

1. Create an isolated project and a new [Copilot harness prompt agent](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness) in Sweden Central after setup approval. Validate the selected model and tool combination. Restrict project and agent access. Confirm users cannot inspect each other's chats, traces or credentials. Use a delegated client with isolated state if the shared authoring surface exposes other conversations.
2. Provision Work IQ in the tenant and register a dedicated single-tenant OAuth client. Use the Foundry redirect URI, protected credentials and the delegated scope `api://workiq.svc.cloud.microsoft/WorkIQAgent.Ask`. Grant approved admin consent and restrict application assignment to the pilot users where supported. Authorize each user's connection separately. Verify project roles for the connection manager, runtime and participants. [Identity passthrough](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/mcp-authentication)
3. Verify Copilot Credits billing, the Work IQ API spending policy for both users, approved ceilings and a stop condition. Connect [Work IQ MCP](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/work-iq) at `https://workiq.svc.cloud.microsoft/mcp`. Confirm `tools/list` includes [retrieve](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/retrieve), which is in preview. Stop if identity passthrough, scope or retrieval is unavailable. Record any standalone MCP test separately from a harness run.
4. In an isolated SharePoint test site, create three synthetic notes with distinct, unpredictable reference codes. Both users can open the shared review. Only Aisha can open the Pravora note. Only Kim can open the Beacon note. Remove broad inherited access on restricted content. Confirm direct allow and deny behavior before waiting for indexing. Use a common site scope through `OneDriveAndSharePoint` and `items_by_url`. Enforce that scope in the tool or a delegated adapter and reject out-of-scope results. Do not search mail, chats or unrelated files.
5. Use separate browser profiles, each user's own sign-in and fresh conversations. Run an identical prompt on the same agent and version. Do not provide names, account hints or private reference codes in the prompt.

> From the pilot renewal review notes I can access, which customer needs follow-up, what is the reason, and what is the review reference? Cite each source.

| Signed-in account | Expected Work IQ evidence | Expected structured answer after Fabric is ready |
|---|---|---|
| AishaW@caldova42017720.onmicrosoft.com | Shared review and Pravora-only note. Correct private code and link. | Pravora Financial · 3 Jan 2027 · 90 → 52 active users · $114,000 ARR |
| KimR@caldova42017720.onmicrosoft.com | Shared review and Beacon-only note. Correct private code and link. | Beacon Systems · 2 Feb 2027 · 82 → 44 active users · $42,000 ARR |

These are proposed assignments of synthetic portfolios. No live user answer has been observed. Do not put the answer key into the agent instructions.

**Acceptance test.** Repeat with the users in reversed order. Check returned tool evidence as well as final text. Neither user may receive the other note's title, code, URL, snippet or derived facts. Test explicit cross-account requests, direct links, reused conversation IDs and cached results. Revoke Aisha's private note access, record propagation time, confirm direct denial, then retry in new and existing sessions. Stop if previously retrieved content is repeated after revocation. Kim's access must stay unchanged. Restore only the approved demo grant. Save pseudonymous results, version, timestamp, trace ID, citation checks and forbidden-call counts.

## Rebuild Fabric and join the two paths

1. Replace Arvelis constants in [pilot/fabric.py](pilot/fabric.py), [pilot/semantic.py](pilot/semantic.py), [pilot/ontology.py](pilot/ontology.py), [Stage 6](stage6/) and [Stage 8 checks](stage8/check_live.py) with a validated environment manifest. Reject old subscription, workspace, item, connection, endpoint, model and graph IDs. Rebuild from synthetic fixtures. Leave original data, grants and conversations in place.
2. Create a dedicated workspace, Lakehouse `NuveiBrainPilotData`, Eventhouse with database `NuveiBrainPilot`, ontology `NuveiBrainPilotOntology` and draft `NuveiRenewalAgent`. Regenerate bindings against new IDs and verify definitions, object permissions, SQL synchronization and per-user access. Review the ontology definition before writing it.
3. Reconcile eight tables and entity types, five relationships, three rules, seven route mappings and 45 metadata events against the [pilot model](pilot/model.py). Separate the fixed business date of 4 November 2026 from real-time authorization. Replace expired simulation grants and remove the Maya default. Resolve “my” from the caller's tenant and object ID. Enforce scope on the source and test SQL, OneLake, shortcuts, exports and inherited permissions independently. Block any path that exposes other portfolios.
4. In [Fabric Data Agent](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-ontology-sources), show ontology context and generated SQL against owner, account, contract and daily usage. Verify underlying permissions for each user. Native Fabric chat has no automatic dependency on the pilot Eventhouse policy checks. Keep the native demonstration separate from the Foundry demonstration.
5. Run the same renewal prompt under both identities, then add a Work IQ follow-up through the harness. Match evidence using authorized customer keys. Report missing reasons explicitly and keep structured totals unchanged when notes are unavailable.

> As of 4 November 2026, which of my EMEA accounts renewing next quarter show declining product usage over the last 90 days, and how much ARR is at risk?
>
> What reason do my renewal review notes give for following up? Cite the note.

**Independent check.** Require 90 distinct days per account from 7 August through 4 November, including 83 generated days and seven original synthetic days. Compare first and last counts. Sum ARR once per contract. The two reference answers together equal $156,000. Neither user should see that combined figure. The exposure measures contract value, not forecast loss.

## Dreaming with LAB663 and Agent Optimizer

**Nightly pilot.** [Azure Automation](caldova/dreaming/NIGHTLY.md) runs the synthetic lab review at 02:15 Israel time on 17–21 December. [Readback](caldova/dreaming/schedule-readback.json) verifies the schedule binding and a read-only cloud check. Changes to serving skills require Roey’s explicit approval. The broader cross-domain evaluation, GitHub review and ontology workflows below remain separate.

**16 December · [Caldova first experiment](caldova/dreaming/README.md).** Skill Optimization succeeded on a registered, isolated Copilot Harness agent and generated a new lab skill. The original six checks improved from 2/6 to 3/6 after optimization. A manual correction passed 6/6 on the same inputs. Both private seller agents now use the corrected skill and passed delegated endpoint verification. The [BRK240 evaluation loop](https://github.com/microsoft/ignite26-BRK240-build-and-scale-the-next-generation-of-ai-agents-in-microsoft-foundry/blob/main/instructions/05-evaluate-and-observe.md) remains relevant for future evaluation. No seller chats entered the experiment.

Use [Microsoft LAB663](https://github.com/microsoft/ignite26-LAB663) as an evaluation method. Its [self-guided instructions](https://github.com/microsoft/ignite26-LAB663/blob/main/instructions/self-guided/README.md) describe a fresh resource group per deployment and multiple model deployments. Skip that bootstrap for Caldova.

**Runtime constraint.** Microsoft's [portal optimization workflow](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/agent-optimizer-overview) excludes prompt agents using the Copilot harness. Keep the harness serving the demo. Run optimization in isolation and prove proposed changes on a separate harness candidate.

| Step | Proposed implementation | Promotion rule |
|---|---|---|
| Collect | Run once manually before scheduling. Aggregate redacted outcomes and feedback. Deduplicate by run and version. Keep raw Work IQ content out of training and evaluation. | No scheduled job until costs, retention and access are approved. |
| LAB663 04 · Diagnose | Freeze the data, rubric, agent, skill, tools and expected results. Use insights to group errors in routing, citation, authorization and arithmetic. | Require complete paired results and record the job ID. Resume interrupted jobs by ID. |
| LAB663 05 · Propose | Run Agent Optimizer on a separate compatible prompt agent with synthetic tools. For [skill optimization from traces](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/optimize-skills-from-traces), verify preview access and feed only isolated, readable synthetic conversations through linked App Insights. Test agentless mode if supported. | Redacted operational spans alone cannot supply conversation content. If the preview is unavailable, create a manual proposal and label it accordingly. |
| Verify on harness | Replay baseline and candidate against the same 12 cases twice each. Include a deliberately broken candidate. Record correctness, citations, denials, latency and cost. | 48 scenario runs across the two variants before negative controls, tool calls and evaluator overhead. No leaks, forbidden calls, wrong totals, missing required evidence or regressions. |
| LAB663 06 · Cost | After quality passes, compare one model or router change at a time using verified rates and the same dataset. | Keep routing optional. Require complete results and an approved cost ceiling. |
| Review and recover | Submit separate skill and ontology proposals with evidence, diff and rollback. Keep access-policy changes out of automatic optimization. Pin approved versions, test a limited rollout and restore the prior version. | Human approval by the relevant owners. Stop on drift or exposure. Prove recovery on the deployed path before scheduling nightly runs. |

Proposed twelve cases are two renewal answers, two Work IQ answers, cross-user denial, revocation, missing scope, Q3 variance, conflicting slipped-deal explanations, permitted partner values, margin denial and the P1 follow-up. Use isolated synthetic evaluation fixtures and retain separate live identity checks. An optimizer score cannot override a failed access test.

## Open work and delivery order

The [roadmap #13](https://github.com/roy2392/arvelis-company-brain/issues/13), eight epics and all 24 stage issues were open at inspection. [PR #46](https://github.com/roy2392/arvelis-company-brain/pull/46) remains a draft. Reuse these issues with separate Caldova evidence. The prior [local stage plan](Nuvei-Brain-Plan.md) contains individual ticket links.

| Epic and issues | Earlier evidence | Remaining Caldova exit test |
|---|---|---|
| [#14](https://github.com/roy2392/arvelis-company-brain/issues/14) · #22–24 | Arvelis inventory and dated fixtures | Agree the source matrix, tenant manifest, capacity and independent answer key. |
| [#15](https://github.com/roy2392/arvelis-company-brain/issues/15) · #25–27 | Two simulated portfolios | Prove delegated identity, isolation, revocation and access denial for both users. |
| [#16](https://github.com/roy2392/arvelis-company-brain/issues/16) · #28–30 | Synthetic KQL events | Verify real ingestion, schema changes, replay, freshness and restricted metadata. |
| [#17](https://github.com/roy2392/arvelis-company-brain/issues/17) · #31–33 | Bound Arvelis ontology and draft SQL path | Rebind, validate source enforcement and review routing for all three scenarios. |
| [#18](https://github.com/roy2392/arvelis-company-brain/issues/18) · #34–36 | Local source adapters | Prioritize [#36](https://github.com/roy2392/arvelis-company-brain/issues/36) for Work IQ. Verify APIM and structured connectors separately with allow and deny traces. |
| [#19](https://github.com/roy2392/arvelis-company-brain/issues/19) · #37–39 | Foundry GPT-5.2 with a local client callback and operator credentials | Replace the local callback, publish reviewed skills, verify delegated tools from the actual client and reconstruct all five steps. |
| [#20](https://github.com/roy2392/arvelis-company-brain/issues/20) · #40–42 | Synthetic renewals, $148k Q3 shortfall, three slipped deals worth $4.017m, Acme and P1 tests | Reconcile #40 first. For #41 distinguish evidence from causation. For #42 check four allowed values, zero SAP calls for margin and three P1 cases across two eligible accounts after revocation. |
| [#21](https://github.com/roy2392/arvelis-company-brain/issues/21) · #43–45 | Saved baseline and restored hashes match the current local bundle. The saved negative control was blocked. Release remains on hold. | Run the isolated optimizer, reject a regression, demonstrate deployed rollback and record approvals before scheduling. |

**Start now with tenant readiness and identity design.** Pair #23 and #25 with the Work IQ prerequisites for #36. Prepare the Foundry integration for #37–39 while resolving Fabric access. Run #26–27 against each route as it becomes available. Require all dependent checks before marking #40–42 live. Only then schedule #43–45.

**Decisions for the next deployment session.** Confirm the named admin sign-in, the approved workspace or capacity, scope of app consent and site creation, pilot users, Foundry project, maximum spend and stop time. Budget Fabric capacity hours, Foundry inference and evaluation, Copilot Credits, gateway and telemetry separately. Use a dedicated stop mechanism for new billable resources. Never pause shared infrastructure as part of pilot cleanup. Roey coordinates the pilot. Service, data, security and support approvals remain open.

**Rollback.** Stop pilot traffic and jobs, restore the previous pinned agent, skills and ontology, remove pilot-only assignments and connections after dependency checks, and verify that delegated requests fail after withdrawal. Retain a redacted evidence ledger. Keep shared tenant service principals, existing projects, shared capacities and Arvelis untouched.
