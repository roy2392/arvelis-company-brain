# Deploy and verify Caldova Checkout

**Goal** · Ask **Can we ship Checkout 4.2?** as a developer and a product owner, verify the evidence behind both answers, then pause compute. This is a private synthetic pilot. The target is the [existing Caldova workspace](https://app.fabric.microsoft.com/groups/3ec20a36-4a54-4c7a-b7f8-b9faf023d49f/lineage?ctid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446&experience=power-bi). A fresh checkout can validate it and restore a missing demo agent. Provisioning an empty tenant requires the separate setup and authorization steps below.

[Architecture and pilot boundaries](README.md) · [Six draw.io pages](SDLC/Caldova-Architecture.drawio) · [Foundry links](SDLC/runtime/STATUS.md) · [Release evidence](SDLC/live/VERIFICATION.md)

## 1. Install and test without cloud credentials

Use Python 3.12 and Node 22. From the repository root, keep the pilot environment separate from the root environment.

```sh
cd pilots/caldova
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m SDLC.deploy plan
sh validate.sh
```

The plan renders the gateway with dummy identities, regenerates the TMDL, verifies the saved ontology digest and compares every release route with the six input tables. Validation adds the local MCP isolation tests, historical regression suites and the client, baseline service and proposed fix tests. Stale metadata is tested on temporary copies. CI does not sign in to Azure.

## 2. Check the target and sign in

Use a signed-in macOS desktop with Azure CLI on the standard Homebrew path for guarded runs. Keep the computer awake, logged in and connected. The launch agent uses the default Azure CLI profile. Remove any shell override for that profile before starting. Use only the authorized operator and separate delegated sessions.

| Check | Expected value |
| --- | --- |
| Operator | CharlotteW in Caldova. Check the pinned [tenant, subscription and account](caldova/cloud.py). |
| Capacity | Dedicated F2 `nuveicaldova42017720` in `rg-nuvei-caldova-pilot`, initially Paused |
| Workspace | Nuvei Caldova Pilot, CheckoutSDLCData, CheckoutSDLCModel, CheckoutSDLC in NuveiBrainPilotEventhouse |
| Source | [Checkout-Release](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release), private and synthetic |
| AishaW | nuvei-review-a, Boards and repository reads, delegated `wit.read` and `repos.read` |
| KimR | nuvei-review-b, Boards only, delegated `wit.read` |
| Runtime | Private OAuth connections, API Management policy and both immutable fragments, skill checkout-release-evidence v1, existing checkout-sdlc-live v3 |

If the default admin session is missing, run the login below and select CharlotteW. The code pins the subscription without changing the CLI default subscription.

```sh
az login --tenant f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446 --output none
python -m caldova.capacity status
python -m SDLC.deploy preflight
```

Preflight resolves the two enabled member accounts via Graph and saves just the IDs in a private local file under `.venv`. On a new machine it stops at the first missing delegated login. Have each user complete their own login once, in order. For existing sessions use only the two `who` commands.

```sh
python -m caldova.delegated login AishaW
python -m caldova.delegated who AishaW
python -m caldova.delegated login KimR
python -m caldova.delegated who KimR
python -m SDLC.deploy preflight
```

Each CLI session lives under `~/.azure/nuvei-caldova-sessions/<alias>`. Foundry also requires each user to have signed in to their own delegated gateway connection. Complete any OAuth prompt in that user's [private Playground](SDLC/runtime/STATUS.md). A missing grant, unexpected principal, changed policy, changed source revision or stale release is a stop condition. Never substitute CharlotteW for a user.

## 3. Reconcile the demo agents

```sh
python -m SDLC.deploy apply
python -m SDLC.runtime.optimizer
```

Apply checks both projects first. It can create **only a missing checkout-sdlc-demo** in a verified project. If an existing agent has a different model, harness, instructions, skill, tool or connection, investigate the drift. An identical deployment needs no write. A partial creation can be inspected with preflight and resumed with apply. This path leaves grants, existing versions, release records, policies and schedules alone.

The independent optimizer command reads the two existing jobs, checks the experiment inputs, verifies digests of the selected operations and confirms the v1 defaults. It never submits a job or prints conversation contents.

## 4. Run the live smoke test

Only run within the authorized pilot window. The budget check combines posted charges and an overlapping account model estimate conservatively, adds a $17 reserve for lag and this run, then stops above $50 or outside December 2026. This admission check cannot enforce an Azure invoice ceiling. The two OAuth credentials expire on **21 December 2026**. Route validity ends **23 December 2026 at 09:47:31 UTC**.

```sh
python -m SDLC.deploy e2e --approve-checkout-reads
python -m caldova.capacity status
python -m caldova.dreaming.budget
```

The explicit flag allows only the exact synthetic read below for each user. A complete run creates four private Foundry conversations with at most eight Responses calls. The first pair declines. Before the second pair, a separate macOS launch agent must report an authenticated heartbeat and a 25-minute pause deadline. The verifier reads the live item IDs, persisted ontology files and current Eventhouse rows, then exercises the same agent endpoints as the Playground. It requests a pause on exit, including on errors after a resume request. Confirm the final **Paused** state.

| Case | Required outcome |
| --- | --- |
| Both users decline | Zero gateway calls and no links. Foundry can prefix the refusal with a denial notice. The test reports exact wording separately. |
| Aisha approves | HOLD with [Bug 2](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_workitems/edit/2) and [draft PR 1](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_git/refunds-api/pullrequest/1) |
| Kim approves | HOLD with [Story 1](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_workitems/edit/1) and [Task 3](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_workitems/edit/3). No engineering references. |
| Source access | Boards returns 200 for both. Both repositories and the PR return 200 for Aisha and 403 or 404 for Kim. |

For a manual demo use the [Playground steps](SDLC/runtime/STATUS.md) in separate browser profiles during an authorized guarded window. Select **checkout-sdlc-demo v1**, ask the exact question in a fresh chat and inspect the one read request. Decline any extra operation. Compare links against the table. Use the [read-only KQL](SDLC/film/Checkout-Metadata.kql) as the administrator to explain the index. The users' runtime calls Eventhouse through the gateway. Native ontology MCP failed for both users. Keep preview authoring restricted to CharlotteW.

## 5. Troubleshooting and shutdown

- **Wrong account or missing sign-in** · Check `who` in the correct profile. Complete the matching user's first-use connection prompt. Leave other sessions intact. Never copy a token, manifest or callback into Git.
- **Guard unavailable** · Check `.venv/caldova-guard.err`, the operator's default Azure CLI login and macOS background permissions. The independent guard remains armed until its deadline and confirms the previous pause before another window can start. Do not remove a pending timer or switch accounts.
- **Interrupted test** · Confirm this is the dedicated pilot F2. If still active, run the following commands immediately. If the CLI is unavailable, use the Azure portal for the named F2 and verify Paused there. Leave an in-progress suspension alone.

```sh
python -m caldova.capacity pause
python -m caldova.capacity status
```

- **Expired credential or metadata** · Recheck the live source versions, linked work items and draft head. Obtain approval for a new window, rotate only the affected delegated connection and refresh the dated snapshot, both stores, route digest and gateway expiry together. A changed timestamp alone cannot establish freshness.
- **Drift** · Inspect the read-only policy, fragment names, skill pin, connection target and the source revision. Avoid running legacy provisioning commands to clear a verification failure. For rollback, stop using the new demo and leave the verified original v3 untouched. No permissions, tables or credentials need to be deleted as part of a smoke test.

## 6. Rebuild order for a separate environment

These modules retain the identifiers and safeguards of this pilot. Treat the list as a dependency map for a reviewed deployment. A new tenant requires new bindings, consent, a budget and its own acceptance evidence.

1. **Identity and projects** · Establish the restricted operator, two member accounts, model deployment and two private projects. Rebind [cloud targets](caldova/cloud.py), [project scopes](caldova/playground.py) and [the workspace](caldova/fabric.py). Keep project access isolated. Verify assignment and principal-specific grants before enabling tools.
2. **Synthetic source** · Create a private Azure DevOps project with [checkout-web](SDLC/repos/checkout-web), [refunds-api](SDLC/repos/refunds-api), a story, bug, task and [draft fix](SDLC/proposal). Record the real IDs and revisions. Confirm the [membership](SDLC/live/membership.py) and [negative repository checks](SDLC/live/access.py). Keep [Confluence fixtures](SDLC/pilot/confluence.json) labeled.
3. **Metadata** · Use [the collector](SDLC/live/model.py) to build a new snapshot in an empty staging path. Review its digest and role tags. With approved capacity, workspace, parent Eventhouse and schema, [load the Delta tables and index](SDLC/live/fabric.py), [bind the ontology](SDLC/live/ontology.py) and [verify the export](SDLC/live/export.py). Initial creation writes private receipts. The regular readback uses saved IDs and actual definitions, so a clone needs no copied receipts.
4. **Runtime** · Establish [the gateway identity](SDLC/runtime/identity.py) with read access to the index only. Review the [policy](SDLC/runtime/gateway.py), [fragments](SDLC/runtime/fragments.py) and [delegated OAuth settings](SDLC/runtime/oauth.py). Rebind audience, callbacks, source allowlists, IDs and expiry together. Require approval for the exact tool. Test anonymously and with both delegated principals.
5. **Foundry** · Establish the [baseline skill and agent](SDLC/live/hosted.py) and review [the indexed definition](SDLC/runtime/agents.py). The current verification contract expects the recorded v3 predecessor. For a fresh lineage, review the new version mapping before updating any pins. Run preflight, apply and the four cases above.
6. **Dreaming** · Review [the actual Checkout findings](SDLC/film/Caldova-Review.md). The two experiments used separate short-lived tracing connections, matched approval IDs to isolated traces, and disconnected tracing afterward. The [experiment builder and verifier](SDLC/runtime/optimizer.py) reconstruct the submitted configuration without storing trace IDs in Git. A new run requires fresh scoped traces and spending authorization. Never substitute the historical renewal schedule.

## 7. Decide what can change

Open [draft review #47](https://github.com/roy2392/arvelis-company-brain/pull/47). Compare each proposal with its own active version. Resolve the developer's out-of-scope example, the product example and both security findings. Replay any revision separately, including denied access, stale records, hostile source text and missing citations. Require Roey's explicit approval for the exact revision before any Foundry promotion. GitHub review and Foundry promotion are separate manual actions. Neither authorizes shipping Checkout.
