# Releasing Arvelis Company Brain

A client deliverable is a reviewed source revision, repeatable deployment,
documented authorization boundary, tested example, and operational handoff.
A badge, Terraform validation, or successful container start is not enough.

## Release contents

Use semantic version tags such as `v0.1.0`. Use a prerelease suffix when a
required capability or external platform dependency remains preview or
unqualified. Record compatibility and platform prerequisites in the release
notes. Do not name an unverified draft as production ready.

Each release should contain:

1. A changelog tied to the exact tag and commit.
2. Architecture diagrams and an explanation of authentication, data flow,
   deployment ownership, and failure behavior.
3. Parameterized deployment instructions and a complete resource inventory.
4. Verification evidence for that exact revision and environment.
5. An operator runbook covering access, monitoring, recovery, rollback,
   source refresh, costs, and credential expiry.
6. License and third-party notices.

The development repository retains historical Era-derived records, synthetic
datasets, raw query answers, and dated evidence. Their presence in Git does not
establish redistribution rights. **GitHub's automatically generated source ZIP
and tarball for a tag contain that tracked content.** Attaching a curated bundle
does not sanitize those source archives. Do not describe the entire release or
repository as free of business data.

The client deliverable is the separately attached **curated implementation
bundle**, created by the exact-path allowlist in `scripts/package_delivery.py`.
It contains implementation, infrastructure, schema contracts and selected
documentation, with a generated placeholder configuration. It excludes the
`data/`, `evidence/`, `docs/history/`, and `fabric/deployed/` trees, credentials,
Terraform state/plans, screenshots, and Git history. It includes a manifest with
per-file SHA-256 hashes and a checksum sidecar for the archive. Content tripwires
are a second check; they are not a guarantee that arbitrary data can be detected.
Every allowlist change requires review.

Build only from the reviewed commit or tag after it contains all delivery files:

```sh
python scripts/package_delivery.py --ref v0.1.0-rc.1 \
  --version v0.1.0-rc.1 \
  --output dist/arvelis-company-brain-v0.1.0-rc.1-delivery.zip
```

The manual **Build curated delivery artifact** Actions workflow performs the
same build and uploads an Actions artifact for inspection. It has read-only
repository permission and does not publish a release. `--preview-working-tree`
is available for local review but marks the archive as a non-release preview;
never attach that preview as a tagged delivery.

The Fabric bootstrap still needs separately authorized CRM Delta inputs and
Jira/Snowflake source connections and data. These inputs are not bundled; follow
[the external-input contract](client-deployment.md). Neutral ontology/agent
templates and join instructions are included. The engineering/Snowflake
contracts describe column schemas and expected scenario counts, not records.
Verify that the client can supply the required inputs before declaring delivery
complete. Keep raw query evidence in an approved private evidence store and
publish only reviewed operational summaries that contain no source rows.

Keep the versioned release private while the full repository retains data with
unreviewed redistribution rights. Release notes must identify the curated asset
as the client package and warn that **Source code (zip/tar.gz)** are full
development-repository archives, not sanitized delivery bundles. A requirement
that every downloadable release file be data-free needs a separately reviewed
clean delivery repository or artifact distribution outside GitHub Releases;
the existing repository's release attachments cannot enforce that requirement.

## Verification before tagging

| Requirement | Evidence to retain |
| --- | --- |
| Source and infrastructure checks | Passing CI for the exact release commit; test counts and covered contracts |
| Repeatable deployment | Deployment receipt and resource inventory from a clean target, plus a second idempotent run |
| Remote MCP | Authenticated discovery and tool calls through the deployed HTTPS endpoint, without a local stdio bridge |
| Access boundaries | MCP rejects anonymous, expired, wrong-audience, wrong-tenant, wrong-client and missing-scope requests; Fabric rejects a valid same-tenant caller who lacks downstream rights; owner checks reject another user's query ID |
| Azure network boundary | Key Vault/Storage public access remains disabled and their NSP associations are Enforced; Log Analytics remains Transition/Learning, not perimeter-enforced; runtime managed identity uses the intended data plane; out-of-scope callers are denied with network/RBAC diagnosis; diagnostics and inherited-policy status are reviewed |
| Fabric wiring | Created items, table selections, ontology bindings, published agent, connection tests, and successful pipeline runs |
| Source fidelity | Independent source/target counts, content hashes, types, keys, and provenance |
| Business answer | One ordinary question combining Jira, GitHub, and Snowflake; source-grounded field comparison and synthetic labels |
| Resilience | Retry/timeout behavior, restart/revision behavior, health probes, and an exercised rollback |
| Client handoff | Working README commands, supported prerequisites, operator ownership, known limits, and current architecture |

Preserve failed checks and recoveries alongside successful results. Separate
an offline mocked policy check from a live negative authorization test. Keep
environment-specific evidence private where required by the client.

Do not attach Terraform state, state backups or saved plans as verification
evidence. They can contain provider-computed Storage keys and connection strings
even though Entra application secrets remain outside Terraform. Retain those
files in the private deployment directory with owner-only permissions or a
properly secured remote backend. A sanitized resource inventory and assertions
are sufficient for release notes; raw state is not.

No per-user application allowlist or mandatory Entra user-assignment gate is
configured by this reference. An authorized-client token can admit a same-tenant
user to the MCP API; downstream Fabric rights decide data access. Test any extra
user-assignment policy separately rather than inferring it from token checks.

The packaged `scripts/validate_remote_mcp.py` starts in offline-plan mode. With
`--execute`, it performs native Entra sign-in, public denial/metadata checks,
authenticated MCP discovery, ontology queries and one three-source reference
question. Its current business prompt targets the reviewed demonstration
scenario; adapt that scenario deliberately for another customer's approved data.
Surface keyword coverage is never business-answer verification. The sanitized
evidence must still show independent business review as required until it has
actually occurred. Keep optional raw answers in an authorized private location
outside the release and Git.

## Publish and verify

After the checks pass, update `CHANGELOG.md`, create an annotated tag from the
reviewed commit, and publish the private GitHub release with the matching notes
and curated implementation asset only. Do not attach raw query answers, customer
records, environment exports, or private input bundles. Verify repository
visibility, the release page, tag target, archive checksums, manifest, links,
and README badges after publishing. Follow the client's change-approval
process before deploying that release to its production environment.

For rollback, redeploy the previous immutable application image/revision and
its compatible configuration. Review data or infrastructure migrations
separately; rolling back application code does not undo a data migration.

## Release-note checklist

Describe the exact version, commit, supported platform dependencies, completed
verification gates, unresolved limits, and required separately authorized
inputs. Link the curated asset and checksum by their exact filenames. Include
this distribution notice verbatim:

> The attached delivery ZIP is the curated implementation package. It excludes
> source-record snapshots, historical query answers, credentials and Terraform
> state. GitHub's automatically generated Source code archives contain the full
> tracked development repository, including historical data and evidence; they
> are not the curated client package. Do not redistribute those archives without
> separately reviewing the underlying data rights and permissions.
