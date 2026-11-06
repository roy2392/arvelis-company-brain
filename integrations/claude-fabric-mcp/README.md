# Claude Desktop bridge to Fabric IQ

This locally authored compatibility bridge forwards a small set of read-only tools to Microsoft's authenticated Fabric MCP endpoints. It uses the official MCP Python SDK. It is scoped to the configured workspace, ontology, and published data agent; it is not an official Claude extension.

## Configure

Install the repository requirements into `.venv` and sign in through Azure CLI for the tenant in `config/demo.json`. The bridge finds `az` on PATH, including common macOS installation paths. It requests a current Fabric token for each operation and keeps the token in memory.

Merge the following two server entries into Claude Desktop's configuration, replacing `/absolute/path/arvelis-company-brain` with the actual checkout. Preserve unrelated MCP registrations. No token belongs in this configuration.

```json
{
  "mcpServers": {
    "arvelis-fabric-iq-ontology": {
      "command": "/absolute/path/arvelis-company-brain/.venv/bin/python",
      "args": ["/absolute/path/arvelis-company-brain/integrations/claude-fabric-mcp/server.py", "ontology"]
    },
    "arvelis-fabric-data-agent": {
      "command": "/absolute/path/arvelis-company-brain/.venv/bin/python",
      "args": ["/absolute/path/arvelis-company-brain/integrations/claude-fabric-mcp/server.py", "agent"]
    }
  }
}
```

For a different environment, supply `ARVELIS_CONFIG` or the `FABRIC_TENANT_ID`, `FABRIC_WORKSPACE_ID`, `FABRIC_ONTOLOGY_ID`, `FABRIC_AGENT_ID`, and `FABRIC_AGENT_TOOL_NAME` environment overrides. The data-agent tool name must match the name discovered from the published endpoint.

## Allowed tools

| Mode | Tools |
| --- | --- |
| Ontology | `ask_ontology`, `list_ontology_entities`, `list_ontology_rules` |
| Data agent | The configured published data-agent tool |
| Local helper | `get_ontology_query_result` retrieves an in-memory ontology query |

Unknown remote tools are not exposed. Redirects are disabled. Errors from background requests expose an error type, not the underlying exception text. `ask_ontology` returns a query ID quickly; poll it until completion instead of submitting the same question again. Jobs last for the current process and are cleared on restart.

## Verify

Offline bridge tests are part of `python -m unittest discover -s tests`. A live verification uses the same installed Python environment as the bridge:

```sh
.venv/bin/python scripts/test_claude_fabric_mcp.py
```

This discovers the tools, reads a CustomerAccount entity, and asks the published agent about Ainsley Financial. It writes new results to ignored `outputs/`. It does not modify Claude configuration or Fabric resources.

The November 1 demonstration returned CA-2495 and LS-1697 with two PRs and four distinct commits in total, labeled synthetic. This is historical evidence, not a fresh service check. See `evidence/2026-11-01` and the [verified Claude conversation](https://claude.ai/chat/4c7c36fc-e665-4b80-b935-c29ad2653a0f).

## Official references

- [Fabric ontology MCP server](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-ontology-mcp-server)
- [Fabric data-agent MCP server](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-mcp-server)
- [MCP Python SDK](https://py.sdk.modelcontextprotocol.io/get-started/real-host/)
