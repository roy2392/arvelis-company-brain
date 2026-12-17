# Stage 6 · Foundry orchestration pilot

Open [Foundry-Pilot.html](../Foundry-Pilot.html) to replay the two simulated users and inspect the two gateway denials. All data is synthetic. The replay embeds both profiles.

## Deployment and live read-back

On 14 December 2026 the operator created **nuvei-brain-pilot-s6**, version 1, in [companybrain-dev-ne-rg](https://portal.azure.com/#@6727d7bc-8242-4a79-84c9-3822e01d2d4b/resource/subscriptions/0a1c7016-102c-4d54-a8e6-f07bee047531/resourceGroups/companybrain-dev-ne-rg/overview). The Foundry account is ai-companybraindev-uhofmg2xrr7qm and the project is company-brain-companybrain-dev in Sweden Central. The agent uses the existing GPT-5.2 deployment. The [definition returned by Foundry](agent.json) confirms the Copilot preview harness, one client function and disabled filesystem read, filesystem write, shell, web and subagents. No existing agent, role, model deployment or Fabric item was changed.

The Python reference client used the agent-scoped Responses endpoint. It created two distinct stored conversations and made six model requests. The [independent read-back](verification.json) matched each stored question, selected skill, function call ID, function output, final answer, references and agent version. Conversation and call identifiers are excluded from the archive. The synthetic conversations remain in Foundry. The agent requires the local function handler to answer. Opening a portal chat alone cannot reach the local gateway.

| Turn | Evidence |
|---|---|
| Maya, renewal | Pravora Financial, $114,000 ARR. Contract and two usage keys verified. |
| Maya, same conversation | Freshly authorized read confirmed 90 to 52 active users across 7 August to 4 November 2026. The first 83 days are generated. |
| Noam, separate conversation | Beacon Systems, $42,000 ARR. Different contract and usage keys verified. |
| Maya, partner margin | Direct gateway control denied before source access. |
| Noam, regional bookings | Direct gateway control denied before source access. |

The model selected the renewal skill and reproduced the client's approved answer. The client calculated the facts and required exact citations. The model did not calculate ARR. Both denials ran directly against the gateway without spending additional model calls.

The fifth response included an interim assistant message before the function call. The initial parser stopped. The recovery routine verified the existing conversation's question, agent, version and call, discarded the interim message and used the sixth request for the answer. The current parser accepts interim assistant messages without displaying them. It still rejects multiple calls, unknown tools and argument overrides. The trace includes the stopped attempt and a separate recovery trace.

## Execution and evidence boundaries

1. The local reference client sets the test persona, selects a fixed question and binds its conversation. The agent selects a domain. Only a single function call with a skill name is eligible for execution.
2. The client validates the [local manifest](skills.json) against its SHA-256 pin, expected intent and version. The four entries are application policies. No Foundry-native skill or API Center registration was created. Business owners in the manifest describe proposed responsibilities.
3. The client checks ontology terms against the reviewed snapshot. On each allowed renewal call the gateway checks the current Fabric IQ definition, KQL scope, pinned OneLake files and scope again.
4. The gateway runs on ephemeral loopback HTTP. The operator identity reads the synthetic Fabric pilot. Simulated authorization is enforced by the application. No caller token or direct source endpoint is passed to the model.
5. The client requires an exact match against the synthetic baseline, composes a cited statement, submits that statement as the function output and checks the final text. This deliberately rejects data drift. It cannot be used for changing production accounts without a replacement evidence policy.

The [results](results.json) record 19,759 input and 389 output tokens. Usage is billable. No dollar estimate or pricing assumption was used. These six requests do not establish latency or cost service levels. The [OpenTelemetry spans](traces.json) cover client decisions, gateway calls, grouped renewal reads, denials and validation. They omit prompts, tokens, records and conversation IDs. Reported API durations and gateway durations are separate. A recovered request span excludes the earlier planning work. The audit comparison is against local gateway receipts, with no independent source-side audit.

## Remaining work in [Epic 6](https://github.com/roy2392/arvelis-company-brain/issues/19)

- [#37](https://github.com/roy2392/arvelis-company-brain/issues/37) covers the client boundary. The Python client worked. Microsoft 365 Copilot, Claude, ChatGPT and a native Codex connection were not tested. The gateway still needs a hosted authenticated endpoint, real user delegation, and non-admin isolation tests. No APIM deployment or real Work IQ content access was attempted.
- [#38](https://github.com/roy2392/arvelis-company-brain/issues/38) covers skill governance. Live model selection was verified for renewal risk only. Regional sales and slippage have synthetic contracts. Partner performance is denial-only. GitHub publication, API Center discovery and production tenant/session management remain pending.
- [#39](https://github.com/roy2392/arvelis-company-brain/issues/39) covers observability. Traces were exported locally. Azure Monitor ingestion, reader permissions, retention, deletion, source-level timing and comparative load tests remain pending.

See Microsoft Learn for [Copilot harness configuration](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness), [supported regions and limits](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions#microsoft-copilot-harness-preview) and [function calling](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/function-calling). The project uses the v1 REST route and MicrosoftCopilot preview feature header.

## Reproduce locally

Run from the archive root on macOS or Linux with Python 3.12 and stage6/requirements.txt. Browser checks require Playwright and Chromium. CHROME may specify the executable path.

```sh
python3 -m unittest -q
python3 -m stage6.run
python3 -m stage6.replay
node stage6/check_ui.cjs
```

The default run uses the local MCP gateway and fixtures. The replay builds the page from live receipts. With the approved Azure CLI account, `python3 -m stage6.run --live` performs read-only Fabric checks with deterministic skill selections. It makes no model calls. The local SDK emitted a Pydantic lifespan annotation warning during tests, with successful startup and shutdown.

The completed Foundry test exhausted its six-request budget. The local run ledger stays under .venv and is deliberately excluded from distribution. Do not use a fresh copy to restart a billed run without a new budget. The deployment module is a create operation. Stage 6 verify needs the original local conversation ledger to perform an authenticated read-back. The archive includes the saved verification receipt.
