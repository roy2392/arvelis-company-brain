# Company Brain response presentation: live end-to-end verification

The three ordinary questions now pass the delivered-response checks for correct
attachment filenames and complete synthetic-data labeling. The combined business
facts still match independently read source records. This verifies the local
Company Brain MCP delivery path; it does not claim that Microsoft's raw endpoint
stopped emitting incorrect attachment extensions.

## Fix and scope

The raw Fabric response names `result_N.json` although its embedded resources
are `file:///result_N.csv` with CSV MIME type. Agent instructions alone did not
reliably correct that mismatch. The bridge now repairs a generated reference
only when an unambiguous matching CSV resource actually exists. Real JSON
resources, conflicting paths, unknown names and external URLs are not guessed.

Every successful nonempty response for the explicitly bound Arvelis demo profile
receives one standard notice covering all six Snowflake scenario categories:
contracts/ARR/renewals, health, retention, product-feature catalog, issue-feature
links and feature demand. The notice distinguishes Jira/support-case snapshots
and disclaims actual requests, predictions, commitments and production fixes.
The profile is checked against runtime tenant/workspace/agent and configured
landing lakehouse; it cannot silently follow an identity override elsewhere.

The published agent and Snowflake source instructions were also strengthened.
Their saved/published readback passed at **15:38:02 UTC**. Only two instruction
fields changed. Ontology bytes, physical relationships, source data, selections,
access and Terraform resources were preserved.

The presenter deep-copies results. It does not rewrite embedded resources,
metadata, structured content, code, serialized JSON or whole CSV/TSV tables.
It does not compute joins or fill missing business facts. Normal desktop use
does not log raw answers; the test-only observer captured result objects for
this evidence, without transport headers, credentials or environment values.

## Live test

The test ran from **15:38:53 to 15:42:14 UTC**. Each ordinary question used a new
real MCP stdio process running the production server implementation. The parent
client verified that its delivered result exactly matched the server observer's
result. The question text contained no expected values, join guidance or extra
formatting instructions.

| Question | Combined rows | Delivery presentation | Business facts |
| --- | ---: | --- | --- |
| Ainsley Financial | 2 | Correct CSV references; all six synthetic domains explicit | 60,000 USD; renewal 2027-05-03; health 85 on 2026-11-04; CA-2495 To Do / ticket-8446 Closed; LS-1697 Blocked / ticket-8502 Closed |
| Ainsley paraphrase | 2 | Same checks passed independently | Same contract, health, feature, issue and case facts |
| Fieldcrest Technologies | 1 | Correct CSV references; all six synthetic domains explicit | 132,000 USD; renewal 2026-12-04; health 85 on 2026-11-04; MD-3 In Progress / ticket-7173 Working |

All three returned correct feature names with the issue/case pairs. The source
comparison used fresh active OneLake reads. Independent Snowflake/Fabric proof
at **15:32:05 UTC** matched all **287 rows, six tables and 61 physical columns**,
full contents and references. There was no fixture fallback.

All three presentation/transport checks pass, including unchanged resource
payloads and every top-level field outside narrative content. The raw response
is retained separately. The normal prose/table answers still produce
`needs-review` in the original strict 14-column-table checker; that machine
status is preserved. A separate AI-assisted direct-answer review compares all
ten business fields against independent rows without filling gaps from the
attachments. See [the review record](answer-reviews.json).

## Client routing and boundaries

Claude's saved data-agent entry originally pointed at the November 1 copied
checkout. After all three delivery cases and business reviews passed, the
connection update changed only its Python command and server path to this
repository, preserving every other setting and registration. A separate live
question through that **exact saved production command** completed at
**15:48:38 UTC**, reported server version **1.2.0**, and passed presentation
checks. Its [answer](desktop-entry-smoke.json) and
[separate business review](desktop-entry-review.json) are retained. The
configuration readback is recorded in
[client configuration](client-configuration.json). After the user unlocked the
Mac, Claude was restarted. At **17:26:59 UTC**, its Extensions settings showed
**arvelis-fabric-data-agent — Running** with this repository's Python command and
`server.py agent` arguments. The [activation screenshot](claude-connection-running.jpg)
records that UI state. No further restart is pending. This activation check did
not repeat the earlier live business questions; their original smoke/review
records retain the then-unverified UI status as dated historical evidence.

The raw Microsoft endpoint can still misname filenames. Clients bypassing this
bridge do not receive its deterministic correction. The strengthened cloud
instructions now produced complete provenance in these raw answers too; the
bridge notice makes delivery independent of that wording. Some answers repeat
the disclosure because both layers include it. This is redundant, not a change
to evidence or a missing label.

These are dated snapshots and synthetic business scenarios. Three questions
across two customers do not prove general accuracy, query efficiency, arbitrary
attachment-format support, aggregate-ARR accuracy or a downstream model's later
paraphrase. Unknown/ambiguous references are left intact and fail presentation
validation rather than being fabricated.

## Evidence and reproduction

- [Fresh source verification](source-verification.json)
- [Actual upstream and delivered responses, comparisons and source snapshots](ordinary-delivery.json)
- [Direct answer review](answer-reviews.json)
- [Reviewed deployment plan](plan.json), [diff](review.diff), [publication readback](deployment-result.json), and [archive hashes](definition-archive.json)
- [Local validation: 107 tests, compilation and implementation hashes](local-validation.json)
- [Bridge behavior and full test commands](../../../integrations/claude-fabric-mcp/README.md)
- [Previous run documenting the defects](../join-repair-e2e/README.md)

The `ordinary-delivery-captures/` files hold the observer's raw and delivered
results; `ordinary-delivery.json` separately records what the MCP client received.
No original result is overwritten or relabeled as an automatic business pass.
