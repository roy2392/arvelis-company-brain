# Arvelis Company Brain

## A one-hour technical deep dive

**Presenter edition · 7 November 2026 · 60 minutes**

**Audience:** solution architects, data engineers, application engineers, security reviewers, and business owners assessing a client deployment.

**Purpose:** explain how a business question becomes a source-grounded answer, show the working demonstration, and make the deployment and operating boundaries understandable.

**Readiness statement:** this paper describes the implemented reference architecture and dated verification. It is not a declaration of production acceptance. The combined data-agent route has produced a reviewed answer through the Azure-hosted MCP service. The separate delegated ontology route still has an unresolved authorization failure. Distinct-user and some independent authentication checks remain unfinished. The presenter must use the current acceptance record before describing the complete solution as ready for a client handoff.

This is an Arvelis project reference architecture built with Microsoft services. It is not an official Microsoft architecture or endorsement. Microsoft documentation is cited for platform behavior; project evidence supports implementation claims. [The source map](source-map.md) identifies both.

## How to use this paper

The timed sections provide the story to tell in the room. Read them beforehand and use their speaking cues during the session. The component reference and questions near the end supply depth when a client asks how a particular step works. Do not attempt to read the entire paper aloud.

Use the companion [demo runbook](demo-runbook.md) for exact screen order, preflight, prompts, and recovery. Replace its neutral customer and issue placeholders only in an approved presenter copy. This client-facing paper contains no customer records, financial values, credentials, tenant identifiers, or live environment addresses.

Keep three kinds of statement distinct throughout the session:

- **Implemented:** the repository and deployed definitions show that a component exists and how it is configured.
- **Observed:** a dated test exercised a behavior and retained evidence of its result.
- **Required before acceptance:** a check, decision, or external dependency is still open.

A diagram is evidence of a design. A successful query is evidence of one execution. Neither by itself proves the whole system, every question, or every user's access boundary.

## The sixty-minute agenda

| Time | Duration | Segment | What the audience should understand |
| --- | ---: | --- | --- |
| 00:00–05:00 | 5 min | Business outcome and data honesty | The decision being supported and what the demonstration data represents |
| 05:00–15:00 | 10 min | Data flow, ingestion, and joins | How source records become usable Fabric tables without losing their meaning |
| 15:00–25:00 | 10 min | Request, identity, and runtime architecture | How a signed-in user reaches Fabric through the cloud MCP service |
| 25:00–43:00 | 18 min | Live demonstration and evidence inspection | One ordinary question, its result, and the source and deployment facts behind it |
| 43:00–52:00 | 9 min | Terraform, deployment, and operations | What can be reproduced, what remains external, and who operates it |
| 52:00–60:00 | 8 min | Technical discussion and next steps | The client's constraints, remaining acceptance work, and evidence needed for a pilot |
| **Total** | **60 min** | | |

The eighteen-minute demonstration is already included in the hour. Do not add another demonstration after the agenda. If discussion runs long, move a detailed question to the final eight minutes rather than skipping source verification.

## 00:00–05:00 — Start with the decision

### Opening narrative

“A customer conversation usually crosses several systems. Jira describes an engineering issue. GitHub describes development activity. Commercial tables describe the account's contract and dated health observations. Each system can be internally correct while the combined business conclusion is wrong.

“Company Brain helps a person ask one question across those records. It brings back evidence and its limits so the person can decide what to investigate or discuss next. We will follow one question from the source records, through Fabric and the cloud service, to the answer in the client.”

Use a neutral example: preparing for a renewal conversation with a demonstration customer. The useful question is which unresolved work matters, what related engineering activity actually shows, and what the commercial context adds. Do not begin by promising churn prediction, automatic prioritization, a release commitment, or an autonomous business action. Those conclusions require evidence and decision rights that this reference does not establish.

### Explain what “brain” means here

The name describes connected organizational context. It does not mean that a model has memorized the company, that all source systems are live at question time, or that a new foundation model was trained on the records. In this implementation, structured data is prepared in Fabric. A published data agent queries selected sources with business instructions. The cloud MCP service connects an authenticated client to that governed capability.

The model's fluent language is the presentation layer. The useful engineering work is preserving identities, dates, business grain, access boundaries, and source evidence through that presentation.

### Establish the demonstration's provenance

The demonstration uses three headline source families, with customer and support context alongside them:

| Source family | What is present in this reference | What the presenter must disclose |
| --- | --- | --- |
| Jira | Engineering records retrieved through the configured integration and materialized into Fabric | The reference uses simulated enterprise records. A working integration does not make the records production facts. The answer uses an ingested snapshot. |
| GitHub | Deterministically generated repository, pull-request, and commit records tied to Jira keys | These are synthetic development records, not observed activity from a live GitHub connector. |
| Snowflake | Six ordinary managed tables containing synthetic commercial and product-demand scenarios | These are generated scenario facts. They are copied into Fabric and are not a fresh Snowflake query for every user question. |
| Customer and support context | Dated account and support-case snapshots in the engineering contract | These are supplied demonstration inputs. The reference does not include a live CRM connector. |

Say this before showing the result. A synthetic health score cannot establish a real customer's condition. A generated merged pull request cannot prove a deployed fix. A closed support case cannot silently replace the recorded Jira status.

**Transition:** “Now that the question and the evidence boundaries are clear, we can explain how these records are connected.”

## 05:00–15:00 — Follow the data into Fabric

### The two flows to keep separate

There is a **refresh flow** that obtains or generates source records, prepares tables, and publishes usable context. There is also a **question flow** that reads those prepared sources. They run at different times and use different identities. A business question does not automatically start a new ingestion pipeline.

![Arvelis Company Brain reference architecture](../assets/architecture.svg)

Walk across the source and Fabric portion of the diagram first. Leave the Azure hosting details for the next segment. The diagram's line between two components shows an intended interaction; the run receipt and readback prove that a particular interaction succeeded.

### Step 1: define the source contract

Before copying anything, establish which records the question requires, their keys, their physical types, and their meaning. The reference's engineering contract describes customers, cases, Jira work, and generated development activity. The Snowflake contract describes contracts, account health, retention scenarios, product features, issue-feature links, and customer feature demand.

This is where a client implementation must resolve apparently simple questions. Is an account key stable across systems? Can a customer have several contracts? Does a support case link to several issues? What distinguishes a missing value from zero? Which timestamp represents an observation rather than an ingestion event?

The bundled demonstration profile expects compatible identifiers and schemas. Pointing it at arbitrary production Jira and Snowflake data is not a supported migration. The production mapping, permissions, provenance labels, and verification contract require deliberate adaptation.

### Step 2: ingest Jira into Eventhouse

The Jira pipeline uses an existing Fabric REST connection and the expected search and pagination contract. The reference can use connection-managed authentication or an explicitly supported runtime bearer parameter. The refresh workflow keeps the bearer value out of a saved pipeline default.

Eventhouse and its KQL database provide the engineering staging surface. This retains the Jira-oriented records and supports the subsequent generation and normalization work. It is not the user's long-term conversation history or the cloud query-result store.

Eventhouse is part of the current blueprint. Do not claim that every Company Brain must use it, or that this one streams every upstream change in real time. The implemented refresh is an explicit pipeline run with recorded status.

### Step 3: generate the GitHub demonstration activity

After Jira ingestion, the generation path creates deterministic development records associated with Jira identifiers. That makes a repeatable scenario possible without implying access to a client's real repositories. Synthetic flags and generation timestamps belong with those rows and with any business answer that uses them.

This step is valuable for demonstrating relationships, but it is not a GitHub ingestion product. A production implementation would need an authorized connector, its own change-handling and rate-limit design, and independent source-to-target verification. It must not simply remove the synthetic label from the generated rows.

### Step 4: copy the Snowflake tables

The existing implementation uses six Fabric Copy activities to read ordinary Snowflake tables into a separate landing lakehouse. The reader has a deliberately narrow data-access role. Explicit type conversion and workspace staging support the materialized copy. Microsoft's Snowflake connector documents staged copy and its workspace-staging option; the exact configuration used here is versioned in the project. [Snowflake Copy documentation](https://learn.microsoft.com/en-us/fabric/data-factory/connector-snowflake-copy-activity).

The landing lakehouse separates imported commercial scenarios from the normalized engineering tables. That separation makes origin and verification clearer. It does not automatically create a distributed SQL join or make every copied column available to an agent.

The copy's completion status is one operational fact. It does not prove that values, types, keys, or row multiplicities are correct. For this reason, publication depends on an independent source-to-target verification step.

### Step 5: normalize engineering records in a Fabric notebook

The combined refresh pipeline waits for its required upstream activities, then runs a Fabric notebook. The notebook materializes the engineering tables using the declared contract and staged demonstration CRM inputs. The work runs in Fabric after submission; a presenter's laptop is not the processing engine that must stay awake.

Normalization turns different source representations into consistent queryable tables. It should preserve source identifiers and provenance rather than manufacture links. If a source key is absent or ambiguous, the correct downstream state may be “unknown.” Making an answer look complete is not a valid reason to invent a relationship.

### Step 6: verify the actual target data

The engineering verifier reads live target Delta data and its physical schema, comparing it with the intended source and snapshot contract. The Snowflake verifier separately reads the source and the active target tables. It checks counts, full-content comparisons, physical types, unique keys, and references between entities. Verification uses a logical table view where deletion vectors are relevant; counting every historical physical file could include rows that are no longer active.

These checks answer different questions. Matching counts do not prove matching values. Matching values do not by themselves prove the declared type is appropriate. A valid key does not prove its business interpretation. The reference therefore retains several complementary assertions, rather than a single green “pipeline succeeded” indicator.

### Explain the joins with a small conceptual example

Use placeholders on a whiteboard, not actual customer rows. Resolve `<DEMO_CUSTOMER>` to an exact account key. An observed support path follows account, case, issue-link, and Jira issue. A separate synthetic-demand path explicitly connects an account, an issue, and a feature. These are different kinds of evidence.

When attaching a support case to a customer demand, retain both the account key and the issue key. Joining only by issue can attach another customer's case to the current customer. A feature-to-issue link alone also does not prove that a particular customer requested that feature.

Commercial amounts stay at contract grain. If one contract is related to several issues, its value can appear beside several rows for context, but it is counted once in a contract total. First choose the latest health observation per account, using its defined ordering, and then combine it with issue and contract facts. Return the observation date so “latest” has a visible meaning.

This is the core lesson of the data segment: a language model cannot repair an undefined business grain. Exact keys and documented evidence paths make the answer assessable.

### Why Copy today, and what about shortcuts?

The present path is a verified Copy design. A recorded comparison with mirroring and shortcuts was missing when that path was selected. Do not retrofit a claim that Copy was proved cheaper, faster, or the only available choice.

For the existing ordinary Snowflake tables, native mirroring is a relevant next evaluation. Microsoft documents continuous replication of managed Snowflake table data into OneLake. A lakehouse shortcut to mirrored data can then expose that OneLake data to a downstream design. Such a shortcut does not remove the preceding Snowflake-to-OneLake replication. Source permissions, supported types, freshness, update and delete behavior, and downstream bindings still need validation. [Snowflake mirroring](https://learn.microsoft.com/en-us/fabric/mirroring/snowflake).

A direct Iceberg shortcut addresses a different storage contract. It references compatible Iceberg table files in supported storage, where OneLake can virtualize table metadata. It requires access to those files and their metadata. Ordinary Snowflake tables in this reference do not become externally accessible Iceberg files merely because a shortcut feature exists. [Iceberg tables with OneLake](https://learn.microsoft.com/en-us/fabric/onelake/onelake-iceberg-tables).

Neither alternative is deployed or validated here. The correct client discussion is a measured comparison against the current baseline, not an untested migration during the demonstration.

**Transition:** “The records are now available with explicit meaning. The next question is how a user reaches them safely.”

## 15:00–25:00 — Follow a question through the cloud

### Begin with the roles, not a list of product names

The AI client is the place where the person asks and reads the answer. The remote MCP service offers a small, authenticated tool interface. Microsoft Entra identifies the caller and issues access tokens. Fabric supplies the selected data-agent and ontology capabilities. Azure Storage keeps temporary job state and answers. The application's managed identity accesses that Azure infrastructure.

A published **Fabric data agent** translates business questions into source queries over its configured data and instructions. An **ontology** describes business entities, relationships, and rules. The **cloud MCP service** connects clients to those capabilities and manages authentication and query jobs. Those roles should not be described as interchangeable agents.

Microsoft currently documents the core Fabric data-agent feature as generally available. Ontology MCP remains a preview capability. Availability of a core product does not automatically establish availability or support terms for every connected source or integration. Confirm the relevant features, capacity, tenant settings, and regions for the customer's environment. [Data-agent concepts](https://learn.microsoft.com/en-us/fabric/data-science/concept-data-agent), [ontology MCP](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-ontology-mcp-server).

### Step 1: the user signs in for the Company Brain API

The client connects to the configured HTTPS MCP endpoint and uses Microsoft Entra sign-in. The token is intended for the Company Brain resource. The service verifies its signature and required claims, including issuer, intended audience, expiry, tenant, approved client application, and delegated permission.

An accepted client application and an accepted tenant are distinct controls. A person also needs the required Fabric data access later in the flow. Tool discovery means the front door is available; it does not prove that a user can query every configured data source.

The public metadata endpoint helps the client discover how to authenticate. It is not an anonymous business-data endpoint. The application accepts bearer credentials in the request header, not in a query string or a caller-supplied identity field.

### Step 2: the API obtains a downstream delegated token

The incoming token belongs to the Company Brain API. The API uses Entra's on-behalf-of flow to obtain a token for Fabric in the user's delegated context. It does not forward the original API token as if Fabric were the same audience. Microsoft's OBO design carries user delegation through a middle-tier API; application infrastructure identity is a separate concern. [Microsoft identity platform OBO flow](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-on-behalf-of-flow).

There are three facts to explain carefully. The user supplies the authority being delegated. The backend authenticates itself when requesting the exchange. Fabric still evaluates the request against its own permissions and policies. Successful token issuance does not prove that a particular Fabric execution endpoint will accept the resulting request.

That last distinction matters in the current reference. The data-agent route has worked through the cloud service. The separate ontology MCP initialization has returned HTTP 401 despite successful token exchange and documented scope checks. Treat that as an unresolved resource-side authorization investigation, not as proof that all OBO is unsupported or that wider consent is the correct fix.

### Step 3: the request becomes a bounded job

The client calls `ask_company_brain` with an ordinary business question. The default route is the configured data agent. Long-running work produces a query identifier promptly, then the client calls `get_query_result` until it reaches a terminal state.

The early query identifier is a receipt for submitted work. It is not an answer. A client must not invent a response while the job is pending or turn a failed operation into a confident business conclusion.

Short polling requests keep a lengthy Fabric call from depending on one desktop connection remaining open. They also allow progress and explicit failure states to be represented. This is an application-level background-task design inside the hosted service, not a claim that every query is an Azure Container Apps Jobs resource or a durable workflow engine.

### Step 4: Fabric queries selected sources and reconciles evidence

The data agent has published selections and instructions. The engineering source supplies exact customer, issue, case, and development references. The Snowflake landing source supplies contract, dated health, and explicit demand evidence. Agent-level instructions require one reconciled business answer with the declared keys and evidence limits.

The agent can query the mounted sources separately and reconcile their returned rows. A correct answer does not require one cross-lakehouse SQL statement or automatic traversal of every ontology relationship. Conversely, an ontology diagram alone does not prove that the data agent selected the necessary tables and columns.

Microsoft describes Fabric data agents as a read-only conversational query capability over configured sources. In this project, the cloud service also exposes only the reviewed read-only tool surface; it exposes no shell, arbitrary target URL, credential argument, or general-purpose database-write tool. These controls complement source permissions; a descriptive MCP read-only hint is not itself a security boundary. [Data-agent source configuration](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-add-datasources).

### Step 5: the answer is stored temporarily and returned to its owner

Job state and results reside in private Azure Blob storage. The application derives job ownership from the authenticated user's tenant and object identity. Retrieval checks ownership as well as the result's existence and expiry. The default application result lifetime is one hour; later storage lifecycle cleanup is a separate mechanism.

Blob leases help distinguish a live worker from abandoned work across replicas. The application renews a lease while it executes a query. If it cannot safely continue after interruption, retrieval reports an explicit failed or interrupted state. Transient retries cover bounded, idempotent storage operations; they do not silently replay the business query.

The result returns to the AI client with source evidence and provenance. At that point, the client is also a recipient of the business answer. A client's security review must therefore cover both the Fabric/Azure deployment and the chosen AI client's data handling. “The data is in Fabric” does not mean that no answer leaves Fabric.

### Step 6: distinguish infrastructure identity from user access

The container's user-assigned managed identity accesses its Azure dependencies. Resource-scoped permissions authorize operations such as private job storage and credential resolution. It does not become a universal Fabric reader for all users. Managed-identity tokens represent an application accessing a resource, not the human asking the question. [Container Apps managed identity](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity).

The backend credential needed for delegated exchange is referenced from Key Vault. It is not embedded in the container image or supplied as a business tool argument. Terraform receives references and public-key material where appropriate. However, provider-generated Terraform state can still contain sensitive storage details. “Credential values are bootstrapped outside Terraform” is not the same claim as “Terraform state is harmless.”

### Why Azure Container Apps was selected

The service is a small containerized HTTP API with a bounded asynchronous query pattern. Container Apps provides managed hosting, HTTPS ingress, managed-identity integration, revision-based deployment, and scaling controls without requiring this project to operate a Kubernetes control plane. Those capabilities fit the reference's needs and reduce the hosting work a client must take on. [Container Apps overview](https://learn.microsoft.com/en-us/azure/container-apps/overview).

This is a workload-specific choice. The reference does not contain a benchmark proving that this platform is best for every MCP workload. A client with different network, tenancy, latency, long-running workflow, or platform-standard constraints may make a different choice. The contract that matters is an authenticated remote service with reproducible deployment and verified behavior.

**Transition:** “We can now inspect the whole chain through one ordinary question, then check the evidence rather than judging only the wording.”

## 25:00–43:00 — Demonstrate the answer and its evidence

### Keep the live sequence to eighteen minutes

| Demo-relative time | On screen | Explain or verify |
| --- | --- | --- |
| 00:00–02:00 | Scenario and provenance notice | The chosen customer and issue are approved demonstration records; identify generated data |
| 02:00–04:00 | Preflight result and configured client connection | The intended cloud service and Fabric target are ready for this rehearsal |
| 04:00–07:00 | Fresh client conversation | Ask one ordinary combined question and follow its query to completion |
| 07:00–11:00 | Answer beside approved source evidence | Check identity, dates, statuses, engineering activity, commercial grain, and uncertainty |
| 11:00–14:00 | Fabric items and published selections | Show the two lakehouses, meaningful relationships, instructions, and publication boundary |
| 14:00–16:00 | Sanitized cloud diagnostics | Show request/job completion, readiness, and the distinction between service health and Fabric access |
| 16:00–18:00 | Acceptance summary | State what this run proved, what it did not prove, and the next delivery requirements |

Start a fresh client conversation for the ordinary-question proof. A previous conversation can contain corrective guidance or cached context. Do not paste an expected answer, numeric values, a hidden join recipe, or a target table into the question. The service's published instructions should carry the integration rules.

The runbook contains the canonical prompt. The presenter fills the approved customer and issue placeholders outside this portable paper:

> How does Jira issue [ISSUE KEY] affect [CUSTOMER NAME]? Combine its recorded Jira status, related GitHub pull request and commits, and Snowflake ARR, renewal date, and latest dated health score in one answer. Does the available evidence establish that a fix was released? Cite the source record identifiers and clearly distinguish simulated data.

The question names the business evidence to examine. It supplies no expected values, join recipe, or corrective feedback. A broader renewal-planning question can be a later discussion extension; do not count an unrehearsed extension as part of the verified primary demonstration.

### Read the response as an analyst

First, confirm that the response used the intended customer identity. A similar display name is insufficient if the account keys disagree. Then check the issue and case anchors, source dates, exact Jira status, and any referenced engineering activity.

Next, inspect the commercial context. Does the answer identify the relevant contract grain and currency? Does it use the latest defined health observation and show its date? Does it accidentally multiply one contract's value across multiple issues or cases? The answer must remain truthful when a relationship is missing or a support case is older than the current engineering record.

Finally, inspect the conclusion. A generated commit can demonstrate a join, but not a real production deployment. An open Jira issue and a merged pull request can coexist. A dated health score and a renewal date can guide investigation, but do not establish churn probability. If release evidence is absent, “release status unknown” can be the most useful answer.

### Show source evidence, not a wall of raw data

The verification view should contain only the approved rows and fields needed to inspect the answer. Do not display a credential pane, full environment export, unrestricted table dump, raw authentication log, or Terraform state on the shared screen.

In the read-only MCP Apps evidence view, returned CSV field names and values appear literally under the returned attachment name. Generated explanations remain separately labeled; Claude's accompanying prose still needs source review. The view receives the existing owner-bound result and adds no source queries, permissions, or actions. Its demonstration notice follows the deployment profile; source-specific labels and dates still matter.

Before presenting, verify this view in the target client and consult [current live status](../LIVE_STATUS.md). Showing exact fields does not validate the source, joins, or business conclusion. Assess facts and provenance independently, and record a wrong first answer as a failed attempt.

### Inspect Fabric without confusing authoring and consumption

Show the engineering and Snowflake landing lakehouses as separate source surfaces. Show that the published agent selected the required tables and columns. Then show a small entity and relationship example in the ontology definition or UI.

Explain that creating an item, saving a draft, publishing it, and querying the published item are distinct operations. A draft can look correct while the published agent still uses an older configuration. The deployment workflow therefore reads back definitions and selections instead of treating a successful write response as sufficient.

The current direct ontology MCP authorization problem must remain visible in the acceptance summary. An ontology definition that exists and is bound correctly does not prove that the cloud caller can initialize that separate endpoint. The working combined data-agent route must not be presented as proof of that unresolved route.

### Explain the cloud view in two minutes

Use one completed query's sanitized operational events. Show that the request reached the remote service, delegated upstream work completed, and the result was retrieved. Keep the business question and answer outside general logs.

Then explain the two health checks. Liveness shows that the service process can respond. Readiness includes a bounded private-storage check. Neither substitutes for a real Fabric query. The reference has already encountered a paused Fabric capacity while the Azure API and storage checks stayed healthy; that is why the preflight and incident runbook include the downstream capacity and data path.

### Handle an unexpected failure honestly

Follow the runbook's bounded recovery. Retain a concrete query identifier and poll its terminal result before submitting another question. An observation delay does not establish that the server stopped. Do not refresh credentials, change grants, or restart shared capacity live in front of the client to make the demonstration appear successful.

If the live demonstration cannot complete, explicitly identify a recorded walkthrough as recorded. State its date and the scope of its evidence. A recorded fallback is useful for explaining architecture; it does not convert the failed live attempt into a passing acceptance result. The original failed outcome remains part of the rehearsal record.

**Transition:** “We have seen the behavior. Now we need to explain how a client recreates and owns the system.”

## 43:00–52:00 — Explain deployment and operating ownership

### Separate three deployment concerns

The reference has Azure, Fabric, and Snowflake infrastructure boundaries. Treat their ownership and state separately. Terraform, REST publication, ingestion, and testing have different jobs; describing all of them as one Terraform apply would hide important dependencies.

| Boundary | What this project controls | What remains external or separately controlled |
| --- | --- | --- |
| Azure runtime | Container hosting, registry, managed identity, job storage, vault references, network/logging configuration, and optional monitoring | Tenant prerequisites, approved app consent and credentials, protected state, chosen notification recipients, and the user's Fabric rights |
| Fabric items | The bootstrap creates the reference topology; Terraform adopts the authored item inventory and supported definitions/metadata | Existing capacity, workspace/capacity policy, source connections, credentials, source records, and definition surfaces owned by the REST workflow |
| Snowflake | Database/schema and table schemas, dedicated reader role/user, and exact reader grants | Existing account and warehouse, administrator authentication, private key, seeded rows, credential renewal, and source operating policy |

### The staged deployment story

First, the operator checks prerequisites and supplies a reviewed, non-secret specification. The capacity, source connections, and private input bundle must already be suitable. The bootstrap fails before cloud mutation if required inputs are missing.

Second, a plan identifies the intended Fabric target and item actions. Creation records the real service-returned identifiers in a journal. Repeating a command uses those recorded identities and refuses unexpected name collisions. It does not silently adopt an unrelated item because the display name happens to match.

Third, the workflow stages approved customer/support inputs, initializes expected Eventhouse schemas, submits one combined refresh, and follows its actual job handle. After it finishes, engineering and Snowflake verifiers inspect the live targets. Publication rebinds the ontology, discovers table/column identifiers, saves the agent configuration, publishes it, and verifies the readback.

Fourth, generated runtime bindings carry the actual workspace and item identifiers together with the exact published agent tool name into the Azure configuration. Correct item identifiers paired with a tool name from another deployment can still fail. The offline binding step checks the tenant and refuses to overwrite an existing destination.

Fifth, Terraform adopts the created Fabric items into a separate state. A reviewed plan must show the intended imports and no unexpected replacements or deletions. A subsequent full plan checks for remaining resource and output changes. The final step is an authenticated business query with independent answer review. Provisioning, publication, and a no-change plan are important milestones, not substitutes for that end-to-end result.

### Explain why some definitions use REST

The pinned Fabric module deliberately manages ontology and data-agent item metadata while their Generation 2 definition and publication workflow remains in versioned REST automation. This is an explicit ownership boundary in this repository. It avoids pretending that the selected provider configuration reproduces definition paths it does not manage.

The resulting deployment can still be repeatable: use versioned templates, readback, hashes, journals, guarded retries, and a known owner for each surface. Do not let Terraform and a REST publisher both overwrite the same definition without a deliberate coordination design. Revisit the boundary when changing provider versions or platform contracts.

### Explain Snowflake administration separately from reading

The deployment identity needs administrative authority to manage the adopted objects and grants. The Fabric application reader has a different role: usage on the required parents and read access to the six selected tables. It does not receive account-wide ownership, future-table access, or permission to grant its privileges onward.

Terraform receives the reader's public key. The private key stays with the approved Fabric connection workflow and protected operator storage. The reader's initially bounded lifetime is preserved by routine applies; an apply is not an implicit access renewal. Expiry and rotation need an operator and a deliberate action.

### Explain the network boundary accurately

The reference keeps Key Vault and Storage public network access disabled with their Network Security Perimeter associations enforced. The configured perimeter admits managed-identity traffic from the selected subscription, while resource-scoped RBAC determines what a particular identity can do. The subscription admission rule is broader than a single-identity network allowlist.

Log Analytics is associated in Transition/Learning mode. It is not perimeter-enforced. This design uses the supported service endpoints under the perimeter configuration; it is not a private-endpoint/VNet deployment. Microsoft's documentation distinguishes enforced rules from transition behavior, so the presenter must not collapse them into a claim that every component is private-network-only. [Network Security Perimeter access modes](https://learn.microsoft.com/en-us/azure/private-link/network-security-perimeter-transition).

### Explain cost as a set of drivers

The cost conversation includes Fabric capacity and workload consumption, Snowflake warehouse work during refresh or replication, OneLake and Azure storage, Container Apps resources and requests, registry use, and operational logging. AI-client licensing and data-governance requirements may add separate commercial considerations.

Container Apps billing depends on the chosen plan and running resources. Its official billing guidance distinguishes compute and request charges and notes additional services. Do not use a platform free grant or the possibility of scale-to-zero as a promise that this deployed solution is free. The reference maintains a running service and depends on separate Fabric and Snowflake resources. [Container Apps billing](https://learn.microsoft.com/en-us/azure/container-apps/billing).

For a client estimate, record the region, currency, capacity choice, operating hours, refresh frequency, query volume and duration, storage retention, and log volume. Price the resulting quantities using the client's current offers and rates. Measure a representative workload before claiming cost per answered question or a performance advantage. The repository is not a current price quotation or a proof of savings from mirroring.

### Make operating ownership concrete

Assign responsibility for source freshness, Fabric capacity availability, credentials, monitoring, incidents, cost review, and recovery. The current reference has manual refresh and operator ownership. Its enabled monitoring can report query failures and zero replicas, but with no notification actions configured, no one is paged automatically.

Protect state, backups, plans, and credential handoffs. The reference's protected local state supports a single operator. A shared deployment requires a separately secured backend with locking and appropriate recovery. The application credential and the Snowflake reader have different expiration and rotation paths.

Roll back a tested immutable application image with compatible configuration. That restores application code; it does not reverse source writes, grants, or a data-schema migration. During a failure, preserve the existing job and its terminal result. Avoid automatic replay of a potentially expensive or ambiguous business operation.

**Transition:** “A client can now evaluate the system as an operating product, with evidence and explicit responsibilities.”

## 52:00–60:00 — Use the discussion to qualify the pilot

Begin with one question: “Which decision should the pilot improve, and what evidence would make its answer trustworthy?” Then connect the client's answer to source mapping, freshness, access, and evaluation. Capture a small acceptance set rather than agreeing that the system should answer everything the company knows.

Use the following responses as concise starting points. Expand only the topics the client needs.

### “Does this query Jira, GitHub, and Snowflake live?”

The demonstrated question reads the prepared Fabric sources. The Jira integration runs during refresh, the reference GitHub activity is generated, and the Snowflake tables are copied into OneLake. Source and observation dates must remain visible. A requirement for fresher data changes ingestion and operations; it is not solved by describing a snapshot as live.

### “Are we locked into Claude?”

The service exposes an authenticated remote MCP interface. Claude is the verified client in the recorded demonstration. Other compatible clients require their own approved OAuth configuration and end-to-end validation; protocol compatibility alone is not evidence that a particular client handles this authentication and polling contract correctly.

### “Can it change Jira or fix an issue?”

This reference exposes read-only tools and answers questions. It does not create tickets, merge code, update commercial records, or deploy fixes. Adding actions would require a separate authorization, confirmation, idempotency, audit, and recovery design. A read-only query architecture should not be advertised as an action system.

### “Is the ontology essential to every answer?”

The ontology expresses entities, relationships, and interpretation rules, and the agent uses published context and selected data sources. The agent can reconcile source queries using declared keys. The separate ontology MCP route is a distinct integration and currently has an unresolved authorization issue. Do not infer the success of that route from a successful combined agent answer.

### “Are official Fabric skills and Osmos doing all the work?”

Official Fabric skills guide an assistant's authoring workflow. They are instructions used during development, not a deployed runtime that automatically owns every component. This project also contains custom deployment, verification, Terraform, and MCP code. [Microsoft Fabric Skills](https://github.com/microsoft/skills-for-fabric).

Project Osmos is a separate Fabric data-engineering agent capability and is not deployed or invoked by this workflow. Microsoft documents persistent tasks that can create and test Spark notebooks, transform data, and validate results under the reviewed access context. It remains preview. It could be evaluated for a deliberate engineering task; it does not replace choosing an ingestion path or verifying the resulting data. [Project Osmos overview](https://learn.microsoft.com/en-us/fabric/data-engineering/data-engineering-agent-overview).

### “Why not use Snowflake shortcuts?”

The existing source tables are ordinary Snowflake tables, and the implemented path is Copy. Native mirroring is relevant to evaluate for those tables; it replicates data into OneLake. A shortcut can reference that mirrored data. Direct Iceberg shortcuts require compatible underlying table files and storage access. Neither alternative has been validated for this deployment, and the initial comparison should have happened before selecting Copy.

### “Does sign-in mean everyone can see the same answers?”

No shared all-data identity is intended for business queries. The API validates the calling user and client, Fabric evaluates delegated data access, and result retrieval checks the job owner. However, intention and offline tests are not enough: the live distinct-user ownership and downstream-denial checks still need completion. State that evidence boundary plainly.

### “What happens when a user's token expires?”

A genuine token was observed to work, then receive rejection after its real expiry, followed by a successful fresh sign-in by the same user. That is a bounded live check. Long-running work remains subject to the application's deadlines and downstream authentication behavior; the service does not persist bearer tokens in job storage as a shortcut around expiry.

### “What happens if Fabric is unavailable while Azure looks healthy?”

The query can fail even while the API and storage readiness checks pass. Operators need a downstream query signal and a capacity/source check, not only a process health badge. The runbook preserves the failed operation and directs diagnosis by stage. The customer should nominate the owner of that dependency and its operating schedule.

### “Can we deploy from the repository into our environment?”

The project includes a parameterized reference bootstrap, Terraform ownership, and a curated implementation package. The receiving environment must supply compatible authorized source connections, capacity, credentials, and private input data. Production schemas and identifiers require mapping and validation. A clean reference deployment and a repeatable second run are useful evidence, not a promise of a one-click migration of arbitrary enterprise data.

### “Can we share the entire repository with another customer?”

The development repository contains historical data and evidence whose redistribution rights need separate review. The client package is a curated implementation archive that excludes those trees, secrets, state, and screenshots. GitHub's automatically generated source archives still represent the full tracked repository. An MIT license on implementation code does not grant rights to every embedded dataset, logo, or third-party artifact.

### “What would make this production ready for us?”

Start with the client's specific sources, users, availability expectations, and governance rules. Complete the unchanged deployment, source-fidelity, authentication, authorization, query-quality, resilience, and operational handoff checks in that target. Resolve the ontology integration if it remains in scope, and retain evidence for the exact release revision. Record preview dependencies and their support implications rather than replacing them with a generic production-ready label.

## Component reference for follow-up questions

Use this table when a client points at the architecture and asks, “Why is that box here?”

| Component | Responsibility in this reference | Input and output | What to inspect | Common misunderstanding to prevent |
| --- | --- | --- | --- | --- |
| Source connections | Authenticate the refresh to approved sources | Connection reference and source request become retrieved records | Intended source, connection test, scope, expiry | A connection identifier is not a credential or proof of data correctness |
| Jira pipeline | Obtain engineering records with the expected REST contract | Source responses become staging records | Pagination, job result, timestamps, schema | A green run does not prove every business record is present |
| GitHub generation pipeline | Build repeatable synthetic development context | Jira references become generated repositories, PRs, and commits | Exact links, synthetic flags, generation time | Generated activity is not a real repository integration |
| Eventhouse and KQL database | Stage and query engineering-oriented records | Ingested/generated records become queryable staging data | Database parent, table schema, current query results | Eventhouse does not make a manually refreshed source real-time |
| Normalization notebook | Materialize the engineering contract in Fabric | Staged data and approved CRM inputs become typed Delta tables | Notebook definition, target lakehouse, schema/content verification | Normalization must not guess missing relationships |
| Engineering lakehouse | Hold normalized engineering and customer/support tables | Typed source records become selected queryable tables | Keys, dates, physical types, active table view | Its presence does not prove publication or access |
| Snowflake source schema | Hold the six synthetic scenario datasets | Seeded scenario rows become scoped reader queries | Table contract, uniqueness, grants, bounded lifetime | Informational source keys do not replace data validation |
| Snowflake Copy pipeline | Materialize source tables in OneLake | Authorized reads become typed landing tables | Staging, conversions, run result, independent comparison | Copy is distinct from mirroring and direct Iceberg shortcuts |
| Snowflake landing lakehouse | Preserve a separate commercial source surface | Copied tables become selected queryable data | Complete values, types, references, provenance | A copied table is not a per-question live Snowflake query |
| Combined refresh pipeline | Coordinate dependent Fabric activities | One submitted job becomes a recorded terminal refresh | Real job handle, dependencies, notebook completion | A local process need not remain connected after submission |
| Fabric ontology | Model entities, relationships, and interpretation rules | Bound source properties become business context | Exact keys, relationships, rule text, definition readback | A model diagram is not a successful direct MCP authorization test |
| Published data agent | Query selected sources using business instructions | Ordinary question becomes source queries and a reconciled answer | Published selections, instructions, returned evidence | A draft save is not publication or answer-quality proof |
| AI client | Ask questions, invoke tools, and present evidence | User question becomes tool calls and a displayed answer | Correct connection, terminal query status, faithful paraphrase | Fluent wording is not evidence of a correct join |
| Remote MCP application | Validate calls, restrict tools, and manage query jobs | Authenticated request becomes bounded delegated work | Audience/client/scope checks, tool allowlist, target bindings | It does not expose a general shell or arbitrary URL proxy |
| Microsoft Entra ID | Authenticate clients/users and issue delegated tokens | Sign-in and token exchange become audience-specific tokens | Intended tenant/app/permissions, safe error categories | Token issuance alone does not establish Fabric execution access |
| Container Apps | Host the remote HTTP service and its revisions | Immutable image and configuration become serving replicas | Image digest, actual ready revision, traffic, health | The presenter's Mac is not the cloud server |
| Managed identity | Access the service's approved Azure infrastructure | Application identity becomes scoped resource access | Resource RBAC and intended identity selection | It is not the signed-in user's Fabric authority |
| Key Vault | Hold backend credential material referenced by the service | Protected credential versions become runtime references | Consumer adoption, expiry, rotation procedure | A vault reference does not mean every other artifact is secret-free |
| Private Blob job store | Persist owner-bound state and temporary results | Job execution becomes running/completed/failed records | Ownership, leases, retention, explicit interruption | Persistent jobs do not imply persisted bearer tokens or automatic query replay |
| Container Registry | Hold the deployable image | Reviewed source build becomes an immutable image digest | Exact digest and build source | A mutable tag alone is not a release identity |
| Log Analytics and alerts | Support bounded operational diagnosis | Safe events and metrics become observable conditions | Failure stage, timestamps, enabled rules, notification actions | Portal-visible alerts do not mean somebody receives a page |
| Terraform and REST publisher | Reproduce and own distinct deployment surfaces | Reviewed configuration becomes infrastructure and published definitions | Plan, state, journal, readback, post-apply result | One tool does not own every row, credential, and definition |

## The acceptance conversation to finish before handoff

The presenter should be able to point to authoritative evidence for each line below. Do not turn an unchecked line into a slide badge.

| Requirement | Evidence that can establish it | Boundary of the present reference |
| --- | --- | --- |
| Repeatable deployment | Clean-target inventory, publication/readback, and an idempotent second run | Demonstrated for the reference inputs; a customer's different contract still needs adaptation |
| Source fidelity | Independent values, schemas, counts, keys, and reference comparisons | Keep the source snapshot and comparison time with the result |
| Combined answer | Fresh ordinary question and independent factual/provenance review | A passing bounded case is not a general answer-accuracy guarantee |
| Remote execution | Authenticated calls through deployed HTTPS without a local stdio bridge | The combined agent route is observed; the separate ontology route remains unresolved |
| Authentication | Live negative checks using appropriate real credentials, plus exact positive controls | Anonymous, real expiry, and controlled client denial/restoration have evidence; other independent cases remain unfinished |
| User authorization | A valid second user cannot retrieve another user's result or query inaccessible Fabric data | Requires a suitable existing consenting test user and effective-rights review |
| Network and infrastructure access | Readback plus allowed/denied data-plane evidence | Preserve the enforced Key Vault/Storage and distinct Log Analytics modes |
| Recovery | Bounded restart/revision/rollback evidence with retained results | Does not prove every outage, data migration, or credential-rotation scenario |
| Operations | Named owners, source schedule, credential handling, escalation, cost review, and monitoring behavior | Manual ownership and portal-only notifications must be explicit |
| Distribution | Exact revision, CI, curated archive, hashes, license/notice review, and release verification | No final client release is established while required gates remain open |

Close with the agreed pilot outcome, the owner of each unresolved dependency, and the evidence that will authorize the next stage. The useful outcome of the deep dive is a shared understanding of the system's behavior and delivery boundary, supported by a demonstration that can be inspected and repeated.

## Reading and supporting material

- [Architecture and diagrams](../architecture.md)
- [Client deployment procedure](../client-deployment.md)
- [Data integration choices](../data-integration-options.md)
- [Join and evidence contract](../COMPANY_BRAIN_JOINS.md)
- [Live access validation](../access-validation.md)
- [Cloud operator handoff](../cloud-operations.md)
- [Release acceptance and distribution rules](../RELEASING.md)
- [Source map for this paper](source-map.md)

Platform documentation and implementation status should be refreshed before a client session. Keep the presenter paper, demo runbook, architecture, source revision, and rehearsal receipt together so the explanation and the demonstration refer to the same system.
