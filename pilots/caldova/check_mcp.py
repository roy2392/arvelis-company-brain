"""Use the SDK client to check the actual local stdio transport."""
import asyncio
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check():
    params = StdioServerParameters(command=sys.executable,
                                   args=[str(Path(__file__).with_name("renewal_mcp.py"))])
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        await session.initialize()
        tools = (await session.list_tools()).tools
        assert len(tools) == 1 and tools[0].annotations.readOnlyHint
        for scope, days in [("all", 7), ("my-emea", 90)]:
            result = await session.call_tool("renewal_risk", dict(quarter="Q1 2027", scope=scope, days=days))
            assert not result.isError, result.content
            data = result.structuredContent
            if days == 7:
                assert data["exposed"] == 156000 and data["rows"][0]["id"] == "acct-31"
            else:
                assert data["status"] == "unavailable" and not {"rows", "exposed"} & data.keys()
            print(scope, days, data["status"])


if __name__ == "__main__":
    asyncio.run(check())
