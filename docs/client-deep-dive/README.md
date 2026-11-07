# Company Brain presenter materials

Use these materials for a 60-minute technical session. The 18-minute live
demonstration is included in that hour.

- [Presenter paper](presenter-paper.md), with component explanations, speaking
  cues, deployment boundaries, and technical questions.
- [Formatted PDF](outputs/company-brain-presenter-paper.pdf) and
  [editable Word document](outputs/company-brain-presenter-paper.docx), 19 pages.
- [Demo runbook](demo-runbook.md), with preparation, exact screen order,
  evidence checks, recovery, and a rehearsal sign-off.
- [Source map](source-map.md), separating platform documentation,
  implementation, and dated observations.
- [Slide content and notes](slides.json) and [editable slide builder](build-slides.mjs),
  used for the 15-slide live presentation.

The paper and runbook use neutral customer and issue placeholders. The
presenter substitutes only the approved demonstration scenario in the private
operator copy. Generated GitHub activity, synthetic Snowflake scenarios, and
simulated Jira/customer snapshots remain clearly identified.

## Use with the repository

These are presenter materials for this development checkout. Their local
references resolve to other repository files. Copying only this directory or
the PDF into a standalone client archive does not preserve those references.
The curated implementation archive has a separate exact allowlist and excludes
development evidence, raw data, and binary outputs.

The live presentation is authored with Artifact Tool. Its reproducible source
is the JSON content and JavaScript builder above. Call `buildSlides` with a
presentation model and the parsed JSON inside an Artifact Session transaction.
It replaces that presentation's slides, so use a dedicated presentation.

The document builder is [build_client_paper.py](../../scripts/build_client_paper.py).
The builder requires `python-docx` and Pillow. Use the bundled document
authoring runtime in Codex, then render and visually inspect every page after editing. Word reflow can change the
pagination. The retained 19-page PDFs and Word files have been reviewed.

## Presentation readiness

Prepared and reviewed materials do not establish full system acceptance.
Use the current [live status](../LIVE_STATUS.md) and the runbook's sign-off
before presenting the demonstration as ready. The paper retains the unresolved
ontology authorization and remaining access-test limits. A failed live answer
must not be replaced by a recorded answer without clearly identifying the
recording and its date.
