# Presenter paper source map

Reviewed on **7 November 2026**. This map supports the [presenter paper](presenter-paper.md) and helps a reviewer distinguish platform documentation, implementation, and dated verification. It contains no deployment identifiers, credentials, customer records, raw answers, or private evidence paths.

## Evidence rules

Repository code and configuration establish what the reference implements. A runbook describes a procedure; it does not prove that the procedure passed. A dated sanitized record describes the covered test, its result, and its limits. Microsoft documentation establishes a platform contract or product status, not successful behavior of this deployment.

The paper's current-status language must be refreshed if the runtime, published agent, source data, identities, or acceptance record changes. A previous successful business query is not proof of a later configuration or an untested client. No statement here declares the full release complete.

## Implementation sources by explanation

Paths below are relative links within the repository. Section names and function names identify the owning source without copying environment-specific configuration into the paper.

| Paper topic | Owning source | What it establishes |
| --- | --- | --- |
| Architecture and the two flows | [Architecture](../architecture.md), “How a question becomes an answer,” “Data plane,” and “Azure control and runtime boundaries” | Intended request, data, identity, storage, and network responsibilities; project architecture attribution |
| Demonstration source provenance | [Client deployment](../client-deployment.md), opening profile description and prerequisites; [integration choices](../data-integration-options.md), “What is implemented” | Jira ingestion, generated GitHub activity, dated CRM inputs, six synthetic ordinary Snowflake tables, manual Copy refresh, no deployed Osmos/mirroring/shortcut migration |
| Authored Fabric topology | [Fabric bootstrap](../../scripts/deploy_fabric_solution.py), `ITEMS`, `create`, and `refresh_pipeline` | Authored item kinds, discovered target identities, staged creation, activity dependencies, and Fabric-hosted normalization |
| Jira and generated GitHub ingestion | [Jira pipeline](../../fabric/pipelines/jira_pipeline.json), [GitHub demonstration pipeline](../../fabric/pipelines/github_pipeline.json), bootstrap `ingestion_pipeline` | Configured source contracts and generated activity; these definitions do not establish a live production GitHub connector |
| Engineering normalization | [Normalization notebook source](../../scripts/fabric_normalize_engineering.py); bootstrap `normalization_notebook` and `verify_engineering` | Materialization of declared engineering schemas and verification against active targets/source contracts |
| Snowflake materialization | [Snowflake integration](../../scripts/snowflake_fabric.py), `build_pipeline` and verification functions | Six-table Copy definition, typed landing contract, source and active OneLake verification |
| Customer/issue/demand joins | [Join contract](../COMPANY_BRAIN_JOINS.md), “Evidence and row contracts”; [agent instructions](../../fabric/instructions/company-brain-joins.md) | Exact account identity, observed case escalation versus synthetic demand, account-plus-issue attachment, latest health ordering, contract-grain totals, source labels |
| Source-specific query guidance | [Engineering instructions](../../fabric/instructions/engineering-source-joins.md) and [Snowflake instructions](../../fabric/instructions/snowflake-source-joins.md) | Distinct source responsibilities and reconciliation requirements; no expected customer answer is embedded in the paper |
| Publication and binding | Bootstrap `publish`, `verify`, `select_tables`, and `agent_seed`; [client deployment](../client-deployment.md), “Verify, publish and test” | Actual source/table/column binding, draft/publication distinctions, and readback checks |
| Azure/Fabric binding handoff | [Remote deployment helper](../../scripts/deploy_remote_mcp.py), `fabric_bound_config`, `bind_fabric`, and `private_create` | Tenant checking, generated agent tool name and item mapping, atomic refusal to overwrite a binding destination |
| Remote MCP tool surface | [MCP application](../../integrations/remote-mcp/app.py), `tools`, `AuthenticatedMCP`, and `create_app` | Allowed tools, default agent route, authentication front door, question/poll contract, input boundaries, safe operational logging |
| Read-only evidence presentation | MCP application `get_query_result` metadata and `read_resource`; [view renderer](../../integrations/remote-mcp/ui/render.mjs), [host bridge](../../integrations/remote-mcp/ui/main.mjs), and [view contract](../../integrations/remote-mcp/ui/README.md) | Literal CSV fields, bounded previews, separate generated explanations, deployment-profile notice, unchanged original tool response, and no new source access or actions; target-client rendering still requires its own verification |
| Delegated authentication | [Authentication implementation](../../integrations/remote-mcp/auth.py), `EntraVerifier`, `Principal`, `FabricDelegation`, and `OBO_SCOPES` | Required signed-token claims, accepted client/scope rules, owner derivation, audience-specific delegated exchange, bounded diagnostic behavior |
| Temporary job state and recovery | [Job implementation](../../integrations/remote-mcp/jobs.py), `BlobJobs`; [settings](../../integrations/remote-mcp/settings.py) | Default result lifetime, owner checks, lease-based worker state, bounded storage retries, interruption behavior, configured deadlines |
| Azure runtime and network configuration | [Azure Terraform](../../infra/azure/main.tf), [Azure guide](../../infra/azure/README.md), and [cloud operator handoff](../cloud-operations.md) | Resource configuration, immutable image/reference design, identity, vault/storage/perimeter behavior, monitoring configuration, operational ownership |
| Snowflake reader and administration boundary | [Snowflake Terraform](../../infra/snowflake/main.tf); [infrastructure guide](../../infra/README.md), “What Terraform does and does not reproduce” | Administrative versus reading identities, exact grants, public-key input, lifecycle guards, expiry preservation, and row-data ownership |
| Fabric adoption and definition ownership | [Fabric Terraform](../../infra/fabric/main.tf); [client deployment](../client-deployment.md), “Adopt every created item with Terraform”; [infrastructure guide](../../infra/README.md) | Item adoption, external capacity/workspace dependencies, metadata-only ontology/agent ownership and versioned REST definition publication |
| Monitoring, state, cost ownership, and recovery | [Cloud operator handoff](../cloud-operations.md), all sections; [credential rotation](../credential-rotation.md) | Manual operating model, alert-action gap, protected local-state boundary, credential procedures and unexercised limits, rollback scope |
| Acceptance and distribution | [Release guide](../RELEASING.md), “Verification before tagging” and distribution notice; [package allowlist](../../scripts/package_delivery.py) | Exact acceptance gates; curated implementation packaging versus full development-repository archives; no blanket redistribution assertion |

## Dated implementation observations

These records are in the development repository's evidence tree. They are not copied into the client paper or presumed to be redistributed in the curated implementation package. Their summaries must retain the original limits.

| Observation used in the paper | Sanitized owning record | Limit to preserve |
| --- | --- | --- |
| Fresh combined answer in native Claude | [Handoff review](../../evidence/2026-11-07/cloud-handoff-refresh/README.md) and its `summary.json` | One ordinary three-source question, independently reviewed; retained baselines plus targeted reads, not a new full source audit or a general accuracy guarantee |
| Genuine expiry and client-policy negative test | [Access-boundary review](../../evidence/2026-11-07/cloud-access-boundaries/README.md) and its `summary.json` | Original token expiry with same-user positive control; one still-valid token through temporary client removal and exact restoration; other independent cases remain open |
| Restored runtime and no-change plan | Access-boundary review, restored health and final Terraform assertions | Dated restored configuration; not a continuous-availability claim |
| Ontology route still unresolved | [Live status](../LIVE_STATUS.md), current cloud status and diagnostics; handoff review | Token exchange or typed metadata success does not prove ontology MCP execution authorization; wider permissions are not established as a fix |
| Reference deployment, source verification, adoption, recovery | Live status, “6 November cloud and isolated-deployment baseline,” and linked dated evidence | Covers the reference environment and source profile; does not establish a new client's schema, access, licensing, operating procedures, or arbitrary outage scenarios |
| Paused Fabric capacity while API remained healthy | Live status, “Earlier 7 November: capacity recovery and guided correction” | Demonstrates why downstream readiness matters; leading explanation and recovery must not be overstated as a universal root-cause proof |

## Current primary platform documentation

The following pages were retrieved on **7 November 2026**. Claims are paraphrased narrowly in the paper. Review again before making a new client commitment, because supported features, prerequisites, limits, regions, and terms can change.

| Topic | Primary source | How the paper uses it |
| --- | --- | --- |
| Container hosting choice | [Azure Container Apps overview](https://learn.microsoft.com/en-us/azure/container-apps/overview) | Managed container hosting and scaling capabilities support the reference choice; this is not a comparative benchmark |
| User delegation | [Microsoft identity platform OBO flow](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-on-behalf-of-flow) | A middle-tier API obtains a downstream delegated token; infrastructure managed identity is distinct from the user's authority |
| Infrastructure identity | [Managed identities in Container Apps](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity) | Azure resource access under an application identity and resource permissions |
| Data-agent status and role | [Fabric data-agent concepts](https://learn.microsoft.com/en-us/fabric/data-science/concept-data-agent) | Core feature documented as generally available; conversational, source-scoped read behavior; separate feature/prerequisite review still required |
| Selected sources | [Configure data-agent sources](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-add-datasources) | Source/table/schema selection and query context; the paper does not claim every documented source is configured here |
| Ontology integration | [Consume ontology as an MCP server](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-ontology-mcp-server) | Ontology MCP capability and preview status; documentation is not proof the custom delegated deployment succeeds |
| Current Snowflake Copy path | [Snowflake Copy activity](https://learn.microsoft.com/en-us/fabric/data-factory/connector-snowflake-copy-activity) | Staged copy and workspace-staging capability; repository definitions establish the selected configuration |
| Native mirroring alternative | [Snowflake mirroring](https://learn.microsoft.com/en-us/fabric/mirroring/snowflake) | Managed-table replication into OneLake; evaluated as a possible alternative, not claimed deployed or cheaper |
| Iceberg shortcut alternative | [Iceberg tables with OneLake](https://learn.microsoft.com/en-us/fabric/onelake/onelake-iceberg-tables) | Compatible table files, storage access, and metadata virtualization; distinct from copying ordinary Snowflake tables |
| Network perimeter modes | [Transition to a Network Security Perimeter](https://learn.microsoft.com/en-us/azure/private-link/network-security-perimeter-transition) | Enforced versus Transition semantics; the reference's Log Analytics association is not described as enforced |
| Cost methodology | [Container Apps billing](https://learn.microsoft.com/en-us/azure/container-apps/billing) | Plan/resource-dependent billing and separate resource charges; no numeric estimate, price guarantee, or “free deployment” claim |
| Official assistant instructions | [Microsoft Fabric Skills repository](https://github.com/microsoft/skills-for-fabric) | Skills guide compatible assistants during work with Fabric; they are not evidence that this project's entire runtime is supplied by Microsoft |
| Separate engineering agent | [Project Osmos overview](https://learn.microsoft.com/en-us/fabric/data-engineering/data-engineering-agent-overview) | Preview persistent data-engineering tasks and notebook/data validation capabilities; not deployed in this reference |

The earlier URL ending in `data-agent-concept` did not retrieve a page during this review. The paper uses the canonical `concept-data-agent` page instead. Current documentation labels the core data agent generally available while ontology MCP and Project Osmos have their own preview boundaries. Avoid a single availability label for the entire architecture.

## Presenter verification before a client session

1. Check the latest accepted source revision and the actual serving runtime/configuration; keep their relationship explicit.
2. Confirm the companion runbook and paper use the same sixty-minute agenda and canonical primary prompt.
3. Rehearse the approved scenario with current source evidence and retain the observed outcome.
4. Review any unresolved acceptance items before labeling the system client-ready.
5. Check all shared screens and exported documents for credentials, environment-specific identifiers, records, unsupported claims, and stale timestamps.
6. Keep the live result, a clearly dated recorded fallback, and the architectural explanation distinct.

The source map supports review. It does not replace running the acceptance checks or convert a prepared presentation into a completed demonstration.
