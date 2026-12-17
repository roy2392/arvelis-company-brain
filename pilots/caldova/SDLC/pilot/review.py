"""Deterministic release review over actual MCP calls. Use --present for terminal recording."""
import asyncio,json,sys
from pathlib import Path
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
from server import ROLES,RELEASE,expected_url
ROOT=Path(__file__).resolve().parent
question="Can we ship Checkout 4.2?"
async def ask(s,name,**fields):
    answer=await s.call_tool(name,fields)
    if answer.isError: raise RuntimeError('Evidence unavailable')
    return json.loads(answer.content[0].text)
async def show(text='',color='0',delay=.45):
    print(f'\033[{color}m{text}\033[0m' if '--present' in sys.argv else text,flush=True)
    if '--present' in sys.argv:await asyncio.sleep(delay)
async def review(user):
    args=StdioServerParameters(command=sys.executable,args=[str(ROOT/'server.py'),user])
    async with stdio_client(args) as (r,w),ClientSession(r,w) as s:
        await s.initialize()
        tools=(await s.list_tools()).tools
        assert {t.name for t in tools}=={'resolve','read_evidence'} and all(t.annotations.readOnlyHint for t in tools)
        if '--present' in sys.argv:print('\033[2J\033[H',end='')
        await show('  LOCAL MCP    /    SYNTHETIC RELEASE    /    READ ONLY','1;36')
        await show('  '+user+'    ·    '+ROLES[user]+'    ·    simulated identity','1;37')
        await show('\n  '+question,'1;33',.8)
        rows=(await ask(s,'resolve',release=RELEASE))['records']
        await show('\n  01   Resolve metadata','1;36')
        for row in rows:
            await show('       %-14s  %-12s  rev %s'%(row['source'],row['entity'],str(row['version'])[:8]))
        await show('\n  02   Read evidence at source','1;36')
        records={}
        for row in rows:
            k=row['id']
            evidence=await ask(s,'read_evidence',record_id=k)
            if evidence.get('status')!='ok' or evidence.get('id')!=k:continue
            rec=evidence['record']
            if rec['url']!=expected_url(k) or rec['version']!=row['version']:continue
            records[k]=rec
            await show('       %-12s  %s'%(row['entity'],rec['state']),'1;37',.7)
        developer=user=='AishaW'
        required={'2','pr','eng'} if developer else {'1','3','uat'}
        if set(records)!=required:
            decision='WITHHELD   Missing evidence'
        elif developer and records['pr']['state']=='Draft' and records['2']['state']=='New':
            decision='HOLD   '+records['eng']['state']
        elif not developer and records['3']['state']=='New' and records['uat']['state']=='Product sign-off pending':
            decision='HOLD   Verify one receipt and record acceptance'
        else:decision='WITHHELD   Reassess release evidence'
        await show('\n  '+decision,'1;33',1)
        if not developer:
            denied=await ask(s,'read_evidence',record_id='pr')
            if denied!={'status':'withheld'}:raise RuntimeError('unexpected disclosure')
            await show('\n  Direct PR read   →   DENIED   ·   No content returned','1;31',1.2)
        if '--present' in sys.argv:await asyncio.sleep(3)
        else:
            for k,rec in records.items():print('  ',rec['url'],'@',rec['version'])
        return records
async def main():
    for user in ROLES:await review(user)
if __name__=='__main__':asyncio.run(main())
