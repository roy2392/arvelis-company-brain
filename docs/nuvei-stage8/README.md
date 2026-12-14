# Nuvei pilot operating plan

**Decision on 14 December 2026 — allow supervised synthetic demonstrations only. Hold production and real-user rollout.** This draft records a recommendation for [Epic 8](https://github.com/roy2392/arvelis-company-brain/issues/21). It grants no access and changes no runtime behavior.

| Flow | Permitted demonstration | What blocks production |
|---|---|---|
| [Renewals #40](https://github.com/roy2392/arvelis-company-brain/issues/40) | Compare two simulated portfolios. Explain the generated history before quoting exposure. | Confirm source ownership, real 90-day history, fiscal boundaries, currency and the decline rule. Verify both users at every source. |
| [Sales #41](https://github.com/roy2392/arvelis-company-brain/issues/41) | Compare regional totals and replay a document revocation. Keep unsupported causes unknown. | Reconcile booking and target grain, obtain actual stage history and prove delegated retrieval, link access and revocation. |
| [Partner #42](https://github.com/roy2392/arvelis-company-brain/issues/42) | Show permitted values, deny margin and intersect current access on the next turn. Use explicit synthetic P1 cases only. | Confirm the Finance rule, exact partner keys, P1 and open-state definitions, case owners, source links and independent downstream audit. |

Read the [aggregate verification record](verification.md) and the [proposed renewal change](proposal.md) before deciding. The local gateway and the native Fabric chat are separate tests. Neither grants end users access. The scope excludes notification work in #6 and unrelated sources.

## Native Fabric demonstration

Follow the [renewal walkthrough and metadata comparison](architecture.md).
Check the workspace, draft agent, ontology, selected tables and synthetic data before
each run. Use the approved operator session only. If a source changes, the owner
filter is missing, or totals differ, stop the demonstration and inspect the
generated SQL. Stop native testing in Fabric separately from stopping the local
gateway. Keep the agent in draft and leave permissions unchanged.

## Accountability

Roey Zalta coordinates the pilot and collects decisions. Coordination carries no approval authority. Each unfilled role is a release blocker. Record a named individual, backup, decision, date and reviewed release digest for each role before launch.

| Accountable role | Appointment | Responsibility and stop authority |
|---|---|---|
| Service owner | Open | Own capacity and model budgets, deployment, roadmap and rollback. Can stop all pilot traffic and restore an approved release. |
| Data owner | Open | Obtain Sales, Finance and Support sign-off for source definitions and evidence. Can quarantine a stale dataset or disable a measure. |
| Security owner | Open | Review identity, delegation, logs, retention, deletion and role grants. Can revoke a tool, session or credential and block release. |
| Support owner | Open | Own incident response, runbook and escalation. Can stop intake and isolate a failing route until the owners clear it. |

During the supervised demo the operator may stop the local client immediately. Do not pause a shared capacity as an incident response without direction from its owner. Do not grant access or change sources to work around a denial.

## Environment and proposed limits

- The development tenant has a shared Fabric F16 in West US. It was active at the last check and remains billable. Do not change its state, configure new recurring jobs or infer production sizing from this pilot. A capacity budget, daily ceiling, concurrency limit and escalation contact remain unapproved.
- The existing GPT-5.2 deployment in Sweden Central used the [Copilot harness preview](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness). Stored conversations and cross-region data handling need retention and residency review. No additional model usage is budgeted for this review.
- Keep [Work IQ retrieval](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/retrieve) off. The last check found no delegated grant for the four applications examined. Confirm tenant policy, delegated consent, spending policy, credits, latency and revocation before enablement.
- Proposed stop conditions for evaluation are any unauthorized field or forbidden call, any missing required citation, a changed scope or an unavailable authoritative source. The local gateway uses a 90-second response deadline, one in-flight call per profile and no automatic tool retries. Production p95, cost per request, capacity utilization and source-specific lag thresholds require owner approval. With no approved freshness window, do not serve live customer data. The simulation is fixed at 4 November 2026.
- The local sales gateway uses KQL and checked OneLake bindings. Native Fabric chat uses Lakehouse SQL. Hold graph-dependent changes until access parity and benefit are demonstrated. A graph item alone is insufficient evidence of queryability.

## Operate and recover

1. **Before a demonstration**, verify capacity state, the identity and scope of the operator, the approved synthetic snapshot, model budget, agent version, tool allowlist and binding hashes. Use the saved replay when any prerequisite is missing. Never serve saved data as a current answer.
2. **During a run**, record only operation, version, duration, decision and aggregate counts. Keep tickets, raw text, conversation identifiers, source rows and individual identities out of telemetry. Evidence access should be limited to appointed reviewers. Do not start central export until retention, deletion and reviewer access have been tested.
3. **On failure**, stop intake or the affected route. Discard pending results, invalidate context and preserve redacted evidence. For stale access or delayed events, resolve the latest consistent grant and check access again. For a model timeout, do not bypass the gateway. For a capacity interruption, withhold results and ask the service owner to coordinate recovery.
4. **Restore as a set.** Freeze the current state for investigation. Select a previously approved skill, routing catalog, source mapping, ontology definition and agent configuration by their recorded digest. Follow [ontology version history](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-version-history) for definition recovery. Reconcile deployment-specific settings separately. Recheck every binding. Where a graph is required, follow [graph materialization and refresh](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-ontology-graph) and wait for completion. Compare the authorized and denied graph views before admitting traffic.
5. **Before reopening**, rerun the three sales flows, the customer-to-commit comparison and a denied control against backend audit. Require exact financial and citation matches, zero unauthorized disclosures or forbidden calls and confirmation of the agreed service limits. The service and security owners must record the reopening decision. No automated process can authorize it.
