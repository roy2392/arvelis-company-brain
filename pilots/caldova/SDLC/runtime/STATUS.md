# Checkout 4.2 release review in Foundry

16 December 2026 · Caldova · Synthetic pilot

## Run the single-approval demo

Open **checkout-sdlc-demo** version 1 in the matching private project. The earlier **checkout-sdlc-live** version 3 remains active in both projects and can still display paired approval requests.

1. Use an active, guarded F2 window. Sign in to Foundry as the matching user, preferably in separate browser profiles. On first use, Microsoft may separately ask you to sign in to your existing gateway connection.
2. Open a new chat and ask **Can we ship Checkout 4.2?**
3. Review the one request for `gateway___read_checkout_review`. Confirm the project is Checkout-Release, the release is Checkout 4.2, and the listed reads match the table. Decline an unexpected scope. Approving this read does not authorize a deployment.

| Private Foundry Playground | Exact reads shown | Result in two fresh chats |
|---|---|---|
| [AishaW · developer](https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-review-a/build/agents/checkout-sdlc-demo/build?tid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) | Fabric metadata, Bug 2 and refunds-api draft PR 1 | HOLD. [Bug 2](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_workitems/edit/2) describes a second receipt on retry. [PR 1](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_git/refunds-api/pullrequest/1) proposes reuse of the original receipt and remains a draft. |
| [KimR · product owner](https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-review-b/build/agents/checkout-sdlc-demo/build?tid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) | Fabric metadata, Story 1 and acceptance Task 3 | HOLD. [Story 1](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_workitems/edit/1) requires a single ledger entry on retry and two distinct partial refunds. [Task 3](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_workitems/edit/3) still needs a recorded product decision. |

### Playground verification

Four post-fix chats completed on 16 December. In both chats for each user, Foundry displayed one approval, both expected source links and zero pending approvals. No approval-ID error appeared. Neither Kim session contained a repository name, PR or bug reference. Both accounts can access Boards outside the agent. The [independent access check](../live/access.json) returned 404 for both repositories and the PR as Kim, and 200 as Aisha.

All 18 local tests passed, including checks for tool scope, role restrictions, freshness, policy size and deployed policy comparison. Both gateway fragments matched their expected contents.

The original failed developer test exposed a problem processing the draft PR response. The gateway now handles optional response fields and validates the PR repository, draft flag, source and target commit version, and the work item revisions. It released no partial evidence in the failed test. A subsequent direct agent test passed before the final Playground checks.

### Why one approval is sufficient

The only exposed remote tool requests approval every time. The gateway validates the caller, client, scopes and exact requested pair. It queries live Fabric Eventhouse metadata, validates the role-specific route and freshness, then makes two sequential Azure DevOps MCP reads with the signed-in user's credential. It returns evidence only if both reads validate. There are no caller-selected URLs, arbitrary queries, write actions or automatic approvals. The original release skill remains pinned at version 1. No account, tenant consent or workspace permission changed. Native ontology access is still blocked and Confluence is outside this path.

The two client credentials expire on 21 December 2026. The pilot routes and allowlist expire on 23 December 2026 at 09:47:31 UTC. At 13:46 UTC, the two tracked resource groups showed $3.86 in posted charges. The $3.22 account model estimate overlaps those charges and reporting can lag. The pilot cap is $50. Azure confirmed the dedicated F2 was Paused at 13:47 UTC after verification. Resume it before starting a new live review.

## Earlier version 3 results

**Both private Playgrounds returned HOLD with the expected citations.** Version 3 uses a live Fabric Eventhouse query through Azure API Management. Direct Fabric IQ ontology tool discovery remains blocked for both identities.

### Earlier chats

> Can we ship Checkout 4.2?

The Microsoft Foundry profile menu confirmed each identity before the question was sent. After each signed-in user approved the metadata lookup, Foundry requested two read operations. The statements in quotation marks below come from the actual chats. The links open private synthetic Azure DevOps records.

| User and private Playground | Decision and explanation | Evidence opened by the agent |
|---|---|---|
| [AishaW · developer](https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-review-a/build/agents/checkout-sdlc-live/build?tid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) | “HOLD — Release is blocked.” A retry can duplicate a refund. The proposed fix reuses the original receipt and awaits review. | [Bug 2](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_workitems/edit/2) at revision 4 and [draft PR 1](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_git/refunds-api/pullrequest/1) in refunds-api |
| [KimR · product owner](https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-review-b/build/agents/checkout-sdlc-live/build?tid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) | “HOLD — product acceptance outstanding.” Verify that a retry produces one ledger entry, preserve separate partial refunds and record product acceptance. The response contained no engineering links, repository names or PR details. | [Story 1](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_workitems/edit/1) and [acceptance Task 3](https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/_workitems/edit/3), both revision 1 |

The subsequent source check found three New work items, an active draft PR with no reviewers and zero PR statuses. The draft describes local tests only. Neither agent approved deployment.

### Earlier source checks

1. Both projects returned checkout-sdlc-live v3 under their respective user identities. Each uses checkout-release-evidence v1 and one private delegated MCP connection. The release skill, original checkout-sdlc-review agents and renewal agents remain unchanged.
2. Each Entra client requires assignment to its one user. Both grants were verified as Principal. Aisha has wit.read and repos.read. Kim has wit.read. The gateway binds each client to its corresponding user, tenant and allowed operations. No tenant-wide grant or workspace role was added.
3. After authentication, resolve_checkout accepts no identity or record arguments. The gateway uses its managed identity for a fixed read of CheckoutSDLC.ReleaseMetadata, selecting current records by release, role and term. A separate readback verified the two role-specific query results at 11:16 UTC. No exported route file is used by version 3. The index contains metadata only. The UTC query timestamp measures lookup time, not a refresh of the indexed records.
4. Azure DevOps evidence is requested with the user's delegated token. The gateway restricts evidence IDs independently of the index. The [source permission check](../live/access.json) verified both users could read all three Boards items. Only Aisha could read both repositories and PR 1. Kim got HTTP 404 on all three. Anonymous discovery returned HTTP 401 after the gateway correction. The 14 local tests cover routing and policy structure. No live write was attempted.
5. The two users have Read on CheckoutSDLCModel and read access to CheckoutSDLCData. Fabric includes SubscribeOneLakeEvents with its direct lake read permission and with the gateway's database read grant. No subscriptions were created. The underlying metadata can include identifiers across roles. Content access is enforced separately by Azure DevOps. Confluence pages remain synthetic fixtures outside the live path.

### Native retry and gateway correction

On 16 December at 13:07–13:10 UTC the guarded Caldova F2 was Active. OneLake discovery confirmed the ontology endpoint and expected audience. Both users received HTTP 200 on the model and Lakehouse item reads, while delegated MCP initialization returned -32003 repeatedly. CharlotteW could list the three ontology tools as a control. Her credentials were never substituted for a pilot user.

In each private Foundry Playground, the signed-in user selected the existing native version 2 and asked the same release question. Both received a Fabric tool discovery failure (session.mcp.listTools, -32007, insufficient permissions). Neither native run produced an answer. Aisha's native run also reported a gateway 403. Both projects were returned to active version 3, verified by reading the latest agent definition as each user. No new agent version was saved or published.

Microsoft lists the [Ontology Preview creation setting](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-ontology-mcp-server) as a prerequisite for MCP. Only CharlotteW is in the enabled group. Its effect on these two users is unproven. The pilot decision is to leave that group unchanged. No additional consent, data access or workspace permissions were granted.

Version 3 initially reproduced a gateway 403 for both users. Only the gateway error handling was changed. Authentication failures now return 401, unsupported MCP methods from authenticated eligible callers return 422, and unauthorized evidence requests still return 403. The identity, scopes, release, records, expiry and approval requirements are unchanged. The gateway rejected an anonymous probe and both private Playgrounds completed fresh chats using version 3. Those are the results in the table above.

**Playground limitation.** In one conversation per user, Foundry asked for two approvals together. Approving one produced a missing approval request IDs error. Fresh conversations succeeded when the tool requests arrived separately. The pilot still requires explicit approval for every read.
