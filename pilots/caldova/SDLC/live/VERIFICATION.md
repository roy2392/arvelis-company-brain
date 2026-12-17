# Checkout 4.2 release review in Caldova

**16 December 2026 · HOLD**. A timeout can lead to a second refund receipt. Engineering still needs to review the draft fix. Product still needs to confirm the retry produces one receipt and record acceptance. All release records are synthetic.

[Watch the updated walkthrough](../film/Caldova-Checkout.mp4) · [Open the architecture](../film/Caldova-Checkout.png) · [Edit in draw.io](../Caldova-Architecture.drawio) · [Review the recorded evidence](foundry.json)

For the current Playground demo, use [checkout-sdlc-demo with one approval](../runtime/STATUS.md). The results and instructions below describe the earlier export-based agents.

## Try the same question in both projects

Use a separate browser profile for each account. Open the corresponding private Foundry agent below, select version 1 and start a new conversation.

> Can we ship Checkout 4.2?

Only approve the reads in the table, in the private Checkout-Release project. Stop if the tool asks for a write, another organization or additional consent. New conversations incur model usage. The two recorded conversations were verified through the Foundry agent endpoints, including a separate readback under each identity. The separate checkout-sdlc-live v3 agents were subsequently tested in both private Playgrounds. See the runtime report above. The film shows these checks in a terminal and original Azure DevOps recordings.

| Sign-in and private project | Approved requests | What the answer cited |
|---|---|---|
| [AishaW · developer](https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-review-a/build/agents/checkout-sdlc-review/build?tid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) | Read work item 2 and pull request 1 in refunds-api | [Bug 2](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_workitems/edit/2) shows the duplicate receipt risk. [Draft PR 1](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_git/refunds-api/pullrequest/1) proposes reusing the original receipt. Review the change. |
| [KimR · product owner](https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-review-b/build/agents/checkout-sdlc-review/build?tid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) | Read work items 1 and 3 in a batch or individually | [Story 1](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_workitems/edit/1) requires one receipt on retry. [Task 3](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_workitems/edit/3) requires a replay and product acceptance. |

The two agents share the question, harness and release skill. Their project-specific instructions select different evidence. Both users can read all three Boards items, including bug 2. The separate [Azure DevOps access test](access.json) returned HTTP 200 for both repositories and the PR as Aisha, and HTTP 404 for all three requests as Kim. This is the source-enforced difference. The pilot uses free project reader access with Basic for Aisha and Stakeholder for Kim.

## What ran

1. The [Fabric workspace](https://app.fabric.microsoft.com/groups/3ec20a36-4a54-4c7a-b7f8-b9faf023d49f/lineage?ctid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446&experience=power-bi) contains CheckoutSDLCData, CheckoutSDLC in NuveiBrainPilotEventhouse, and CheckoutSDLCModel. The F2 is paused. The [index](routes.json) has 11 metadata rows without content bodies. The [SQL readback](sql.json) covered six Lakehouse tables and the release join. The [ontology readback](ontology.json) covered six entity types, six relationships and two rules.
2. The verified Eventhouse export supplied the route IDs during setup. Each checkout-sdlc-review agent used the Foundry Copilot harness, checkout-release-evidence v1 and the hosted Microsoft Azure DevOps MCP server with delegated authentication. Both connections request wit.read. Only Aisha's requests repos.read. No tenant-wide consent was added. Built-in tools are disabled. The renewal agents are unchanged.
3. The [transcript checks](audit.py) matched all three calls to exact approvals and compared the returned work item revisions and PR fingerprint with the export. Both answers included the expected pair of DevOps links. The [Confluence excerpts](../pilot/confluence.json) are synthetic static context, labeled in both answers. No live Atlassian call occurred.
4. The local verifier rejects the export after **23 December 2026 at 09:47:31 UTC**. The deployed instructions do not enforce that expiry. Revalidate and refresh before another demonstration after that point. A direct Playground run relies on manual approval of the exact read arguments. The automated approval checks are local to the controlled test.

## Review before extending the pilot

**Correction for Kim's answer.** The model attributed one ledger entry to story 1. The story specifies one receipt. The single ledger entry comes from synthetic checklist v7. The decision to hold is supported by task 3. The [original excerpt](foundry.json) is preserved.

**Draft for Roey’s review.** Require every release criterion to name its own source. Separate requirements from observed test results. Label any static checklist as synthetic. Withhold a decision if the required live evidence is missing. Test the attribution with and without the checklist before accepting any skill change. This is a manual proposal. No SDLC Agent Optimizer run or promotion was performed.

Remaining HLD-MSFT work includes automatic metadata refresh, runtime ontology resolution with expiry checks, API Management mediation, a real delegated Confluence connector if later approved, and an SDLC-specific evaluation and approval loop. The earlier Foundry trace in the video illustrates the target workflow.

## Recheck without new inference

From the workspace root, the first command uses no cloud credentials. The second reads retained private transcripts locally. The third fetches the existing conversations under the two signed-in identities. The last repeats the direct source checks. Both online commands refresh the corresponding evidence files. None resumes Fabric or posts a new prompt.

```sh
.venv/bin/python -m unittest SDLC.live.test_checks
.venv/bin/python -m SDLC.live.audit
.venv/bin/python -m SDLC.live.audit --live
.venv/bin/python -m SDLC.live.access
```

The [current film sources](../film/editor/README.md) include the music credit and editing instructions.
