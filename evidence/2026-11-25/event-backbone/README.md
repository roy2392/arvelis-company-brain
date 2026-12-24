# Event backbone: live keyless delivery verified

On 2026-11-25, the 30 synthetic events previously sent to Azure Event Hubs
were replayed through `ArvelisBrainEventBackbone` into
`ArvelisBrainEvents.BrainEvents`. Authenticated KQL queries confirmed delivery.

## Working configuration

- Namespace: `ehns-arvelis-brain-0a1c`; hub: `brain-events`.
- Source: `BrainEventHub`, type **AzureEventHubExtended**.
- Authentication: the existing Fabric **workspace identity** connection
  `48cb4e0f-08e5-4caf-840c-afc6bb14fade`, with Data Receiver on the hub.
- Consumer group: `fabric-eventstream`; initial start position: `Earliest`.
- Existing `BrainIntake` custom endpoint remains connected to the default stream.
- Destination remains `BrainEventsDest`, Eventhouse ProcessedIngestion.
- Eventstream retention remains 7 days and throughput remains Low.
- Namespace read-back confirmed `disableLocalAuth: true` and provisioning Succeeded.
  The working path uses no SAS key. No Basic connection was successfully created.

The earlier workspace-identity rejection applied to the Basic `AzureEventHub`
source. The **Extended** source supports workspace identity, as documented in
[Microsoft's connector guide](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/event-streams/add-source-azure-event-hubs?pivots=extended-features).
No manual password entry is needed for this configuration.

## Evidence

| Simulated source | Landed rows |
|---|---:|
| Azure Monitor | 2 |
| Confluence | 7 |
| Dynamics 365 | 6 |
| GitHub | 4 |
| Jira | 6 |
| SharePoint | 5 |
| **Total** | **30** |

KQL returned 30 distinct event IDs, all 30 marked `payload.simulation = true`,
zero missing ACL values and zero missing payload values. Both sources, the
default stream and the destination reported Running.

- [verification.json](verification.json): exact queries, results and verification time.
- [topology.json](topology.json): authenticated runtime topology read-back.
- [Deployable topology](../../../fabric/eventstreams/brain_event_backbone.json):
  synchronized with the live definition, with platform node IDs omitted.

These results verify the live ingestion path using synthetic events. They do
not establish that live GitHub, Jira, Confluence, SharePoint, Dynamics 365 or
Azure Monitor producers are connected, nor that ACL enforcement is implemented.

During troubleshooting, attempts to enable SAS authentication did not produce
an observed enabled state; the original disabled setting was explicitly
reasserted and verified before completion. The pre-existing `fabric-listen`
policy remains unused. Its keys are not present in these artifacts.

## Fresh Custom Endpoint replay check

`fresh-custom-endpoint-check.json` records a new check at 12:36 UTC: three synthetic
events (new version, older version, replay of new version) were sent through
`BrainIntake`. Raw storage contained all three, two distinct event IDs, and
`BrainEntityLatest()` returned one row with the newest version. Send start to
successful query read-back was 12.703 seconds, including connection setup and
query latency. This is an observed single-run upper bound, not a production SLA.

`scripts/verify_brain_event_transport.py` reproduces this using runtime-discovered
IDs and in-memory connection retrieval. No connection string is stored in evidence.
The caller was an operator; this is not a real consumer-identity access test.
