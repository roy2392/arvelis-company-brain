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

The narrative covers the eleven Fabric items, inlined refresh activities,
Eventhouse staging, Spark normalization, managed Delta tables, SQL metadata
readiness, ontology entity/property/relationship bindings, publication and
Terraform adoption. Copy, mirroring and Iceberg shortcuts have separate roles.

The current reference queries selected lakehouse tables with ontology context.
The installer does not provision a materialized Graph Model. The separate
ontology MCP route retains an unresolved authorization issue. Current platform
ontology capabilities and the project's Generation 2 artifacts have different
version boundaries, explained in the speaker notes and paper.

## Using and rebuilding the materials

The live deck uses editable Artifact Tool shapes and tables. Its reproducible
source is the JSON and JavaScript above. Call `buildSlides` inside an Artifact
Session transaction with a dedicated presentation. The builder replaces that
presentation's slides. The previous live version is retained privately for
recovery, and Git retains the earlier source.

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
