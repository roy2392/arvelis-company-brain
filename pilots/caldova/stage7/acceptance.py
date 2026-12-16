"""Three synthetic acceptance paths plus a direct reconciliation of pinned Fabric files."""
import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
from pilot.answer import read_table
from pilot.model import generate
from pilot.fabric import token
from stage5.check_mcp import host
from stage6.cloud import guard
from stage6.bridge import lookup
from stage6.policy import cited
from stage6.run import Trace,span
from .gateway import AcceptanceGateway
from .partner import Partner
from .reconcile import reconcile_sales,reconcile_renewal

HERE=Path(__file__).resolve().parent


def extracts(live):
    if not live:
        return generate()
    names=['accounts','contracts','usage_daily','bookings','targets','opportunities']
    token('https://storage.azure.com')
    with ThreadPoolExecutor(4) as pool:
        return dict(zip(names,pool.map(read_table,names)))


async def run(live=False):
    t=await asyncio.to_thread(extracts,live)
    g=AcceptanceGateway(live)
    trace=Trace()
    output={'liveFabric':live,'simulation':True,'asOf':'2026-11-04','renewals':[]}
    async with host(g) as url:
        async def call(key,tool,expected='synthetic'):
            with span(trace.tracer,'mcp.request',tool=tool) as request:
                before=len(g.audit)
                answer=await lookup(url,key,tool,catalog=g.catalog)
                guard(answer['status']==expected and len(g.audit)==before+1 and
                      g.audit[-1]['operation']==tool and g.audit[-1]['decision']==expected)
                request.set_attribute('decision',expected)
                return answer

        a,b=g.issue('A'),g.issue('B')
        with span(trace.tracer,'flow.renewals'):
            for p,key in [('A',a),('B',b)]:
                r=await call(key,'my_emea_renewals')
                cited('renewal',p,r)
                row=reconcile_renewal(p,r,t)
                output['renewals'].append(row)
                print('renewal',p,row['exposed'],flush=True)

        with span(trace.tracer,'flow.sales'):
            r=await call(a,'q3_sales_review')
            cited('sales','A',r)
            cited('slips','A',r)
            summary=reconcile_sales(r,t)
            guard(g.search_count==summary['deals'])
            g.revoked_refs.add('mail-17')
            after=await call(a,'q3_sales_review')
            guard(r['regions']==after['regions'] and reconcile_sales(after,t)==summary)
            guard(g.search_count==2*summary['deals'] and 'mail-17' not in json.dumps(after))
            before_by_id={d['id']:d['evidence']['state'] for d in r['deals']}
            after_by_id={d['id']:d['evidence']['state'] for d in after['deals']}
            guard(before_by_id['opp-acct-278']=='supported' and after_by_id['opp-acct-278']=='insufficient')
            await call(b,'q3_sales_review','denied')
            guard(g.search_count==2*summary['deals'])
            output['sales']=dict(regions=r['regions'],deals=r['deals'],summary=summary,
                                 afterRevocation=after_by_id,searches=g.search_count)
            print('sales',summary,flush=True)

        with span(trace.tracer,'flow.partner'):
            deals=await call(b,'acme_h2')
            guard(deals['margin']=='denied' and all('marginUsd' not in d for d in deals['deals']))
            with span(trace.tracer,'policy.margin',decision='denied',sapCalls=g.partner.calls.count('SAP')):
                guard(g.partner.calls==['Opportunity'])
            await call(g.issue('B'),'acme_p1','denied')
            await call(a,'acme_p1','denied')
            guard(g.partner.calls==['Opportunity'])
            g.partner.revoked.add('acct-26')
            cases=await call(b,'acme_p1')
            guard(cases['excluded']==1 and cases['accounts']==2 and cases['count']==3)
            guard('acct-26' not in json.dumps(cases) and 'case-03' not in json.dumps(cases))
            await call(b,'acme_p1','denied')
            with span(trace.tracer,'policy.followup',decision='reauthorized',sapCalls=g.partner.calls.count('SAP')):
                guard(g.partner.calls==['Opportunity','Service Cloud'])
            control=Partner()
            with span(trace.tracer,'control.finance'):
                margins=control.finance_control()
                guard(control.calls==['SAP'] and {d['id'] for d in margins}=={d['id'] for d in deals['deals']})
            output['partner']=dict(deals=deals,cases=cases,channelAudit=g.partner.calls,
                financeAudit=control.calls,controlCount=len(margins),unsignedPolicy='unavailable')
            print('partner',cases['accounts'],cases['count'],g.partner.calls,flush=True)
    output.update(checkedAt=datetime.now(timezone.utc).isoformat(),audit=list(g.audit))
    if live:
        for name,data in [('results',output),('traces',trace.records())]:
            (HERE/(name+'.json')).write_text(json.dumps(data,indent=2)+'\n')
    return output


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--live',action='store_true')
    asyncio.run(run(parser.parse_args().live))
