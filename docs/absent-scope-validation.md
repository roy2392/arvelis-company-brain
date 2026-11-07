# Genuine absent-scope validation

`scripts/validate_mcp_absent_scope.py` prepares a narrow check that the existing
MCP service rejects a genuine Entra app-only token with no `scp` claim. Its
command-line entry point is offline only: it cannot read a credential, request
a token, or call the service. The live helper requires operator coordination.

This check does **not** establish rejection of a delegated token whose present
`scp` contains another permission instead of `tool.execute`. The runtime checks
claim presence before scope membership. The two cases must remain separate in
evidence and release claims.

## Existing configuration

Microsoft permits roleless client-credentials tokens when the target service
principal does not require app-role assignments. The existing backend's
read-only Graph inspection on 7 November 2026 returned `accountEnabled=true`,
`appRoleAssignmentRequired=false`, and no exposed `appRoles`. This is a
feasibility observation, not a successful token request or MCP access test.
The helper rereads this setting before and after a live attempt. It also checks
the existing confidential client's enabled service principal and its object ID.

If issuance is denied, stop. Do not add permissions, change assignment settings,
create another credential or registration, or alter redirect URIs for this test.

## Prepare without network access

```sh
python scripts/validate_mcp_absent_scope.py \
  --public-url "https://YOUR-SERVICE/mcp" \
  --tenant-id "YOUR-TENANT-GUID" \
  --backend-client-id "YOUR-BACKEND-APP-GUID" \
  --validation-client-id "YOUR-EXISTING-NATIVE-CLIENT-GUID" \
  --claude-client-id "YOUR-EXISTING-CLAUDE-CLIENT-GUID"
```

## Operator-coordinated live attempt

An authorized operator invokes `run_check(config, target, delegated_token,
credential_loader)` from a private orchestration process. Build `config` using
`validate_remote_mcp.configuration` and `target` using
`validate_mcp_client_policy.target_config`, including the independently observed
current ready revision. Obtain the delegated token through the existing native
client's normal sign-in and keep it in memory. A previous receipt or a token
extracted from another application's session is not a positive control.

The helper first verifies the delegated token's Microsoft signature, audience,
issuer, tenant, authorized client, object-ID shape, version, required scope and
lifetime. It checks the current serving revision and performs authenticated MCP
discovery. Only after this positive control succeeds does it invoke the lazy
credential loader. `read_existing_credential(path)` accepts an existing regular,
owner-only mode-0600 handoff file and refuses symlinks; it never exports,
replaces or deletes that file. The caller must bind this existing handoff to the
reviewed confidential client using its nonsecret creation journal.

The helper requests one app-only token from the same tenant for the existing
backend `/.default` resource. It follows no HTTP redirects. The returned token
must have a verified Microsoft signature and every runtime claim predicate
except `scp`, which must be absent. Its `oid` must match the existing client
service principal; `roles` must also be absent for this roleless case.

The only negative request is MCP initialization. Passing requires exactly the
service's generic HTTP 401 response and expected authentication headers,
successful delegated discovery again afterward, and unchanged serving
configuration and assignment metadata. No business question or Fabric OBO
request is intentionally executed. The orchestration is bounded to 240 seconds,
the existing credential loader is given 10 seconds, and insufficient token
lifetimes are refused. Cancellation stops orchestration and prevents token
acquisition after a loader timeout; it cannot forcibly terminate an already
running loader thread. That worker's eventual result is unused, and process
shutdown may wait for it. Use the provided local regular-file reader rather
than a loader that can wait indefinitely.

Tokens, credential values, claims, query IDs and responses are not placed in
the returned receipt. Save its allowlisted assertions and timestamps using
`private_create(private_path(path), receipt)` from the existing validation
helpers, in ignored `.local/` or outside the repository. Do not overwrite a
previous receipt. A failed or unavailable delegated positive control leaves
this live check pending and prevents credential loading and app-token issuance.

## References

- [Microsoft roleless client-credentials tokens](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-client-creds-grant-flow#controlling-tokens-without-the-roles-claim)
- [Microsoft access-token claims](https://learn.microsoft.com/en-us/entra/identity-platform/access-token-claims-reference)
- [Service-principal assignment requirement](https://learn.microsoft.com/en-us/graph/api/resources/serviceprincipal?view=graph-rest-1.0#properties)
