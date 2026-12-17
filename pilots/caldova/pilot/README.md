# Two simulated portfolios in Arvelis

Open [Portfolio-Comparison.html](../Portfolio-Comparison.html) to compare saved results. Select any of the seven renewing accounts to inspect daily counts and contract IDs. **Inspect routing** shows the business terms, intended sources and actual pilot fields.

## What ran

On 14 December 2026 the operator used the [Arvelis Company Brain workspace](https://app.fabric.microsoft.com/groups/e8c45168-db2c-4a66-abd3-1f30d20dd138/list) in West US. All data is synthetic. The operator used existing credentials. No new users, grants or scheduled jobs were created.

| Layer | State |
|---|---|
| NuveiBrainPilotData | New Lakehouse with eight dbo Delta tables. Version 0 is pinned by 16 file digests. Each uploaded file was fetched again and compared byte for byte. |
| NuveiBrainPilot | New database under ArvelisBrainEventhouse. PilotMetadata stores 45 test events. PilotLookupSimulated filters the latest nonconflicting version and enforces the dated simulation scope. |
| NuveiBrainPilotOntology | Created and read back as Generation 2. All 25 reviewed TMDL parts matched after normalizing whitespace and rule tag order. Fabric added the platform metadata. The binding set covers eight tables, five relationships and three rules. |
| Request path | A local MCP client calls a separate stdio server per simulated owner. The server queries Fabric KQL, validates the current Fabric IQ definition, reads five pinned OneLake tables, checks the source catalog and account scope, computes the result and repeats the scope check. |
| External sources | Salesforce, SAP and Snowflake are proposed routing destinations. No customer API or live CRM, ERP or warehouse was queried. There is no continuous Eventstream feed for this pilot. |

No change was observed in the original engineering ontology definition. The SHA-256 of its sorted path and payload pairs was c22b418dbaf912ea1ae50b45dfd05ffd38949b86ab034edc2b494d92c9e84c44 before and after creation of the new ontology.

## Ontology verification

The [item receipt](evidence/item.json), [read-back definition](evidence/ontology.json) and [verified bindings](evidence/bindings.json) document the deployment. The live request checks all parts of the current model against the reviewed definition before loading sales data. If the definition changes or cannot be read, the calculation withholds the answer. The offline replay performs the same check against the captured definition.

The resolver uses OwnedBy to match the simulated sales owner. ContractForCustomer and HealthForCustomer join renewal values to usage by AccountId. SourceRoute records the intended destination for each business term. These are application-side joins over OneLake. Fabric also created a managed graph model, Eventhouse and KQL database. The graph job history returned no runs, and this demo does not rely on graph materialization.

## Evidence

| Scenario | Eligible EMEA accounts | Q1 renewals | Declining account | First and last users | Associated ARR |
|---|---:|---:|---|---|---:|
| Maya | 10 | 4 | Pravora Financial | 90 → 52 | $114,000 |
| Noam | 10 | 3 | Beacon Systems | 82 → 44 | $42,000 |
| Unknown | 0 | Withheld | Withheld | Withheld | Withheld |

Use 4 November 2026 as the snapshot date. The comparison covers 7 August through 4 November inclusive. Each series contains 83 simulated days and the original seven days. A decrease is a lower endpoint, with all 90 dates required. It does not measure churn. Three original Q1 renewals are outside the simulated EMEA region. The original [seven-day demo](../Renewal-Risk.html) remains available.

The pilot stores 2,250 usage rows, 25 accounts, 25 contracts, two owners, 25 opportunities, 13 bookings, two regional targets and seven routes. The sales examples beyond renewal are fixtures for future testing. No revenue or booking is a real customer result.

See [KQL checks](evidence/index.json), [MCP checks](evidence/mcp.json), [file digests](evidence/checksums.json), [Maya](evidence/answer-A.json) and [Noam](evidence/answer-B.json). Direct KQL lookup returned zero records for an unknown persona. The MCP tool rejects that persona locally before reading files. Probes cover revocation, partial records, deletes, unresolved access, expiry, conflicting versions and late delivery. Evaluation time is fixed at the snapshot date.

## Security boundary

The operator has workspace admin access and reads complete synthetic table files before application filtering. Persona selection is a simulation. The KQL function accepts an explicit test key. The replay contains both portfolios and the tables inherit workspace access. Do not use this design as a permission boundary for real data. No two-person Entra test, source-side isolation, Fabric graph refresh or published-agent result has been verified. Require delegated user reads, non-admin tests, revocation and independent source reconciliation before changing that status.

## Reproduction

Run from the package root. The static replay and unit tests need only Python 3.10+.

```sh
python3 -m unittest -v
python3 -m pilot.answer --persona A
python3 -m pilot.answer --persona B
python3 -m pilot.replay
```

For authenticated reads use an environment with Azure CLI signed in to the Arvelis subscription and dependencies in pilot/requirements.txt. The live check reads the frozen pilot version, compares it to the recorded file hashes, and does not change Fabric. It writes a local evidence file. The MCP server exposes a single read-only tool, my_emea_renewals. The persona is fixed when starting each process.

```sh
python3 -m pilot.semantic
python3 -m pilot.answer --persona A --live
python3 -m pilot.check_mcp --live
python3 -m pilot.mcp_server --persona B --live
```

Run `python3 -m pilot.refresh_evidence` to re-read both answers and update their local evidence after comparison with the fixed cohort. Rebuild the page with `python3 -m pilot.replay`.

Run node pilot/check_ui.cjs with Playwright and Chromium for the offline UI checks. The optional CHROME environment variable selects a local browser binary. The deployment inputs in fabric.py, index.kql and create.json are for review. Replaying ingestion appends events. Do not use those files for a read-only check.
