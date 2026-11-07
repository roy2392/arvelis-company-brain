# Fabric engineering and ontology presenter materials

Use this 19-slide deck for a 60-minute customer technical session. It explains
what the deployment creates, how Fabric ingests and prepares data, how ontology
binds that data, and what the customer operates after deployment. The technical
walkthrough occupies minutes 43–54. Business values are only demonstration inputs.

- [Slide content and speaker notes](slides.json), with a continuous 60-minute agenda.
- [Editable slide builder](build-slides.mjs), used for the live Artifact Session presentation.
- [Presenter paper](presenter-paper.md), explaining each slide and deployment stage.
- [Formatted PDF](outputs/company-brain-presenter-paper.pdf) and
  [editable Word paper](outputs/company-brain-presenter-paper.docx).
- [Technical demo runbook](demo-runbook.md), with screen order, timing and fallback cues.
- [Source map](source-map.md), linking platform documentation and owning implementation.

The narrative covers the eleven authored Fabric items, inlined refresh activities,
Eventhouse staging, Spark normalization, managed Delta tables, SQL metadata
readiness, ontology entity/property/relationship bindings, publication and
Terraform adoption. Copy, mirroring and Iceberg shortcuts have separate roles.

The observed workspace contains seventeen items: eleven authored items plus six
additional backing items and SQL endpoints, including Eventhouse, KQL database
and Graph Model items. The Graph Model creation origin is unverified. The current
reference queries selected lakehouse tables
with ontology context. A backing Graph Model's presence does not prove graph
materialization, query readiness or refresh. This workflow does not explicitly
configure or validate those graph operations. The separate ontology MCP route
retains an unresolved authorization issue. Current platform
ontology capabilities and the project's Generation 2 artifacts have different
version boundaries, explained in the speaker notes and paper.

## Using and rebuilding the materials

The live deck uses Segoe UI, native editable text and architecture diagrams, and
unchanged official Microsoft Fabric product icons. It is an independently
authored reference implementation, with no Microsoft authorship or endorsement
claim. The [asset manifest](assets/attribution.json) records source URLs, hashes,
license and usage restrictions; the [asset notes](assets/README.md) explain reuse.

Its reproducible source is the JSON and JavaScript above. Read each manifest
asset's SVG as text and construct an object keyed by its `key`. Call
`buildSlides(presentation, spec, assets)` inside an Artifact Session transaction
with a dedicated presentation. The builder replaces that presentation's slides.
The previous live version is retained privately for recovery, and Git retains
the earlier source.

The paper builder is [build_client_paper.py](../../scripts/build_client_paper.py).
Use the bundled document runtime, render the Word output, and inspect every
page before publishing the PDF. The paper and runbook share the slide timings.

These materials belong to the development checkout. Relative source links
resolve inside the repository. Copying the paper alone does not include those
source files. The curated implementation archive has a separate allowlist.

## Demonstration scope

Use only the approved private demonstration scenario when showing source rows.
Keep its simulation labels visible. Show a completed refresh with its real date,
and distinguish that from a newly submitted run. The talk does not run a new
infrastructure deployment or imply a recurring refresh schedule exists.

Consult [live status](../LIVE_STATUS.md) before the session. The revised deck is
presentation material; it does not close the remaining access and release gates.

The [7 November technical rehearsal](../../evidence/2026-11-07/fabric-technical-rehearsal/README.md)
did not pass client-demo acceptance. It records fresh healthy infrastructure and
published bindings alongside the failed ontology route, browser display problems
and one unsupported relationship claim in the new generated answer. Keep these
operator findings separate from the customer-facing engineering explanation.
