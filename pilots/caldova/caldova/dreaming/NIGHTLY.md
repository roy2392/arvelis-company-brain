# Nightly Dreaming in Caldova

**Enabled on 16 December 2026.** [Verified schedule and cloud readiness check](schedule-readback.json). The completed read-only job found six eligible traces and a conservative combined usage figure of $4.12. It did not submit an optimization.

## First requested run on 16 December

[Foundry result and proposed changes](https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-caldova-pilot/build/agents/nuvei-synthetic-renewal-lab-reference/optimization/opt_acba3325751f40fca343fb315816d5bd?tid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) · **Succeeded in 4m 17s. No changes proposed.**

The one-time Azure Automation job `309a1df0-cbab-4ae4-977e-3bbbd0b21985` reserved the six approved traces. Foundry rejected the managed identity during dependency validation with HTTP 403. After confirming no job was created, CharlotteW's existing session submitted the same batch once under the same reservation and spending checks. The unattended path still needs verification. The scheduler lacks [skill read and version creation permissions](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/optimize-skills-from-traces). No privileges were added.

Foundry confirmed the exact six synthetic trace IDs and reported four learnings. Two traces were excluded from learning because the evidence could not be verified. No human annotations or evaluation scores were available. No skill version was generated, validated or published. The optimizer used 58,096 tokens. The post-run check combined $1.83 in reported group charges with a potentially overlapping $2.57 model estimate. Billing can lag.

The lab still pins skill v3. Both seller agents remain at v5 with skill v2. Fabric stayed paused. The nightly schedule has one binding and the reservation remains held. Future checks will see this completed job and stop before submission. The reservation and job history both gate submissions. A new run requires separate review of those controls. Any future promotion still needs Roey's explicit approval.

## Operating window

[Azure Automation](https://portal.azure.com/#@caldova42017720.onmicrosoft.com/resource/subscriptions/39bb8b03-c43d-4e7b-8ef0-28b957618c7e/resourceGroups/rg-nuvei-caldova-pilot/providers/Microsoft.Automation/automationAccounts/nuvei-dreaming/overview) runs `Review-NuveiRenewals` in Sweden Central. The daily schedule `Nuvei-Nightly-Review` is limited to 17–21 December 2026 at 00:15 UTC, 02:15 in Israel. The pilot window ends before the delegated connections expire. Check the schedule binding and the latest job output before relying on any execution.

## What gets processed

1. Check the Caldova lab project for a previous job. An unfinished, failed or unreviewed job holds further submissions. The first historical experiment is explicitly excluded.
2. Read current-month costs for both pilot resource groups and estimated model usage on the Foundry account since 13 December. Require USD charges, a complete response and an available usage reading. These sources overlap and can lag. This schedule never crosses a billing month.
3. Query the pilot telemetry with KQL. Join the corrected agent's request and dependency spans. Match the six exact approved synthetic prompts by hash, select one trace per prompt and ignore other inputs. The query returns IDs, timestamps and hashes. No seller projects, seller transcripts, delegated Work IQ reads or Fabric resumes are part of this job.
4. If there is eligible activity, reserve the submission before calling [Foundry Skill Optimization](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/optimize-skills-from-traces). Use up to six distinct traces from the previous UTC day with any matching feedback, the lab agent version 1 and pinned lab skill version 3. Use a 48-hour lookup limit for those selected IDs. Never retry an uncertain submission automatically.
5. Stop at a proposed lab skill version. A job ID goes to Azure Automation output. Inspect the run on the [lab agent](https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-caldova-pilot/build/agents/nuvei-synthetic-renewal-lab-reference/build?tid=f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446) under **Optimize**. The next night checks the hold. No skill is pinned to a serving agent automatically.

## Budget and review

The $50 limit covers the whole pilot. The admission check adds both overlapping readings, sets aside $15 for other activity and $12 for the planned job, and blocks if their sum exceeds $50. It independently stops at $15 of estimated account model usage. It requests cancellation after 12 minutes or loss of monitoring. The threshold is conservative. There is no guaranteed Azure spending cap, and delayed usage or a failed cancellation can still affect billing. See [Foundry cost and usage limitations](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/agent-optimizer-costs).

The runbook has no seller data-plane role or ability to edit agent definitions. The write allowlist contains only submitting the fixed lab request and cancelling a matching lab job. The service can save candidate skill versions in the lab. It cannot make a release decision. Review is manual. Roey must explicitly approve the exact candidate and target projects before any release. Neither an optimizer score nor a completed job is approval.

For review, keep the job ID, before/after skill diff, validation checks, token usage and six-case results. Include the missing-reference denial and the original one-reference citation requirement. Review the delegated access boundaries, rollback target and any ontology proposal separately. Keep the current seller agent v5 and skill v2 pinned until approval. The nightly path has no PR merge, approval inference, access policy change, or promotion step.

To pause, disable the schedule in Azure Automation. Check Foundry separately for an already running optimization. Verify any timeout by job ID before considering a retry. Leave the reservation intact while a decision is pending.
