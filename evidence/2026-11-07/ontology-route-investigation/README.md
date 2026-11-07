# Ontology MCP authorization investigation — 7 November 2026

**Unresolved: no fix or service-side root cause has been established.** Earlier
authenticated cloud tests reached ontology MCP initialization and received HTTP
401. The initial read-only investigation checked current registration/consent
and the public endpoint contract without obtaining a new OBO token. A subsequent
fresh Claude web prompt at about 17:42 UTC also failed; its two automatic client
attempts are recorded separately below. No runtime, permission, credential or
cloud configuration was changed. The successful table-backed data-agent route remains a separate
observation; it does not establish native ontology MCP or graph execution.

The machine-readable record is [summary.json](summary.json). This record contains
no deployment, user, item, query or correlation identifiers, credentials,
business values or raw response bodies. Private receipts remain local; their
hashes below support operator review without publishing their contents.

## Observations and comparison limits

| Check | Observed result | What it establishes and what it does not |
| --- | --- | --- |
| Earlier delegated cloud requests | Ontology initialization returned 401 despite diagnostic flags for the expected Fabric audience, user and existing granular scopes | The failure precedes ontology tool execution. Diagnostic token decoding is not independent signature verification or proof of resource-side authorization |
| Earlier metadata diagnostic | Ontology item metadata GET returned 200 using the same delegated token; MCP initialization returned 401 | Metadata read access works in that control. It does not prove execution access |
| Earlier audience-alias comparison | Power BI-qualified and Fabric API-qualified requests for the same existing Item scopes both failed | Changing only that requested resource alias did not resolve the observed failure |
| Earlier forced-refresh diagnostic | The original OBO token and its refresh-derived replacement both failed initialization | A simple refresh did not resolve that case. The replacement retains OBO lineage; it is not a separate authorization-code control |
| Local CLI initialize-only control, 02:44 UTC | Initialization completed with the same FabricUpstream transport and skill header; no tool request reached the network | The request path can initialize with a different client/token. The CLI token used `user_impersonation`, so this is not an equivalent application or scope control |
| CLI granular-scope control, 07:03 UTC | Existing-session token acquisition failed with AADSTS65002 before initialization; no consent attempt or tool request | This is an unavailable comparison, not another downstream MCP rejection |
| Current Entra read-only audit, recorded 17:36 UTC | Enabled backend service principal; single-tenant app; planned resource permissions and known clients match; one operator-specific Fabric grant contains the three approved scopes | No current registration or consent drift was found in the audited objects. It does not reconstruct historical Entra state or expose undocumented downstream policy |
| Public endpoint contract, 17:32:52 UTC | Unauthenticated 401 with `invalid_request` and `resource_metadata`; advertised metadata GET 200 | An unauthenticated 401 is an expected challenge, not a fresh reproduction of the authenticated failure |
| Configured target comparison | Canonical service configuration, generated Fabric configuration and the retained revision-17 ARM readback agree on the isolated workspace, ontology and agent | The stale shared-workspace browser tab was not the configured cloud target. This was a local comparison of retained evidence, not a new ARM inventory |
| Fresh Claude web ontology prompt, about 17:42 UTC | One prompt led to two automatic attempts. The retained UI capture contains a terminal `upstream_failed` response and the requested query identifier | This is fresh authenticated failure evidence. It is separate from the earlier unauthenticated challenge and from the combined data-agent question |
| One bounded revision-17 log read, 17:41 UTC onward | Two ontology failures at `fabric_initialize`, HTTP 401 with `invalid_request`; failed job durations 348 ms and 202 ms | Safe token flags again show the Fabric audience, delegated v1 token and all three existing scopes. No queried runtime event contains the supplied query identifier, so association is by revision/time window only |

The current consent audit found exactly `Item.Execute.All`, `Item.Read.All` and
`DataAgent.Execute.All` in the relevant per-user grant, with no tenant-wide or
other-user Fabric grant in that audited backend/resource relationship. No
assignment requirement was enabled. Backend redirect URI lists were empty, so
an independent same-application, non-OBO sign-in control is not already available
under the existing registration.

The fresh initialization failures were logged at **17:42:20.6528836 UTC** and
**17:42:30.6023427 UTC**. Response classification again found an
`Item.Execute.All` text mention without an identified reason category. These
diagnostics do not establish a missing scope or resource-side cause. The
[technical rehearsal record](../fabric-technical-rehearsal/README.md) separately
records the completed combined-agent request, browser evidence-card problems
and answer-review limitation; that rehearsal did not pass overall.

## Endpoint and transport contract

The runtime uses the documented template:

```text
https://api.fabric.microsoft.com/v1/mcp/dataPlane/workspaces/{workspace}/items/{ontology}/ontologyEndpoint
```

It sends the delegated bearer token and `x-ms-fabric-skill` header through the
pinned Streamable HTTP MCP client, then initializes a session. Inspection found
no bearer-header overwrite or differing ontology endpoint template; the local
CLI control used the same transport. No request/protocol code defect was
established. See the [official ontology MCP endpoint documentation](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-ontology-mcp-server),
[runtime upstream implementation](../../../integrations/remote-mcp/upstream.py)
and [route-specific OBO implementation](../../../integrations/remote-mcp/auth.py).

The freshly advertised metadata contained only `authorization_servers`, `issuer`,
`resource` and `scopes_supported`. It identified the Fabric API resource, Fabric
`/.default` scope and an organizations v2.0 authority. It did not disclose client
registration, delegation or grant-flow restrictions. This does not establish
that the metadata scope string is a required replacement for the documented
granular scopes.

The preview ontology MCP documentation lists service-principal access as
unsupported. That statement alone does not explain rejection of a delegated
user OBO token. The [Foundry Fabric IQ documentation](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/fabric-iq)
describes user-context and custom OAuth integrations with `Item.Execute.All` and
`Item.Read.All`; those supported Foundry flows do not prove that every custom
client or flow is accepted. The separate [Fabric IQ MCP connector](https://learn.microsoft.com/en-us/fabric/iq/connectors/fabric-iq-mcp)
has its own routing contract; its endpoint-specific headers are not evidence for
changing the ontology endpoint used here.

## Why the proposed REST fallback was not implemented

The typed [Get Ontology Definition](https://learn.microsoft.com/en-us/rest/api/fabric/ontology/items/get-ontology-definition)
operation requires `Item.ReadWrite.All` and read/write permission on the item.
The generic [Get Item Definition](https://learn.microsoft.com/en-us/rest/api/fabric/core/items/get-item-definition)
operation likewise requires an applicable read/write scope and item permission.
Both exceed the existing read/execute permission set, even though the intended
use would only inspect a definition. No permission expansion was made.

[Get Ontology metadata](https://learn.microsoft.com/en-us/rest/api/fabric/ontology/items/get-ontology)
supports `Item.Read.All` and exposes item properties, including generation; it
does not return the entity/rule definition needed to implement those tools.
A cached definition, an administrator token or generated schema prose would not
be an equivalent live, same-user replacement. Routing a business question to a
published data agent with ontology context could only be an explicitly labelled
alternative; it would not repair native ontology MCP or the entity/rule tools.
No such rerouting was implemented.

## Ruled out within the observed scope; still unknown

The fresh audit found no missing planned consent, scope-name mapping mismatch,
disabled backend service principal, assignment requirement or wrong configured
workspace in the inspected records. The historical alias/refresh experiments
did not resolve the failure. These are bounded findings, not proof that every
authorization predicate or service state is correct.

The exact resource-side reason for the authenticated 401 remains unknown.
Possible client/flow eligibility or service behavior remains unconfirmed. A safe
classifier observed a scope topic and an `Item.Execute.All` text mention in an
earlier response, but no recognized stable service code or explicit challenged
scope established missing permission. A mention must not be treated as a grant
request. Public metadata cannot settle the unknown policy.

The next useful evidence is a service-side explanation using the retained
private request/correlation records, or a separately reviewed supported control
that changes only the authentication flow. Neither was completed here. The
[official troubleshooting page](https://learn.microsoft.com/en-us/fabric/iq/ontology/resources-troubleshooting)
does not establish a self-service correction for this observed delegated failure.
No support message was sent by this investigation.

## Demonstration and acceptance boundary

Keep the ontology route marked unresolved. Demonstrate the separately rehearsed
table-backed data-agent path with its actual source selections and published
ontology context; do not label it native ontology/graph execution. If the native
ontology route fails during a demonstration, preserve the failure and continue
only with the already rehearsed, explicitly separate path. Do not add grants,
switch identities, reuse saved answers as live results or silently route around
the authorization result. The [prior native rehearsal evidence](../cleanup-recovery-e2e/README.md)
retains its original bounds. Overall release readiness is not established by
this investigation.
