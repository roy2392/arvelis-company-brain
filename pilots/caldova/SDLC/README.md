# Can we ship Checkout 4.2?

**Current Caldova demo** · [Cookbook](../COOKBOOK.md) · [Foundry results](runtime/STATUS.md) · [Film](film/Caldova-Checkout.mp4) · [Optimizer review](film/Caldova-Review.md)

## Earlier local demonstration

Use the narrated MP4 for the walkthrough. The two private repositories and the project are real. The checkout, orders and refunds are fictional. No payments, hosted builds or deployments are involved.

## Where to look in Azure DevOps

- [Checkout client](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_git/checkout-web) sends the same request ID again after a timeout.
- [Refund service](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_git/refunds-api) on main creates a new receipt on each call.
- [Story 1](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_workitems/edit/1) requires one refund per request. [Bug 2](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_workitems/edit/2) and [task 3](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_workitems/edit/3) are children of the story.
- [Draft pull request 1](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_git/refunds-api/pullrequest/1) links to bug 2. It adds regression tests, then reuses the prior receipt when request ID, amount and order match. It rejects reuse with conflicting inputs. This single-process example does not cover concurrency, persistence or production transaction handling.

Two API tests failed when run against the original implementation with the proposed regression suite. All four passed on the candidate. The two checkout tests passed. Product acceptance and code review are still open.

## Architecture in the original recording

Open the first page of [Caldova Architecture](Caldova-Architecture.drawio) for the updated runtime. The five original pages follow it unchanged in substance. The new page shows the proposed metadata and runtime paths.

1. Publish source IDs, fields, revisions, business terms, lineage and access tags to Fabric. The pilot’s equivalent is pilot/metadata.json. It contains no code, document text, work item titles or outcomes.
2. Map a release to its authorized bug, PR, checklist or task. In the target, Fabric IQ resolves those relationships. The pilot uses a deterministic release mapping.
3. At request time, call read-only MCP tools with the caller’s identity. In the target, API Management mediates delegated source access. In the pilot, a real local MCP client starts a separate stdio process per simulated user. It reads a verified Azure DevOps snapshot and two synthetic Confluence page records. It has no Azure or Atlassian connection.
4. The MCP service filters metadata and checks each record against local permissions, source version and citation. The client uses explicit rules, with no language model calls. Aisha sees the bug, PR and runbook. Kim sees the story, task and checklist. A direct PR read by Kim is denied. Both decisions are to hold.
5. The Foundry clip illustrates trace playback in the earlier pilot. SDLC traces, hosted identity delegation, the Fabric SDLC ontology, live Confluence and automatic optimization remain future work. A proposed skill change always needs human approval.

These roles simulate separate access. This earlier recording predates the Azure DevOps memberships for Aisha and Kim. Someone controlling the local files can select either fixture. This is not an identity or security boundary for a deployed service.

## Reproduce the earlier pilot locally

Use Python 3.12 with mcp==1.29.0 installed. From the Nuvei Brain workspace run

```sh
.venv/bin/python SDLC/pilot/review.py
.venv/bin/python SDLC/pilot/test_pilot.py
(cd SDLC/repos/checkout-web && node --test)
(cd SDLC/proposal && python3 -B -m unittest -v)
```

The capture reflects December 16, 2026. The index expires in seven days. Expired records are withheld. The terminal recordings in the editable archive preserve the original run. Refresh requires a new verified read of the approved sources and regeneration of the metadata with matching revisions. Never relabel an old snapshot as fresh.

## Re-edit

The editable archive contains the HyperFrames project, trimmed media, session recordings, script, captions, chapters, and separate voice and music tracks. The main film runs 2 minutes 22 seconds at 1080p and 30 fps. When publishing, include the credit in Music-credit.txt. Review project identifiers and product branding before publishing.
