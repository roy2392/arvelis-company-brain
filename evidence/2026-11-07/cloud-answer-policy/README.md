# Answer-policy review — 7 November 2026

**Acceptance remains incomplete.** This finalized, dated [evidence record](summary.json)
covers failed business reviews on revisions `0000013`, `0000014` and `0000015`.
The second policy at source `6996877401d4f9d580fd3729de8161090985eab3` was deployed
and exercised through Claude web. Its final chat and rendered artifact still
failed independent semantic review. No passing demonstration, release or
production-readiness claim follows from these changes.

| Check | Observation and limit |
| --- | --- |
| Revision 13 | The combined answer returned, but its opening converted missing fix evidence into a negative assertion. The conclusion inferred current health, impact and risk from dated demonstration records. Source labels and timestamp meaning were also incomplete or wrong |
| Revision 14 | Release uncertainty, currency, update-time semantics and the recorded-link caveat improved. Review still failed: unsupported relative risk ranking, omitted Era simulated provenance, an absent assignment field treated as an unassigned issue, and unsupported health/trend interpretation |
| Revision 15 deployment | The expected immutable image was the sole ready revision at 14:49:58 UTC. Health and storage readiness passed; unauthenticated MCP returned 401. The final Terraform plan had zero resource changes, resource drift or output changes; both optional ontology diagnostics remained disabled |
| Revision 15 transport | The combined request failed at the Fabric tool stage with HTTP 500. Claude independently split it into two narrower queries, both successful. Bounded revision logs show one failure at 101.906 seconds and two completions at 29.181 and 23.137 seconds. Logs omit query IDs, so association with the UI sequence is temporal, not exact correlation; the cause of HTTP 500 is unestablished |
| Revision 15 answer | Final chat still asserted unbounded release absence, subsequent inactivity and ongoing impact from dated evidence. The artifact scoped release uncertainty correctly but described UpdatedAt as closure time and inferred no later engineering activity. Explicit source provenance, unavailable-assignee wording and seeded-health limits improved. Acceptance failed despite successful recovery |
| Source comparison | Reviews used retained exact records and schemas. A fresh OneLake attempt did not obtain rows or schemas. A later bounded diagnostic observed active capacity and HTTP 403 on the exact metadata paths; neither establishes current source facts or the cause of denied access |
| Offline implementation | 334 Python tests passed for the deployed source. Its [exact-commit CI](https://github.com/roy2392/arvelis-company-brain/actions/runs/42382934573) passed both jobs. A separate working-tree suite including the subsequent absent-scope validator passed 349 tests; that is not the deployed runtime count. Shared policy reaches client instructions, business-tool descriptions, saved results and the upstream agent question; the original question stays verbatim. Demo-specific labels remain profile-gated |
| Question budget | Full agent prompt is limited to 10,000 characters. Original questions allow 8,397 characters for the verified demo profile or 8,748 for neutral profiles; ontology retains 10,000. Oversize inputs are rejected before execution, not truncated |
| Curated archive | The exact-commit review ZIP contains 166 payload files plus manifest. Source/hash/allowlist closure, exclusions and 44 relative links passed; 49 extracted focused tests passed with project imports confined to the extraction and outbound sockets blocked |

The second policy requires unknown/unavailable wording for missing fields,
comparison evidence for trends and risk rankings, and explicit simulated,
generated and synthetic labels in every answer format. These are enforced
request-construction and response-context rules; they do not guarantee what a
model will say. The fresh Claude web run invoked the deployed business tools,
but it does not establish every live conditional-schema boundary. Expanded tool
excerpts were truncated. The artifact initially displayed a spinner; its built-in
Refresh control recovered the rendered page without a corrective prompt or
answer change. The final chat and recovered artifact were reviewed separately.

Earlier successful bounded runs remain historical evidence. No failed
rehearsal is reclassified as passing, and failed source reads are not evidence
that records or fields are absent. The separate delegated ontology failure,
distinct-user checks and other unfinished [release gates](../../../docs/RELEASING.md)
remain open.

A separate native-authentication retry ended without a token after the user
sign-in was not completed. It made zero credential reads and zero application-token
requests; absent-scope validation was not exercised. The expected existing private
credential handoff was also unavailable. No new credential export or grant followed.

The [presenter paper](../../../docs/client-deep-dive/presenter-paper.md),
[demo runbook](../../../docs/client-deep-dive/demo-runbook.md) and
[source map](../../../docs/client-deep-dive/source-map.md) are development-repository
materials prepared for separate client distribution. They are intentionally
excluded from this curated implementation ZIP. Prepared materials and document
QA do not establish a completed timed rehearsal.

Only reviewed assertions and private-receipt hashes are retained here. Raw
answers, records, screenshots, account/query/request identifiers, credentials
and Terraform state are excluded. This archive is for review only; no tag or
release was created by these checks.
