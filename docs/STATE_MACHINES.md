# Company Brain state-machine audit

Audited 7 November 2026. Scope: the **Arvelis Company Brain** application, its local Claude bridge, cloud MCP service, evidence view, ingestion and deployment tools, Terraform, and acceptance workflows.

This inventory maps **46 areas**. They overlap: a request contains worker, lease, storage, and display lifecycles. Some areas already have named phases; others are derived views, stateless guards, or dependency-owned protocols. This is not a claim of 46 independent hidden machines.

An implicit state machine is behavior whose next action depends on earlier events, stored flags, tasks, caches, timestamps, or files, without one declared transition model. A straight-line transform or a condition on an input is not enough by itself.

Source baseline: `2e26406775850c676eba0e2ee0e62edaff69c613`, plus the current working tree after both defect fixes. Source references and hashes were updated for the fixes. Deployment and end-to-end acceptance are recorded separately in [live status](LIVE_STATUS.md). The complete structured inventory is in [state-machines.json](state-machines.json).

## Two reproduced defects, now fixed

### 1. Completed requests leave owner counters behind

Before the fix, the cloud job service reserved a counter for each owner. Both cleanup paths decremented it, but neither removed a zero entry. Forty sequential synthetic owners left forty zero entries while the active-job total returned to zero. This grows bookkeeping with the number of distinct owners over the process lifetime; no production memory exhaustion was observed.

The shared [release helper](../integrations/remote-mcp/jobs.py#L143) now removes the final owner entry under the admission lock. Both setup failure and worker cleanup call it. Positive counts for overlapping jobs and the existing quota are preserved.

Forty distinct owners leave an empty counter map after completion, with saved results still retrievable. Tests also cover overlap/refill/reuse, initial-write and lease failures, setup cancellation, operation failure, timeout, and cancellation during execution or final persistence.

### 2. An interrupted Fabric checkpoint write can prevent resume

Before the fix, Fabric deployment replaced its journal by truncating and rewriting the same file. A partial write could leave invalid JSON. Resume parsed that file before reconciling cloud state, so it stopped immediately. A local injected write interruption reproduced this path without network calls or cloud mutations. No live crash or lost cloud resource was observed.

The [writer](../scripts/deploy_fabric_solution.py#L78) now validates and serializes before touching the destination. It writes a private same-directory temporary, flushes and syncs it, atomically replaces the target, and syncs the parent directory where supported.

Fault tests preserve the previous JSON during a partial temporary write, file-sync failure, and interrupted replacement. A failure after replacement leaves the complete new checkpoint and reports the durability error. A fake-API bootstrap resumes the preserved journal and a repeat run creates no duplicate items.

**Recovery boundary:** handled failures clean up temporary files. A hard kill can leave a private temporary. Cloud mutation and its first local checkpoint remain separate operations; unknown remote outcomes still require reconciliation. The fix does not claim a distributed transaction.

## One request has several independent states

```mermaid
flowchart TD
    Auth[Request identity accepted] --> Admission[Capacity reserved]
    Admission --> Worker[Query worker]
    Worker --> Lease[Lease renewal]
    Worker --> Result[Tool result or failure]
    Result --> Stored[Persisted job document]
    Stored --> Poll[Owner and expiry checked on poll]
    Poll --> Display[Host card and evidence display]
    Display --> Review[Business answer reviewed separately]
```

- Stored `completed` means execution returned a result. That result can still have `isError=true`.
- Expired and interrupted are polling interpretations. They are not additional stored job statuses.
- A healthy process, accessible storage, accepted identity, completed query, rendered evidence, and correct business answer are separate claims.
- The host owns its card lifecycle. Retrying that card need not repeat the business query.

## Inventory index

| Area | Representation | Main state holder |
| --- | --- | --- |
| [1. Service lifecycle](#machine-1) | implicit | Process-memory ready flag and task set; reset on restart. |
| [2. Cached storage readiness](#machine-2) | implicit | Memory-only storage_ready/readiness_checked, independent of lifecycle ready. |
| [3. Per-process admission and reservations](#machine-3) | implicit | Counters and tasks are local to a replica; no distributed quota record. |
| [4. Durable job document and returned-result status](#machine-4) | partly-explicit | Private owner-scoped blob persists status/result/error; Principal/token/execution closure are not part of its schema. |
| [5. Operation and heartbeat task race](#machine-5) | implicit | Async tasks are memory-only; terminal effects are persisted separately. |
| [6. Blob lease liveness](#machine-6) | dependency-managed lease with application renewal coordinator | Lease is storage-owned and survives process death until expiration; renewal bookkeeping is local. |
| [7. Storage write retries and acknowledgment](#machine-7) | implicit | Acknowledged blob is durable; local attempt/deadline state is not. |
| [8. Owner-bound polling, expiry and interruption projection](#machine-8) | derived-view with a request-local long-poll loop | Expired/interrupted are response interpretations, not new persisted statuses; result retrieval does not mutate the job. |
| [9. Bearer authentication and request identity context](#machine-9) | request pipeline and scoped identity context | Principal/token are request/process memory only. Stable owner derives from tenant and object ID, not token or OAuth client. |
| [10. Dependency-owned signing-key cache](#machine-10) | dependency-managed cache | Process-local PyJWT caches; installed implementation has sixteen-entry per-key LRU with no time expiry separate from key-set TTL. |
| [11. Delegated-token exchange and shared cache mutex](#machine-11) | implicit | Shared per-process MSAL state, lock and tokens; no persistent token cache or assertion in job blob. |
| [12. Upstream route and MCP session phases](#machine-12) | protocol with partly explicit phases | Per-call client/session/stage in memory; returned result persistence belongs to BlobJobs. |
| [13. Optional non-gating ontology metadata probe](#machine-13) | optional request protocol | Request-local status only; no source rows or token persistence. |
| [14. Isolated refresh-grant diagnostic](#machine-14) | bounded diagnostic protocol | Isolated in-memory token/HTTP caches discarded after request; no refresh-token export or grant changes. |
| [15. Result presentation, provenance profile and historical snapshot](#machine-15) | transform | Presented result is persisted once; later configuration changes do not recompute historical results. New envelope is response-only. |
| [16. Stateless MCP dispatch and static resource delivery](#machine-16) | protocol | Transport is stateless; job persistence and identity are separate. Static HTML contains no query/owner data. |
| [17. Local bridge background queries](#machine-17) | implicit | Process-memory dictionary of request key, Task and monotonic creation time. |
| [18. Local bridge sign-in and remote session](#machine-18) | protocol and external login cache | Azure CLI owns the external login cache; token/session are transient. |
| [19. Local bridge tool discovery cache](#machine-19) | implicit | One process-local variable initialized to None. |
| [20. Evidence app connection and host lifecycle](#machine-20) | dependency-managed SDK and host lifecycle | App/SDK instance and DOM only. The host owns the enclosing card. |
| [21. Evidence app result display](#machine-21) | derived-view | DOM fields and a pure classifier; no durable transition record. |
| [22. Attachment selection and preview modes](#machine-22) | derived-view | Derived for each result; expandable record/raw-text controls live in DOM. |
| [23. Ontology extension and source mounting](#machine-23) | partly-explicit | Definition trees, review plan, operation-phase journal and separate mount-operation journal. |
| [24. Join repair write reconciliation](#machine-24) | partly-explicit | Plan, baseline/desired/readback trees and a phase journal. |
| [25. Transport, presentation and business acceptance](#machine-25) | derived acceptance axes and partly explicit evaluator lifecycle | Dated reports with source snapshots, response hashes and per-case outcomes. |
| [26. Azure namespace and account preflight](#machine-26) | stateless prerequisite decision/guard; not a temporal machine | Optional bounded report; no provider-registration journal. |
| [27. Azure reviewed foundation and service deployment](#machine-27) | implicit persisted workflow | Owner-only local Terraform state/plans/review JSON; atomic private writes. |
| [28. Entra registration and credential provisioning](#machine-28) | journaled external-operation saga | auth-registration.json, credential-deployments.json, temporary pending secret, owner-only Claude handoff, registered.tfvars.json. |
| [29. Image build, rollout and health verification](#machine-29) | cross-tool lifecycle | Git commit/image digest, service.tfvars.json, local Terraform state and receipts. |
| [30. Fabric workspace and item bootstrap](#machine-30) | journaled resumable workflow | plan.json, bootstrap-journal.json, runtime-config.json and generated item definitions. Checkpoint writes now validate and serialize first, sync a private same-directory temporary, replace atomically, and sync the directory where supported. |
| [31. Fabric refresh and independent source fidelity](#machine-31) | remote job plus verification lifecycle | refresh-job.json; engineering-upload.json; engineering-verification.json. |
| [32. Fabric ontology/data-agent publication and adoption handoff](#machine-32) | gated staged publication | SQL metadata/publication verification receipts; runtime config; generated Terraform import inputs. |
| [33. Full authenticated MCP acceptance runner](#machine-33) | explicit staged validator | Sanitized evidence and optional0600 raw-answer file; tokens memory-only. |
| [34. Two-user result ownership and downstream access](#machine-34) | explicit multi-principal validator | Sanitized receipt; query/result hashes; tokens only in memory. |
| [35. Genuine token expiration validation](#machine-35) | time-dependent validator | In-memory original/fresh token; final sanitized receipt. |
| [36. Same-token deny/restore policy observer](#machine-36) | operator-coordinated state machine | Private phase directory/signals/receipt; token only in live process. |
| [37. Real app-only absent-scp rejection](#machine-37) | bounded existing-identity validator | Sanitized allowlisted receipt; credentials and tokens in memory; CLI is plan-only. |
| [38. Curated review/archive construction](#machine-38) | file-backed deterministic lifecycle | Immutable archive, manifest, checksum; no release marker or Git tag. |
| [39. Validation and manually dispatched delivery workflow](#machine-39) | external CI state machines | GitHub run status/logs and bounded-retention Actions artifact. |
| [40. Terraform phase, monitoring and adoption flags](#machine-40) | coupled declarative flags and provider-managed lifecycles; not one executable machine | Sensitive local Terraform state; imported identifiers; cloud alert/user state. |
| [41. Snowflake connection, pipeline and source verification](#machine-41) | explicit command workflow with implicit cross-command lifecycle | Fabric connection/pipeline/job state, reviewed local definition, sanitized verification report. The helper exposes separate commands rather than a durable orchestration journal. |
| [42. Fabric asynchronous-operation observers](#machine-42) | nested temporal mechanism reused by provisioning and publication; not an additional top-level deployment | Remote operation is durable at Fabric; location, headers and loop position are only in process memory in this helper. |
| [43. Jira paging and ordered synthetic GitHub ingestion](#machine-43) | nested provider-executed workflow; includes a historical provisioning path | Fabric pipeline activity/job states and Eventhouse rows. Historical creation records its final pipeline response locally, without a table-by-table recovery journal. |
| [44. Normalization notebook table commits and final report](#machine-44) | nested stateful data-publication workflow; distinct from its pure row transform | Each table has its own Delta commit. A final normalization-result.json is written after the loop; this is not one transaction across all tables. |
| [45. Conditional OneLake file and Delta-log publication](#machine-45) | nested resumable file-publication mechanism with a historical standalone uploader | Remote files already uploaded survive interruption. Bootstrap returns a verified seed report to its caller; the historical script writes its aggregate receipt only at the end. |
| [46. One-shot local engineering Delta materialization](#machine-46) | historical local filesystem publication workflow; its row transformations are not separate temporal machines | Individual local Delta tables are durable as the loop progresses; the aggregate work/arvelis-data-manifest.json appears only after all writes finish. No progress journal is maintained. |

## Cloud runtime

<a id="machine-1"></a>

### 1. Service lifecycle

**Representation:** implicit.

**State vocabulary (not a linear sequence):** constructed/not-ready; open/serving; draining; closed.

**Transitions:** open verifies private storage before setting ready close clears ready before draining registered tasks grace expiry cancels remaining tasks, then closes storage and credential

**Guards:** private result container configured shutdown grace

**State holder:** Process-memory ready flag and task set; reset on restart.

**Recovery:** New process must open storage again; unfinished work is not reconstructed.

**Risk or boundary:** Potential race: close snapshots registered tasks while an admitted start may still await blob/lease setup. Existing drain test starts after task registration; no live failure demonstrated.

**Source:** [integrations/remote-mcp/jobs.py:49](../integrations/remote-mcp/jobs.py#L49), [integrations/remote-mcp/jobs.py:67](../integrations/remote-mcp/jobs.py#L67), [integrations/remote-mcp/jobs.py:89](../integrations/remote-mcp/jobs.py#L89), [integrations/remote-mcp/app.py:205](../integrations/remote-mcp/app.py#L205), [tests/test_remote_mcp.py:368](../tests/test_remote_mcp.py#L368).

<a id="machine-2"></a>

### 2. Cached storage readiness

**Representation:** implicit.

**State vocabulary (not a linear sequence):** unchecked; cached-ready; cached-not-ready; probe-due.

**Transitions:** after ten seconds, one lock-protected probe refreshes readiness private storage response sets storage_ready; exception/public access clears it lifecycle not-ready bypasses probe

**Guards:** readiness_lock coalesces probes four-second probe timeout configuration ten-second cache

**State holder:** Memory-only storage_ready/readiness_checked, independent of lifecycle ready.

**Recovery:** A later successful probe restores readiness; liveness endpoint remains independently available.

**Risk or boundary:** Potential invariant gap: start guards ready, not storage_ready. A failed readiness probe does not itself close admission; no deployed data leak or query failure inferred.

**Source:** [integrations/remote-mcp/jobs.py:63](../integrations/remote-mcp/jobs.py#L63), [integrations/remote-mcp/jobs.py:75](../integrations/remote-mcp/jobs.py#L75), [integrations/remote-mcp/app.py:213](../integrations/remote-mcp/app.py#L213), [integrations/remote-mcp/app.py:216](../integrations/remote-mcp/app.py#L216), [tests/test_remote_mcp.py:383](../tests/test_remote_mcp.py#L383).

<a id="machine-3"></a>

### 3. Per-process admission and reservations

**Representation:** implicit.

**State vocabulary (not a linear sequence):** slot-available; reserved/setup; registered-worker; released; rejected.

**Transitions:** under lock reserve owner/global counters before any storage await write initial blob and acquire lease before registering task setup failure or worker cleanup releases one reservation under the lock and removes the owner entry when its final slot is released

**Guards:** ready is true owner count below four process active count below thirty-two admission lock

**State holder:** Counters and tasks are local to a replica; no distributed quota record.

**Recovery:** Setup failure and worker cleanup share one release helper. Positive owner counts survive overlapping work; the final release removes the entry without deleting stored results.

**Risk or boundary:** The original zero-counter retention defect is fixed and covered by distinct-owner, overlap, failure, timeout and cancellation tests. Per-process limits are still not fleet-wide quotas.

**Source:** [integrations/remote-mcp/jobs.py:152](../integrations/remote-mcp/jobs.py#L152), [integrations/remote-mcp/jobs.py:164](../integrations/remote-mcp/jobs.py#L164), [integrations/remote-mcp/jobs.py:170](../integrations/remote-mcp/jobs.py#L170), [integrations/remote-mcp/jobs.py:233](../integrations/remote-mcp/jobs.py#L233), [tests/test_remote_mcp.py:437](../tests/test_remote_mcp.py#L437), [tests/test_remote_mcp.py:449](../tests/test_remote_mcp.py#L449), [integrations/remote-mcp/jobs.py:143](../integrations/remote-mcp/jobs.py#L143).

<a id="machine-4"></a>

### 4. Durable job document and returned-result status

**Representation:** partly-explicit.

**State vocabulary (not a linear sequence):** absent; running; completed with CallToolResult; failed with controlled error.

**Transitions:** initial create writes running with creation/expiry times returned operation result changes local document to completed, then persists exception/cancellation changes local document to failed, then attempts persistence

**Guards:** owner/query identifiers validated leased terminal write four-MiB serialized-document limit

**State holder:** Private owner-scoped blob persists status/result/error; Principal/token/execution closure are not part of its schema.

**Recovery:** Another replica reads stored result; unfinished operation is never reconstructed or replayed.

**Risk or boundary:** Important parallel state, not a defect: completed can contain isError=true. Offline reproduction confirmed this. In-memory terminal status can differ from durable status if persistence fails.

**Source:** [integrations/remote-mcp/jobs.py:159](../integrations/remote-mcp/jobs.py#L159), [integrations/remote-mcp/jobs.py:204](../integrations/remote-mcp/jobs.py#L204), [integrations/remote-mcp/jobs.py:207](../integrations/remote-mcp/jobs.py#L207), [integrations/remote-mcp/jobs.py:222](../integrations/remote-mcp/jobs.py#L222), [integrations/remote-mcp/jobs.py:266](../integrations/remote-mcp/jobs.py#L266), [tests/test_remote_mcp.py:303](../tests/test_remote_mcp.py#L303), [tests/test_remote_mcp.py:417](../tests/test_remote_mcp.py#L417).

<a id="machine-5"></a>

### 5. Operation and heartbeat task race

**Representation:** implicit.

**State vocabulary (not a linear sequence):** operation-and-heartbeat-running; operation-returned; heartbeat-lost; deadline-elapsed; cancelled; persisting; cleaning-up.

**Transitions:** start both tasks and wait for first completion or query deadline heartbeat completion takes precedence if both tasks are done persist terminal document before cancelling/joining children and releasing lease

**Guards:** query_timeout heartbeat must remain alive shared persistence budget

**State holder:** Async tasks are memory-only; terminal effects are persisted separately.

**Recovery:** Failure/cancellation produces controlled error when possible; otherwise poll detects lost lease.

**Risk or boundary:** Potential deadline concern: operation cancellation happens during final cleanup, after a terminal persistence attempt; operation-returned is not yet durable-success. No live bound violation demonstrated.

**Source:** [integrations/remote-mcp/jobs.py:180](../integrations/remote-mcp/jobs.py#L180), [integrations/remote-mcp/jobs.py:189](../integrations/remote-mcp/jobs.py#L189), [integrations/remote-mcp/jobs.py:194](../integrations/remote-mcp/jobs.py#L194), [integrations/remote-mcp/jobs.py:200](../integrations/remote-mcp/jobs.py#L200), [integrations/remote-mcp/jobs.py:224](../integrations/remote-mcp/jobs.py#L224), [tests/test_remote_mcp.py:537](../tests/test_remote_mcp.py#L537), [tests/test_remote_mcp.py:576](../tests/test_remote_mcp.py#L576).

<a id="machine-6"></a>

### 6. Blob lease liveness

**Representation:** dependency-managed lease with application renewal coordinator.

**State vocabulary (not a linear sequence):** available; leased; renewing; renew-retry; lost/expired; breaking; released.

**Transitions:** acquire a sixty-second lease before launching execution renew every fifteen seconds with transient retries release at cleanup; absence of a live lease later enables interruption detection

**Guards:** renew retries end fifteen seconds before expiry measured from last successful renewal lease conflicts are permanent, not retryable

**State holder:** Lease is storage-owned and survives process death until expiration; renewal bookkeeping is local.

**Recovery:** No worker recovery/replay; polling recognizes expired lease after the age guard.

**Risk or boundary:** Lease state and document status are independent. A running document can outlive the process; breaking is temporarily treated as live by poll.

**Source:** [integrations/remote-mcp/jobs.py:43](../integrations/remote-mcp/jobs.py#L43), [integrations/remote-mcp/jobs.py:166](../integrations/remote-mcp/jobs.py#L166), [integrations/remote-mcp/jobs.py:181](../integrations/remote-mcp/jobs.py#L181), [integrations/remote-mcp/jobs.py:230](../integrations/remote-mcp/jobs.py#L230), [integrations/remote-mcp/jobs.py:270](../integrations/remote-mcp/jobs.py#L270), [tests/test_remote_mcp.py:405](../tests/test_remote_mcp.py#L405), [tests/test_remote_mcp.py:537](../tests/test_remote_mcp.py#L537).

<a id="machine-7"></a>

### 7. Storage write retries and acknowledgment

**Representation:** implicit.

**State vocabulary (not a linear sequence):** attempting; transient-failure; backoff; retrying; acknowledged; permanent-failure; deadline-exhausted.

**Transitions:** idempotent renewal/terminal writes retry after 0.5 and 2 seconds permanent errors or exhausted deadline propagate cancelled worker attempts failure persistence once without retry

**Guards:** fixed transient error/status allowlist twenty-second shared final-write budget initial blob creation is not retried four-MiB serialization cap

**State holder:** Acknowledged blob is durable; local attempt/deadline state is not.

**Recovery:** Failure-write shares the success-write budget; if no terminal write succeeds, lease-based polling reports interruption.

**Risk or boundary:** Potential ambiguity: a write may commit before its acknowledgment is lost, leaving durable completed data while local cleanup logs failed. This ambiguity is not covered by the before-write failure fake.

**Source:** [integrations/remote-mcp/jobs.py:34](../integrations/remote-mcp/jobs.py#L34), [integrations/remote-mcp/jobs.py:113](../integrations/remote-mcp/jobs.py#L113), [integrations/remote-mcp/jobs.py:120](../integrations/remote-mcp/jobs.py#L120), [integrations/remote-mcp/jobs.py:138](../integrations/remote-mcp/jobs.py#L138), [integrations/remote-mcp/jobs.py:198](../integrations/remote-mcp/jobs.py#L198), [integrations/remote-mcp/jobs.py:217](../integrations/remote-mcp/jobs.py#L217), [tests/test_remote_mcp.py:526](../tests/test_remote_mcp.py#L526), [tests/test_remote_mcp.py:550](../tests/test_remote_mcp.py#L550), [tests/test_remote_mcp.py:563](../tests/test_remote_mcp.py#L563).

<a id="machine-8"></a>

### 8. Owner-bound polling, expiry and interruption projection

**Representation:** derived-view with a request-local long-poll loop.

**State vocabulary (not a linear sequence):** unavailable; pending; completed-result; failed-result; expired; interrupted; temporary-storage-error.

**Transitions:** validate owner/query and read blob expiry overrides every stored status completed/failed return directly running with live lease remains pending old running without live lease rereads to resolve completion race, else returns interruption long poll repeats pending until deadline

**Guards:** owner hash path expiresAt wall clock age over sixty seconds before lost-worker interpretation twelve-second read deadline at-most-two-second poll delay

**State holder:** Expired/interrupted are response interpretations, not new persisted statuses; result retrieval does not mutate the job.

**Recovery:** Retry same ID for temporary storage failure; submit a new query only for intentionally new execution.

**Risk or boundary:** TTL uses wall clock while worker/retry deadlines use monotonic time. Unknown or unavailable source results must not be inferred from pending/expired/interrupted responses.

**Source:** [integrations/remote-mcp/jobs.py:105](../integrations/remote-mcp/jobs.py#L105), [integrations/remote-mcp/jobs.py:237](../integrations/remote-mcp/jobs.py#L237), [integrations/remote-mcp/jobs.py:248](../integrations/remote-mcp/jobs.py#L248), [integrations/remote-mcp/jobs.py:258](../integrations/remote-mcp/jobs.py#L258), [tests/test_remote_mcp.py:396](../tests/test_remote_mcp.py#L396), [tests/test_remote_mcp.py:405](../tests/test_remote_mcp.py#L405), [tests/test_remote_mcp.py:595](../tests/test_remote_mcp.py#L595).

<a id="machine-9"></a>

### 9. Bearer authentication and request identity context

**Representation:** request pipeline and scoped identity context.

**State vocabulary (not a linear sequence):** unauthenticated; verifying; rejected; principal-established; dispatching; context-reset.

**Transitions:** read only Authorization Bearer verify signing key and required claims rejection returns401; acceptance sets Principal context finally resets context after dispatch

**Guards:** RS256 and expected issuer/audience/tenant approved client and required delegated scope v2 token, time claims and UUID object ID sixteen-KiB inbound token bound

**State holder:** Principal/token are request/process memory only. Stable owner derives from tenant and object ID, not token or OAuth client.

**Recovery:** Every request, including polling, authenticates again; new same-user token can retrieve retained owner-bound results.

**Risk or boundary:** Authentication, job execution and storage lifetime are independent. An admitted job does not continuously revalidate its incoming token while executing.

**Source:** [integrations/remote-mcp/auth.py:94](../integrations/remote-mcp/auth.py#L94), [integrations/remote-mcp/auth.py:103](../integrations/remote-mcp/auth.py#L103), [integrations/remote-mcp/auth.py:115](../integrations/remote-mcp/auth.py#L115), [integrations/remote-mcp/auth.py:135](../integrations/remote-mcp/auth.py#L135), [integrations/remote-mcp/app.py:62](../integrations/remote-mcp/app.py#L62), [tests/test_remote_mcp.py:61](../tests/test_remote_mcp.py#L61), [tests/test_remote_mcp.py:68](../tests/test_remote_mcp.py#L68), [tests/test_remote_mcp.py:76](../tests/test_remote_mcp.py#L76).

<a id="machine-10"></a>

### 10. Dependency-owned signing-key cache

**Representation:** dependency-managed cache.

**State vocabulary (not a linear sequence):** cold-key-set; cached-key-set; expired-key-set; cached-signing-key; unknown-key.

**Transitions:** cold/expired key-set lookup fetches issuer keys known signing key may return from LRU unknown key can trigger dependency-managed refresh/cooldown

**Guards:** configured tenant JWKS URL key-set lifetime three hundred seconds cache_keys enabled

**State holder:** Process-local PyJWT caches; installed implementation has sixteen-entry per-key LRU with no time expiry separate from key-set TTL.

**Recovery:** Key-set refresh replaces the key-set cache, not an already cached per-key LRU entry. Per-key entries leave through LRU eviction, explicit cache clearing, or process restart.

**Risk or boundary:** Potential test gap: project tests do not exercise key removal/eviction or rotation cooldown. A three-hundred-second key-set TTL does not imply every cached signing key is rechecked on that interval; not a demonstrated production vulnerability.

**Source:** [integrations/remote-mcp/auth.py:107](../integrations/remote-mcp/auth.py#L107).

<a id="machine-11"></a>

### 11. Delegated-token exchange and shared cache mutex

**Representation:** implicit.

**State vocabulary (not a linear sequence):** waiting-for-lock; exchanging; token-available; delegation-required; cancelling/waiting-for-worker.

**Transitions:** serialize shared MSAL cache behind lock perform route-specific OBO in a worker thread return delegated token or controlled DelegationError on cancellation await shielded worker before releasing lock

**Guards:** approved route and fixed existing scopes incoming Principal assertion confidential backend credential memory-only cache and no raw-token logging

**State holder:** Shared per-process MSAL state, lock and tokens; no persistent token cache or assertion in job blob.

**Recovery:** Subsequent request may obtain a new delegated token; controlled consent/sign-in failure asks connector reconnection, without automatic grant.

**Risk or boundary:** Potential bound/test gap: cancellation waits for synchronous worker completion. An HTTP socket timeout alone does not prove a whole-operation wall-clock shutdown bound. The lock serializes users/routes per process.

**Source:** [integrations/remote-mcp/auth.py:143](../integrations/remote-mcp/auth.py#L143), [integrations/remote-mcp/auth.py:209](../integrations/remote-mcp/auth.py#L209), [integrations/remote-mcp/auth.py:220](../integrations/remote-mcp/auth.py#L220), [tests/test_remote_mcp.py:84](../tests/test_remote_mcp.py#L84), [tests/test_remote_mcp.py:94](../tests/test_remote_mcp.py#L94), [tests/test_remote_mcp.py:135](../tests/test_remote_mcp.py#L135).

<a id="machine-12"></a>

### 12. Upstream route and MCP session phases

**Representation:** protocol with partly explicit phases.

**State vocabulary (not a linear sequence):** route-validated; delegation; fabric_connect; fabric_initialize; fabric_tool; fabric_close; presentation; returned; exception.

**Transitions:** validate route/tool and prefix agent question only obtain delegated token and open fresh HTTP/MCP session initialize then call fixed tool close transport before presentation and returning result error logs bounded phase/categories then rethrows

**Guards:** fixed endpoints/tool allowlists question budgets without truncation connect/read/query timeout configuration redirects disabled

**State holder:** Per-call client/session/stage in memory; returned result persistence belongs to BlobJobs.

**Recovery:** Application layer does not replay failed business calls. Returned MCP isError is distinct from transport exception.

**Risk or boundary:** Phase label is explicit, but legal transitions are procedural. A failure during session close can prevent a previously obtained tool result from being returned.

**Source:** [integrations/remote-mcp/upstream.py:279](../integrations/remote-mcp/upstream.py#L279), [integrations/remote-mcp/upstream.py:313](../integrations/remote-mcp/upstream.py#L313), [integrations/remote-mcp/upstream.py:322](../integrations/remote-mcp/upstream.py#L322), [integrations/remote-mcp/upstream.py:347](../integrations/remote-mcp/upstream.py#L347), [integrations/remote-mcp/upstream.py:352](../integrations/remote-mcp/upstream.py#L352), [integrations/remote-mcp/upstream.py:357](../integrations/remote-mcp/upstream.py#L357), [tests/test_remote_mcp.py:633](../tests/test_remote_mcp.py#L633), [tests/test_remote_mcp.py:656](../tests/test_remote_mcp.py#L656).

<a id="machine-13"></a>

### 13. Optional non-gating ontology metadata probe

**Representation:** optional request protocol.

**State vocabulary (not a linear sequence):** disabled/bypassed; requesting; success; http-failure; transport-failure; timeout; continuing-original-call.

**Transitions:** only ontology plus enabled flag runs fixed-URL GET with same token discard response bodies and log bounded outcome continue original MCP call after ordinary failure

**Guards:** default-off flag same fixed endpoint/token whole-probe deadline no redirects or body read

**State holder:** Request-local status only; no source rows or token persistence.

**Recovery:** Ordinary probe failure never gates MCP; outer cancellation propagates.

**Risk or boundary:** A successful metadata probe is not proof of ontology MCP authorization. No demonstrated runtime defect.

**Source:** [integrations/remote-mcp/upstream.py:192](../integrations/remote-mcp/upstream.py#L192), [integrations/remote-mcp/upstream.py:339](../integrations/remote-mcp/upstream.py#L339), [tests/test_upstream_auth_diagnostics.py:240](../tests/test_upstream_auth_diagnostics.py#L240), [tests/test_upstream_auth_diagnostics.py:262](../tests/test_upstream_auth_diagnostics.py#L262), [tests/test_upstream_auth_diagnostics.py:277](../tests/test_upstream_auth_diagnostics.py#L277).

<a id="machine-14"></a>

### 14. Isolated refresh-grant diagnostic

**Representation:** bounded diagnostic protocol.

**State vocabulary (not a linear sequence):** disabled; isolated-context; original-OBO; eligible-initialize-auth-failure; precondition-unavailable; refreshing; probe-token-ready; probe-initialize-completed/unavailable; original-error-propagated.

**Transitions:** enabled ontology creates fresh request-local MSAL context only pure initialize-stage401/403 failures trigger one probe check account/refresh token identity and existing scope bounds optionally initialize once with refreshed token, never call business tool preserve original failure or outer cancellation

**Guards:** default-off flag one matching user/tenant/client account same audience and existing scopes only refreshed scopes cannot increase whole-control deadline

**State holder:** Isolated in-memory token/HTTP caches discarded after request; no refresh-token export or grant changes.

**Recovery:** Diagnostic never upgrades original failure into a successful answer; unavailable states remain bounded labels.

**Risk or boundary:** Diagnostic token claim parsing is sanity checking, not an authorization verifier. No demonstrated defect; cancellation can abandon the isolated bounded worker without sharing its cache.

**Source:** [integrations/remote-mcp/auth.py:155](../integrations/remote-mcp/auth.py#L155), [integrations/remote-mcp/auth.py:167](../integrations/remote-mcp/auth.py#L167), [integrations/remote-mcp/auth.py:180](../integrations/remote-mcp/auth.py#L180), [integrations/remote-mcp/auth.py:193](../integrations/remote-mcp/auth.py#L193), [integrations/remote-mcp/upstream.py:290](../integrations/remote-mcp/upstream.py#L290), [integrations/remote-mcp/upstream.py:361](../integrations/remote-mcp/upstream.py#L361), [tests/test_ontology_refresh_diagnostic.py:288](../tests/test_ontology_refresh_diagnostic.py#L288), [tests/test_ontology_refresh_diagnostic.py:309](../tests/test_ontology_refresh_diagnostic.py#L309), [tests/test_ontology_refresh_diagnostic.py:335](../tests/test_ontology_refresh_diagnostic.py#L335).

<a id="machine-15"></a>

### 15. Result presentation, provenance profile and historical snapshot

**Representation:** transform.

**State vocabulary (not a linear sequence):** raw-error/empty; raw-business-result; policy-presented; persisted-version; response-metadata-copy; reserved-key-collision.

**Transitions:** errors/empty results bypass added guidance business results receive idempotent generic guidance and profile-gated demo notice ontology metadata bypasses business wrapper saved historical results are returned unchanged pending helper copies typed attachments into response-only metadata if key absent

**Guards:** exact demo-profile binding no inferred source fields typed EmbeddedResource blocks only preserve original metadata collisions

**State holder:** Presented result is persisted once; later configuration changes do not recompute historical results. New envelope is response-only.

**Recovery:** Clients retain ordinary content fallback; no source-query replay or stored-document mutation for metadata projection.

**Risk or boundary:** This is a guarded transformation, not proof of model semantic correctness. The current-working-tree metadata helper was pending at audit time and was not demonstrated by the failed exact-blob read.

**Source:** [integrations/remote-mcp/upstream.py:243](../integrations/remote-mcp/upstream.py#L243), [integrations/remote-mcp/upstream.py:259](../integrations/remote-mcp/upstream.py#L259), [integrations/remote-mcp/upstream.py:354](../integrations/remote-mcp/upstream.py#L354), [integrations/remote-mcp/jobs.py:266](../integrations/remote-mcp/jobs.py#L266), [integrations/remote-mcp/app.py:41](../integrations/remote-mcp/app.py#L41), [integrations/remote-mcp/app.py:178](../integrations/remote-mcp/app.py#L178), [tests/test_evidence_synthesis.py:78](../tests/test_evidence_synthesis.py#L78), [tests/test_evidence_synthesis.py:253](../tests/test_evidence_synthesis.py#L253), [tests/test_mcp_evidence_ui.py:237](../tests/test_mcp_evidence_ui.py#L237).

<a id="machine-16"></a>

### 16. Stateless MCP dispatch and static resource delivery

**Representation:** protocol.

**State vocabulary (not a linear sequence):** HTTP request; authenticated; initialize/discovery/tool/resource dispatch; schema-validated; resource-found/unavailable; response.

**Transitions:** authenticate every MCP request before manager dispatch SDK dispatches initialize/list/call/read methods exact resource URI returns fixed HTML with boolean profile substitution unknown/missing resource returns controlled error

**Guards:** exact /mcp route allowed host/origins sixty-four-KiB request-body limit fixed static resource URI/path same bearer wrapper for resources

**State holder:** Transport is stateless; job persistence and identity are separate. Static HTML contains no query/owner data.

**Recovery:** Clients can retry resource display without resubmitting business query; ordinary text/resource fallback remains.

**Risk or boundary:** Stateless transport does not make the application stateless. Client rendering/bridge transitions are outside this backend audit.

**Source:** [integrations/remote-mcp/app.py:147](../integrations/remote-mcp/app.py#L147), [integrations/remote-mcp/app.py:160](../integrations/remote-mcp/app.py#L160), [integrations/remote-mcp/app.py:198](../integrations/remote-mcp/app.py#L198), [integrations/remote-mcp/app.py:225](../integrations/remote-mcp/app.py#L225), [tests/test_remote_mcp.py:714](../tests/test_remote_mcp.py#L714), [tests/test_mcp_evidence_ui.py:112](../tests/test_mcp_evidence_ui.py#L112), [tests/test_mcp_evidence_ui.py:130](../tests/test_mcp_evidence_ui.py#L130), [tests/test_mcp_evidence_ui.py:139](../tests/test_mcp_evidence_ui.py#L139).


## Local bridge, evidence view, and answer acceptance

<a id="machine-17"></a>

### 17. Local bridge background queries

**Representation:** implicit.

**State vocabulary (not a linear sequence):** absent; running; returned; errored; evicted.

**Transitions:** start creates a Task; equivalent in-flight arguments reuse it; poll reads Task completion; later starts evict old completed work or one finished job when the 16-slot map is full.

**Guards:** Only ontology ask calls use jobs; all 16 running rejects new work. Poll never resubmits.

**State holder:** Process-memory dictionary of request key, Task and monotonic creation time.

**Recovery:** Restart loses every handle. Only done jobs are eligible for age cleanup on a later start; the 1800-second threshold measures age from creation, not completion.

**Risk or boundary:** Eviction and expiry are lazy and depend on another request, not a dedicated timer.

**Source:** [integrations/claude-fabric-mcp/server.py:105](../integrations/claude-fabric-mcp/server.py#L105), [integrations/claude-fabric-mcp/server.py:203](../integrations/claude-fabric-mcp/server.py#L203).

<a id="machine-18"></a>

### 18. Local bridge sign-in and remote session

**Representation:** protocol and external login cache.

**State vocabulary (not a linear sequence):** acquiring CLI token; connecting; initializing; executing; closing; renewal required.

**Transitions:** Each operation starts a token subprocess, opens a remote session, initializes and closes it. Nonzero exit asks for renewal; 45-second acquisition timeout kills and reaps the subprocess.

**Guards:** Fixed tenant/resource and endpoint allowlist; no redirects.

**State holder:** Azure CLI owns the external login cache; token/session are transient.

**Recovery:** Operator renews login, then the next operation acquires a token afresh.

**Risk or boundary:** This is the historical local connection, separate from the deployed cloud OBO path.

**Source:** [integrations/claude-fabric-mcp/server.py:61](../integrations/claude-fabric-mcp/server.py#L61), [integrations/claude-fabric-mcp/server.py:84](../integrations/claude-fabric-mcp/server.py#L84).

<a id="machine-19"></a>

### 19. Local bridge tool discovery cache

**Representation:** implicit.

**State vocabulary (not a linear sequence):** cold; discovering; cached; failed-discovery.

**Transitions:** First successful discovery filters upstream tools and caches the list; later discovery returns it unchanged. Failure leaves it cold.

**Guards:** Only configured names are exposed; ontology adds its local poll helper.

**State holder:** One process-local variable initialized to None.

**Recovery:** A process restart clears the cache; there is no explicit invalidation transition.

**Risk or boundary:** An empty or outdated successful discovery remains cached for the process lifetime; a client refresh alone need not re-query the upstream.

**Source:** [integrations/claude-fabric-mcp/server.py:142](../integrations/claude-fabric-mcp/server.py#L142), [integrations/claude-fabric-mcp/server.py:160](../integrations/claude-fabric-mcp/server.py#L160).

<a id="machine-20"></a>

### 20. Evidence app connection and host lifecycle

**Representation:** dependency-managed SDK and host lifecycle.

**State vocabulary (not a linear sequence):** waiting for host; connecting; connected; cancelled; connection failed; host card failed.

**Transitions:** The app installs result/cancellation handlers before SDK connect. Its callbacks replace the derived display. Host card failure and Retry are externally observed host behavior, not transition logic implemented by the app.

**Guards:** Read-only SDK connection; no source tool calls or external requests.

**State holder:** App/SDK instance and DOM only. The host owns the enclosing card.

**Recovery:** Host Retry/remount creates a fresh app; no application-owned retry policy.

**Risk or boundary:** A healthy backend and completed query do not establish that the host mounted or displayed the app. This was observed in the revision-16 rehearsal.

**Source:** [integrations/remote-mcp/ui/main.mjs:4](../integrations/remote-mcp/ui/main.mjs#L4), [integrations/remote-mcp/ui/render.mjs:74](../integrations/remote-mcp/ui/render.mjs#L74), [integrations/remote-mcp/ui/template.html:20](../integrations/remote-mcp/ui/template.html#L20).

<a id="machine-21"></a>

### 21. Evidence app result display

**Representation:** derived-view.

**State vocabulary (not a linear sequence):** waiting; running; error; evidence; empty; view unavailable.

**Transitions:** Each tool result clears prior content, classifies the result, and renders a new view. isError wins; a complete running envelope in the first text block yields running.

**Guards:** Running needs status, query ID and next action. No business answer is displayed while pending.

**State holder:** DOM fields and a pure classifier; no durable transition record.

**Recovery:** A new result replaces the old display; cancellation/connection failure clears records.

**Risk or boundary:** Transport, tool outcome and evidence content are separate axes. The classifier is not an answer-accuracy check.

**Source:** [integrations/remote-mcp/ui/evidence-data.mjs:128](../integrations/remote-mcp/ui/evidence-data.mjs#L128), [integrations/remote-mcp/ui/render.mjs:80](../integrations/remote-mcp/ui/render.mjs#L80).

<a id="machine-22"></a>

### 22. Attachment selection and preview modes

**Representation:** derived-view.

**State vocabulary (not a linear sequence):** original typed resources; metadata fallback; plain text only; CSV preview; raw fallback; preview capped.

**Transitions:** Prefer original typed resources, otherwise a validated versioned metadata copy. Explicit CSV MIME enables parsing; malformed or oversized data falls back; only the first 20 records are previewed.

**Guards:** No reconstruction from ordinary prose; original names/values are literal text nodes; each text attachment is bounded to 1 MiB.

**State holder:** Derived for each result; expandable record/raw-text controls live in DOM.

**Recovery:** Original response remains available when preview is unavailable. Invalid metadata is ignored wholesale.

**Risk or boundary:** Metadata fallback is a tested working-tree change, not a verified deployed feature. Host-preserved text and host-preserved typed resources are different states.

**Source:** [integrations/remote-mcp/ui/evidence-data.mjs:109](../integrations/remote-mcp/ui/evidence-data.mjs#L109), [integrations/remote-mcp/ui/render.mjs:31](../integrations/remote-mcp/ui/render.mjs#L31).

<a id="machine-23"></a>

### 23. Ontology extension and source mounting

**Representation:** partly-explicit.

**State vocabulary (not a linear sequence):** prepared; ontology verified; mount request accepted; mount verified; agent source verified; draft verified; published verified.

**Transitions:** Review hashes bind baseline and proposed definitions; updates are read back; source discovery precedes table selection and publication. Resume checks the same ontology, baseline and verification evidence.

**Guards:** Exact reviewed IDs/hashes; no invented element IDs; fresh source verification; owned definition changes only.

**State holder:** Definition trees, review plan, operation-phase journal and separate mount-operation journal.

**Recovery:** Published-verified short-circuits after a hash check; partial state can resume only when the saved/live definitions match.

**Risk or boundary:** The main phase journal uses atomic replacement, but mount-operation records use direct writes. Cloud success and local recording are not one transaction.

**Source:** [scripts/extend_snowflake_ontology.py:418](../scripts/extend_snowflake_ontology.py#L418), [scripts/extend_snowflake_ontology.py:540](../scripts/extend_snowflake_ontology.py#L540), [scripts/extend_snowflake_ontology.py:561](../scripts/extend_snowflake_ontology.py#L561), [scripts/extend_snowflake_ontology.py:618](../scripts/extend_snowflake_ontology.py#L618).

<a id="machine-24"></a>

### 24. Join repair write reconciliation

**Representation:** partly-explicit.

**State vocabulary (not a linear sequence):** reviewed; write started; write submitted; operation recovered; ontology verified; draft verified; published verified.

**Transitions:** Each mutation records started then submitted. A submitted operation is polled before another write. Live definitions must match the reviewed baseline or desired tree before advancing.

**Guards:** Started with unknown outcome stops. Missing operation ID without terminal response stops. Hash mismatches fail closed.

**State holder:** Plan, baseline/desired/readback trees and a phase journal.

**Recovery:** Resume reconciles exact live definitions and existing operation IDs; unknown outcomes require inspection.

**Risk or boundary:** The named phases are explicit; permitted transitions are spread across conditionals and file hashes rather than one transition table.

**Source:** [scripts/repair_company_brain_joins.py:223](../scripts/repair_company_brain_joins.py#L223), [scripts/repair_company_brain_joins.py:239](../scripts/repair_company_brain_joins.py#L239), [scripts/repair_company_brain_joins.py:269](../scripts/repair_company_brain_joins.py#L269).

<a id="machine-25"></a>

### 25. Transport, presentation and business acceptance

**Representation:** derived acceptance axes and partly explicit evaluator lifecycle.

**State vocabulary (not a linear sequence):** independent facts read; running; failed; needs review; machine passed; manual review passed; presentation passed but business review required.

**Transitions:** Live evaluation compares complete combined rows and provenance. Separate delivery checks compare source/presented payloads. Manual review requires a nonempty reviewer identifier and validates a populated checklist, visible anchors, and exact transcribed business rows. Source/response hashes are recorded separately; this reviewer gate does not validate supplied hashes.

**Guards:** A successful tool call or filename/disclosure check cannot by itself produce business acceptance.

**State holder:** Dated reports with source snapshots, response hashes and per-case outcomes.

**Recovery:** An incomplete comparison remains needs-review; independent manual review can add its bounded result without silently changing the original evidence.

**Risk or boundary:** Different layers use similar status words. The report should retain every axis rather than flatten them into one success boolean.

**Source:** [scripts/evaluate_company_brain_e2e.py:224](../scripts/evaluate_company_brain_e2e.py#L224), [scripts/evaluate_company_brain_e2e.py:242](../scripts/evaluate_company_brain_e2e.py#L242), [scripts/test_company_brain_delivery.py:148](../scripts/test_company_brain_delivery.py#L148), [scripts/evaluate_company_brain_presentation.py:138](../scripts/evaluate_company_brain_presentation.py#L138), [scripts/evaluate_company_brain_e2e.py:336](../scripts/evaluate_company_brain_e2e.py#L336), [scripts/evaluate_company_brain_presentation.py:145](../scripts/evaluate_company_brain_presentation.py#L145).


## Deployment, validation, and delivery

<a id="machine-26"></a>

### 26. Azure namespace and account preflight

**Representation:** stateless prerequisite decision/guard; not a temporal machine.

**State vocabulary (not a linear sequence):** unknown; account matched; providers registered; ready; review required.

**Transitions:** Run read-only preflight: unknown→account matched→all eight namespaces Registered→ready. Account mismatch, unavailable state, or any other provider state→review_required.

**Guards:** Configured subscription and tenant must match active account before provider reads. Only fixed namespace/state labels are emitted.

**State holder:** Optional bounded report; no provider-registration journal.

**Recovery:** Operator resolves registration/account prerequisites; rerun is read-only.

**Risk or boundary:** A transitional namespace state is a review dependency, not proof that regional deployment will fail.

**Source:** [scripts/azure_prerequisites.py:85](../scripts/azure_prerequisites.py#L85), [scripts/azure_prerequisites.py:101](../scripts/azure_prerequisites.py#L101), [scripts/azure_prerequisites.py:119](../scripts/azure_prerequisites.py#L119).

<a id="machine-27"></a>

### 27. Azure reviewed foundation and service deployment

**Representation:** implicit persisted workflow.

**State vocabulary (not a linear sequence):** unbound inputs; Fabric-bound foundation inputs; planned; reviewed; applied foundation; service configured; applied service; verification pending.

**Transitions:** bind-fabric atomically creates foundation inputs from validated generated Fabric bindings. plan foundation/service→saved plan plus review hashes; apply→Terraform state/output. Once service exists, foundation planning is forbidden.

**Guards:** Exact allowed input keys; no secret material; actual tenant/subscription. Service requires immutable image, IDs, explicit allowed clients and generated agent tool name. Apply requires unchanged config/template/binary-plan hashes; rejects delete/replacement, wrong RG and secret-value resources.

**State holder:** Owner-only local Terraform state/plans/review JSON; atomic private writes.

**Recovery:** Generate and review a new plan after input/template drift. Failed apply may leave partial Terraform state; inspect/replan, never treat plan success as deployment readiness.

**Risk or boundary:** No single global state enum binds Fabric publication, auth completion, Azure health and business acceptance. Presence of runtime-config IDs is not proof of publication; callers must respect the separate publication gate.

**Source:** [scripts/deploy_remote_mcp.py:196](../scripts/deploy_remote_mcp.py#L196), [scripts/deploy_remote_mcp.py:217](../scripts/deploy_remote_mcp.py#L217), [scripts/deploy_remote_mcp.py:299](../scripts/deploy_remote_mcp.py#L299), [scripts/deploy_remote_mcp.py:330](../scripts/deploy_remote_mcp.py#L330), [scripts/deploy_remote_mcp.py:356](../scripts/deploy_remote_mcp.py#L356).

<a id="machine-28"></a>

### 28. Entra registration and credential provisioning

**Representation:** journaled external-operation saga.

**State vocabulary (not a linear sequence):** auth plan; application created; application journaled; service principal ensured; credential pending; vault stored; registered inputs ready.

**Transitions:** register-auth validates exact auth plan/output URL, then creates/reuses journaled apps. addPassword→private pending file/journal→secureString ARM vault write→stored journal→pending file removed.

**Guards:** Names with unjournaled existing apps/secrets are refused. Journal app/vault binding must match; missing pending credential never silently replaced. Stored status is resumable completion, not rotation.

**State holder:** auth-registration.json, credential-deployments.json, temporary pending secret, owner-only Claude handoff, registered.tfvars.json.

**Recovery:** Resume a matching journal; mismatch or missing pending state requires operator reconciliation. Credential rotation is the separate manual runbook, not register-auth.

**Risk or boundary:** Remote-success→local-checkpoint crash windows remain: app/password can exist before its local journal is saved. Not observed live in this audit. Losing the handoff cannot be repaired by reading stored status; explicit credential recovery/rotation is required.

**Source:** [scripts/deploy_remote_mcp.py:68](../scripts/deploy_remote_mcp.py#L68), [scripts/deploy_remote_mcp.py:412](../scripts/deploy_remote_mcp.py#L412), [scripts/deploy_remote_mcp.py:461](../scripts/deploy_remote_mcp.py#L461), [scripts/deploy_remote_mcp.py:513](../scripts/deploy_remote_mcp.py#L513).

<a id="machine-29"></a>

### 29. Image build, rollout and health verification

**Representation:** cross-tool lifecycle.

**State vocabulary (not a linear sequence):** dirty or unreviewed checkout; clean committed source; built digest; service inputs updated; reviewed image plan; applied revision; public smoke passed; business review pending.

**Transitions:** build requires clean Git checkout→git archive→ACR build/digest→new service inputs. Reviewed plan/apply activates an Azure revision; verify checks health/storage/anonymous OAuth boundary.

**Guards:** Git archive excludes untracked local files; Docker context has exact file exceptions. Digest format validated; no mutable image tag accepted for service deployment. Health result explicitly says business query not tested.

**State holder:** Git commit/image digest, service.tfvars.json, local Terraform state and receipts.

**Recovery:** Previous digest rollback requires a fresh reviewed plan/apply; there is no automatic rollback on failed smoke/business checks.

**Risk or boundary:** A healthy Container App/Blob readiness does not prove Fabric authorization, source freshness or faithful model output.

**Source:** [scripts/deploy_remote_mcp.py:551](../scripts/deploy_remote_mcp.py#L551), [scripts/deploy_remote_mcp.py:589](../scripts/deploy_remote_mcp.py#L589), [.dockerignore:1](../.dockerignore#L1), [infra/azure/main.tf:170](../infra/azure/main.tf#L170).

<a id="machine-30"></a>

### 30. Fabric workspace and item bootstrap

**Representation:** journaled resumable workflow.

**State vocabulary (not a linear sequence):** spec validated; inventory reviewed; workspace known; items partially created; lakehouses ready; data targets created.

**Transitions:** plan captures inventory/spec/template hashes. create finds or creates workspace and each item, checkpoints IDs, waits for SQL endpoint readiness, emits runtime bindings.

**Guards:** Explicit bundled-demo profile and authorized external CRM Delta inputs. Spec/templates unchanged; duplicate names, changed IDs or disappeared reviewed items fail closed. Existing items may be verified but are not silently overwritten/adopted.

**State holder:** plan.json, bootstrap-journal.json, runtime-config.json and generated item definitions. Checkpoint writes now validate and serialize first, sync a private same-directory temporary, replace atomically, and sync the directory where supported.

**Recovery:** Rerun reuses matching journaled IDs; ambiguous remote creation requires manual reconciliation.

**Risk or boundary:** The reproduced in-place checkpoint corruption defect is fixed and tested with partial writes, sync failures and interrupted replacement. Cloud success preceding its first checkpoint remains a separate non-transactional window requiring reconciliation. A hard kill can leave an owner-only temporary, but the target remains complete old/new JSON.

**Source:** [scripts/deploy_fabric_solution.py:107](../scripts/deploy_fabric_solution.py#L107), [scripts/deploy_fabric_solution.py:190](../scripts/deploy_fabric_solution.py#L190), [scripts/deploy_fabric_solution.py:209](../scripts/deploy_fabric_solution.py#L209), [scripts/deploy_fabric_solution.py:220](../scripts/deploy_fabric_solution.py#L220), [scripts/deploy_fabric_solution.py:236](../scripts/deploy_fabric_solution.py#L236), [scripts/deploy_fabric_solution.py:269](../scripts/deploy_fabric_solution.py#L269), [scripts/deploy_fabric_solution.py:78](../scripts/deploy_fabric_solution.py#L78).

<a id="machine-31"></a>

### 31. Fabric refresh and independent source fidelity

**Representation:** remote job plus verification lifecycle.

**State vocabulary (not a linear sequence):** seed/schema inputs ready; definitions verified; Submitted; remote running; Completed/Failed/Cancelled/Deduped; verified; stale verification.

**Transitions:** Explicit start-refresh verifies deployed pipeline/notebook and submits once when no journal/active job exists. Existing refresh-job.json routes directly to status. Completed→full row/schema comparison→passed receipt; receipt age over24h blocks publication.

**Guards:** Existing active job blocks another submission. Runtime Jira credential stays in process/request, never journaled. Job workspace/item binding exact; all engineering tables and physical schemas compared.

**State holder:** refresh-job.json; engineering-upload.json; engineering-verification.json.

**Recovery:** Poll same handle; failed/unknown submission requires inspection. Terminal handle does not automatically authorize another refresh in the same output directory.

**Risk or boundary:** API submission and job-handle persistence are not one transaction; do not equate missing local handle with no remote job. In-place JSON writes have the same atomicity weakness as bootstrap.

**Source:** [scripts/deploy_fabric_solution.py:519](../scripts/deploy_fabric_solution.py#L519), [scripts/deploy_fabric_solution.py:557](../scripts/deploy_fabric_solution.py#L557), [scripts/deploy_fabric_solution.py:570](../scripts/deploy_fabric_solution.py#L570), [scripts/deploy_fabric_solution.py:605](../scripts/deploy_fabric_solution.py#L605).

<a id="machine-32"></a>

### 32. Fabric ontology/data-agent publication and adoption handoff

**Representation:** gated staged publication.

**State vocabulary (not a linear sequence):** data verification pending; fresh gates passed; SQL metadata ready; ontology verified; agent draft selected; published; published bindings verified; Terraform adoption inputs emitted.

**Transitions:** publish verifies fresh Snowflake/engineering evidence and seed identity, refreshes SQL metadata, verifies ontology, selects all tables/columns and publishes. Existing non-journal-created agent is verify-only. Verified published=draft definitions→provenance config plus fabric.auto.tfvars.json.

**Guards:** Exact plan/journal identity; complete table/column discovery; ontology context/entity selections. No automatic ontology overwrite on readback mismatch. Definition publication returns businessQueryVerified=false.

**State holder:** SQL metadata/publication verification receipts; runtime config; generated Terraform import inputs.

**Recovery:** Resolve discovery/unpublished-draft/readback failure and rerun without recreating journaled objects.

**Risk or boundary:** runtime-config receives created agent IDs before final publication succeeds; its existence alone must not drive a later completed/adopted state. No transaction spans draft selection, publish, verification and local handoff files.

**Source:** [scripts/deploy_fabric_solution.py:801](../scripts/deploy_fabric_solution.py#L801), [scripts/deploy_fabric_solution.py:837](../scripts/deploy_fabric_solution.py#L837), [scripts/deploy_fabric_solution.py:848](../scripts/deploy_fabric_solution.py#L848), [scripts/deploy_fabric_solution.py:864](../scripts/deploy_fabric_solution.py#L864), [scripts/deploy_fabric_solution.py:895](../scripts/deploy_fabric_solution.py#L895).

<a id="machine-33"></a>

### 33. Full authenticated MCP acceptance runner

**Representation:** explicit staged validator.

**State vocabulary (not a linear sequence):** offline plan; public boundary; interactive authentication; discovery; ontology entities; ontology rules; business query/poll; answer review; passed/needs-review/failed.

**Transitions:** --execute starts public checks/login; exact four-tool discovery precedes sequential ontology and business calls. A query handle remains stable until nonpending completion. Independent reviewer plus coverage can pass; absent reviewer is needs-review.

**Guards:** Expected read-only inventory; timeout; same query ID; tool errors/empty ontology results rejected. Coverage regexes are explicitly not correctness proof.

**State holder:** Sanitized evidence and optional0600 raw-answer file; tokens memory-only.

**Recovery:** Failure stops later stages; rerun only after dependency is resolved, preserving prior failed receipts.

**Risk or boundary:** One failed ontology stage prevents this runner from attempting the later business stage by design. Independent per-route tests must not be merged into an unqualified full-run pass.

**Source:** [scripts/validate_remote_mcp.py:219](../scripts/validate_remote_mcp.py#L219), [scripts/validate_remote_mcp.py:273](../scripts/validate_remote_mcp.py#L273), [scripts/validate_remote_mcp.py:282](../scripts/validate_remote_mcp.py#L282), [scripts/validate_remote_mcp.py:325](../scripts/validate_remote_mcp.py#L325).

<a id="machine-34"></a>

### 34. Two-user result ownership and downstream access

**Representation:** explicit multi-principal validator.

**State vocabulary (not a linear sequence):** offline plan; A authenticated; B authenticated; distinct identities proved; A completed result; A before control; B known-ID denied; A after control; B own query; needs-review/failed.

**Transitions:** Real A/B logins→same tenant/distinct object IDs→both admitted→A completes. B polls known A handle; exact generic notfound and identical A before/after hash establish ownership. B own Fabric query outcome remains separately reviewed.

**Guards:** Signature-backed backend admission, expected token claims; no mixed-invalid-token shortcut. B failure alone never proves actual Fabric permissions denial.

**State holder:** Sanitized receipt; query/result hashes; tokens only in memory.

**Recovery:** Choose actual authorized second user; private effective-rights/OBO/Fabric-denial review completes downstream gate.

**Risk or boundary:** Overall needs-review is intentional even when owner isolation passes; capacity/transport failures are not authorization evidence.

**Source:** [scripts/validate_remote_mcp_access.py:163](../scripts/validate_remote_mcp_access.py#L163), [scripts/validate_remote_mcp_access.py:190](../scripts/validate_remote_mcp_access.py#L190), [scripts/validate_remote_mcp_access.py:207](../scripts/validate_remote_mcp_access.py#L207), [scripts/validate_remote_mcp_access.py:222](../scripts/validate_remote_mcp_access.py#L222).

<a id="machine-35"></a>

### 35. Genuine token expiration validation

**Representation:** time-dependent validator.

**State vocabulary (not a linear sequence):** valid token; positive discovery; waiting to actual expiry+35s; same-token401; fresh same-owner positive; passed/failed.

**Transitions:** Real login→positive→bounded wait without changing token→negative→fresh login/positive.

**Guards:** Wait≤7200s; identity/tenant must match across fresh token; no token forging.

**State holder:** In-memory original/fresh token; final sanitized receipt.

**Recovery:** Interrupted wait loses live proof; rerun is a new timed test, not continuation from a fabricated expiry.

**Risk or boundary:** Pass covers expiry only; audience/tenant/client/scope and distinct-user gates remain separate.

**Source:** [scripts/validate_remote_mcp_access.py:242](../scripts/validate_remote_mcp_access.py#L242), [scripts/validate_remote_mcp_access.py:286](../scripts/validate_remote_mcp_access.py#L286).

<a id="machine-36"></a>

### 36. Same-token deny/restore policy observer

**Representation:** operator-coordinated state machine.

**State vocabulary (not a linear sequence):** baseline pending; baseline ready; waiting deny revision; deny checked; restore required; waiting restore revision; restored; passed/failed/inconclusive/incomplete.

**Transitions:** Runner emits baseline-ready only after exact serving state and positive discovery. Operator applies reviewed client-removal or audience delta and writes deny-ready. Runner checks same valid token401, writes deny-checked and always attempts restore wait after ordinary denial errors. Operator restores; exact readback+same-token positive determines result.

**Guards:** One ready active revision; old revision replicas/traffic0; exact non-policy fingerprint. Token lifetime checked all phases; audience test retains client list and uses discovery only. Phase/evidence files private, non-overwriting; runner performs no cloud mutation.

**State holder:** Private phase directory/signals/receipt; token only in live process.

**Recovery:** Independent prepared restore inputs/operator are mandatory; cleanup is explicitly not guaranteed by observer.

**Risk or boundary:** Operator/runner and Azure revision state are separate coupled machines. Cancellation/process loss cannot restore cloud policy by itself. Audience deny phase intentionally interrupts all clients; it is not an OBO/business-tool experiment.

**Source:** [scripts/validate_mcp_client_policy.py:190](../scripts/validate_mcp_client_policy.py#L190), [scripts/validate_mcp_client_policy.py:263](../scripts/validate_mcp_client_policy.py#L263), [scripts/validate_mcp_client_policy.py:296](../scripts/validate_mcp_client_policy.py#L296), [scripts/validate_mcp_client_policy.py:326](../scripts/validate_mcp_client_policy.py#L326), [scripts/validate_mcp_client_policy.py:406](../scripts/validate_mcp_client_policy.py#L406), [scripts/validate_mcp_client_policy.py:494](../scripts/validate_mcp_client_policy.py#L494).

<a id="machine-37"></a>

### 37. Real app-only absent-scp rejection

**Representation:** bounded existing-identity validator.

**State vocabulary (not a linear sequence):** offline plan; serving/assignment preconditions; signed delegated positive; lazy credential read; one roleless token request; signed app-token predicates; exact401; delegated positive after; unchanged-state check; passed/failed.

**Transitions:** Operator supplies existing fresh delegated token; guarded lazy credential loader runs only after first positive. One existing confidential-client token request→independent signature/claim checks→exact denial→repeat control and readback.

**Guards:** No new grant/identity; no roles and no scp; all other predicates valid. 240s workflow bound and bounded credential loader; exact same serving config/assignments after.

**State holder:** Sanitized allowlisted receipt; credentials and tokens in memory; CLI is plan-only.

**Recovery:** Any failure leaves passed=false; caller must supply a fresh control and explicitly rerun.

**Risk or boundary:** Tests absent scp/app-only admission, not delegated wrong-scope membership. Cancelled bounded worker cannot forcibly stop an already-running credential loader thread; result is unused.

**Source:** [scripts/validate_mcp_absent_scope.py:109](../scripts/validate_mcp_absent_scope.py#L109), [scripts/validate_mcp_absent_scope.py:199](../scripts/validate_mcp_absent_scope.py#L199), [scripts/validate_mcp_absent_scope.py:275](../scripts/validate_mcp_absent_scope.py#L275), [scripts/validate_mcp_absent_scope.py:288](../scripts/validate_mcp_absent_scope.py#L288).

<a id="machine-38"></a>

### 38. Curated review/archive construction

**Representation:** file-backed deterministic lifecycle.

**State vocabulary (not a linear sequence):** explicit Git ref or working-tree preview; source set validated; payload adapted/scanned; ZIP created; checksum created; complete or cleanup.

**Transitions:** Exact revision resolves allowlist blobs; preview has distinct status. Validate semantic version/paths/content, generate placeholders, adapt excluded links, write deterministic manifest/ZIP/checksum.

**Guards:** No existing output overwrite; exact allowlist, forbidden parts, hashes and size/content tripwires. Preview cannot masquerade as committed source.

**State holder:** Immutable archive, manifest, checksum; no release marker or Git tag.

**Recovery:** On ordinary creation exception remove new ZIP; resolve cause and use a clean unused destination.

**Risk or boundary:** ZIP+checksum are two files, not an atomic pair under process death; a partial artifact is not proof of completion. Successful packaging does not evaluate live acceptance gates.

**Source:** [scripts/package_delivery.py:193](../scripts/package_delivery.py#L193), [scripts/package_delivery.py:343](../scripts/package_delivery.py#L343), [scripts/package_delivery.py:385](../scripts/package_delivery.py#L385), [scripts/package_delivery.py:411](../scripts/package_delivery.py#L411).

<a id="machine-39"></a>

### 39. Validation and manually dispatched delivery workflow

**Representation:** external CI state machines.

**State vocabulary (not a linear sequence):** push/PR queued; offline checks; UI reproducible-build check; Terraform checks; success/failure; manual delivery ref selected; package checked; artifact uploaded.

**Transitions:** Push/PR runs independent Python/UI and Terraform jobs. Manual delivery checks selected ref, runs package boundary tests, builds and uploads the exact artifact for14days.

**Guards:** Read-only repository permissions; delivery cannot publish releases. Pinned SDK/esbuild lock plus --check; no install lifecycle scripts.

**State holder:** GitHub run status/logs and bounded-retention Actions artifact.

**Recovery:** Failed job blocks that run; rerun or new commit retains prior evidence. No auto deploy/release.

**Risk or boundary:** Build/test success and artifact upload are separate from approval, deployment, live validation and release publication.

**Source:** [.github/workflows/validate.yml:3](../.github/workflows/validate.yml#L3), [.github/workflows/validate.yml:16](../.github/workflows/validate.yml#L16), [.github/workflows/validate.yml:24](../.github/workflows/validate.yml#L24), [.github/workflows/validate.yml:30](../.github/workflows/validate.yml#L30), [.github/workflows/delivery.yml:4](../.github/workflows/delivery.yml#L4), [.github/workflows/delivery.yml:15](../.github/workflows/delivery.yml#L15), [.github/workflows/delivery.yml:23](../.github/workflows/delivery.yml#L23), [.github/workflows/delivery.yml:40](../.github/workflows/delivery.yml#L40).

<a id="machine-40"></a>

### 40. Terraform phase, monitoring and adoption flags

**Representation:** coupled declarative flags and provider-managed lifecycles; not one executable machine.

**State vocabulary (not a linear sequence):** foundation only; service enabled; monitoring/OIDC enabled; adoption imports; managed nondestructive resources; alert normal/fired/resolved; credential active/expired.

**Transitions:** enable_service false→true adds service only after preconditions. Monitoring and GitHub trust can enable only with service. Fabric/Snowflake import flags map existing objects into state; they do not validate business queries. Alerts evaluate/auto-resolve externally; Snowflake service-user expiry advances externally.

**Guards:** prevent_destroy plus deploy-helper no-delete guard blocks disabling/removing already-managed core resources. query_timeout≤500 fits600s shutdown; min_replicas≥1; max≥min. KV/Blob Enforced perimeter; LAW Learning is deliberate and separate. Snowflake days_to_expiry/mins_to_unlock ignored to avoid accidental renewal/unlock; public-key-only input.

**State holder:** Sensitive local Terraform state; imported identifiers; cloud alert/user state.

**Recovery:** Use reviewed plans/import inputs and operator reconciliation; flags are not reversible pause switches. Empty action groups mean portal-only alerts; credential rotation is manual.

**Risk or boundary:** Turning monitoring/OIDC off would require deletions that the safe helper rejects; no implicit teardown path. Fabric metadata adoption intentionally leaves definitions to REST because of provider representation limits.

**Source:** [infra/azure/main.tf:170](../infra/azure/main.tf#L170), [infra/azure/main.tf:251](../infra/azure/main.tf#L251), [infra/azure/variables.tf:85](../infra/azure/variables.tf#L85), [infra/azure/monitoring.tf:1](../infra/azure/monitoring.tf#L1), [infra/azure/github_oidc.tf:1](../infra/azure/github_oidc.tf#L1), [infra/azure/network.tf:23](../infra/azure/network.tf#L23), [infra/azure/network.tf:43](../infra/azure/network.tf#L43), [infra/fabric/main.tf:26](../infra/fabric/main.tf#L26), [infra/fabric/imports.tf:1](../infra/fabric/imports.tf#L1), [infra/snowflake/main.tf:44](../infra/snowflake/main.tf#L44), [infra/snowflake/imports.tf:2](../infra/snowflake/imports.tf#L2).


## Ingestion and nested data workflows

<a id="machine-41"></a>

### 41. Snowflake connection, pipeline and source verification

**Representation:** explicit command workflow with implicit cross-command lifecycle.

**State vocabulary (not a linear sequence):** connection absent; connection created or explicitly reused; reviewed definition built; pipeline deployed; job submitted; remote terminal status observed; source and destination compared; passed or partial verification.

**Transitions:** An operator supplies an existing reviewed connection or creates a uniquely named one; builds and validates the six-table definition; creates or updates the reviewed pipeline; submits a job; polls its status; separately compares source rows, schemas and reference joins with the destination.

**Guards:** Connection-name collision requires explicit reuse; update requires matching pipeline name; definition validation precedes deployment and execution; source credentials stay outside definition files; Submitted carries dataVerified=false; verification without reference sets is partial.

**State holder:** Fabric connection/pipeline/job state, reviewed local definition, sanitized verification report. The helper exposes separate commands rather than a durable orchestration journal.

**Recovery:** Reuse only explicit reviewed IDs, inspect unresolved operation/job status before resubmission, and rerun the independent comparison after successful ingestion. Deployment or job completion alone does not satisfy data verification.

**Risk or boundary:** This describes the existing lifecycle, not a new failure finding or proof that its live gates currently pass.

**Source:** [scripts/snowflake_fabric.py:130](../scripts/snowflake_fabric.py#L130), [scripts/snowflake_fabric.py:340](../scripts/snowflake_fabric.py#L340), [scripts/snowflake_fabric.py:362](../scripts/snowflake_fabric.py#L362), [scripts/snowflake_fabric.py:375](../scripts/snowflake_fabric.py#L375), [scripts/snowflake_fabric.py:413](../scripts/snowflake_fabric.py#L413), [scripts/snowflake_fabric.py:782](../scripts/snowflake_fabric.py#L782).

<a id="machine-42"></a>

### 42. Fabric asynchronous-operation observers

**Representation:** nested temporal mechanism reused by provisioning and publication; not an additional top-level deployment.

**State vocabulary (not a linear sequence):** immediate response; accepted 202; waiting retry interval; polling; succeeded with result; failed or cancelled; still pending after poll budget.

**Transitions:** Standalone Snowflake provisioning uses finish_operation: a 202 response enters up to 30 polls, then fetches the successful result or reports failure/cancellation/pending. Bootstrap and ontology workflows use the separate extend_snowflake_ontology.finish helper: an operation ID is polled under a 900-second loop deadline, with one-to-thirty-second delays. Neither helper rolls back a remote operation.

**Guards:** The Snowflake helper restricts the status-location hostname to api.fabric.microsoft.com. The ontology helper builds its status URL from a UUID operation identifier. Their budgets differ: thirty rounds versus a 900-second loop deadline.

**State holder:** Remote operation is durable at Fabric; location, headers and loop position are only in process memory in this helper.

**Recovery:** Inspect the existing remote operation after failure, interruption or pending timeout before retrying a mutation. The observer does not cancel or roll back the server operation.

**Risk or boundary:** These are two related nested observers, not one shared implementation. One-shot fabric_api/ontology_api request wrappers add no polling mechanism. A local wait timeout is not proof that the remote operation failed.

**Source:** [scripts/snowflake_fabric.py:313](../scripts/snowflake_fabric.py#L313), [scripts/snowflake_fabric.py:319](../scripts/snowflake_fabric.py#L319), [scripts/snowflake_fabric.py:328](../scripts/snowflake_fabric.py#L328), [scripts/snowflake_fabric.py:350](../scripts/snowflake_fabric.py#L350), [scripts/extend_snowflake_ontology.py:304](../scripts/extend_snowflake_ontology.py#L304).

<a id="machine-43"></a>

### 43. Jira paging and ordered synthetic GitHub ingestion

**Representation:** nested provider-executed workflow; includes a historical provisioning path.

**State vocabulary (not a linear sequence):** Jira copy pending; Jira pages being appended; Jira copy succeeded; synthetic repositories generated; synthetic pull requests generated; synthetic commits generated; dependent normalization eligible; failed or skipped dependencies.

**Transitions:** The Jira copy advances offsets by 100 until an empty issues page. Synthetic GitHub activities run in dependency order; the composed refresh connects their first activity to Jira success and makes normalization wait for the final GitHub activity and all Snowflake copies. Historical github_setup create first creates tables, then creates the pipeline.

**Guards:** Pipeline concurrency is one; copy retries are zero; dependency conditions require Succeeded; stable generated IDs are anti-joined against existing sink IDs; the historical creator refuses to proceed if any target GitHub table already exists.

**State holder:** Fabric pipeline activity/job states and Eventhouse rows. Historical creation records its final pipeline response locally, without a table-by-table recovery journal.

**Recovery:** Inspect failed activity and existing target tables before a rerun. Previously generated IDs are skipped, not updated. Historical partial table creation needs explicit reconciliation because the creator rejects an existing target table.

**Risk or boundary:** Append-only synthetic generation does not update the status of a previously generated PR when Jira later changes. Historical creator partial completion is a recovery limitation visible in source, not a newly observed incident. This expands the existing refresh record rather than treating each activity as an unrelated machine.

**Source:** [fabric/pipelines/jira_pipeline.json:25](../fabric/pipelines/jira_pipeline.json#L25), [fabric/pipelines/github_pipeline.json:172](../fabric/pipelines/github_pipeline.json#L172), [fabric/pipelines/github_pipeline.json:430](../fabric/pipelines/github_pipeline.json#L430), [fabric/pipelines/github_pipeline.json:621](../fabric/pipelines/github_pipeline.json#L621), [scripts/github_setup.py:39](../scripts/github_setup.py#L39), [scripts/github_setup.py:56](../scripts/github_setup.py#L56), [scripts/deploy_fabric_solution.py:404](../scripts/deploy_fabric_solution.py#L404).

<a id="machine-44"></a>

### 44. Normalization notebook table commits and final report

**Representation:** nested stateful data-publication workflow; distinct from its pure row transform.

**State vocabulary (not a linear sequence):** workspace and marker validated; source datasets read; rows normalized; table schema checked; table overwritten; table readback checked; next table; completion report written; failed with earlier table commits retained.

**Transitions:** After checking deployment identity and reading sources, the notebook processes each configured table in sequence: validate schema, overwrite its Delta data, reread count/schema, then advance. It writes the completion report only after all configured tables pass.

**Guards:** Current workspace and deployment marker must match the reviewed bundled-demo target; KQL endpoint is constrained; row fields must exactly match the schema contract; every table readback must match count and schema.

**State holder:** Each table has its own Delta commit. A final normalization-result.json is written after the loop; this is not one transaction across all tables.

**Recovery:** Resolve the failure and rerun the pipeline/notebook under the existing deployment guards, then repeat independent source-fidelity verification. No automatic rollback of earlier table commits is implemented.

**Risk or boundary:** An interrupted run can leave earlier tables at the new version and later tables at the old version. This is a source-level multi-table atomicity limit, not an observed live failure. Completion of this loop remains separate from independent verification and publication acceptance.

**Source:** [scripts/fabric_normalize_engineering.py:94](../scripts/fabric_normalize_engineering.py#L94), [scripts/fabric_normalize_engineering.py:105](../scripts/fabric_normalize_engineering.py#L105), [scripts/fabric_normalize_engineering.py:130](../scripts/fabric_normalize_engineering.py#L130), [scripts/fabric_normalize_engineering.py:139](../scripts/fabric_normalize_engineering.py#L139), [scripts/fabric_normalize_engineering.py:144](../scripts/fabric_normalize_engineering.py#L144), [scripts/deploy_fabric_solution.py:422](../scripts/deploy_fabric_solution.py#L422).

<a id="machine-45"></a>

### 45. Conditional OneLake file and Delta-log publication

**Representation:** nested resumable file-publication mechanism with a historical standalone uploader.

**State vocabulary (not a linear sequence):** deployment marker absent or matching; data file absent or existing; conditional upload attempted; created or already exists; content verified; commit-log files published; all files verified; mismatch or upload failure.

**Transitions:** The bootstrap path conditionally creates and checks its deployment marker, publishes each table’s Parquet files before Delta logs, and verifies exact uploaded bytes. The historical uploader uses the same create-or-existing pattern and verifies length plus MD5 before continuing.

**Guards:** If-None-Match prevents overwrite; an existing object returns 412 and must still pass content verification; bootstrap rejects a different marker and verifies SHA-256 bytes; commit logs follow referenced data files.

**State holder:** Remote files already uploaded survive interruption. Bootstrap returns a verified seed report to its caller; the historical script writes its aggregate receipt only at the end.

**Recovery:** Rerun can reuse matching existing files. A mismatching marker or file requires explicit operator reconciliation; the code does not silently replace it or undo earlier successful uploads.

**Risk or boundary:** This is partial-progress reuse, not a multi-file transaction or rollback mechanism. Historical and current upload paths have different verification and host-handling details; the inventory does not claim they are interchangeable.

**Source:** [scripts/deploy_fabric_solution.py:628](../scripts/deploy_fabric_solution.py#L628), [scripts/deploy_fabric_solution.py:645](../scripts/deploy_fabric_solution.py#L645), [scripts/deploy_fabric_solution.py:657](../scripts/deploy_fabric_solution.py#L657), [scripts/upload_ontology_tables.py:8](../scripts/upload_ontology_tables.py#L8), [scripts/upload_ontology_tables.py:13](../scripts/upload_ontology_tables.py#L13), [scripts/upload_ontology_tables.py:19](../scripts/upload_ontology_tables.py#L19), [scripts/upload_ontology_tables.py:24](../scripts/upload_ontology_tables.py#L24).

<a id="machine-46"></a>

### 46. One-shot local engineering Delta materialization

**Representation:** historical local filesystem publication workflow; its row transformations are not separate temporal machines.

**State vocabulary (not a linear sequence):** source rows prepared; destination table absent; Delta table written; manifest entry accumulated; next table; aggregate manifest written; failed with partial output retained.

**Transitions:** For each nonempty prepared table, check the target path is absent, write a Delta table in error-if-existing mode, and accumulate its manifest entry. The aggregate manifest is written only after the loop finishes.

**Guards:** Existing prepared table directories cause refusal; Delta writes use mode=error. Empty row sets are skipped by this historical path.

**State holder:** Individual local Delta tables are durable as the loop progresses; the aggregate work/arvelis-data-manifest.json appears only after all writes finish. No progress journal is maintained.

**Recovery:** Inspect and reconcile partial local output before starting again; a simple rerun stops at the first existing table. No automated rollback or resume is implemented.

**Risk or boundary:** This historical helper is not the current cloud normalization notebook. Partial-output recovery is a visible lifecycle property, not a new live defect claim.

**Source:** [scripts/prepare_ontology_data.py:65](../scripts/prepare_ontology_data.py#L65), [scripts/prepare_ontology_data.py:71](../scripts/prepare_ontology_data.py#L71), [scripts/prepare_ontology_data.py:72](../scripts/prepare_ontology_data.py#L72), [scripts/prepare_ontology_data.py:78](../scripts/prepare_ontology_data.py#L78).

## Where explicit models would help most

1. **Cloud job lifetime.** Separate execution, lease, persistence acknowledgment, visibility/expiry, and admission reservation. State the cleanup obligations for every terminal path. Add a fault test for shutdown during admission setup before task registration.
2. **Deployment checkpoint recovery.** The Fabric writer is now atomic. Broader operation recovery should still model started-with-unknown-outcome separately from submitted and verified. A cloud write and local checkpoint are never one transaction.
3. **Refresh and publication.** Treat table writes, complete batch verification, metadata discovery, draft publication, and published readback as separate phases. A partial overwrite can leave mixed table versions until verification succeeds.
4. **Evidence display.** Keep host connection, query result, attachment decoding, preview mode, and business review separate. Model cancellation and late results deliberately; a UI label must not act as an accuracy claim.
5. **Acceptance and release.** Use an explicit matrix of deployment health, token controls, ownership isolation, downstream access, source fidelity, host rendering, and answer correctness. Passing one dimension must not silently promote another.
6. **Caches and limits.** Document invalidation and ownership for tool discovery, signing keys, readiness, and delegated-token caches. The current admission quota is per process, not a distributed fleet quota.

## Coverage and verification limits

- Reviewed first-party runtime, UI source, scripts, pipeline definitions, Terraform, and CI entrypoints. Reused subroutines are grouped rather than counted once per caller.
- The CSV parser already declares its states: `start`, `unquoted`, `quoted`, and `afterQuote`. It is an explicit parser, not a hidden lifecycle. See [evidence-data.mjs](../integrations/remote-mcp/ui/evidence-data.mjs#L27).
- `fabric_api.py` and `ontology_api.py` make bounded single requests. The shared asynchronous operation poller is separately inventoried. Pure table builders, comparison functions, static SQL/TMDL, and generated bundles do not add hidden workflow counts.
- `read_era_lake.py` replays Delta add/remove records into an active-file set. That is a derived snapshot reducer, not an independently running application workflow.
- External Jira/PR/customer statuses are data consumed by this app. Their source systems own their transitions. Synthetic generation is included because this repository owns it.
- Dependency, browser-host, cloud-provider, and Terraform-provider internals are not exhaustively audited. The signing-key cache is included because the application explicitly configures and depends on it.
- Verified every cited file and line exists. The two defects were reproduced locally, then fixed with cleanup and recovery regressions. Other risks are source-review findings or test gaps, not claims of observed production failures.
- The audit originally made no runtime changes. This updated map records the subsequently authorized fixes. It does not establish that the wider client delivery is ready; current deployment and end-to-end evidence are separate.
