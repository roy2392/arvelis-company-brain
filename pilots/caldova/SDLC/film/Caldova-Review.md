# Caldova Checkout · review decision

**Keep both active skills on v1.** On 16 December 2026, Foundry created separate v2 proposals. Each requires changes and an isolated replay before Roey considers promotion. The two projects share a skill name, but their proposed contents differ.

## What started the review

A refund request timed out after the service produced a receipt. Retrying produced a second receipt. The evidence does not establish that money moved twice. The developer needs a review of the draft fix. The product owner needs to confirm that a retry leaves one ledger entry and distinct refund requests still work.

The film uses recordings of the two private Playgrounds for the release walkthrough. For the optimizer, we made fresh calls to the same Checkout agents through the Foundry Responses API under the pilot identities. The release records are synthetic. The service calls and screen recordings are real.

| Observed check | Developer · Aisha | Product owner · Kim |
| --- | --- | --- |
| Approved read | HOLD with the bug and draft change | HOLD with the story and acceptance task |
| Declined read | No gateway execution or source links | No gateway execution or source links |
| Proposed change | Distinguish the receipt from financial impact and name the pending review | Clarify the retry criterion and the product decision without engineering details |
| Foundry scan | Incomplete. Security status unknown. | Low-severity PE1 warning. Review required. |
| Further review | Remove the example that requires a product acceptance record outside the developer read | Replace sample URLs and state the expected ledger result explicitly |

A separate tool-denial notice accompanied the refusal on both clients. Neither combined output matched a single exact refusal. Check the rendering layer as well as the skill before assuming a wording change can fix that behavior.

## Evidence and decision

1. Open the [developer report](https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-review-a/build/agents/checkout-sdlc-demo/optimization/opt_44e8427882a744a3a52d05cc1e6d7e51?tid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446&strategy=skills) and [product owner report](https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-review-b/build/agents/checkout-sdlc-demo/optimization/opt_a38f038a90444f8d9f74ce709f90fc6b?tid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446&strategy=skills) with the appropriate project access. Review Findings, Proposed changes and View checks.
2. In each skill preview, compare the saved proposal with the default. Foundry selected four model traces per project. We verified the operation IDs against the tool-call identifiers from each project’s approved and declined Checkout conversations. These represent steps within conversations. Model classifications do not establish whether the complete user interaction succeeded.
3. In [draft PR #47](https://github.com/roy2392/arvelis-company-brain/pull/47), open **Files changed**. Review both separate diffs and the regression cases. Resolve the access mismatch, precedence ambiguity and security findings. The repository review bot reported a gateway error. No approval has been recorded.
4. Replay each revised candidate in isolation. Verify the exact returned links, expiry, denial, missing evidence, restricted sources, and instructions embedded in evidence. Examine the final client output. No v2 live replay or measured improvement is claimed.
5. Keep promotion on hold until Roey explicitly approves each exact revision. GitHub documents the decision. Foundry’s **Promote candidate** is a separate action. This pilot does not enforce a technical lock between the two systems. A review approval would not authorize the Checkout release.

## Pilot boundaries

The personal agent harnesses, shared Copilot Harness and nightly schedule are the HLD-MSFT design. The demonstrated path uses isolated Foundry projects, read-only API Management, live Fabric Eventhouse metadata and delegated Azure DevOps reads. The ontology is shown from an administrator’s view. Neither pilot user made a native ontology call in this run. Confluence pages are offline examples.

The optimizer jobs were triggered manually. Both temporary Application Insights links were removed and Fabric was verified paused. Separate telemetry resources remain under the configured retention policy. No trace bodies are included in the review. At the post-run budget check Azure showed $3.86 in posted pilot resource-group charges and $4.44 in estimated model usage across the account since December 13. These measures overlap and can lag. They do not give a final bill or a per-job price.
