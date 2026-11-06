from fabric_api import ROOT
import asyncio,json,pathlib,sys
from datetime import timedelta
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT=pathlib.Path(__file__).resolve().parents[1]
BRIDGE=ROOT/'integrations/claude-fabric-mcp'
async def main():
 for mode in ['ontology','agent']:
  params=StdioServerParameters(command=sys.executable,args=[str(BRIDGE/'server.py'),mode])
  async with stdio_client(params) as (read,write):
   async with ClientSession(read,write,read_timeout_seconds=timedelta(seconds=330)) as session:
    await session.initialize()
    tools=await session.list_tools()
    print(mode,'tools:',[t.name for t in tools.tools],flush=True)
    if mode=='ontology':
     result=await session.call_tool('list_ontology_entities',{'entityName':'CustomerAccount'})
    else:
     result=await session.call_tool('DataAgent_ArvelisEngineeringAgent',{'userQuestion':'For Ainsley Financial, query the open Jira issues explicitly linked through support cases. Return Jira issue keys, distinct linked case count, PR count, and distinct commit count. Count PRs and commits only for the open issues. Say whether the GitHub data is synthetic and whether it proves a production fix. Keep the answer concise.'},read_timeout_seconds=timedelta(seconds=300))
    (ROOT/f'outputs/claude-fabric-{mode}-test.json').write_text(result.model_dump_json(indent=2))
    print(mode,'isError:',result.isError,flush=True)
    for c in result.content:
     if c.type=='text':print(c.text[:6000],flush=True)
    assert not result.isError,mode+' tool failed'
asyncio.run(main())
