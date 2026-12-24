# Company Brain source relay

Python 3.12 Azure Functions v2 adapters for the shared `brain-event/v1` envelope.
This implementation covers GitHub, Jira, Confluence, SharePoint, Dataverse and
Azure Monitor. Adapter code and passing tests do **not** establish a connected
source. See [the issue delivery status](../../docs/event-backbone-issue-status.md)
for deployed components, evidence and remaining acceptance work.

## Contract and access

Events carry source/type/key, authoritative timestamp, operation, title, actor,
ACL and payload. `payload.event_id` is deterministic for source deliveries;
transport is at least once. `payload.simulation=false` identifies actual source
adapter output. The separate demo simulator must retain its synthetic flag.
Bodies are bounded to 900 KB; document bytes travel separately to OneLake.

`SOURCE_ACL_MAP` is a JSON object keyed by source and exact source entity, for
example `{"github":{"owner/repo":{"users":["<Entra-object-id>"]}}}`.
The adapter validates UUIDs and emits `resolved=false` for absent mappings.
Confluence always remains unresolved until an authoritative current-restriction
resolver is implemented; a later page edit cannot restore cached static grants.
Friendly labels and source role names never become permissions. Mapping a
principal requires source permission verification; it is not permission discovery.
The KQL policy must also approve any mapped groups. Keep source polling disabled
until permissions, hydration and destination access are verified.
The registered SharePoint timer refuses activation even if its enable flag is
changed: its destination access enforcement is unfinished.

Latest-state, revocation and partial-update behavior is documented in
[backbone-state-and-governance.md](../../docs/backbone-state-and-governance.md).
KQL row-level security does not protect exported OneLake bytes.

## Local checks

```bash
python3.12 -m venv .local/event-relay-venv
.local/event-relay-venv/bin/pip install -r integrations/event-relay/requirements.txt
.local/event-relay-venv/bin/python -m unittest discover -s tests -p test_event_relay.py -v
.local/event-relay-venv/bin/python -m unittest discover -s integrations/event-relay/tests -v
az bicep build --file infra/event-relay/main.bicep --outfile .local/event-relay-template.json
```

The GitHub test uses the official HMAC test vector. Runtime tests cover signature
rejection, source scoping, transport failure, notification batches, permission
invalidation, unsafe redirects and file paths. Tests use mocks for cloud I/O.

## Infrastructure and deployment

`infra/event-relay/main.bicep` provisions Flex Consumption (512 MB, no always-ready
instances), a dedicated managed identity, Storage, Key Vault, monitoring and
private connectivity. Storage public access/shared keys and vault public access
are disabled. The identity has Event Hubs Data Sender on the selected hub,
Blob Data Owner and Queue Data Contributor on its own storage, and Secrets User
on its own vault. Source credentials are read from Key Vault, never app settings.

The network module expects an existing blob private DNS zone in the resource
group, creates queue/vault zones, and links a dedicated VNet. Check address space
overlap before reusing the default `10.114.0.0/16`. Inspect an incremental what-if
before deployment. Preserve source settings in the `sourceSettings` parameter on
every deployment; app settings are replaced by the template.

Create a ZIP with `host.json`, `requirements.txt` and the top-level Python files
at its root, then deploy using `az functionapp deployment source config-zip` with
`--build-remote true`. No credentials or local state belong in the ZIP. Verify
`GET /api/health`, function indexing, a rejected unsigned webhook, then a real
source delivery and KQL read-back. A successful ARM deployment alone is insufficient.

The initial package upload returned `BlobUploadFailedException` with Storage 403.
After private connectivity, role/DNS read-back and a restart of the new Function,
the next upload succeeded. The health route returns 200 and all nine functions
are indexed. Storage and Key Vault public access remain disabled. Storage access
diagnostics are enabled for future investigation. Source delivery still requires
its own end-to-end evidence; health alone does not prove ingestion.

## Source setup

| Source | Configuration and credentials | Acceptance still required |
| --- | --- | --- |
| GitHub | `GITHUB_REPOSITORIES`; `github-webhook-secret` in Key Vault; push, pull_request, issues webhook | Signed real PR delivery through the deployed Function to KQL/latest state; replay/redelivery |
| Jira | `JIRA_PROJECT_KEY`; `ERA_POLLING_ENABLED=true`; `ERA_CLIENT_ID` + `ERA_CLIENT_SECRET_NAME` | Registered renewable service client, project permission checks, live status update within one minute and nightly reconciliation |
| Confluence | `CONFLUENCE_SPACE_IDS`; same Era credential and polling flag; optional Function-key webhook | Actual restriction hierarchy resolution, create/update/remove/restriction events, attachment/content hydration |
| SharePoint | `SHAREPOINT_POLLING_ENABLED=true`, drive/subscription IDs, approved download hostname, OneLake target; `graph-client-state` secret | Graph subscription and restricted app/site grants, permission discovery/revocation, actual file SHA-256 round trip |
| Dataverse | `DATAVERSE_ORGANIZATION_ID`; Function-key webhook registered to post-operation asynchronous account/incident steps | Environment/service-endpoint registration, authoritative full row hydration and permission resolution |
| Azure Monitor | Function-specific key in action-group receiver; resource-group prefix | Actual rule fired/resolved delivery and selected Application Insights telemetry export |

`configure_event_relay.py github` requires the app health probe before registering
or reactivating the exact repository hook. It generates a signing secret in memory
and provisions it using the Key Vault ARM endpoint; the secret is not printed or
written locally. Existing hooks are reused without rotating their signing secret.
`configure_event_relay.py azure-monitor` creates an action group after readiness;
it keeps the Function key in the receiver configuration and out of output.
An action group alone is not an alert rule or evidence of alert delivery.

The Era OAuth issuer is restricted to `https://issuer.era.eon.io`; REST requests
are restricted to `https://jira-confluence-mcp.era.eon.io`. Client credentials
require an actually registered service client. `ERA_BEARER_SECRET_NAME` exists
for an explicitly supplied credential but does not meet unattended renewal
acceptance. No interactive token cache is copied into the deployment.

Jira uses a one-minute timer, two-minute overlap and a leased Blob watermark.
The credential's Jira timezone must be UTC for the JQL window. Its first pass
covers one hour; this is not a historical bootstrap or nightly full reconciliation.
Confluence performs a bounded current-page scan and never infers deletion from a
missing or inaccessible page. Permission webhooks invalidate cached grants;
they do not assert new permissions. All pollers advance their cursor only after
acknowledged sends, and fail without advancing if pagination is incomplete.

SharePoint delta processing fetches bytes before acknowledging metadata. Set
`SHAREPOINT_HOSTNAME`, `ONELAKE_WORKSPACE_ID`, and `ONELAKE_LAKEHOUSE_ID` for
the approved site and separately secured destination. It accepts only the exact
configured download host and never forwards the Graph bearer to a preauthorized
download URL. Files over 50 MB stop the cursor; they are not silently truncated.
Subscriptions are renewed every 12 hours but initial creation and Graph permission
grants require the actual site/library. A timer consumes delta even if a webhook
notification is missed. File access revocation and deletion need a consumer-safe
retention/access policy for previously copied bytes before enabling this source.
The unregistered integration path persists delta-page observation times before
emission. Tombstone retries retain that time and cursor identity; they cannot
silently acquire a new timestamp. The time is labeled as an observation rather
than an authoritative SharePoint deletion timestamp.

Dataverse update attributes are partial. The adapter records that fact and latest
state suppresses the entity until a complete hydrated snapshot arrives. Do not
replace an existing customer/case table with partial attributes.

## Operational verification

For each source, record source ID, delivery ID, source change UTC, KQL ingestion
UTC and latest-state result. Test replay, deletion, out-of-order arrival and ACL
revocation separately. Graph/Dataverse/Teams registration requires explicit target
IDs; credential availability is not authorization to choose a target.

Rollback disables that source's polling/webhook, preserves the event log and its
RLS policy, and leaves existing batch consumers intact. Failed GitHub deliveries
need explicit redelivery after recovery; GitHub does not guarantee automatic retry.
