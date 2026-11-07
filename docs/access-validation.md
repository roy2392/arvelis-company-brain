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

See the unchanged [release acceptance requirements](RELEASING.md) and
[operator guide](cloud-operations.md).
