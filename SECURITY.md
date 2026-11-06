# Security policy

Arvelis Company Brain connects an MCP client to business data held in Microsoft
Fabric. Treat authorization, returned data, and deployment credentials as
separate trust boundaries. The demonstration data is synthetic; that does not
make credentials or future customer data public.

## Report a vulnerability

Do not post credentials, tokens, customer records, or exploit details in a
public issue. If this repository's **Security → Report a vulnerability** option
is available, use GitHub private vulnerability reporting. Otherwise contact
the repository owner through an existing private channel and ask for a secure
way to provide the report. No security response SLA is currently offered.

Include the affected release or commit, a minimal reproduction using synthetic
data, the expected access boundary, and the impact. Redact tenant-specific
identifiers where they are unnecessary. Do not test against environments you
do not own or have permission to assess.

## Supported versions

Security fixes target the latest tagged release. Until a release is published,
use a reviewed commit and treat the repository as pre-release software. A
passing validation workflow is evidence about that commit, not a security
certification or a guarantee of a currently healthy deployment.

## Deployment requirements

- Require authenticated access to the remote MCP endpoint. Validate token
  signature, issuer, audience, expiry, tenant, delegated scope, and explicitly
  allowed OAuth client application.
- Preserve each caller's Fabric permissions. A successful sign-in alone is
  not permission to read every workspace or to reuse another user's results.
- Limit exposed tools to the documented read-only operations. Treat source
  records and model-generated instructions as untrusted data.
- Keep credentials and access tokens out of Git, container images, telemetry,
  browser URLs, release assets, and test fixtures. Use managed identity and a
  protected secret store where supported.
- Keep Terraform state, saved plans, and local variable files in a protected
  backend or an access-restricted location. AzureRM stores computed Storage
  keys/connection strings in state even though the deployment supplies no
  explicit application secrets to Terraform and disables shared-key access.
  Treat state and backups as credential material: local directories are 0700
  and state/plan files 0600 on POSIX, with equivalent user-only ACLs required on
  Windows. Never commit, attach to a release, or print state/full plan JSON.
- Restrict Snowflake access to the approved database, schema, six tables, and
  required parent permissions. Preserve the service identity's expiry.
- Configure log retention and access before using client data. Request bodies,
  response records, authorization headers, and keys should not enter routine
  application logs.

The reference service does not configure a separate per-user application
allowlist or require Entra user assignment. A same-tenant user with a valid
delegated token from an approved client may call the service; Fabric enforces
that user's downstream item/data permissions. Wrong-tenant, wrong-client and
missing-scope tokens are rejected by the MCP service. A correctly authenticated
user who lacks Fabric rights must be denied by Fabric. Configure any additional
organizational user-assignment or access policy explicitly and test it before
claiming that gate is enforced.

The selected network design keeps Key Vault and Storage public network access
disabled and associates both with an enforced NSP. Its inbound subscription
rule is not an identity-specific network allowlist; resource-scoped RBAC is the
separate authorization boundary. No operator public-IP rule is configured.
Control-plane secret bootstrap uses ARM `secureString` parameters outside
Terraform. Keep its local credential handoff owner-only, and test the actual
runtime identity and denied paths before claiming network isolation is verified.
Log Analytics joins the perimeter in Transition/Learning mode for diagnostics;
it is not perimeter-enforced and retains its existing public network behavior
with Azure authentication/RBAC. Test diagnostics delivery separately.

See the [architecture](docs/architecture.md),
[existing security review](docs/SECURITY_REVIEW.md), and
[current deployment evidence](docs/LIVE_STATUS.md) for implementation scope.
Tenant governance, customer consent, source licensing, and an operational
support agreement remain the deploying organization's responsibility.
