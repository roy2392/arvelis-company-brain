# Fabric technical demo rehearsal — 7 November 2026

**Client demonstration acceptance: not passed.** The presentation redesign is
complete, but the fresh rehearsal exposed unresolved execution, display and
answer-quality limitations. No runtime, identity, permission, capacity or source
data change was made during this work.

## Presentation materials

The [19-slide source](../../../docs/client-deep-dive/slides.json) retains the
continuous 60-minute technical agenda. The rebuilt live presentation uses
Segoe UI, open layouts, editable diagrams and 26 placements of unchanged
official Microsoft Fabric icons. The [asset provenance and usage terms](../../../docs/client-deep-dive/assets/attribution.json)
identify the Microsoft archive, individual hashes and permitted uses. The deck
is labelled an independent reference implementation, not Microsoft-authored.

All 19 rendered slides were visually reviewed at full size. Connector spacing
and crowded rules were corrected and the four affected slides were rerendered
and reviewed. The [presenter paper](../../../docs/client-deep-dive/presenter-paper.md)
and its Word/PDF outputs remain 22 pages. Changed pages 1, 4 and 13 were visually
reviewed; the other 19 rendered pages matched the preceding reviewed version.
The slide source, builder, artwork, paper and runbook are versioned together.

Inventory wording distinguishes 11 authored items from the 17 observed workspace
items. An additional GraphModel exists outside the managed journal. Its presence
does not prove materialization, data freshness or successful graph queries.

## Fresh technical checks

[readiness.json](readiness.json) records the bounded, read-only checks:

- F8 capacity was Active; the serving revision was Running and ready.
- All 11 managed items were present among 17 workspace items.
- Both lakehouse SQL endpoints reported Success.
- Published and draft agent definitions matched, with two lakehouse sources,
  all 17 required table/column selections and 15 selected ontology entities.
- The latest combined refresh was Completed. This was a fresh read of the
  **6 November** run, not a newly submitted refresh or current source-content audit.

An operator metadata/definition read does not establish the delegated ontology
MCP route. Earlier table fidelity checks retain their original dates and scope.

## Consumer rehearsal and visible limitations

One unchanged, previously approved combined-source question was submitted in a
separate Claude web chat. No expected values, join hints or corrective prompt
were added. The native desktop attempt was abandoned before submission when the
user changed the active desktop chat; this is not a new native-client pass.

Claude returned a completed prose answer and generated an artifact. Runtime
events on the serving revision showed a successful agent call and a completed
job in **73.901 seconds** in the corresponding time window. The log does not
carry query IDs, so this timing remains window/revision-correlated.

The independent review compared the visible prose with the retained, dated
landed-source snapshot: **36 of 37 checks matched**. One material claim described
the support-case relationship as the only account-to-issue link, despite a
separate explicitly synthetic planning relationship in that snapshot. This new
answer therefore does not receive semantic acceptance. Previous successful
answers do not override the new finding.

Four MCP evidence cards showed host display errors. No Retry control or
corrective prompt was used. The generated artifact remained on Loading in the
captured view, so its contents and source citations were not independently
verified. No full attachment/cell fidelity claim is made.

One separate ontology-listing prompt produced two automatic client attempts,
both terminal failures. This was not a manual retry or a successful listing.
See the [ontology investigation](../ontology-route-investigation/README.md)
for the current authentication evidence and its limits.

## Fabric screen rehearsal

The isolated workspace inventory opened and displayed 17 items. The combined
refresh designer stayed on Loading/blank content after one reload and a check
through the previously working Fabric tab. The ontology authoring page also
failed to expose its content. Foregrounding the pages did not establish a
working designer or artifact view.

A subsequent read-only browser diagnostic was unavailable because the control
tool reported that it was resolving a paused document response. No network
diagnostic or additional reload ran in that attempt. These blank authoring views
therefore remain an automation/display observation, not an established Fabric
product outage. The control-plane checks above passed independently.

Consequently, the planned eleven-minute screen sequence was **not completed**.
The historical completed run and source-controlled definitions remain useful
explanatory material, but are not labelled a successful live authoring rehearsal.
No pipeline was run, notebook published, connection edited or data written.

## Remaining gates

The client demonstration needs successful delegated ontology initialization and
listing, functioning Fabric authoring screens, a visible consumer evidence view,
and a fresh answer without the unsupported exclusive-link claim. The exact
ontology authorization cause remains unestablished. No broader grants, alternate
administrator identity, cached-answer substitution or silent rerouting was used.

Raw UI captures, answers, private trace identifiers and screenshots remain local
and are excluded from Git. This evidence contains status and bounded findings,
not business records. It must not be used as a production-readiness claim.
