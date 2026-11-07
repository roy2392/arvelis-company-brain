# Live access boundaries — 7 November 2026

[Sanitized observations](summary.json) record two passing live checks.
**Overall acceptance remains incomplete.** No tag or release was published.

The genuine expiry check completed at approximately **09:07:07 UTC**. One
valid token initialized MCP, that exact token received HTTP 401 after its real
expiry plus the clock margin, and fresh sign-in by the same user initialized
MCP again. Tokens stayed only in memory.

The client-policy check completed at approximately **09:18:49 UTC**. It used
one unchanged genuine token and fresh HTTP sessions for all three phases:

| Phase | Independently checked service state | Live result |
| --- | --- | --- |
| Baseline | Revision `0000011`; existing native validator and Claude allowed | Authenticated discovery passed |
| Temporary denial | Revision `0000012`; only the native validator removed | Same still-valid token received HTTP 401 |
| Restoration | Revision `0000013`; exact original client list restored | Same still-valid token completed discovery again |

Each phase required a single ready, healthy serving revision. An initial
readback during activation was not accepted; verification waited for old
replicas to stop serving. The operator used reviewed Terraform plans for
removal and restoration. The runner only observed and tested. All other app
configuration and the immutable image were preserved. Claude stayed in the
allowed list. No identity, consent, scope or credential was changed. This is
one controlled run, not a guarantee of automatic recovery from interruption.

On restored revision `0000013`, health, private-storage readiness, anonymous
HTTP 401 and OAuth resource metadata passed at **09:20:22 UTC**. The final
**09:20:56 UTC** Terraform plan had zero resource changes, output changes and
drift. Only the computed latest-revision output was synchronized first.

Validator source `b14753f` passed the 309-test suite and both exact-commit
[CI jobs](https://github.com/roy2392/arvelis-company-brain/actions/runs/42358725443).
Independent review verified the actual Azure response projections and rejected
client-ID casing changes. The runtime image still uses source `bfa1299`; no
new image was needed for these operator tools and records. The prior fresh
Claude business-answer check belongs to revision `0000011`, as recorded in
the [handoff review](../cloud-handoff-refresh/README.md).

The exact `b14753f` curated review ZIP contains 165 payload files plus a
manifest. Its allowlist, byte/hash closure, exclusions and 44 relative links
passed review. The extracted validator's offline plan ran with network,
sign-in and subprocess guards and an empty executable path. It made no such
calls and wrote no phase or evidence files. Runtime and infrastructure trees
matched the prior reviewed bundle, so broad mock tests were not repeated.

Delegated ontology still returns HTTP 401. A suitable second user has not
been provided, so distinct-user ownership and downstream denial remain unrun.
Independent wrong-audience, wrong-tenant and missing-scope cases also remain
pending. The [release requirements](../../../docs/RELEASING.md) are unchanged.
Only receipt hashes and bounded assertions are published here; raw answers,
source rows, tokens, credentials, Terraform state and screenshots are excluded.
