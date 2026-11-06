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
  A fresh combined answer on revision `0000007` passed source comparison and
  provenance review at **21:04:05 UTC**. The trace showed a new submission and
  three result polls. Native Claude Desktop and the artifact preview were not
  verified.
- A direct remote-agent query was pending when a rolling restart was requested.
  It completed, a new ready replica appeared, and the stored result remained
  unchanged after replacement. Independent review checked the answer's business
  fields, resource filenames, simulated-data labels, and release conclusion.

The earlier direct remote-agent business/restart observations used `8e01fb7`
on revision `0000003`. A separate image rollback to `8e01fb7` on ready revision
`0000005`, followed by restoration of `9a28387` on ready revision `0000006`,
passed authenticated discovery, public boundary checks, and unchanged stored
answer retrieval.

The current ready revision is `arvelis-brain-mcp--0000007`, built from
`4f71fadc626a0af523d136986df5f463bcb887cd`, with digest
`sha256:ae0a7e0324192d79287c318a274c9811c33702ad39de79bacf53f8a7aeb8d858`.
The earlier stored answer also matched its prior hash through this revision.
The final Azure plan at **21:04:32 UTC** exited **0**, with no resource/output
changes or drift. Only the computed revision output was synchronized in local
state beforehand; no cloud resources changed during that synchronization.

**235 offline tests** passed for the current source revision, and
[its CI run succeeded](https://github.com/roy2392/arvelis-company-brain/actions/runs/42292486301).
Those source checks are separate from the dated live checks above. The current
Claude review used verified source snapshots and a renewed schema/release-link
check; it covers one simulated reference scenario.

## Limits and outstanding gates

The remote ontology route still fails with **HTTP 401 during Fabric
initialization**. OBO completed, the token tenant matched, and all expected
delegated permissions were present. A controlled comparison changed the token
resource audience from Power BI on revision `0000006` to Fabric API on revision
`0000007`; both failed at the same stage. This resource-alias change did not
resolve the failure. Its cause remains unestablished, and broader permissions
are not justified by these observations. Direct operator-token success does not
prove the remote delegated ontology route.

Live testing with a second authorized user is still required for downstream
Fabric denial and query-result ownership. Anonymous, malformed-token, and
wrong-resource denials were observed. The wrong-resource token differed in
other claims too, so it does not isolate every JWT validation branch.

The restart exercise demonstrates one rolling restart with a pending query.
The separate rollback exercise covers compatible application images and stored
result retrieval. Neither establishes abrupt-crash recovery, zero downtime,
data/schema migration rollback, or ontology success. An earlier same-image
configuration rollback reset the cooldown; the reviewed Terraform recovery
restored it. Failed attempts and their limits remain in the private receipts.

The dataset has **1,465 unmatched support-case Jira references**, which are
reported and excluded from relationships; **888 links** matched exact keys.
The data is simulated, and the reviewed answer covers one reference scenario.
No live GitHub or CRM connector, recurring refresh, alert rules, or cost budget
is supplied by this deployment.

Delegated ontology acceptance, remaining live access checks, and the final
exact-revision delivery archive/release remain open.
The [release criteria](../../../docs/RELEASING.md#verification-before-tagging)
are unchanged. See the [operator handoff](../../../docs/cloud-operations.md)
for state protection, credential rotation, freshness, and manual responsibilities.
