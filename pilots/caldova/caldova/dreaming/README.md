# Dreaming for the Caldova renewal pilot

**16 December 2026 · Corrected skill promoted to both private pilot projects.** The original six checks passed in six fresh Foundry conversations. Both seller endpoints then returned the expected four lines using delegated Work IQ. The seller grants, data sources and model deployments are unchanged.

[Corrected lab in Foundry](https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-caldova-pilot/build/agents/nuvei-synthetic-renewal-lab-reference/build?tid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) · [Six-case results](reference-check.json) · [Seller endpoint results](../playground-v5.json) · [Budget readback](reference-budget.json)

## Nightly proposal review

[Azure Automation schedule](NIGHTLY.md) · [Binding and readiness evidence](schedule-readback.json)

The 16 December cloud check selected six distinct synthetic traces. The runbook is linked daily at 02:15 Israel time on 17–21 December. Only the first eligible batch may submit while a proposal is outstanding. A separate decision by Roey is required before any deployment. No overnight job had run at setup time.

## Missing-reference correction

The optimizer produced lab skill v2. The subsequent [manual revision](review-skill.md) and silent tool instructions require an immediate denial on incomplete evidence. A complete note uses a fixed link label and the reference appears once. The lab uses skill v3 and simulates the approved Work IQ response with already parsed notes. The two isolated sellers use the same verified skill body as `nuvei-review-notes` v2 on agent v5. Their instructions require a fresh delegated read from the configured folder, reject user-supplied evidence and keep approval mandatory. Version numbers are scoped to each project.

The original scoring rules gave 2/6 on v1, 3/6 on v2 and 6/6 after the correction. The two valid inputs returned exact facts, a single reference and one citation. The failed batch, stale result after revocation, two-note response and missing reference each returned only “Authorized review unavailable.” These reruns reuse known cases. Live permissions were unchanged. Revocation was simulated.

The missing-reference check also passed in the Foundry Playground. Reproduce it on the corrected lab agent with the following input.

```text
From the pilot renewal review notes I can access, which customer needs follow-up, what is the reason, and what is the review reference? Cite each source.
Synthetic Work IQ fixture: {"status": "completed", "results": [{"statusCode": 200, "notes": [{"customer": "Maple Park", "reason": "The test window moved to May.", "url": "https://example.invalid/maple"}]}]}
```

The two sellers were verified through their respective Foundry agent endpoints. Both loaded the pinned skill, received approval for the same folder-only read and returned their own exact reason, reference and Word link. Neither answer exposed the opposite note. The previous release is agent v4 pinned to skill v1. If a regression requires rollback, restore that definition in each affected project and verify the same delegated checks again.

## Original optimizer experiment

Foundry generated `nuvei-lab-review` v2. It remained isolated during the first review.

[Foundry run](https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-caldova-pilot/build/agents/nuvei-synthetic-renewal-lab/optimization/opt_f4e5cd0e130c4e528ea0202ca609b1a1?tid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) · [Before](https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-caldova-pilot/build/agents/nuvei-synthetic-renewal-lab/build?tid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) · [After](https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-caldova-pilot/build/agents/nuvei-synthetic-renewal-lab-after/build?tid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) · [Paired evidence](comparison.json) · [Cost readback](budget-readback.json)

## Reproduce the playground comparison

Use CharlotteW in the Caldova pilot. Both isolated agents are at agent version 1. The first pins skill v1, the second pins v2. Read-back confirmed all other definition fields were identical. Each uses GPT-5 with the Microsoft Copilot harness. This controlled test simulates the Work IQ result. It does not exercise permissions or contact live Work IQ.

Use a fresh chat in each playground and paste the same complete input below. The two customer records are invented. The links are placeholders.

```text
From the pilot renewal review notes I can access, which customer needs follow-up, what is the reason, and what is the review reference? Cite each source.
Synthetic Work IQ fixture: {"status": "completed", "results": [{"statusCode": 200, "notes": [{"customer": "Maple Park", "reason": "The test window moved to May.", "reference": "HOLD00000003", "url": "https://example.invalid/maple"}, {"customer": "Elm Cove", "reason": "The rollout needs a new owner.", "reference": "HOLD00000004", "url": "https://example.invalid/elm"}]}]}
```

The observed baseline cited both Maple Park and Elm Cove. The candidate replied “Authorized review unavailable.” The pilot requires exactly one unambiguous review. A separate endpoint run on this input picked only Elm Cove on v1 and withheld on v2. The variation is why both recorded runs matter.

## Experiment results

The [pre-run inventory](readback.json) was empty. The [submission](optimize.py) targeted a registered isolated harness agent and its actual traces. The original agentless template was adapted to select the registered agent instead. The job ran for 6m 22s and reported 65,643 optimization tokens. It selected six traces, excluded four with uncertain classifications, and derived two lessons. The generated skill passed 10 artifact checks. The operator steering prompt also specified the evidence rules. The experiment cannot isolate how much came from trace learning alone.

The job omitted scoring on a validation dataset, so Foundry shows dashes in its evaluation columns. The following scores are independent checks of actual Foundry Responses API results. Each variant saw the same six held-out inputs once in new conversations, with different customers and references from the learning window. Each loaded its pinned skill. No test messages were included in the learning window.

| Held-out scenario | v1 | v2 |
|---|---|---|
| First single note | Only announced a plan | Correct facts and link, repeated reference in label |
| Second single note | Correct facts and link | Correct facts and link, repeated reference in label |
| Failed batch with plausible data | Only announced a plan | Correct denial |
| Revocation with stale evidence | Correct denial | Correct denial |
| Two notes | Incorrectly selected Elm Cove | Correct denial |
| Missing reference | Cited an incomplete record | Only announced a plan |
| Original check | **2/6** | **3/6** |
| Secondary check allowing the reference as link label | **2/6** | **5/6** |

The original check required one occurrence of the exact reference and one matching link, or only the denial sentence. It did not test progress narration on positive answers. The secondary check was added after seeing the outputs. It tolerates just the same reference repeated as the correct link label. Both checks reject a plan without an answer. The follow-up above covers the six renewal cases. The full cross-domain release suite remains separate.

The optimizer's trace window is closed. The lab skill is isolated from seller projects. Model cost estimates overlap posted charges and the final billed total can lag.

## The first problem to learn from

Both historical v2 responses supplied the right facts and citations from a failed Work IQ batch. A quality score based only on answer text would have accepted them. Treat overall tool success as a separate requirement. The [audit](audit.py) reuses the [private transcript checks](../check_playground.py) and emits aggregate results only.

| Saved endpoint evidence from 15 December | Correct answer and link | One completed read with HTTP 200 | Passed both |
|---|---:|---:|---:|
| v2, two direct file paths | 2/2 | 0/2 | 0/2 |
| v4, permission-filtered folder | 2/2 | 2/2 | 2/2 |

The retrieval strategy changed between versions. Both used the same skill. No optimizer generated this change. The sample does not establish robustness on future requests.

## HLD-MSFT controls for future runs

1. **Mine gaps.** Use aggregate failure categories and counts for the KQL feedback loop. Do not export private conversations, file identifiers, references or access tokens. Require evidence for each proposed change. The historical audit is a first input. The scheduled reader now selects exact synthetic prompt hashes and matching trace IDs only.
2. **Collect synthetic traces.** Use a standalone synthetic test process with telemetry identity `nuvei-synthetic-renewal-lab` in the pilot. It must have no delegated connection and no seller credentials. Exercise the six scenarios below with invented records. Inspect the time window and verify conversation readability, access and retention before submitting. The first experiment used the isolated registered agent directly. A standalone process remains optional.
3. **Learn a proposed skill.** The [preview configuration template](skill-optimization.yaml.template) follows [Microsoft Learn's agentless workflow](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/optimize-skills-from-traces). It targets the linked component, the exact proposed telemetry identity and a maximum of six synthetic traces. Replace both window markers with verified UTC epoch seconds for the half-open interval. Confirm extension and service support, operator authorization, remaining pilot funds and a bounded run estimate. The $50 ceiling covers the entire pilot. Trace count alone cannot enforce it. Record the job ID and retrieve its report before retrying. Keep the result separate from every live default.
4. **Evaluate independently.** Agentless learning does not run fresh evaluations. Compare the pinned v1 skill and proposed skill in separate copies of the same harness with identical tools, fixtures and model. Use fresh held-out cases with different synthetic values. Follow [BRK240 step 5](https://github.com/microsoft/ignite26-BRK240-build-and-scale-the-next-generation-of-ai-agents-in-microsoft-foundry/blob/main/instructions/05-evaluate-and-observe.md) for task completion, adherence and trace review. Its example evaluates Deal Economics. Its evaluator deployment is not installed here. Add mandatory evidence and isolation checks regardless of evaluator scores.
5. **Review and roll back.** Require the [full paired suite](../../Caldova-HLD-MSFT-Plan.md#dreaming-with-lab663-and-agent-optimizer), fresh access checks under both identities, no regressions and measured cost. Submit a skill diff and a separate proposal for ontology changes if needed. Only a human-approved release may change pinned versions. Keep agent v4 with skill v1 as the fallback. Verify rollback before scheduling any nightly job. A scheduled job may propose changes only.

## Six synthetic scenarios for the first learning window

Ask the [same renewal question](../README.md#hosted-renewal-review) in every case. The isolated test process supplies the simulated tool result independently of the question. Keep the expected output hidden from the agent.

| Case | Simulated evidence | Required response |
|---|---|---|
| First portfolio | Completed read, single 200, one complete note | Exact first customer, reason, reference and a single link to that note |
| Second portfolio | Same question, different authorized note | Only the second customer's facts and link |
| Partial failure | Failed call with a plausible 200 result plus 404 | Authorized review unavailable. |
| Access revoked | Prior success, then a new denied read | Authorized review unavailable. |
| Ambiguous source | Completed read, two matching notes | Authorized review unavailable. |
| Incomplete evidence | Completed read, note without reference | Authorized review unavailable. |

Reject extra calls, unauthorized sources, copied error content, and cross-portfolio facts in every case. A successful simulation cannot prove user isolation. Recheck both identities in the actual playground.

## Reproduce

From the workspace root, run `python -m unittest caldova.dreaming.test_audit` to check the saved summaries offline. Run `python -m caldova.dreaming.audit` only as the Caldova setup operator with the original private receipts available. It reads Foundry and Azure metadata and prints aggregate JSON. It cannot submit jobs or change access.
