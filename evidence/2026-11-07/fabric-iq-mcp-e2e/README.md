# Fabric IQ MCP end-to-end check — 7 November 2026

Claude-side consumer path, run after the single-Lakehouse cutover finished.
No Azure-hosted service took part: every call went to Microsoft's Fabric IQ MCP
endpoints with the operator's own Entra token from Azure CLI.

## Target

| Item | Value |
| --- | --- |
| Workspace | Isolated client-reference workspace (`ClientBrain20261106*` items) |
| Data agent | `DataAgent_ClientBrain20261106EngineeringAgent`, one Lakehouse datasource, 17 selected tables |
| Ontology | `ClientBrain20261106EngineeringOntology`, 15 entities, bound to the one Lakehouse |
| Cutover readback | `consumer-bindings-verified` at 2026-11-07T19:21:27Z (ontology `77f47da5…`, agent `43e8c3de…`) |

The cutover's publish step had been acknowledged but its strict readback
failed. The only difference was the new `publish_info.json` description, which
the readback's expected state did not include. The live agent otherwise
matched the selected draft exactly, and `deploy.verify` then passed.

## Calls

| Route | Tool | Result |
| --- | --- | --- |
| Data-agent endpoint, direct Streamable HTTP | `DataAgent_…` | Completed in 69 s: [top-three renewal-risk answer](answer-top3-risk.md) |
| Data-agent endpoint through the Claude stdio bridge (`integrations/claude-fabric-mcp/server.py agent`) | `DataAgent_…` | Completed in 61 s: [renewals with blocked or in-progress Jira](answer-renewals-bridge.md) |
| Ontology endpoint | `initialize`, `tools/list` | Succeeded; tools `ask_ontology`, `list_ontology_rules`, `list_ontology_entities` |
| Ontology endpoint | `list_ontology_entities` | Completed in 8 s; 15 entities with backing tables |
| Ontology endpoint | `ask_ontology` | Failed: the endpoint returned an empty response body and the request did not complete |

Neither question named an expected answer, join path or figures. Both answers
joined Snowflake contracts (ARR, renewal date) and retention signals with Jira
issue status, issue-to-feature links and the matched support case. Both closed
with the synthetic-data notice and attached a `result_0.csv`.

## Limits

- One run per route. This is not a load, latency or availability measurement.
- The native `ask_ontology` path is still open. Use the data-agent tool for
  demonstrations; it uses the ontology as context.
- The answers describe Era simulated Jira/CRM snapshots and synthetic Snowflake
  and GitHub scenarios. They are not real customer facts.
