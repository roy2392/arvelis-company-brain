# Handoff checks and refresh diagnostic — 7 November 2026

[Sanitized observations](summary.json) cover source
`bfa12998b1934263d57c501b80b467b500833217`. **Acceptance remains incomplete.**
Revision `0000011` passed health checks at 08:04:57 UTC with both temporary
diagnostics off. The final 08:09:52 UTC Terraform plan had no resource changes,
output changes or drift after computed-output-only synchronization. A fresh
combined answer and page passed bounded independent review. No tag or release
is claimed.

| Check | Observation and limit |
| --- | --- |
| Source validation | 289 Python tests passed; [CI run 42353074842](https://github.com/roy2392/arvelis-company-brain/actions/runs/42353074842) passed both jobs |
| Curated archive | Exact-commit review ZIP has 163 payload files plus manifest. Source/content hashes, exclusions, local links, setup copies, fixture references and extracted configuration binding passed |
| Terraform | Final live plan: zero resource changes, output changes or drift. Extracted offline mock tests passed 12 Azure and two Snowflake checks |
| Fresh combined answer | Revision `0000011`: one ask, four polls, 60.143-second server query. 21 business, five provenance and 13 extra planning checks passed, with a separate semantic review |
| Client binding | A single atomic configuration write carries the generated tool name and four Fabric IDs after tenant validation; no original-demo tool-name fallback. The extracted command worked with external CLIs unavailable |
| Prerequisites and rotation | All eight required Azure provider namespaces were registered. This does not establish regional/RBAC/policy readiness. The manual rotation guide and secureString-only template received offline checks; no credential rotation was performed |
| Ontology refresh diagnostic | Fresh native Claude request on revision `0000010`: one ask and result polling (exact poll count not retained). At approximately 07:58:39 UTC, original initialization returned 401, refresh was ready with equal scope sets, and refreshed initialization also returned 401. The failed operation took 815 ms; the original failure was preserved |
| Alert resolution | The query-failure alert fired at 07:22:56 UTC and resolved at 07:38:56 UTC, confirmed by a read-only observation at 07:54 UTC. No notification delivery or induced zero-replica outage is established |

The refresh diagnostic used an isolated in-memory context for the same user,
backend application and existing scopes. It sent no business query with the
refreshed token, added no permissions and did not fix ontology initialization.
The refreshed token retains OBO lineage; this is not an independent
authorization-code comparison. The first sign-in-audit read returned 401.
An explicit Graph token then reached request validation, exposing an invalid
version/property combination. A corrected read using the
[documented non-interactive beta query](https://learn.microsoft.com/entra/identity/monitoring-health/howto-analyze-activity-logs-with-microsoft-graph#access-reports-using-microsoft-graph-explorer)
returned two events for the exact backend, user and bounded test window, at
07:58:38 and 07:58:39 UTC. Both had error code zero and Conditional Access
success. Resource identity and token/request correlation were not selected,
so this does not prove they are the exact Fabric-bound tokens or establish
ontology execution authorization. No new grants or sign-in were performed.

The final combined answer was reviewed against retained verified source
baselines and targeted local row rereads. Its additional current GitHub
snapshot times were independently checked at 08:21:51 UTC by a fresh logical
read of the exact PR and two commits, projecting only keys and generation
timestamps. All three rows matched. This is one bounded answer check, not a
full current source audit or a general accuracy guarantee; the earlier GitHub
whole-table hash caveat remains. The page correctly qualifies the older
support-case dates, simulated planning estimates and unknown release status.
Earlier runs remain in the
[monitoring/diagnostic record](../cloud-monitoring-diagnostics/README.md).

The genuine-token expiry check passed, with the receipt saved at **09:07:07
UTC**. It first initialized MCP with a genuine valid token, waited for that
exact token to expire plus the clock margin, received HTTP 401, and initialized
MCP again after a fresh sign-in by the same user. Token material stayed only in
memory. This does not establish the other independent token boundaries. A
second user has not yet been provided, and distinct-user validation has not run. Delegated ontology,
live access boundaries and the unchanged [release requirements](../../../docs/RELEASING.md)
remain open. Receipt hashes are retained here; raw answers, source rows,
authentication material, account/query/request identifiers, screenshots and
Terraform state are excluded.
