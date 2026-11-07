# Cleanup, recovery and native E2E on 7 November 2026

**The requested native-client E2E case passed within its recorded bounds.
Overall release acceptance remains incomplete.** Revision `0000017` deploys
the owner-counter cleanup, atomic Fabric checkpoints and typed evidence
transport correction. This record preserves the separate failed Edge readback
and the limits of visible-preview verification.

The [machine-readable summary](summary.json) contains counts, source/image
hashes and private-receipt hashes. It excludes business identifiers and values,
questions, answers, credentials, private paths, tool payloads and screenshots.

## Deployed source and checks

| Check | Recorded result |
| --- | --- |
| Source | `180535dfeae8c2e7315f531723aaede0c710b010` |
| Image digest | `sha256:732780adde35554e2cccf97cc5bbf6ca4eba065903c4ff655212eb6dc99a6751` |
| Ready revision | `0000017` at 16:43:20 UTC; sole healthy serving revision, one replica; earlier revisions inactive at zero replicas |
| Change boundary | Application image only; identity, access policy, secret references, network and scaling preserved; both ontology diagnostics off |
| Service/storage | Healthy; anonymous MCP returned 401; OAuth metadata matched |
| Final Terraform plan | 16:44:28 UTC: zero resource/output changes and drift after computed-revision-output-only synchronization |
| Source validation | 375 Python and 19 Node tests; bundle and compilation checks passed |
| Exact-source CI | [Both jobs passed](https://github.com/roy2392/arvelis-company-brain/actions/runs/42391829982) |
| Curated review archive | 182 payload files plus manifest; exact source/hash/license/link closure passed; 70 extracted Python and 19 Node tests passed without network access |

The archive is a review artifact, not a release. Its SHA-256 is
`5893f4d23cf39b9212bddc0ddeb1acd6bb63fb3e0eeb42a7560e970e09e1e2c5`.
Presenter materials are separate and are not included in that implementation ZIP.

Owner cleanup now removes bookkeeping when the final reservation ends while
preserving saved results and admission limits. Fabric checkpoints serialize and
validate before writing, synchronize a private temporary file, and atomically
replace the destination. Directory synchronization is used where supported.
Tests injected partial writes, synchronization failures and interruption;
fake-API resume reused already journaled resources without duplicate creation.
**No live cloud crash was induced.** Successful remote creation before its first
checkpoint remains a separate ambiguity requiring reconciliation.

## Fresh comparison basis and native rehearsal

At 16:35:42 UTC, read-only projections from 13 active landed OneLake tables
completed with no local-data fallback, new sign-in or refresh. These recorded
Delta snapshots covered the approved account/issue and its relationship context.
They are neither a direct Snowflake reread nor a complete 17-table ingestion
comparison, and they are not one cross-service transactional snapshot.

One fresh native Claude Desktop question used five result polls: four pending
cards and one completed view. It received no corrective prompt, host Retry or
artifact Refresh. No native host-display error was observed; offscreen cards
mounted after scrolling. Independent review matched 62 fact, schema, context
and status comparisons after documented display-format normalization, with no
material discrepancy.

| Surface | Bounded result | Remaining limit |
| --- | --- | --- |
| Native main chat | Passed semantic review | One minor wording caveat: unavailable assignee information was called empty, without claiming the issue was unassigned |
| Native generated artifact | Passed within frozen source-snapshot scope | This single answer does not guarantee future model behavior or exhaustiveness across other systems |
| Native evidence view | Completed view, two CSV cards and 40 exact visible field labels; checked values included 11 contract fields and nine account attributes | Individual accessibility text nodes clipped at 500 characters; complete CSV-cell fidelity was not verified |
| Later Edge saved-chat readback | Failed host display | Two errors remained after one host Retry; no new question was submitted and the cause remains unverified |

The reviewed artifact retained source-specific simulation labels, separate
support and authored planning relationships, correct timestamp meanings,
unavailable-assignee handling and release uncertainty. The native evidence
preview is literal display; generated explanations and model prose still have
separate semantic review.

Runtime logs recorded a successful agent result and a completed job lasting
79.667 seconds. The association uses revision and time window only because the
logs omit query identifiers; logs do not establish answer accuracy.

## Remaining acceptance boundaries

Delegated ontology initialization retains its unresolved HTTP 401 outcome.
Distinct-user validation awaits a supplied second user, and remaining independent
token-boundary cases are open. Complete CSV-cell verification, browser-host
rendering, current upstream Snowflake equality and overall client release
acceptance are not established by this run. Native zero-Retry success does not
imply reliable rendering across all clients or continuous service availability.

The [revision-13 through revision-15 record](../cloud-answer-policy/README.md)
and [revision-16 record](../cloud-evidence-view/README.md) remain unchanged.
The new bounded pass does not erase those failures. Consult
[current live status](../../../docs/LIVE_STATUS.md), the
[release gates](../../../docs/RELEASING.md) and the separate
[one-hour presenter materials](../../../docs/client-deep-dive/README.md).
