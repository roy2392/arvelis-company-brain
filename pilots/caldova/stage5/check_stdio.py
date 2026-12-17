"""Smoke test the client-facing local subprocess."""
import asyncio
import sys
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
from .gateway import TOOLS


async def check(persona):
    params=StdioServerParameters(command=sys.executable,args=['-m','stage5.gateway','--persona',persona])
    async with stdio_client(params) as streams, ClientSession(*streams) as client:
        await client.initialize()
        assert {t.name for t in (await client.list_tools()).tools}==set(TOOLS)
        r=await client.call_tool('q3_sales_review',{})
        assert not r.isError
        if persona=='A':
            assert len(r.structuredContent['deals'])==3
        else:
            assert r.structuredContent=={'simulation':True,'status':'denied'}
        print(persona,r.structuredContent['status'])


if __name__=='__main__':
    for user in 'AB':
        asyncio.run(check(user))
