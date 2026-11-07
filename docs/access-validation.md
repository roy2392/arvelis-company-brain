# Live access validation

`scripts/validate_remote_mcp_access.py` prepares and runs a narrow access test
against an existing remote MCP deployment. Its default is an offline plan with
no network requests or sign-in. It creates no users, applications, permissions,
Fabric items or service configuration. Install the repository requirements first.

Use the already approved native validation client and backend application from
the deployment's private authentication receipt. The client requests the same
backend `/.default` scope used by `validate_remote_mcp.py`. Do not substitute a
new app or broaden consent for this check.

```sh
python scripts/validate_remote_mcp_access.py \
  --public-url "https://YOUR-SERVICE/mcp" \
  --tenant-id "YOUR-TENANT-GUID" \
  --backend-client-id "YOUR-BACKEND-APP-GUID" \
  --validation-client-id "YOUR-EXISTING-NATIVE-CLIENT-GUID"
```

Replace all placeholders. To execute the reviewed plan, append `--execute
--evidence .local/access-isolation-review.json`. Use a new evidence filename for
each attempt; existing receipts are never overwritten. Exit code 0 means an
offline plan or a completed expiry check, 1 means a failed check, and 2 means
the isolation observations need private downstream-access review.

## Two existing users

Have both consenting users available before execution. The browser first asks
for owner A, who already has access to the configured Fabric data agent. The
second account selector must use a different existing user B in the same tenant.
The script checks their actual token object IDs differ and checks the expected
tenant, audience, authorized client and scope. The deployed service validates
token signatures; local claim decoding is only a test precondition.

Both users must be able to sign in through the already approved client. For the
downstream-denial check, an operator must confirm B has no effective access to
the target workspace or data agent, including group, inherited workspace-role
and item-sharing access. Do not remove or add permissions to make this test pass.
If no such existing user is available, that live check remains pending.

The test completes a small count-only agent query as A, obtains the saved result
as A, then asks B to read that exact query ID. B must receive only the generic
not-found error. A reads the same result again immediately afterward; both
positive controls must match the original completed result. An expired result,
changed result, different error or additional payload cannot pass isolation.
Two logins of one user, two apps, an arbitrary query ID or another workspace do
not prove this distinct-owner boundary.

B then submits its own count-only question through the working agent route.
A completed query does not demonstrate downstream denial. A generic
`upstream_failed`, `delegation_required`, timeout, capacity problem, or ontology
401 does not demonstrate it either. The receipt always leaves this part for
private review: confirm B's effective lack of Fabric access, successful OBO,
and an actual Fabric permission-denial response during the recorded UTC window.
Retain only a sanitized, independently reviewed conclusion alongside the
original receipt. The script deliberately does not turn an upstream error into
a passed authorization gate.

## Optional real-token expiry check

Run the same command with `--mode expiry --execute --evidence
.local/access-expiry-review.json`. This separate mode uses one existing user,
initializes MCP with a genuine valid token, keeps that exact token only in
memory until its real expiry plus a 35-second clock margin, and requires HTTP
401 afterward. A fresh interactive sign-in by the same user must then initialize
MCP successfully. `--expiry-max-wait-seconds` caps the wait at 7,200 seconds by
default and accepts a smaller bound; a token lasting longer fails the bound
without waiting. Keep the process alive; interruption is not a completed check.

Tokens, token caches, account IDs, query IDs and answers are never saved by this
runner. Receipts are mode 0600, stored outside the repository or under ignored
`.local/`, and contain only assertions, bounded codes and timing. Answers remain
subject to the deployed service's existing result retention. These checks do
not establish business-answer accuracy or the remaining independent live
wrong-audience, wrong-tenant, wrong-client and missing-scope cases. Offline mocks
and edited JWTs are separate evidence; they do not isolate those live branches.

## Controlled client or audience policy validation

`scripts/validate_mcp_client_policy.py` prepares a separate offline plan by
default. Its `--execute` mode obtains one genuine token through the existing
native client, keeps it only in memory, and checks authenticated MCP discovery
before, during and after an operator-controlled policy change. It never
changes Azure resources, credentials, consent or permissions. This procedure is
not a completed live check until its final receipt passes.

Before starting, finish any unrelated expiry test, let active queries drain,
and independently save reviewed Terraform inputs that restore the current
configuration. Keep an operator available to restore them even if the runner
stops. The backend, native validator and Claude registration IDs must be three
distinct, nonempty canonical lowercase GUIDs. The baseline must allow the
native and Claude clients; other already approved clients may remain. Use a new private phase directory and a
new evidence path for every attempt. Execute mode requires POSIX ownership,
permission and no-follow file checks; it refuses unsupported environments.

```sh
python scripts/validate_mcp_client_policy.py \
  --boundary client \
  --public-url "https://YOUR-SERVICE/mcp" \
  --tenant-id "YOUR-TENANT-GUID" \
  --backend-client-id "YOUR-BACKEND-APP-GUID" \
  --validation-client-id "YOUR-EXISTING-NATIVE-CLIENT-GUID" \
  --claude-client-id "YOUR-EXISTING-CLAUDE-CLIENT-GUID" \
  --subscription-id "YOUR-SUBSCRIPTION-GUID" \
  --resource-group "YOUR-EXISTING-RESOURCE-GROUP" \
  --container-app-name "YOUR-APP" \
  --baseline-revision "YOUR-APP--CURRENT-READY-REVISION" \
  --phase-dir .local/client-policy-attempt \
  --evidence .local/client-policy-attempt-review.json
```

`--boundary client` is the default. The deny phase removes exactly the native
validator from the original allowed-client list; Claude and every other client
remain. The backend audience stays unchanged through all three phases.

For a separately coordinated audience test, use `--boundary audience` with new
phase/evidence paths. Keep `--backend-client-id` set to the original backend
registration. The only permitted temporary audience is the existing
`--validation-client-id`; there is no arbitrary replacement-audience option.
The operator's deny revision changes only the runtime `ENTRA_CLIENT_ID` from
the backend ID to that native validator ID. The entire original allowed-client
list, credentials and secret references must remain unchanged. The runner
checks the app and serving revision independently and compares the full
configuration hash with only that deliberate audience change and the existing
revision/traffic normalization excluded. Restore `ENTRA_CLIENT_ID` to the
original backend ID for the final control.

**Audience mode requires a planned outage for all normal backend clients,
including Claude.** Let queries drain and stop all business-tool calls for the
whole exercise. No OBO or Fabric tool calls are permitted; the runner only
initializes MCP and lists its static tool definitions. Changing
`ENTRA_CLIENT_ID` also changes the runtime's OBO client setting while retaining
the original secret, so business calls must not be used to validate the deny
revision. Runtime MSAL construction only reads public Entra discovery metadata
and does not authenticate that secret; an offline test runs the installed MSAL
constructor with a fake GET-only transport and rejects token-endpoint POSTs.
JWT verification can also read public signing keys. Initialization and
`tools/list` do not invoke OBO. These code checks are not live execution evidence.

After reviewing the offline plan, append `--execute`. The token must initially
have at least 2,700 seconds remaining and cover both phase waits plus the
runner's safety margin. `--phase-wait-seconds` defaults to 900 and cannot exceed
900; keep the process alive and do not substitute a newly acquired token. In
both modes, the token's required issuer, audience, tenant, authorized client and
scope remain the original backend configuration before and after every probe.
Audience mode never requests or accepts a token for the temporary audience.

Wait for the runner's owner-only `baseline-ready.json`: it follows a successful
authenticated control and checks of the expected revision, policy, template
and traffic. This is the sole cue permitting the initial change. Then use a
separately reviewed Terraform plan for the single change described by the
selected boundary. Preserve the original image, unrelated settings and traffic
policy. In client mode preserve Claude and every other baseline client; in
audience mode preserve the complete original allowed-client list.
Wait for the intended revision to be ready before publishing `deny-ready.json`.
The runner writes owner-only `deny-checked.json` and prints
`Denied phase finished; restore original policy now.` after its denied-phase
attempt, including a failed or inconclusive attempt. That cue does not mean the
denial passed. Restore immediately through the reviewed Terraform plan; also
restore independently if the runner is interrupted or times out after the
change. Wait for the restored revision, then publish `restore-ready.json` for
the runner's final check. Do not change the runner's baseline signal.

Publish each operator signal atomically with the exact ready revision. This
local example creates no credentials and refuses an existing signal; change
`phase` to `restore` and supply the corresponding revision for the second
signal:

```sh
python3 - <<'PY'
import json, os, uuid
from pathlib import Path
phase = "deny"
revision = "YOUR-APP--ACTUAL-READY-REVISION"
folder = Path(".local/client-policy-attempt")
destination = folder / (phase + "-ready.json")
temporary = folder / (".signal-" + uuid.uuid4().hex)
descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
try:
    with os.fdopen(descriptor, "w") as stream:
        json.dump({"phase": phase, "expected_revision": revision}, stream)
    os.link(temporary, destination)
finally:
    temporary.unlink(missing_ok=True)
PY
```

The runner uses a fresh MCP session for each phase and the same still-valid
token. Passing requires HTTP 401 only during the selected deliberate policy
change, successful discovery after restoration, and exact policy/template/traffic
checks around both transitions. A failed denial still waits for restoration.
There is no automatic cleanup guarantee if the process is killed, the network
fails or a wait expires: the operator must independently restore and verify the
original policy. Receipts contain bounded assertions and timestamps, not tokens
or account identifiers. Client and audience modes are separate evidence: a pass
for one does not establish the other. Audience mode checks the original genuine
token against a deliberately changed expected audience; it does not acquire a
token for another resource or change any consent. Neither mode establishes
distinct-user isolation, downstream Fabric denial, or the independent tenant
and scope gates. An offline plan or passing mock tests never establish a live
boundary result.

The separate [genuine absent-scope check](absent-scope-validation.md) covers a
genuine app-only token with no `scp` claim. Its command-line entry point is
offline only; live execution requires an operator-coordinated positive control.
It does not establish rejection of a delegated token carrying a different scope.

See the unchanged [release acceptance requirements](RELEASING.md) and
[operator guide](cloud-operations.md).
