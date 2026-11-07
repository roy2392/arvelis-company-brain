# Cloud evidence-view rehearsal on 7 November 2026

**Overall acceptance remains incomplete.** Revision `0000016` is deployed and
healthy at the recorded check. The main Claude web chat passed a bounded
semantic review; the generated artifact needs a relationship-scope correction,
and the MCP Apps source-field view did not pass live rendering verification.
These are separate outcomes, not a successful end-to-end presentation gate.

This sanitized record contains deployment identities, test counts, result
categories and limits. It excludes business rows, customer or record identifiers,
raw answers, tool payloads, credentials, private paths and private application
URLs. Private operator receipts retain the underlying observations. The
[machine-readable summary](summary.json) includes receipt hashes for traceability.

## Deployed source and infrastructure

| Check | Recorded result |
| --- | --- |
| Source | `2e26406775850c676eba0e2ee0e62edaff69c613` |
| Image digest | `sha256:e1b0f61b55a5941c74bf7059c89dfd7e66a4554b2390f527df98aa9eab66dd9a` |
| Ready revision | `0000016` |
| Readback at 15:48:22 UTC | Sole healthy serving revision; prior revisions inactive with zero replicas |
| Service and storage | Healthy; anonymous MCP returned HTTP 401 |
| Change boundary | Independently reviewed application-image update; identity, client policy, audience/scopes, secret references, network and scaling configuration preserved |
| Temporary ontology diagnostics | Both off |
| Final plan at 15:49:53 UTC | Zero resource changes, output changes and drift after computed-revision-output synchronization |
| Exact-source CI | [Both jobs passed](https://github.com/roy2392/arvelis-company-brain/actions/runs/42387457071) |
| Python test accounting | 358 tests in the retained full-suite run for the UI source, plus one container-boundary test added at the deployed commit: 359 total |

Health, anonymous denial and a no-change plan do not establish authenticated
business correctness or complete authorization coverage. The image change did
not add source access or change the ontology authorization outcome.

## Fresh Claude web rehearsal

The MCP Apps view is designed to present literal returned CSV fields separately
from generated explanation. It consumes the existing owner-bound result and
adds no queries, source permissions or actions. Its demonstration notice follows
the deployment profile; it is not inferred from record contents.

The host showed four initial app-display errors. Its Retry control recovered
the final evidence card, showing the demonstration notice, a separately labeled
generated explanation and raw CSV text. **No source resource cards or tables
were observed.** The visible evidence therefore does not establish a successful
literal field/table view or complete attachment delivery. The DOM review alone
did not establish the error's cause; the reviewer did not inspect a raw host
notification. A separately attempted read of the known stored result failed
and supplied no replacement payload evidence.

The model-generated artifact had a separate preview problem. Its Refresh
control recovered the display. These host controls did not supply a corrective
prompt or edit the answer. Recovery is recorded separately from semantic review.

| Surface | Independent review result | Boundary |
| --- | --- | --- |
| Main chat | Passed bounded semantics | Requested core fields, source-specific demonstration labels and uncertainty were supported by selected retained records and schemas; this is one case |
| Generated artifact | Needs revision | An exclusive recorded-connection claim is not limited to the returned relationship type or evidence; a separate authored planning relationship exists |
| MCP Apps evidence card | Incomplete, text-only after Retry | The card rendered but source resource cards and tables both numbered zero; field-view fidelity did not pass |

The artifact otherwise improved timestamp interpretation, missing-assignee
handling, release uncertainty, seeded-health limitations and source-specific
labels. Clarity observations also require keeping release lookup scope and
mapped-versus-raw source references explicit. Those improvements do not cancel
the material relationship-scope finding or earlier failed rehearsals.

## Review scope and remaining work

Independent review reread selected retained engineering records and schemas,
and retained Snowflake scenario files. It did **not** establish a current
OneLake source audit. In particular, currently displayed generation dates were
not independently reverified against the live target. Earlier source reads
failed, and CLI principal drift remains unresolved. A failed read is not
evidence that a row or relationship is absent.

A metadata-fallback correction has **363 passing Python tests and 19 passing
Node tests locally**. It is work in progress and **not deployed** in revision
`0000016`; these local results do not resolve the observed host behavior.

Native Mac access has been restored, but fresh native authentication has not
yet completed. The following gates remain open:

- Delegated ontology initialization still returns HTTP 401.
- Distinct-user access validation is pending a suitable second user.
- Remaining independent token-boundary cases have not all passed.
- Source-operator session drift and fresh source verification are unresolved.
- The generated artifact's relationship scope and MCP Apps field-view behavior
  require correction and a new live rehearsal.
- Overall release and client-delivery acceptance are incomplete.

The [19-page presenter paper and editable document/PDF](../../../docs/client-deep-dive/README.md),
[timed demo runbook](../../../docs/client-deep-dive/demo-runbook.md) and
[15-slide source](../../../docs/client-deep-dive/slides.json) explain the view's
literal-data boundary. Their review does not establish application readiness.
Consult [current live status](../../../docs/LIVE_STATUS.md) before presenting.
The [revision-13 through revision-15 evidence](../cloud-answer-policy/README.md)
remains historical evidence and has not been overwritten.
