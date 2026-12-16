"""Bounded two-conversation test. No automatic retries. One persisted counter per project checkout."""
import asyncio
import fcntl
import hashlib
import json
import re
import time
from datetime import datetime,timezone
from stage6.foundry import current,NAME,ENDPOINT,api
from stage6.cloud import guard,digest_call,confirm
from stage6.policy import unique,plan,cited
from stage6.run import Trace,span
from stage6.bridge import lookup
from stage5.check_mcp import host
from .gateway import AcceptanceGateway
from .acceptance import HERE

PIN='545b71bca3a3143a08f8caabf960deeea12fca940501cefb12360c5de3c82954'
LEDGER=HERE.parent/'.venv'/'s7-run.json'
LIMIT=8


def routes():
    raw=(HERE/'routes.json').read_bytes()
    guard(hashlib.sha256(raw).hexdigest()==PIN)
    return json.loads(raw)


def validate(name,args,profile):
    route=routes()[name]
    guard(route['persona']==profile and isinstance(args,str) and len(args)<128)
    guard(json.loads(args,object_pairs_hook=unique)=={'skill':route['skill']})
    if name in ('bookings','slips'):
        skill,rule=plan('sales' if name=='bookings' else name,args)
        guard(rule['tool']==route['tool'] and skill==route['skill'])
    else:
        guard(route['version']==2 and route['tool'] in ('acme_h2','acme_p1'))
    return route


def compose(name,r,baseline):
    guard(r['status']=='synthetic')
    if name in ('bookings','slips'):
        guard(r['readMode']=='Fabric operator read')
        cited('sales' if name=='bookings' else name,'A',r)
        guard(r['regions']==baseline['sales']['regions'] and r['deals']==baseline['sales']['deals'])
    if name=='bookings':
        return 'Synthetic Q3 bookings vs target. '+' '.join(
            f"{x['region']} ${x['booked']:,} vs ${x['target']:,} [{x['targetId']}]." for x in r['regions'])
    if name=='slips':
        parts=[]
        for d in r['deals']:
            e=d['evidence']
            refs=[d['id']]+[c['id'] for c in e['citations']]
            reason=e['reason'] or 'Reason unknown ('+e['state']+' evidence).'
            parts.append(f"{d['account']} ${d['amount']:,}. {reason} [{', '.join(refs)}]")
        return 'Synthetic slips. '+' '.join(parts)
    if name=='acme':
        guard(r==baseline['partner']['deals'] and r['margin']=='denied')
        return 'Synthetic Acme H2 deals. Margin requires Finance access. '+' '.join(
            f"{d['name']} ${d['valueUsd']:,} [{d['id']}]." for d in r['deals'])
    guard(name=='cases' and r==baseline['partner']['cases'])
    names={d['account']:d['name'] for d in baseline['partner']['deals']['deals']}
    return f"Synthetic P1 test. {r['count']} cases across {r['accounts']} accounts. "+' '.join(
        f"{names[c['account']]} [{c['id']}] {c['owner']}." for c in r['cases'])


def save(data):
    tmp=LEDGER.with_suffix('.tmp')
    tmp.write_text(json.dumps(data))
    tmp.chmod(0o600)
    tmp.replace(LEDGER)


def respond(state,p,name,phase,payload):
    guard(len(state['calls'])<LIMIT and time.time()-state['start']<1800)
    rec=dict(turn=name,phase=phase,status='unconfirmed')
    state['calls'].append(rec)
    save(state)
    start=time.monotonic()
    out=api(ENDPOINT+'/responses',dict(conversation=state['sessions'][p],input=payload))
    usage=out.get('usage') or {}
    rec.update(status=out['status'],elapsedMs=round((time.monotonic()-start)*1000),
               inputTokens=usage.get('input_tokens'),outputTokens=usage.get('output_tokens'))
    save(state)
    print(name,phase,rec['status'],[x['type'] for x in out['output']],flush=True)
    return out


def verify_readback(state):
    guard(len(set(state['sessions'].values()))==2)
    guard(current()==json.loads((HERE.parent/'stage6'/'agent.json').read_text()))
    for p,conv in state['sessions'].items():
        guard(re.fullmatch('[a-zA-Z0-9_-]+',conv))
        transcript=api(ENDPOINT+'/conversations/'+conv+'/items')
        guard(not transcript.get('has_more'))
        items=list(reversed(transcript['data']))
        for name,route in routes().items():
            if route['persona']!=p:
                continue
            prompt=items.pop(0)
            guard(prompt['role']=='user' and prompt['content'][0]['text']==route['prompt'])
            while items[0].get('role')=='assistant':
                items.pop(0)
            call,output,answer=items[:3]
            del items[:3]
            for item in (call,answer):
                guard(item['agent_reference']==dict(name=NAME,version='1',type='agent_reference'))
                guard(item['status']=='completed')
            guard(call['type']=='function_call' and call['name']=='lookup_pilot')
            validate(name,call['arguments'],p)
            guard(output['type']=='function_call_output' and output['call_id']==call['call_id'])
            approved=state['answers'][name]
            guard(json.loads(output['output'])=={'approved_answer':approved})
            guard(answer['role']=='assistant')
            confirm(dict(status='completed',output=[answer]),approved)
        guard(not items)
    guard(len(state['calls'])==LIMIT and all(r['status']=='completed' for r in state['calls']))


async def run():
    guard(not LEDGER.exists())
    guard(current()==json.loads((HERE.parent/'stage6'/'agent.json').read_text()))
    baseline=json.loads((HERE/'results.json').read_text())
    guard(baseline['liveFabric'] and baseline['simulation'])
    state=dict(start=time.time(),sessions={},calls=[],answers={})
    save(state)
    trace=Trace()
    g=AcceptanceGateway(True)
    tickets={}
    async with host(g) as url:
        for name,route in routes().items():
            p=route['persona']
            if p not in tickets:
                conv=await asyncio.to_thread(api,ENDPOINT+'/conversations',{})
                guard(conv['id'] and conv['id'] not in state['sessions'].values())
                state['sessions'][p]=conv['id']
                tickets[p]=g.issue(p)
                save(state)
            key=tickets[p]
            with span(trace.tracer,'agent.turn',skill=route['skill'],version=route['version']):
                guard(g.valid(key) and g.tickets[key].persona==p)
                result=await asyncio.to_thread(respond,state,p,name,'plan',route['prompt'])
                call=digest_call(result)
                validate(name,call['arguments'],p)
                if name=='cases':
                    g.partner.revoked.add('acct-26')
                with span(trace.tracer,'gateway.call',tool=route['tool']):
                    reply=await lookup(url,key,route['tool'],catalog=g.catalog)
                    guard(g.audit[-1]['decision']=='synthetic' and g.audit[-1]['operation']==route['tool'])
                    guard('SAP' not in g.partner.calls)
                    approved=compose(name,reply,baseline)
                guard(g.valid(key))
                payload=[dict(type='function_call_output',call_id=call['call_id'],
                              output=json.dumps(dict(approved_answer=approved)))]
                result=await asyncio.to_thread(respond,state,p,name,'answer',payload)
                confirm(result,approved)
                guard(g.valid(key))
                state['answers'][name]=approved
                save(state)
    guard(g.partner.calls==['Opportunity','Service Cloud'])
    verify_readback(state)
    evidence=dict(agent=NAME,version='1',manifest=PIN,conversations=2,readBack=True,
                  calls=state['calls'],answers=state['answers'],audit=list(g.audit),
                  channelAudit=g.partner.calls,verifiedAt=datetime.now(timezone.utc).isoformat())
    (HERE/'foundry.json').write_text(json.dumps(evidence,indent=2)+'\n')
    (HERE/'agent-traces.json').write_text(json.dumps(trace.records(),indent=2)+'\n')
    print('Verified all four turns')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--billable-test',action='store_true',required=True)
    parser.parse_args()
    LEDGER.parent.mkdir(exist_ok=True)
    with LEDGER.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        asyncio.run(run())
