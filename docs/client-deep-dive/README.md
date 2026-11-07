# One Lakehouse with ontology: presenter materials

This 19-slide, 60-minute Fabric engineering session follows source ingestion,
one Lakehouse table surface, Generation 2 ontology bindings, published agent
access and deployment ownership. The technical walkthrough occupies minutes
43–54. The example retains Era simulation, generated-GitHub and synthetic
Snowflake provenance.

- [Slide content and speaker notes](slides.json).
- [Editable slide builder](build-slides.mjs), used by the live Artifact Session.
- [Presenter paper](presenter-paper.md).
- [Operator demo runbook](demo-runbook.md), including current preparation status.
- [Source map](source-map.md), with primary platform documentation and implementation ownership.

## Architecture and current boundary

The target has seven foundation items plus one native Snowflake mirror. One
Lakehouse contains eleven managed `dbo` tables, six `snowflake` table shortcuts
and four `Files/raw` inspection shortcuts. The combined batch pipeline embeds
five activities. Snowflake CDC replication and the five-minute KQL OneLake
export target have independent progress and freshness.

The fifteen-entity ontology binds seventeen semantic tables. The target agent
mounts the same one Lakehouse and retains ontology context. Optional graph
materialization and native ontology MCP execution remain separate capabilities.
A backing GraphModel item does not prove materialization or query readiness.
Project Osmos and continuous Jira/GitHub producers are not deployed here.

Fresh data-plane verification passed for all eleven engineering tables and all
six Snowflake source/shortcut tables. The latter covers 287 rows and 61 business
columns with live references and physical-schema checks. **Consumer cutover,
authentication and the complete consolidated-client rehearsal remain pending
until a later dated result confirms them.** Ontology and combined-refresh definitions have been updated, and the reviewed
Fabric adoption reached no-change. Strict published-agent selection readback
and consumer acceptance remain separate unfinished checks. Consult [live status](../LIVE_STATUS.md)
and the runbook. The prior [technical rehearsal](../../evidence/2026-11-07/fabric-technical-rehearsal/README.md)
remains a failed acceptance record.

Eight is an authored target count. Four legacy authored items remain retirement
candidates. The final observed inventory, including backing items and SQL
endpoints, requires a fresh read after reviewed retirement. The diagram does
not authorize deletion or claim completed cleanup.

## Visual style and rebuilding

The deck retains Segoe UI, native editable text/diagrams and unchanged official
Microsoft Fabric product icons. This is independently authored material, with
no Microsoft authorship or endorsement claim. The [asset manifest](assets/attribution.json)
records source URLs, hashes, licensing and usage restrictions. See the
[asset notes](assets/README.md) before reuse.

Load each manifest SVG as text, construct an object keyed by its asset `key`,
and call `buildSlides(presentation, spec, assets)` in a dedicated Artifact Session
transaction. The builder replaces that presentation's slides. Preserve the
previous live version privately for recovery and inspect all nineteen rendered
slides before presenting.

The paper builder is [build_client_paper.py](../../scripts/build_client_paper.py).
Use the bundled document runtime, render the Word output and inspect every page
before publishing PDF. The paper, runbook and slide timings must agree.
Existing [PDF](outputs/company-brain-presenter-paper.pdf) and
[Word](outputs/company-brain-presenter-paper.docx) exports may precede the source
revision until rebuilt; do not treat them as the updated narrative without
checking their build provenance.

These materials belong to the development checkout. Relative source links
resolve inside the repository. The curated implementation archive has a separate
allowlist. Keep private environment details and rehearsal records out of the
customer materials, and label saved screens as saved when used as fallback.
