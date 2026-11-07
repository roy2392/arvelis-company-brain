# Changelog

Release notes distinguish repository changes from dated live observations.
A release tag does not establish continuous service availability.

## Unreleased

### Changed

- Claude now reaches Company Brain only through Microsoft's Fabric IQ MCP
  endpoints, using the local Claude bridge and each user's own Entra token.
  The Azure Container Apps remote MCP service, its Terraform root, deployment
  and validation scripts, evidence view, and their docs and tests were removed,
  and the Azure resource group was deleted. Git history keeps them.
- The single-Lakehouse cutover finished: the agent is published with one
  datasource and seventeen tables, and strict binding readback passed. The
  cutover's publish readback had compared against the old publish description.
- Architecture diagram, README, security policy, release criteria, deployment
  guide, runbook and one-hour deep-dive materials describe the Fabric IQ MCP
  consumer path.

### Verified

- 7 November 2026: combined Jira + Snowflake + CRM questions completed through
  the Fabric IQ data-agent MCP endpoint, directly (69 s) and through the Claude
  bridge (61 s). See the [record](evidence/2026-11-07/fabric-iq-mcp-e2e/README.md).
  Native `ask_ontology` still returns an empty response.

### Added

- A read-only MCP Apps evidence view for exact returned CSV field names and
  values, with original text fallback, deployment-specific demo labeling and
  no external requests or actions. The self-contained, licensed bundle and
  parser checks are reproducible. Revision `0000017` displayed two CSV cards and
  checked literal previews in native Claude; complete CSV-cell fidelity and
  browser-host reliability remain unverified. Generated prose has a separate
  review gate. See the [bounded E2E record](evidence/2026-11-07/cleanup-recovery-e2e/README.md).
- A narrowly scoped app-only/absent-`scp` validator with signed delegated positive
  controls before credential loading, bounded in-memory token handling and
  unchanged-configuration checks. Its CLI is offline-only. Live execution is
  pending; it does not test a delegated token with a different scope value.
- One-hour client preparation materials: a component paper, editable document
  and PDF, timed demo runbook, slide source and primary-source map. These retain
  open acceptance gates and are separate from the curated implementation ZIP.
  The reviewed 19-page document and 15-slide source now explain the read-only
  evidence view, literal fields, provenance profile and target-client check.
- An offline-first observer for an operator-controlled native-client denial
  and restoration check, using one genuine token and independent Azure
  readbacks. It never changes policy itself and requires independent recovery.
- The same observer supports a controlled expected-audience restriction using
  the existing validation identity, exact restoration, and bounded failure
  diagnostics. Live audience validation is not yet established.
- A default-off ontology refresh-grant diagnostic that uses the same app and
  existing scopes in a request-local memory cache, probes initialization only,
  and preserves the original failure. It is not a production fallback.
- A read-only Azure prerequisite checker for the active tenant/subscription and
  all eight required provider namespaces, plus a manual credential-rotation
  procedure and secure ARM template. Rotation has not been exercised live.
- Optional Terraform monitoring for query failures and zero replicas, with a
  dedicated workspace-scoped log-reader identity and no default notification
  actions. Live portal-only observations remain separate from outage testing.
- A same-token ontology metadata diagnostic with bounded status/identity
  comparisons; it is disabled again after the controlled check.
- An offline-first live access validator for two existing users and an optional
  real-token expiry check, with private sanitized receipts and no permission
  changes. Distinct-user execution remains pending a supplied second user.
- An explicit comparison of the implemented Snowflake Copy path, native
  mirroring, Iceberg shortcuts and the separate role of Project Osmos. The guide
  is included in curated delivery; no ingestion migration is claimed.
- MIT license, contribution guidance, security policy, and release criteria.
- Original Arvelis project branding and architecture documentation using
  attributed Microsoft service icons.
- Curated implementation packaging with an exact file allowlist, neutral Fabric
  templates, placeholder runtime configuration, per-file hashes and an archive
  checksum. Historical data/evidence and private inputs remain excluded.
- A manual, read-only build workflow for reviewing the curated artifact before
  separately approved release publication.
- Azure Container Apps hosting for remote Streamable HTTP MCP, with Entra
  delegated authentication, protected-resource discovery, and private query
  jobs that support short submission/polling calls.
- Terraform for the Azure service, managed identity, private job storage,
  credential references, and governed network/logging configuration.
- A resumable isolated Fabric bootstrap covering source pipelines,
  normalization, ontology/data-agent publication, and eleven-item adoption.
- Independent live engineering and Snowflake verification, plus an interactive
  remote validator that keeps raw answers and authentication material private.
- A cloud operator handoff included in the curated package, covering manual
  ownership, protected state, rotation, monitoring/cost gaps, and safe recovery.
- Bounded upstream authentication diagnostics and redaction tests, preserving
  fixed error categories without logging tokens, raw errors, or business data.

### Fixed

- Job cleanup now removes an owner counter when its final reservation is released,
  including setup failure, timeout and cancellation. Saved results and quotas
  are preserved.
- Fabric checkpoints now use private temporary files, file synchronization and
  atomic replacement, with directory synchronization where supported. Interrupted
  writes preserve a complete checkpoint; resume tests avoid duplicate creation
  from already journaled resources. Unknown remote-write outcomes still need
  reconciliation. The combined local suite passes 375 Python and 19 Node tests.
- The [state-machine map](docs/STATE_MACHINES.md) documents 46 related areas,
  with the two reproduced defects updated to their tested fixes.
- A metadata-fallback correction preserves typed evidence resources for hosts
  that flatten ordinary content. Deployed in revision `0000017`, it passed the
  native completed-card and checked-preview review; a separate Edge readback
  still failed. No universal host-support or complete CSV-cell claim is made.
- Shared MCP instructions, business-tool descriptions and leading result context
  carry evidence rules for uncertainty, field meanings, provenance and currency.
  They distinguish missing fields from absent facts and require evidence for
  trends and risk rankings. The demo profile explicitly labels Era simulated
  Jira/CRM, generated GitHub and synthetic Snowflake in every output form.
- Agent requests now include the same policy before the unchanged user question.
  The complete delegated prompt is bounded to 10,000 characters: user questions
  allow 8,397 characters for the demo profile or 8,748 for neutral profiles.
  Ontology requests retain their 10,000-character limit and original contents.
  Oversize requests fail before execution; no text is silently truncated.
  These controls enforce request construction, not model correctness or a
  successful live demonstration; fresh client verification remains required.
- Saved asynchronous results preserve MCP metadata aliases through polling and
  a second service instance. Existing saved results remain readable.
- New-client deployment carries the exact published Fabric agent tool name
  together with its item IDs, with no demonstration-name fallback. The offline
  binding command atomically refuses to overwrite existing files or symlinks.
- Fabric runtime pipeline parameters use the supported execution-data contract
  without persisting the Jira bearer credential as a pipeline default.
- Normalization accepts the service's HTTPS OneLake endpoint and carries the
  new lakehouse's `dbo` schema through verification.
- Delta verification uses a logical scan for deletion-vector tables, retaining
  physical type checks and failing closed instead of returning deleted rows.
- Network deployment establishes the Log Analytics perimeter association before
  enforcing the credential vault association.
- The curated delivery archive includes portable source-fidelity tests.
- Curated bundles now include neutral Terraform setup examples and the
  Snowflake mock-test/public-key fixture required by the documented commands.
- Diagnostic operator UUID comparisons ignore letter case, avoiding false
  identity mismatches without logging account identifiers.

### Cloud delivery in progress

On 7 November, revision `0000017` deployed source `180535d` and image digest
`sha256:732780adde35554e2cccf97cc5bbf6ca4eba065903c4ff655212eb6dc99a6751`.
The image-only update preserved access, network and scaling configuration.
Service/storage health passed at **16:43:20 UTC**; the **16:44:28 UTC** plan had
zero resource/output changes and drift after computed-revision-output-only
synchronization. Both exact-source [CI jobs passed](https://github.com/roy2392/arvelis-company-brain/actions/runs/42391829982),
with 375 Python and 19 Node tests. The 182-file review package passed closure
checks and 70 extracted Python plus 19 Node tests; it was not released.

A fresh native Claude question and generated artifact passed bounded review:
62 comparisons matched fresh projections from 13 landed OneLake tables, with
one minor unavailable-versus-empty assignee wording caveat and no material
discrepancy. Five polls produced two CSV cards and 40 checked visible labels,
without corrective prompts, Retry or Refresh. Accessibility clipping limits
full CSV-cell verification. A later Edge readback retained two display errors
after one Retry; no new query was submitted. The runtime completion was 79.667
seconds, correlated by revision/time window only. Recovery tests used injected
local failures and a fake Fabric API, not a live cloud crash. Direct upstream
Snowflake equality, ontology authorization, remaining token/multiuser checks
and overall release acceptance are not established by this case. See the
[sanitized E2E record](evidence/2026-11-07/cleanup-recovery-e2e/README.md).

The following revision-16 observations remain historical:

On 7 November, revision `0000016` deployed source `2e26406` and image digest
`sha256:e1b0f61b55a5941c74bf7059c89dfd7e66a4554b2390f527df98aa9eab66dd9a`.
The sole healthy revision passed service/storage checks at **15:48:22 UTC**;
the **15:49:53 UTC** Terraform plan had no changes or drift after synchronizing
only its computed revision output. The exact-source
[CI run](https://github.com/roy2392/arvelis-company-brain/actions/runs/42387457071)
passed both jobs, with 359 Python tests accounted for by the full suite and
added container-boundary check. The reviewed update preserved access and
network configuration and both disabled ontology diagnostics.

The fresh Claude web main chat passed bounded semantic review against retained
records, while its generated artifact still overstates an exclusive recorded
relationship. Four initial MCP Apps display errors were followed by host-Retry
recovery to a text-only card; zero source tables were observed. The generated
artifact recovered through its own Refresh control. These recoveries used no
corrective prompt or answer edit. A fresh source audit, remaining authorization
cases, distinct-user validation and delegated ontology success remain open.
Native Mac access is restored, but fresh native authentication has not yet
completed. See the [separate surface outcomes](evidence/2026-11-07/cloud-evidence-view/README.md).

The genuine expired-token and disallowed-client checks passed on 7 November.
The client check used one still-valid token through removal and exact policy
restoration, preserving Claude. Restored revision `0000013` passed health and
the 09:20:56 UTC no-change Terraform plan. Validator source `b14753f` passed
309 tests and both CI jobs; its 165-file curated review payload passed bounded
package checks. See the [access record](evidence/2026-11-07/cloud-access-boundaries/README.md).

On 7 November, source `bfa1299` passed **289 offline tests** and both CI jobs.
A fresh native Claude Desktop combined answer and page passed bounded
field/provenance review on final revision `0000011`: one query and four polls,
**60.143 seconds**, with no corrective guidance. Checks used retained source
baselines and targeted local rereads, plus a fresh exact-row comparison of the
three current GitHub generation timestamps, not a new full live audit.

Both temporary diagnostics are off. Health passed and the final **08:09:52 UTC**
Terraform plan had no resource changes, output changes or drift, after
computed-output-only synchronization. The original query-failure alert fired
and resolved; notification delivery and zero-replica incident behavior remain
unverified. The 163-file curated payload passed hash/setup review and extracted
mock tests: **12 Azure and two Snowflake**.

The same-app refresh diagnostic returned the same ontology 401 with equal
scopes and preserved the original failure. It is not a fix or an independent
authorization-code comparison. The genuine-token expiry check passed on
7 November: the unchanged expired token was denied, and fresh sign-in by the
same user initialized MCP successfully;
a second user has not been supplied, so distinct-user validation remains open.
No tag or release was published. See the
[sanitized current record](evidence/2026-11-07/cloud-handoff-refresh/README.md).

Earlier on 7 November, the first native Claude Desktop attempt failed while the shared
Fabric capacity was paused. The existing capacity was resumed, but Desktop
required renewed sign-in. A fresh native Desktop agent query then completed in
57.33 seconds with independently checked core facts. Its paraphrase incorrectly
applied a Snowflake scenario label to GitHub; explicit feedback corrected the
displayed summary without a new query. This is not an unguided presentation pass.
The separate ontology call still returned HTTP 401 despite a successful local
CLI initialization control. See the dated follow-up in `docs/LIVE_STATUS.md`.

The isolated Fabric environment completed refresh, source-fidelity checks,
ontology/agent publication, and adoption of all 11 authored items. Its inventory
contains six additional service-created dependents. Repeating creation preserved
the environment, and the post-adoption Fabric plan exited 0 with no changes.

At the end of 6 November, ready Azure revision `0000007` used source `4f71fad`. Health and boundary checks
passed; the final Azure plan exited 0 with no changes or drift after synchronizing
only the computed revision output. A fresh Claude web three-source answer passed
source/provenance review on this revision on 6 November. That web example does
not establish general answer accuracy; the separate Desktop follow-up above
has its own evidence and limits.

A remote-agent query completed across a rolling restart on revision `0000003`
and retained the same result. A separate compatible-image rollback to `8e01fb7`
on revision `0000005` and restoration of `9a28387` on revision `0000006` passed
authenticated discovery, public boundary checks, and stored-result retrieval.
These drills do not qualify abrupt-crash recovery or data/schema migrations.

That 6 November source had **235 passing offline tests** and
[successful CI](https://github.com/roy2392/arvelis-company-brain/actions/runs/42292486301).
The diagnostic patch records bounded upstream rejection categories. A controlled
resource-audience comparison still returned ontology HTTP 401 with the expected
delegated permissions present; changing the resource alias did not fix it and
provides no basis for broader grants.

Delegated ontology success, live other-user isolation, remaining independent
token-boundary tests, and final delivery gates remain open. See the
[incomplete cloud acceptance record](evidence/2026-11-06/cloud-acceptance/README.md)
and [dated status](docs/LIVE_STATUS.md). No production-qualified release is
claimed.

## November 2026 integration baseline

This historical baseline predates a versioned release.

- Ingested the Jira/CRM demonstration snapshot and generated explicitly
  synthetic GitHub records.
- Added six Snowflake scenario tables, 287 rows, and source-to-Fabric content
  and physical-type verification.
- Adopted the existing Fabric and Snowflake resources with Terraform without
  recreating the shared workspace or capacity.
- Published the extended ontology and data agent with persistent exact-key
  reconciliation rules.
- Corrected attachment references and synthetic-data notices in the local MCP
  bridge; retained raw responses and bounded business-field reviews.
- Verified Claude Desktop activation against the repository command at
  commit `ec021c8`.

See [dated evidence](evidence/2026-11-06/response-presentation-e2e/README.md)
and [live status](docs/LIVE_STATUS.md) for the precise checks and limits.
