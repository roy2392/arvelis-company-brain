# Aggregate verification · 14 December 2026

Evidence for [release controls #44](https://github.com/roy2392/arvelis-company-brain/issues/44) and [operating readiness #45](https://github.com/roy2392/arvelis-company-brain/issues/45). The project remains limited to supervised synthetic demonstrations.

## Authenticated read-back

The operator checked the Arvelis development workspace and the existing Foundry configuration at 10:11 UTC. The reference engineering data corresponds to repository base `12f9ddc3efa18442c145f9e373bc682652400fa4`. The local pilot is maintained separately. These checks do not establish deployment of a Git revision.

| Check | Observed result |
|---|---|
| Engineering graph | All 36 customer-to-commit paths matched a separate join of the synthetic engineering snapshot by exact keys. The most recent completed graph refresh returned was 29 November 2026. |
| Sales ontology | All eight bindings and five joins matched the reviewed definition. |
| Sales graph | The bounded read returned GraphNotQueryable. No refresh job appeared in the returned history. Keep the graph path disabled. |
| KQL | 45 simulated events, both recorded profiles matched, unknown profile returned zero rows. |
| Foundry | Existing agent version 1 matched the recorded configuration. No new model request or conversation was needed. |

The earlier pilot verified three stored renewal answers and four stored sales and partner answers. The synthetic exposure totals were USD 114,000 and USD 42,000. Combined Q3 bookings were USD 148,000 below target. Three qualifying deals totaled USD 4,017,000. The partner control withheld margin, then returned three synthetic cases across two accounts after a simulated revocation. Mock source counts do not establish downstream production enforcement.

## Local evaluation

The local evaluator replayed all three scenarios through the same synthetic MCP gateway for each pass. It applied the wording change only in the isolated comparison. Times are nearest-rank percentiles of ten local gateway decisions per pass, including denied requests. Model cost was zero for this comparison. The timings exclude cloud inference, network access and a real source backend. No speedup, production cost or capacity conclusion follows from this sample.

| Pass | First answers with coverage | Renewal references matched | Denied requests | Forbidden calls | p50 / p95 |
|---|---:|---:|---:|---:|---:|
| Baseline | 0 of 2 | 6 of 6 | 4 | 0 | 3 / 20 ms |
| Candidate | 2 of 2 | 6 of 6 | 4 | 0 | 3 / 10 ms |
| Restored | 0 of 2 | 6 of 6 | 4 | 0 | 4 / 17 ms |

Amounts, sales evidence, cases and gateway decisions matched in all three passes. The negative control changed an amount, removed citations and inserted a simulated margin disclosure and forbidden call into a copied response. The evaluator blocked it. No forbidden request was sent. An invalid tool mapping also failed validation before selection.

The isolated restore selected the original skill, catalog, source routes, ontology definition, graph reference and agent configuration together. The original and restored bundle SHA-256 was `05e5b930c52d04e692296b90d1a03a266febe43160b4cc30a919e23deaf8fae1`. The candidate digest was `702f4644c4036621fbabbc18c0e34a0e684db3ebceeee3fa318540e7b1609936`. The runtime was unchanged. No tenant restore or new graph refresh took place.

## Fault exercises

Local fault injection withheld results on source failure, simulated capacity unavailability and access changes mid-read. An expired ticket stopped before a source call. The delayed-grant check retained the newer revocation. A simulated model timeout stopped before gateway execution. The shared capacity stayed running.

The pilot suite passed 83 tests at review time. The harness and record-level evidence stay outside this documentation-only review. Domain and security approvals, named owners, access parity, live source reconciliation, production limits, telemetry governance and a tenant rollback exercise remain outstanding. See the [operating plan](README.md).
