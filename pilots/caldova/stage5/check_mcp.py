"""Bind to ephemeral loopback, exercise real HTTP MCP clients, release the socket."""
import asyncio
import json
import socket
import sys
from contextlib import asynccontextmanager
from datetime import datetime,timezone
from pathlib import Path

import httpx
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from .gateway import Gateway, TOOLS, MAX_BODY
from .review import review

HERE=Path(__file__).resolve().parent


@asynccontextmanager
async def host(gateway):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(gateway,access_log=False,log_level='error',ws='none'))
        task=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            while not server.started:
                if task.done():
                    raise RuntimeError('Local server unavailable')
                await asyncio.sleep(.02)
            yield f'http://127.0.0.1:{port}/mcp'
        finally:
            server.should_exit=True
            await task


async def call(url,key):
    async with httpx.AsyncClient(headers={'Authorization':'Bearer '+key},timeout=110,trust_env=False) as client:
        async with streamable_http_client(url,http_client=client,terminate_on_close=False) as (read,write,_):
            async with ClientSession(read,write) as s:
                await s.initialize()
                tools=(await s.list_tools()).tools
                assert {t.name for t in tools}==set(TOOLS)
                assert all(t.annotations.readOnlyHint and not t.inputSchema['properties'] for t in tools)
                results=[]
                for tool in TOOLS:
                    reply=await s.call_tool(tool,{})
                    assert not reply.isError
                    results.append(reply.structuredContent)
                return results


async def controls(url,g):
    key=g.issue('B')
    request={'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':TOOLS[1],'arguments':{'persona':'A'}}}
    async with httpx.AsyncClient(trust_env=False) as c:
        async def check(ticket,expected,body=None,extra=None):
            h={'Authorization':'Bearer '+ticket,**(extra or {})}
            result=await c.post(url,content=body or json.dumps(request),headers=h)
            assert result.status_code==expected and not result.content, result.status_code
        for bad in ('bad',g.issue('A',ttl=-1),g.issue('A',audience='Work IQ')):
            await check(bad,401)
        await check(key,403,extra={'Origin':'https://example.invalid'})
        await check(key,400)
        await check(key,413,b'x'*(MAX_BODY+1))
        g.limit=len(g.usage['B'])
        await check(key,429)


async def main(live):
    g=Gateway(live)
    async with host(g) as url:
        a,b=await asyncio.gather(*(call(url,g.issue(p)) for p in 'AB'))
        assert a[0]['exposed']==114000 and b[0]['exposed']==42000
        for x,y in ((a,b),(b,a)):
            assert not {r['id'] for r in x[0]['rows']} & {r['id'] for r in y[0]['rows']}
        assert b[1]==a[2]==b[2]=={'simulation':True,'status':'denied'}
        assert a[1]==dict(review('A'),readMode='Fabric operator read' if live else 'offline fixture'),a[1]['status']
        await controls(url,g)
    report={'checkedAt':datetime.now(timezone.utc).isoformat(),'transport':'MCP Streamable HTTP on loopback',
            'review':a[1],'control':b[1],'renewals':[x[0]['exposed'] for x in (a,b)],
            'margin':[x[2]['status'] for x in (a,b)],'audit':list(g.audit)}
    print(report['review']['readMode'],report['renewals'],len(a[1]['deals']),'deals',report['margin'])
    if live:
        (HERE/'results.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    asyncio.run(main('--live' in sys.argv))
