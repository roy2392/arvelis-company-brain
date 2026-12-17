"""Local MCP caller. No model-controlled URLs, arguments, auth or resource identifiers."""
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from stage5.gateway import TOOLS
from .cloud import guard


async def lookup(url,key,operation,*,catalog=TOOLS):
    guard(operation in catalog)
    async with httpx.AsyncClient(headers={'Authorization':'Bearer '+key},timeout=100,trust_env=False) as client:
        async with streamable_http_client(url,http_client=client,terminate_on_close=False) as (read,write,_):
            async with ClientSession(read,write) as session:
                await session.initialize()
                tools=(await session.list_tools()).tools
                guard(len(tools)==len(catalog) and set(t.name for t in tools)==set(catalog))
                guard(all(t.annotations.readOnlyHint and not t.inputSchema['properties'] for t in tools))
                reply=await session.call_tool(operation,{})
                guard(not reply.isError)
                return reply.structuredContent
