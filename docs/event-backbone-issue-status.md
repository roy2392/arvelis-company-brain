# Event backbone issue delivery, 2026-11-25

Scope: the eleven open issues authored by `roy2392` in
`roy2392/arvelis-company-brain`. Snowflake stays on its existing mirroring path;
WorkIQ stays on live permission-aware retrieval.

The shared Event Hubs → Eventstream → Eventhouse path is running. All 30 explicitly
synthetic source events were read back, with 30 distinct IDs and ACL/payload fields.
Workspace-identity authentication is in use, with Event Hubs local authentication
disabled. Deterministic latest-state functions and KQL RLS are also deployed and
read back. The source relay is deployed with nine indexed functions and a passing
health probe. Its initial Storage 403 was resolved after private connectivity was
configured and the new Function restarted. Real source delivery is assessed
separately from deployment.

The live repository PR #12 update arrived in `BrainEntityLatest()` within 11.954
seconds of GitHub's source timestamp. GitHub recorded HTTP 202. Redelivery
increased raw rows from one to two for that event ID while preserving one latest
entity. Unsigned requests were rejected with HTTP 401. These are operator
read-backs of a real source event, not consumer-authorization proof.

A fresh Custom Endpoint check passed at 12:36 UTC: three deliberately replayed
and out-of-order synthetic events produced one correct latest row in 12.703
seconds from send start to query read-back. This satisfies #2's shared-intake
acceptance with the latest-state function already accepted in its issue comment.

| Issue | Delivered | Remaining acceptance |
| --- | --- | --- |
| #1 shared backbone epic | Running backbone, shared source envelope, adapters, deployment scripts and evidence | Complete all source and consumer gates below; measure real end-to-end freshness |
| #2 Eventstream/latest state | Custom Endpoint fresh delivery/replay in 12.703 seconds; managed-identity hub source, processed ingestion, 7-day retention, deterministic latest-state function and live query regressions | Shared-intake acceptance complete; raw-to-OneLake export belongs to #5/#11 and remains gated |
| #3 GitHub relay | Deployed private-dependency Function, Key Vault HMAC, exact repository hook, real PR update in 11.954 seconds, successful redelivery dedup and unsigned HTTP 401 | Connector acceptance complete; end-user authorization remains under #11 |
| #4 Jira | Minute poller with leased cursor/overlap, scoped webhook, renewable OAuth client path | Registered Era service credential/project, live update latency and nightly reconciliation |
| #5 OneLake/latest tables | Consumer definition preflight and independent 7-table business baseline | Separately secured hydrated destination, exact semantic schemas, fresh same-workspace source comparison, bindings and no-regression E2E |
| #6 Activator | Disabled rule builder and structure tests using real sink readback | Recipient email, actual sink/source mappings, key-customer mapping and qualifying simulated created-P1 event; live delivery measurement |
| #7 Confluence | Bounded scoped polling/webhook, version/restriction invalidation semantics | Era credential/space, real permission hierarchy, content hydration, create/update/delete/permission E2E |
| #8 SharePoint | Graph validation/client-state checks, delta/renewal, versioned bytes-to-OneLake adapter | Site/library, Graph app grants/subscription, secured destination, source ACL resolution, actual content/deletion/revocation E2E |
| #9 Dataverse | Organization-scoped account/case webhook and explicit partial-update handling | Environment ID, registered steps/service endpoint, full snapshot hydration and permissions, live create/update/delete |
| #10 Azure Monitor | Deployed scoped common-alert adapter, action group, real validation metric-alert delivery through Eventstream | Complete lifecycle evidence and selected App Insights telemetry export |
| #11 governed ontology | Latest-ACL KQL policy, unresolved-deny behavior, engine regression and binding/access preflight | Real consumer identities, permission mappings, OneLake/ontology/agent policies and two-user revocation proof |

## Evidence and limits

- [Backbone transport read-back](../evidence/2026-11-25/event-backbone/README.md).
- [State/security evidence](../evidence/2026-11-25/backbone-state-security/README.md).
- [Governance design and cutover gates](backbone-state-and-governance.md).
- [Relay operation and source setup](../integrations/event-relay/README.md).
- [Real GitHub delivery and replay](../evidence/2026-11-25/event-relay/github-live-delivery.json).

The current lakehouse's `DefaultReader` grants `Read` on `*` to item `ReadAll`
members. Copying restricted raw events there would bypass KQL RLS. No raw export,
table replacement, ontology/agent rebinding, or changes to existing batch consumer
contracts were performed. The independent business baseline is useful evidence
of the current tables, but the full E2E evaluator rejected the available stale,
different-workspace comparison report. It is not a passing end-to-end test.

Inputs still needed: SharePoint site/library; Dataverse environment; Teams recipient
email; Jira/Confluence project/space and registered renewable Era credential;
approved source-to-Entra permissions and two consumer identities. Supply names or
URLs in conversation and provision secrets through Key Vault, never issue comments.
