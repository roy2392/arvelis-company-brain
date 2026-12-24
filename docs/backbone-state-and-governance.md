# Event backbone state and governed consumption

The 2026-11-25 deployment enables deterministic latest state and KQL row-level security on `ArvelisBrainEvents.BrainEvents` in workspace `e8c45168-db2c-4a66-abd3-1f30d20dd138`. It preserves the existing `BrainEntityLatest()` signature. The Lakehouse, ontology, published Data Agent, and nightly normalization remain on their existing tables. They are not yet consumers of the event backbone.

## Deployed KQL behavior

`scripts/brain_event_state.py` generates and deploys four functions and an RLS policy:

- `BrainEntityState()` returns one latest row per `(source, entity_type, entity_id)`, including tombstones.
- `BrainEntityLatest()` removes `deleted`, `removed`, and `delete` tombstones. It also hides an entity whose newest event has `payload.partial_update=true` until a full hydrated event arrives.
- `BrainEventsAccess()` protects raw events with the **latest entity ACL**. A later revocation hides earlier history; an earlier grant cannot be resurrected by filtering before latest-state selection.
- `BrainBackboneHealth()` reports recent volume, distinct event IDs, unresolved ACLs, and pending hydration.

State ordering uses UTC event time, tombstone precedence at equal timestamps, event ID, then a content hash. Replayed and out-of-order events therefore do not create duplicate latest rows. Equal-time updates use a deterministic tie break, not an inferred source sequence. Sources must supply authoritative `occurred_at` and full snapshots; source-specific hydration is still required for partial webhooks.

Fabric rejected `summarize` inside RLS. The deployed policy selects the newest ACL using a self anti-join containing only the allowed operators. This is verified for the demo workload, but history-per-entity growth can make the join expensive. Benchmark realistic volumes and move to a separately governed maintained ACL-state table before large-scale adoption; do not remove the policy to improve performance.

## Explicit security boundary

An ordinary caller must be in the configured tenant, have `acl.resolved=true`, and match an ACL user object ID or a configured Entra group object ID whose membership the KQL engine validates. Friendly names such as `engineering` and `all-employees` grant no access. The initial deployment has **zero mapped consumer groups**.

Two already existing workspace administrators are explicit operator exceptions: `8490fec1-a895-4cf1-8a02-5d51fda72ac3` and `b6f82b7b-140b-4a12-a37f-63c174406b12`. The operator exception is intentional administrative access, including unresolved demo events. An operator's successful query is not evidence that a consumer can read permitted rows or is denied forbidden rows.

The live policy read-back and synthetic KQL engine regressions passed. The regressions inject a simulated principal into an isolated `datatable`; they neither impersonate a user nor create persistent records. Two real consumer identities and group membership/revocation tests are still required.

## Reproduce

Use an owner-only runtime config populated from live Fabric item discovery. `config/demo.json` points at an older environment and must not be used for this deployment. The runtime requires `tenant_id`, `workspace_id`, the live `eventhouse_database` metadata, and:

```json
{"brain_security":{"operator_object_ids":["<explicit-existing-operator-object-id>"],"mapped_group_object_ids":[]}}
```

```bash
.venv/bin/python scripts/brain_event_state.py plan --config .local/backbone-runtime.json --output .local/backbone-plan.json
.venv/bin/python scripts/brain_event_state.py inspect --config .local/backbone-runtime.json --output .local/backbone-before.json
.venv/bin/python scripts/brain_event_state.py apply --config .local/backbone-runtime.json --output .local/backbone-apply.json
.venv/bin/python scripts/brain_event_state.py verify --config .local/backbone-runtime.json --output .local/backbone-verify.json
.venv/bin/python scripts/brain_event_state.py regression --config .local/backbone-runtime.json --output .local/backbone-regression.json
.venv/bin/python scripts/brain_consumer_preflight.py --config .local/backbone-runtime.json --output .local/backbone-consumers.json
.venv/bin/python -m unittest discover -s tests -p 'test_brain_*.py' -v
```

The script refuses schema drift, unrelated existing RLS policies, and raw-table mirroring. Save the inspection receipt before applying; Fabric function/policy commands are not transactional. The deployment alters no table schema or stored rows. To change policy behavior, review generated KQL and explicit operator/group IDs, deploy, then rerun the engine regressions and actual consumer authorization checks. Do not disable RLS as a routine rollback.

## OneLake, ontology, and Data Agent migration gates (#5 and #11)

The live Lakehouse has `DefaultReader` permitting `Read` on `*` for its item `ReadAll` members. Both ontology and published agent definitions contain zero backbone bindings. A generic event envelope also does not satisfy the existing 21-table semantic contract. Replacing `dbo.jira_issues`, `dbo.repositories`, or other existing tables with envelope shortcuts would lose columns, relationships, and historical coverage.

The safe next implementation is a separately secured, hydrated snapshot destination with the exact existing table projections, followed by parallel verification and a binding cutover. Required evidence:

1. Approved source permission mappings to Entra IDs, including removals and unresolved mappings.
2. Separate OneLake access policies verified against direct storage reads and the intended users. KQL RLS is not exported with Parquet/Delta files.
3. Full source hydration and schema/key/relationship checks for each replaced semantic table, including deletions and reconciliation.
4. Fresh authenticated same-workspace Snowflake/Fabric comparison accepted by `evaluate_company_brain_e2e.py`, then no-regression business-answer evaluation.
5. Allowed and denied reads, plus revocation, through OneLake, ontology, and the published Data Agent using two actual consumer identities.
6. A reviewed cutover and rollback retaining the nightly reconciliation path.

No raw mirroring, table replacement, shortcut swap, or ontology/agent update was performed. The existing e2e runner was invoked and correctly rejected the available November 7 verification report: it is stale and identifies another workspace. That is a blocked evaluation, not a passing test. These issues remain open.

Microsoft documents [OneLake availability and its RLS limitation](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/event-house-onelake-availability) and [KQL RLS behavior, including administrative callers](https://learn.microsoft.com/en-us/kusto/management/row-level-security-policy?view=microsoft-fabric).

## Activator (#6)

`scripts/brain_activator_rule.py` is an **offline, disabled rule builder**. It appends to an existing decoded Activator readback and requires an actual sink-created SourceEvent ID, existing container, observed flat field mappings, and explicit Teams recipient email addresses. Its EventTrigger requires all four conditions: `priority=P1`, `is_key_customer=true`, `operation=created`, and `simulation=true`. Messages are clearly labeled simulation and contain no customer incident payload.

No Activator item, Eventstream sink, or notification was created. The current simulator has nested priority/customer fields but no verified key-customer flag or created-issue signal. A representative qualifying event, approved key-customer mapping, flat projection into an Activator sink, and recipient are still needed. The native TeamsMessage definition accepts recipient emails; a channel URL is not a recipient substitute. The builder cannot invent source entities or recipients, and refuses repeated appends.

The local tests verify rule structure and disabled settings. They are not a server import or sub-minute Teams delivery test. Once inputs are supplied, use the documented sink-first Eventstream workflow, append the rule to fresh readback, validate references, persist with `updateDefinition`, read back, explicitly enable it, and measure delivery with a simulated event ID. An incoming duplicate can still trigger repeated notifications; do not claim notification exactly-once semantics.
