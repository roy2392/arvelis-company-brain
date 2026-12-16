"""Invoke the identical MCP tool for two simulated portfolios and a denied control."""
import asyncio, sys, json, os
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from .model import HERE


async def call(persona,live):
    args=['-m','pilot.mcp_server','--persona',persona]
    if live:
        args+=['--live']
    params=StdioServerParameters(command=sys.executable,args=args,env={'PYTHONPATH':os.environ.get('PYTHONPATH','')})
    async with stdio_client(params) as streams, ClientSession(*streams) as s:
        await s.initialize()
        tools=(await s.list_tools()).tools
        assert len(tools)==1 and tools[0].annotations.readOnlyHint and not tools[0].inputSchema['properties']
        r=await s.call_tool('my_emea_renewals',{})
        assert not r.isError, r.content
        return r.structuredContent


async def check(live):
    a,b,x=await asyncio.gather(*(call(p,live) for p in 'ABX'))
    assert a['exposed']==114000 and b['exposed']==42000
    expected=json.loads((HERE/'evidence'/'bindings.json').read_text())
    for result in (a,b):
        assert result['ontologyId']==expected['id'] and result['definitionHash']==expected['sha256']
        assert set(result['joinPaths'])=={'OwnedBy','ContractForCustomer','HealthForCustomer'}
    assert x['status']=='withheld' and not {'rows','exposed','total'} & x.keys()
    for source,target in ((a,b),(b,a)):
        assert all(r['id']+'"' not in json.dumps(target) and r['name'] not in json.dumps(target) for r in source['rows'])
    result=[{k:r[k] for k in ['persona','status','exposed','count','readMode','ontologyId','definitionHash','joinPaths'] if k in r} for r in (a,b,x)]
    print(result)
    if live:
        (HERE/'evidence'/'mcp.json').write_text(json.dumps(result,indent=2))


if __name__=='__main__':
    asyncio.run(check('--live' in sys.argv))
