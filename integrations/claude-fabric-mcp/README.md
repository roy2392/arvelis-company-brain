# Claude Desktop bridge to Fabric IQ

This locally authored compatibility bridge forwards a small set of read-only tools to Microsoft's authenticated Fabric MCP endpoints. It uses the official MCP Python SDK. It is scoped to the configured workspace, ontology, and published data agent; it is not an official Claude extension.

## Configure

This bridge is the supported way to connect Claude to Company Brain. It talks
only to Microsoft's Fabric IQ MCP endpoints; no hosted service sits in between.

1. Install the repository requirements into `.venv`.
2. Sign in as the user who will ask questions:
   `az login --tenant <tenant-id> --allow-no-subscriptions`. The bridge finds
   `az` on PATH, including common macOS install paths, and requests a fresh
   Fabric token for each operation. Tokens stay in memory.
3. Write a private JSON file (outside Git) for the target environment:

   ```json
   {
     "tenant_id": "<tenant-id>",
     "workspace_id": "<workspace-id>",
     "ontology_id": "<ontology-id>",
     "agent_id": "<data-agent-id>",
     "agent_tool_name": "DataAgent_<PublishedAgentName>"
   }
   ```

   Copy the values from the deployment's generated `runtime-config.json`. The
   tool name must match the name discovered from the published endpoint.

4. Register both modes in Claude Desktop, replacing the paths with this
   checkout and your config file. Preserve unrelated MCP registrations.

   ```json
   {
     "mcpServers": {
       "arvelis-fabric-data-agent": {
         "command": "/absolute/path/arvelis-company-brain/.venv/bin/python",
         "args": ["/absolute/path/arvelis-company-brain/integrations/claude-fabric-mcp/server.py", "agent"],
         "env": {"ARVELIS_CONFIG": "/absolute/path/private/company-brain.json"}
       },
       "arvelis-fabric-iq-ontology": {
         "command": "/absolute/path/arvelis-company-brain/.venv/bin/python",
         "args": ["/absolute/path/arvelis-company-brain/integrations/claude-fabric-mcp/server.py", "ontology"],
         "env": {"ARVELIS_CONFIG": "/absolute/path/private/company-brain.json"}
       }
     }
   }
   ```

   For Claude Code, register the same commands:

   ```sh
   claude mcp add arvelis-fabric-data-agent \
     -e ARVELIS_CONFIG=/absolute/path/private/company-brain.json -- \
     /absolute/path/arvelis-company-brain/.venv/bin/python \
     /absolute/path/arvelis-company-brain/integrations/claude-fabric-mcp/server.py agent
   ```

5. Fully quit and reopen Claude Desktop so it reloads the configuration. The
   [MCP SDK host guidance](https://py.sdk.modelcontextprotocol.io/get-started/real-host/)
   also requires a host restart after configuration changes.

Without `ARVELIS_CONFIG` the bridge reads `config/demo.json`. Individual values
can also be overridden with `FABRIC_TENANT_ID`, `FABRIC_WORKSPACE_ID`,
`FABRIC_ONTOLOGY_ID`, `FABRIC_AGENT_ID` and `FABRIC_AGENT_TOOL_NAME`.

Use the data-agent tool for business questions. It uses the ontology as
context and returns a CSV resource with the answer. On 7 November 2026 the
ontology endpoint's `list_ontology_entities` worked, but `ask_ontology` returned
an empty response and did not complete.

## Allowed tools

| Mode | Tools |
| --- | --- |
| Ontology | `ask_ontology`, `list_ontology_entities`, `list_ontology_rules` |
| Data agent | The configured published data-agent tool |
| Local helper | `get_ontology_query_result` retrieves an in-memory ontology query |

Unknown remote tools are not exposed. Redirects are disabled. Errors from background requests expose an error type, not the underlying exception text. `ask_ontology` returns a query ID quickly; poll it until completion instead of submitting the same question again. Jobs last for the current process and are cleared on restart.

## Response presentation

Agent-mode results pass through [`presentation.py`](presentation.py) before
delivery. This corrects two presentation defects without recomputing joins or
changing the returned business facts:

- A generated `result_N.json` reference is corrected to `result_N.csv` only when
  the response actually contains an unambiguous canonical `file:///result_N.csv`
  resource with CSV MIME type. An actual JSON resource, conflicting same-stem
  resource, unknown filename or ambiguous path prevents that correction. Exact
  eligible inline references and relative/file Markdown links can be corrected;
  external URLs and links are preserved.
- A standalone demo-data notice explicitly labels all six Snowflake scenario
  categories: contract values including ARR and renewals, health observations,
  retention signals, the product-feature catalog, issue-feature links and
  customer feature demand. It distinguishes these from dated ingested Jira and
  support-case snapshots and does not imply actual requests, churn predictions,
  commitments, production fixes or deployments.

The notice requires the `response_provenance` profile in
[`config/demo.json`](../../config/demo.json) to match the configured and runtime
tenant, workspace, agent and landing lakehouse. A missing or mismatched profile
disables the notice; identity overrides do not automatically carry the demo
claim to an unrelated environment. Filename correction is separately justified
by the returned resources and does not depend on the demo profile. The notice
is added once to a successful nonempty result, never to an error or empty result.
Ontology-mode responses do not use this agent presenter.

Embedded resource payloads and URIs, metadata, structured output and errors
remain unchanged. Fenced/indented code, executable inline code, serialized JSON
and whole consistent CSV/TSV tables with identifier headers are treated as
opaque data. The presenter does not fill missing answer values, synthesize a
combined answer from attachments, or guess an unknown artifact. Unresolved
references remain unchanged and the separate delivery evaluator flags them;
leaving them unchanged is not an assertion that they are valid.

Microsoft's raw response may still misname CSV attachments as JSON or label
only some synthetic values. The fixed delivery boundary is the local MCP
result. Downstream clients should preserve its provenance notice and actual
resource names. That boundary does not certify a client's later paraphrase or
prove that the raw Microsoft service behavior changed.

Normal desktop use does **not** log raw responses. `make_server` has an optional
test-only `response_observer` callback that receives deep copies of upstream
and delivered result objects. The live test uses it to retain auditable
evidence; it does not capture authentication headers, tokens or the environment.

## Verify delivery end to end

Offline bridge and presentation tests are part of
`python -m unittest discover -s tests`. The complete delivery test requires a
fresh independent source-verification report, Azure CLI sign-in and the existing
external Snowflake reader key. Run from the repository root:

```sh
delivery_run="work/company-brain-delivery-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$delivery_run"

.venv/bin/python scripts/snowflake_fabric.py verify \
  --server asjbpbu-ow16151.snowflakecomputing.com \
  --private-key-file "$HOME/.config/arvelis-company-brain/arvelis_fabric_reader.p8" \
  --output "$delivery_run/source-verification.json"

.venv/bin/python scripts/test_company_brain_delivery.py \
  --verification "$delivery_run/source-verification.json" \
  --output "$delivery_run/stdio-e2e.json"
```

For encrypted-key configuration, see the
[operations runbook](../../docs/RUNBOOK.md). Neither command changes the cloud
data or Claude configuration. Use a new output path; the runner refuses to
overwrite an existing report or its capture directory.

The runner independently rereads active OneLake tables and sends three ordinary
business questions through the same server implementation in fresh MCP stdio
subprocesses. It adds no expected values, join guidance or formatting instructions
to those questions. Each observer capture retains the raw Fabric response and
the result delivered by the bridge. Hash comparison proves that the MCP client
received the same result the observer captured. A separate evaluator checks
filename references, complete affirmative synthetic-data scope and preservation
of original evidence; it does not call the presenter to manufacture its expected
answer.

Business correctness remains a separate check against live source rows. A
readable prose/table answer can leave the strict 14-column automatic comparison
at `needs-review`, even when presentation checks pass. The suite then records
`presentation-passed-business-review-required` and exits nonzero. Retain that
machine result and perform the separate direct-answer transcription review
described in the [join runbook](../../docs/COMPANY_BRAIN_JOINS.md); do not fill
missing answer facts from component files or relabel it an automatic pass.
Completed live outcomes belong in dated evidence and
[live status](../../docs/LIVE_STATUS.md), not in this procedure's existence.

## Basic connection smoke test

The earlier connection smoke test remains available:

```sh
.venv/bin/python scripts/test_claude_fabric_mcp.py
```

This discovers the tools, reads a CustomerAccount entity, and asks the published agent about Ainsley Financial. It writes new results to ignored `outputs/`. It does not modify Claude configuration or Fabric resources. It does not replace the raw-versus-delivered stdio proof above.

The November 1 demonstration returned CA-2495 and LS-1697 with two PRs and four distinct commits in total, labeled synthetic. This is historical evidence, not a fresh service check. See `evidence/2026-11-01` and the [verified Claude conversation](https://claude.ai/chat/4c7c36fc-e665-4b80-b935-c29ad2653a0f).

## Official references

- [Fabric ontology MCP server](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-ontology-mcp-server)
- [Fabric data-agent MCP server](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-mcp-server)
- [MCP Python SDK](https://py.sdk.modelcontextprotocol.io/get-started/real-host/)
