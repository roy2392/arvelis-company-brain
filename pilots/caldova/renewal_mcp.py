"""Local stdio only. Never connects to customer systems."""
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from renewal import read_snapshot, report

server = FastMCP("Arvelis renewal replay")


@server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
def renewal_risk(quarter: Literal["Q4 2026","Q1 2027","Q2 2027"],
                 scope: Literal["all","my-emea"], days: Literal[7,90]) -> dict[str, Any]:
    """Synthetic Arvelis usage declines and associated ARR, as of 4 Nov 2026.
    Use scope my-emea for personal or regional requests. Never silently widen
    the requested scope or shorten the requested period. No churn prediction.
    """
    return report(read_snapshot(), quarter, scope, days)


if __name__ == "__main__":
    server.run(transport="stdio")
