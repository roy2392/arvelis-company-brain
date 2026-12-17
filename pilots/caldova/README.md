# Caldova · Can we ship Checkout 4.2?

A customer retries a refund after a timeout. Checkout may issue a second receipt. Aisha needs to review the proposed fix. Kim needs to decide whether the retry behavior meets the product requirement. They ask the same question in separate Foundry projects. Both should **hold the release**, for reasons each can verify.

[Deployment cookbook](COOKBOOK.md) · [Editable architecture](SDLC/Caldova-Architecture.drawio) · [Watch the walkthrough](SDLC/film/Caldova-Checkout.mp4) · [Optimizer chapter](SDLC/film/Caldova-Optimizer.mp4) · [Review the proposals](SDLC/film/Caldova-Review.md)

![Checkout runtime with personal clients, the Microsoft harness, Fabric metadata, delegated evidence and the review loop](SDLC/film/Caldova-Checkout.png)

## Read the diagram

Open the [six-page file](SDLC/Caldova-Architecture.drawio) in draw.io. Start on **HLD-MSFT · Checkout runtime**. The original HLD, HLD-LEONID, Overview, HLD-MSFT and Flow tabs follow it. Use **HLD-MSFT** for the intended design and **Flow** for the user journey. The [standalone runtime page](SDLC/film/Caldova-Checkout.drawio) is the source for the film.

| Layer | Implemented in the pilot | Boundary |
| --- | --- | --- |
| Personal assistants | Separate private Foundry projects for AishaW and KimR using the Microsoft Copilot harness | Other personal clients in the diagram are design examples. |
| Metadata | CheckoutSDLCData → CheckoutSDLCModel and CheckoutSDLC.ReleaseMetadata | Six tables, six relationships and two rules. Only CharlotteW has the preview author setting. Both user paths query Eventhouse. |
| Evidence | One approval → API Management → Azure DevOps MCP under the caller's delegated identity | The gateway identity can read metadata. Source permissions still apply to evidence. Confluence uses two local fixtures only. |
| Decision | Developer sees the bug and draft PR. Product owner sees the story and acceptance task. | Both can read Boards directly. Only Aisha can read the repositories. The agent further narrows the answer. |
| Improvement | Separate Checkout Agent Optimizer runs and [draft review #47](https://github.com/roy2392/arvelis-company-brain/pull/47) | Manual experiments. Version 1 stays pinned. The renewal scheduler is a different experiment. |

## Start here

- **Presenter** · [Open the two Playgrounds](SDLC/runtime/STATUS.md) during a guarded window, or use the [captioned recording](SDLC/film/Caldova-Checkout.mp4) with [English subtitles](SDLC/film/Caldova-Checkout.en.srt). [Editing instructions and credits](SDLC/film/editor/README.md) accompany the trimmed footage.
- **Operator** · Follow the [cookbook](COOKBOOK.md) from a fresh clone. The live commands target the existing private Caldova deployment and dated synthetic records. Offline checks work after the pilot expires.
- **Engineer** · Start with [the entry point](SDLC/deploy.py), [gateway](SDLC/runtime/gateway.py), [approval scope](SDLC/runtime/review.py), [metadata queries](SDLC/runtime/index.py) and [agent definition](SDLC/runtime/demo.py). [The local MCP pilot](SDLC/README.md) uses simulated roles.
- **Reviewer** · Compare [the actual optimizer findings](SDLC/film/Caldova-Review.md) and [version checks](SDLC/runtime/optimizer.py). Read approval, skill promotion and product release are independent decisions.

## Earlier work

[Arvelis renewal](RENEWAL.md), [Caldova Work IQ](caldova/README.md), [the design plan](Caldova-HLD-MSFT-Plan.md) and [the renewal optimizer](caldova/dreaming/README.md) preserve the earlier stages. Their identities, data, receipts and setup commands are specific to those stages. Use the Checkout cookbook for the current demo.

Keep this pilot inside the authorized private repository. It contains synthetic business records, tenant resource references and cropped pilot footage. Do not redistribute the recordings as a customer delivery. See [soundtrack attribution](SDLC/film/editor/Music-credit.txt) and the font licenses in the editor assets.
