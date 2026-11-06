# Cloud acceptance — incomplete

This dated record covers one isolated deployment of the bundled demonstration
profile. [The sanitized summary](summary.json) contains assertions, counts, and
private-receipt fingerprints. It contains no source rows, raw answers,
credentials, Terraform state/plans, or screenshots. A passed example does not
establish general answer accuracy, continuous availability, or a production SLA.

## Verified scope

- Fabric created **11 authored items** and **six service-created dependents**.
  The complete refresh succeeded. All **11 engineering tables** and **six
  Snowflake tables containing 287 rows** passed independent source/target and
  physical-schema checks.
- Publication verified 15 ontology entities and the required selections across
  17 source tables. Terraform imported the 11 authored items with no additions
  or deletions; the provider reported 11 changed items during adoption. The
  subsequent plan exited **0 with no changes**.
- Repeating creation preserved the configuration, journal, item inventory, and
  publication bindings. It did not rerun ingestion.
- Azure readiness, public denial, network, and diagnostic checks passed.
  Key Vault and Storage remain perimeter-enforced with public access disabled.
  Log Analytics remains **Transition/Learning**, not Enforced.
- **Claude web** connected through OAuth and discovered four read-only tools.
  A fresh combined answer passed bounded source comparison and provenance
  review. Native Claude Desktop and the artifact preview were not verified.
- A direct remote-agent query was pending when a rolling restart was requested.
  It completed, a new ready replica appeared, and the stored result remained
  unchanged after replacement. Independent review checked the answer's business
  fields, resource filenames, simulated-data labels, and release conclusion.

The business/restart observations used source commit `8e01fb7` on revision
`arvelis-brain-mcp--0000003`. The next diagnostic image, from `4d11fd3`, was being
deployed when this record was assembled. Its readiness and retest are deliberately
left pending here. **231 offline tests** passed for that source revision, and
[its CI run succeeded](https://github.com/roy2392/arvelis-company-brain/actions/runs/42290013706).
Those source checks are separate from live image verification.

## Limits and outstanding gates

The remote ontology route still fails with **HTTP 401 during Fabric
initialization**. OBO completed, the token tenant matched, and the token carried
`Item.Read.All`, `Item.Execute.All`, and `DataAgent.Execute.All`. The cause remains
unestablished. Direct ontology success with an operator's CLI token does not
prove this delegated route or justify broader permissions.

Live testing with a second authorized user is still required for downstream
Fabric denial and query-result ownership. Anonymous, malformed-token, and
wrong-resource denials were observed. The wrong-resource token differed in
other claims too, so it does not isolate every JWT validation branch.

The restart exercise demonstrates one rolling restart with a pending query.
It does not prove abrupt-crash recovery, zero downtime, or rollback to a prior
application-code version. An earlier same-image configuration rollback reset
the cooldown; the reviewed Terraform recovery restored it. Failed attempts and
their limits remain in the private receipts.

The dataset has **1,465 unmatched support-case Jira references**, which are
reported and excluded from relationships; **888 links** matched exact keys.
The data is simulated, and the reviewed answer covers one reference scenario.
No live GitHub or CRM connector, recurring refresh, alert rules, or cost budget
is supplied by this deployment.

The final diagnostic-image acceptance, remaining access/recovery gates, final
Azure no-change plan, and exact-revision delivery archive/release remain open.
The [release criteria](../../../docs/RELEASING.md#verification-before-tagging)
are unchanged. See the [operator handoff](../../../docs/cloud-operations.md)
for state protection, credential rotation, freshness, and manual responsibilities.
