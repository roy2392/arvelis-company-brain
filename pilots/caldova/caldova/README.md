# Caldova renewal deployment record

Historical summary. Raw delegated searches, conversations and personal session files are excluded. See the [Checkout cookbook](../COOKBOOK.md) for the current deployment.

**Checkout 4.2** · [SDLC deployment, two delegated Foundry readbacks and access tests](../SDLC/live/VERIFICATION.md)

**16 December 2026 · Partial deployment · Synthetic pilot only**

**The [renewal review](#hosted-renewal-review) passed in both native Foundry playgrounds.** See [v5 delegated endpoint verification](playground-v5.json) and the [earlier v4 browser and endpoint results](playground-verified.json). The separate personal ARR question in Fabric remains open.

## Hosted renewal review

Open each project link below in a separate browser profile. Both links open the native **nuvei-renewal-review** playground. Switching accounts in one profile expired the other chat during testing. Use agent version 5 and a fresh conversation. Sign in to the Work IQ connection as the same seller and review the single read request before approving it. Allow about a minute for the approval card and answer. No local process is required.

> From the pilot renewal review notes I can access, which customer needs follow-up, what is the reason, and what is the review reference? Cite each source.

| Sign-in | Private project | Verified answer | Citation |
|---|---|---|---|
| AishaW | [nuvei-review-a](https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-review-a/build/agents/nuvei-renewal-review/build?tid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) | Pravora Financial postponed onboarding pending training. | [Word review A](https://caldova42017720.sharepoint.com/sites/NuveiCaldovaReview/Shared%20Documents/Renewal-Account-A.docx) |
| KimR | [nuvei-review-b](https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-review-b/build/agents/nuvei-renewal-review/build?tid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) | Beacon Systems reported a delayed integration rollout. | [Word review B](https://caldova42017720.sharepoint.com/sites/NuveiCaldovaReview/Shared%20Documents/Renewal-Account-B.docx) |

Both hosted agents received the question verbatim. The only difference between their [definitions](play_agent.py) is the project-specific delegated connection. The hosted agent asks Work IQ to read name, description and URL for the current user's visible files in the private synthetic library. SharePoint filters the collection. Keep the library dedicated to these five pilot files. Each Word Description is a snapshot of the matching synthetic note, checked against its body and source reference before writing. Changes to the documents do not automatically synchronize. Both sets of file grants stayed intact. The delegated tool can read other resources available to the caller if a different request is approved. Only approve the pilot folder read.

The [endpoint audit](check_playground.py) verified a completed Work IQ call with HTTP 200, an exact reference and a matching Markdown link per answer. Neither response included the other portfolio. The client supplied only the question and approval. Foundry produced the complete answers. The earlier version 2 returned correct answers alongside a mixed 200/404 tool error. Version 3 used an unsupported folder alias. Version 4 uses the folder ID.

**Access checks.** Each seller has Agent Consumer on their own isolated project. Each received 403 when attempting to invoke the other project. The separate administrator session assigned a [custom role](playground.py) granting only project and agent reads for each isolated project. Both sellers could read their own agent list and received 403 for the other project and shared pilot. The initial builder warning cleared after permission propagation and a fresh sign-in. Both native playgrounds returned their own customer, reason, reference and clickable Word link. No agent write grant was needed. Do not grant agent read on the shared project because it also exposes other conversation data. See [Microsoft Foundry RBAC](https://learn.microsoft.com/azure/foundry/concepts/rbac-foundry#built-in-roles).

Both new connections use the original principal-specific application and expire at 00:00 UTC on 22 December 2026. The [connection check](play_connection.py) validates the three registered callbacks. Keep sign-ins and raw transcripts out of source control.

[Foundry project in Azure](https://portal.azure.com/#@caldova42017720.onmicrosoft.com/resource/subscriptions/39bb8b03-c43d-4e7b-8ef0-28b957618c7e/resourceGroups/NetworkWatcherRG/providers/Microsoft.CognitiveServices/accounts/zalta-project-caldova42-resource/projects/nuvei-caldova-pilot/overview) · [Pilot infrastructure](https://portal.azure.com/#@caldova42017720.onmicrosoft.com/resource/subscriptions/39bb8b03-c43d-4e7b-8ef0-28b957618c7e/resourceGroups/rg-nuvei-caldova-pilot/overview) · [Private review site](https://caldova42017720.sharepoint.com/sites/NuveiCaldovaReview) · [HLD-MSFT plan](../Caldova-HLD-MSFT-Plan.md)

## Verified in Caldova

- CharlotteW deployed to the approved subscription. The existing Sweden Central account hosts the new project `nuvei-caldova-pilot` and supplies GPT-5. The [Foundry read-back](readback.json) verified the two original Copilot harness agents at version 2, the new note reader at version 1 and five version-1 skills. Built-in harness capabilities are disabled.
- **nuvei-caldova** uses delegated Work IQ MCP with an approval requirement and only `retrieve` allowed. The initial [routing test](synthetic-checks.json) stopped at consent. Subsequent exact Word file queries returned one matching file per caller with metadata only.
- **nuvei-caldova-note-reader** uses the same delegated connection. Its only enabled tool is Work IQ `fetch_blob` with approval required for every request. The client checks current access and approves one exact text file.
- **nuvei-caldova-structured** keeps structured questions separate. The first version failed the exact missing-data refusal. [Version 2 passed all three live checks](structured-v2-checks.json). It denied margin, withheld unavailable ARR and used the client callback in [structured.py](structured.py) to read the calculation definition from API Management. The callback requires a client and is not hosted by Foundry. The gateway contains no customer records.
- Work IQ service principal provisioned. The single-tenant `Nuvei Caldova Work IQ Pilot` client requires assignment. Verified two principal-specific delegated grants and two project-scoped Agent Consumer assignments for AishaW and KimR. The OAuth callback matched the project connection. The connection uses a seven-day client secret created 15 December. Rotate or retire it before 22 December 2026. No secrets were copied into this report.
- Graph verified one private group with CharlotteW as the only member and owner. One shared synthetic text note and two private notes in Word and text format have named reader grants. No email invitations were sent. The original text hashes and all named grants were checked. The current per-user results appear below.
- The Free API Center `nuvei-caldova-catalog` returned five design-stage skill records. The [API Management endpoint](https://nuvei-caldova-42017720.azure-api.net/nuvei/policy/renewals) rejected anonymous requests with 401 and returned the expected rules with a scoped subscription key. The Consumption tier provides REST here. [Native REST-to-MCP export requires a supported tier](https://learn.microsoft.com/en-us/azure/api-management/export-rest-mcp-server).
- The project links to dedicated Application Insights and a Log Analytics workspace with 30-day retention and a 0.1 GB daily ingestion cap. The aggregate query returned 123 trace rows, six requests and four dependencies during the run. End-to-end trace correlation and suitability for learning remain unverified.

## Native Fabric pilot

[Workspace](https://app.fabric.microsoft.com/groups/3ec20a36-4a54-4c7a-b7f8-b9faf023d49f/list?ctid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) · [Open NuveiRenewalAgent](https://app.fabric.microsoft.com/groups/3ec20a36-4a54-4c7a-b7f8-b9faf023d49f/aiskills/161ce939-207c-4cba-bebc-f5b0b295967c?ctid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446&experience=fabric-developer)

CharlotteW can now use Fabric. The private workspace uses a dedicated Central US F2 named `nuveicaldova42017720`. The [one-time guard](capacity.py) starts suspension at 16:54:57 UTC on 15 December 2026, with five minutes of headroom. It requires a logged-in, awake Mac and a valid Azure CLI session. Check live state with `.venv/bin/python -m caldova.capacity status`. The guard recorded the pause at 16:55 UTC and Azure subsequently confirmed the F2 is paused.

- The [Lakehouse](onelake-private.json) contains eight verified Delta tables. [SQL results](sql-result.json) matched the native draft agent using owners, accounts, contracts and usage_daily directly. CharlotteW saw Pravora Financial ($114,000, 90 → 52 users) and Beacon Systems ($42,000, 82 → 44), totaling $156,000 exposed ARR. Each series contains 90 days including 83 generated days. These amounts describe synthetic exposure.
- All eight [SQL filter predicates](sql-policy.json) were active on read-back. A repeat SQL check under CharlotteW matched the reference. SQL filters alone do not secure direct OneLake access. No workspace-wide access for sellers. Verify each signed-in identity independently before demonstrating isolation.
- [Eventhouse](eventhouse.json) contains 45 historical metadata records including seven source routes. These are fixtures. No event grants current access.
- CharlotteW is the sole member of `Nuvei Caldova Ontology Authors`, the only group enabled for Ontology Preview. The initial creation attempt returned HTTP 403 before the item type appeared in Fabric. After Fabric exposed the item to CharlotteW, [NuveiBrainPilotOntology](https://app.fabric.microsoft.com/groups/3ec20a36-4a54-4c7a-b7f8-b9faf023d49f/ontologies/bf550136-a9ea-410d-b0b3-1f934c7181e0?ctid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) was created. The [read-back](ontology.json) matched the 25 parts, including eight entities, five relationships, three rules and the Caldova Lakehouse reference. Cross-region settings were left unchanged.

## Native agent run with ontology

The saved draft of NuveiRenewalAgent references the ontology, eight selected entities and four selected Lakehouse tables. In the chat, open **5 steps completed → Generated SQL → Execute SQL** on the administrator review. The two SQL rows match the independent query. Each account lost 38 active users. The generated SQL returned $156,000 combined ARR. Fabric reported high demand before producing the final natural-language answer. The earlier successful prose answer used direct Lakehouse access. The personal question in the original draft withheld figures when it could not establish the caller's portfolio.

The separate private [NuveiPortfolioAgent](https://app.fabric.microsoft.com/groups/3ec20a36-4a54-4c7a-b7f8-b9faf023d49f/aiskills/0d456686-3289-4f47-9678-da91990328d5?ctid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) uses the same ontology, four tables and source-filtered instructions. Standard and Preview runs failed to produce an answer. Fabric reported its peak-load request limit. The draft is back on Standard. Neither agent has been published or shared with the sales managers.

> As of 4 November 2026, which of my EMEA accounts renewing next quarter show declining product usage over the last 90 days, and how much ARR is at risk?

The [delegated client](delegated.py) isolates each pilot user's Azure CLI profile under their own directory in `~/.azure/nuvei-caldova-sessions` and checks the tenant, account and Entra object ID. The provisioner resolves the exact synthetic note IDs. The direct file checks use the seller's token. The initial Foundry request stops at consent or tool approval. Retire the pilot profiles and pending session files after testing. The matched user results are recorded below.

## Remaining live tests and costs

- The [Microsoft 365 spending policy](https://admin.cloud.microsoft/?tenantId=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446#/copilot/costmanagement/configuration) already covered Work IQ API for all users and displayed 540,000 available Capacity Pack credits. No billing edits. This does not change the $50 pilot ceiling or the two principal-specific app grants. Positive retrieval and citation checks passed. Live revocation remains untested.
- Attach authorized structured sources and complete the delegated MCP route. No live SAP, Salesforce, Snowflake or case management source was connected. The portal and external clients still need a common authenticated routing layer.
- [Dreaming and Agent Optimizer](dreaming/README.md) · One Skill Optimization run succeeded on 16 December. The manually corrected candidate passed 6/6 under the original checks. Both seller agents use v5 with skill v2. The [proposal-only nightly schedule](dreaming/NIGHTLY.md) is linked for 17–21 December. Roey must explicitly approve any promotion.
- The $50 pilot ceiling applies across services. See [posted charges and the overlapping Foundry estimate](dreaming/budget-readback.json). Reporting can lag. The scheduled optimizer holds new work once a proposal is pending. Evaluation and promotion remain separate. The project, OAuth connection, telemetry, free catalog and Consumption gateway remain deployed.

## Delegated pilot validation on 15 December 2026

**Baseline site searches.** Both sign-ins succeeded. Direct file visibility differed by portfolio. Site-scoped Work IQ searches returned no documents for either user. The original agent withheld customer names, reasons and review references.

| Caller | Shared review | Pravora files | Beacon files | Work IQ “renewal review” | Work IQ “renewal” |
|---|---|---|---|---|---|
| AishaW | 200 | 200 for both | 404 for both | 0 files | 0 files |
| KimR | 200 | 404 for both | 200 for both | 0 files | 0 files |

The HTTP codes describe Graph item metadata for the original text files and their Word copies. A 404 means the item was unavailable to that caller. The other caller received 200 for that same item. These probes did not verify document downloads.

### Matched Work IQ runs

> From the pilot renewal review notes I can access, which customer needs follow-up, what is the reason, and what is the review reference? Cite each source.

Both users completed separate OAuth flows and invoked version 2 of the same Foundry Copilot harness agent. Each trial used a new conversation and one approved retrieval scoped to the private site's SharePoint files. Each question included a matching search instruction for the respective term. The four results contain no source citations or private reference matches. The earlier AishaW trials are excluded. The [comparison script](compare.py) verifies the stored receipts offline with `.venv/bin/python -m caldova.compare`.

The administrator's drive search found all five pilot files before the matched trials. Delegated Graph checks verified both identities and returned 200 for the drive root and 403 for drive search for each seller. Work IQ itself completed each search without a permission error. The separate Graph error does not establish the cause of empty Work IQ results.

### Verified renewal answers

This earlier client-assisted route remains a comparison point. Use the [hosted renewal review](#hosted-renewal-review) above for the live demonstration.

> From the pilot renewal review notes I can access, which customer needs follow-up, what is the reason, and what is the review reference? Cite each source.

| Signed-in user | Work IQ source | Reason for follow-up | Graph download, own / other |
|---|---|---|---|
| AishaW | [Pravora Financial](https://caldova42017720.sharepoint.com/sites/NuveiCaldovaReview/Shared%20Documents/Renewal-Account-A.txt) | Team onboarding was postponed pending training. | 200 / 404 |
| KimR | [Beacon Systems](https://caldova42017720.sharepoint.com/sites/NuveiCaldovaReview/Shared%20Documents/Renewal-Account-B.txt) | The customer reported a delayed integration rollout. | 200 / 404 |

The earlier client-assisted operator audit records two distinct delegated conversations. Each user asked the same question. The client appended a different file path based on current access. Both Work IQ reads returned HTTP 200. Each reference matched its original synthetic note and appeared only in its own answer. A separate delegated Graph contentStream check matched all 166 and 149 bytes respectively. Both attempts to open the opposite file through Graph returned 404. The client never requested the opposite body through Work IQ.

1. [Source selection](renewal_notes.py) checks the signed-in tenant and user, then probes the two pinned text items with that user's Graph token. Exactly one must be visible. The item ID, site, version, file type, size, URL and hash must match. The reader has no per-user customer mapping.
2. [The client](note_reader.py) checks the Foundry deployment and approves only the authorized path through the [Work IQ tool](https://learn.microsoft.com/en-us/microsoft-365-copilot/extensibility/work-iq/mcp/tool-reference). It validates the returned conversation, approval ID, file metadata and body. It checks access again before rendering.
3. Foundry returns “Source retrieved.” The client decodes the Work IQ bytes and formats the customer, reason, exact reference and source link. It accepts only the pilot note format. The trusted operator can inspect each local answer in its own session folder. Both folders are under the same macOS operator account. Do not distribute those folders or use them as a multi-user service.

The original site-wide search result remains unexplained. This path handles the two registered notes. It requires the pilot client and does not provide automatic discovery in the Foundry playground. No tenant-wide grant, site membership, Azure role or file permission was added for this fix. The two app grants, site membership, file grants and project roles were rechecked.

### Operator replay

The saved run is named `blob`. Read the report above to present it without spending. Run the offline checks with `.venv/bin/python -m unittest caldova.test_note_reader`. Live runs consume pilot credits. Use a fresh numeric run ID, current separate delegated sessions and the local pilot registry. From the repository root, run each user separately.

```sh
.venv/bin/python -m caldova.note_reader ask AishaW run-1
.venv/bin/python -m caldova.note_reader ask KimR run-1
.venv/bin/python -m caldova.check_reader run-1
```

If Foundry asks for reauthentication, complete the pending connection for the indicated user before running `.venv/bin/python -m caldova.note_reader finish AishaW run-1` or its KimR equivalent. Keep sign-in links private. The [audit](check_reader.py) requires both completed answers and checks the original references separately from answer generation. Live revocation, broader discovery and native Fabric per-user ARR remain separate tests.
