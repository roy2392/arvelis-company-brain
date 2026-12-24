# Backbone state and security verification

Live changes: four KQL functions deployed and `BrainEventsAccess()` enabled as the `BrainEvents` row-level security policy. Original function/schema inspection is in `before.json`; current read-back is in `verification.json`. No stored rows or legacy tables were replaced.

`kql-regression.json` records a passing live-engine synthetic datatable test: only the newest active entity survived, revoked-user history returned zero rows, unresolved ACL history returned zero rows, and tombstone/partial states were suppressed. This is a simulated-principal contract test, **not** a second-user authentication test. The two existing administrator object IDs in `deployment.json` are explicit operator exceptions.

Sixteen local tests pass across `tests/test_brain_event_state.py` and `tests/test_brain_activator_rule.py`.

`consumer-preflight.json` captures live ontology/agent definition hashes, no backbone bindings, and the existing Lakehouse `DefaultReader` wildcard read rule. Raw events were not exported into that access scope. `consumer-baseline.json` independently read seven current OneLake Delta snapshots and built all three expected business cases; it did not call or evaluate the published agent. The full e2e CLI rejected the available stale, different-workspace source verification report as designed.

`activator-readiness.json` observed six Jira events, four with P1 priority and six with customer tags. None had the explicit key-customer flag or `created` operation needed by the demo rule. No Activator, sink, or Teams message was created. The disabled local rule builder also requires explicit recipient email addresses.

Issue status: #2 state implementation is live (real source latency depends on the separate connector proof). #5, #11, and #6 remain open for secured snapshot/binding migration, distinct consumer identity checks, and the simulated Teams delivery test respectively. See `docs/backbone-state-and-governance.md` for deployment commands and migration gates.
