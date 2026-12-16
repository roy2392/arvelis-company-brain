"""Agent-scoped Responses transport. Persist only local run control, never credentials."""
from datetime import datetime,timezone
from pathlib import Path
import json
import time
import re
from .foundry import api,ENDPOINT,current,HERE

BUDGET=6
STATE=HERE.parent/'.venv'/'s6-run.json'
QUESTIONS={
 'renewal':'Which of my EMEA accounts renewing in Q1 2027 had declining usage, and how much ARR is exposed?',
 'support':'Which usage readings and contract support that renewal exposure? Recheck my current access.',
 'sales':'How did Q3 2026 bookings compare with regional targets?',
 'slips':'Which open deals over $1M slipped from Q3 into Q4, and why?',
 'margin':'Show partner margin by product.'}


def guard(ok):
    if not ok:
        raise ValueError('Pilot policy check failed')


def digest_call(response):
    guard(response.get('status')=='completed')
    # An interim assistant message carries no authority and is never shown or executed.
    calls=[x for x in response['output'] if x['type']!='reasoning'
           and not (x['type']=='message' and x.get('role')=='assistant')]
    guard(len(calls)==1)
    call=calls[0]
    guard(call['type']=='function_call' and call['name']=='lookup_pilot')
    guard(isinstance(call['call_id'],str) and 0<len(call['call_id'])<256)
    return call


def confirm(response,answer):
    guard(response.get('status')=='completed')
    out=[x for x in response['output'] if x['type']!='reasoning']
    guard(len(out)==1 and out[0]['type']=='message')
    content=out[0]['content']
    guard(len(content)==1 and content[0]['type']=='output_text')
    guard(content[0]['text'].strip()==answer)


def session():
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {'start':time.time(),'requests':[],'sessions':{}}


def save(state):
    path=STATE.with_suffix('.tmp')
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(state))
    path.chmod(0o600)
    path.replace(STATE)


class Cloud:
    def __init__(self):
        self.state=session()
        guard(time.time()-self.state['start']<1800)
        guard(current()==json.loads((HERE/'agent.json').read_text()))

    def respond(self,persona,question,answer=None):
        state=self.state
        guard(persona in ('A','B') and question in QUESTIONS)
        guard(len(state['requests'])<BUDGET and time.time()-state['start']<1800)
        sessions=state['sessions']
        if persona not in sessions:
            conv=api(ENDPOINT+'/conversations',{})['id']
            guard(conv and all(x['id']!=conv for x in sessions.values()))
            sessions[persona]={'id':conv}
            save(state)
        s=sessions[persona]
        if answer is None:
            guard('pending' not in s)
            if question=='support':
                guard(s.get('last')=='renewal')
            content=QUESTIONS[question]
        else:
            guard(question==s['pending']['question'])
            content=[dict(type='function_call_output',call_id=s['pending']['call_id'],
                          output=json.dumps({'approved_answer':answer}))]
        start=time.monotonic()
        rec={'index':len(state['requests'])+1,'phase':'plan' if answer is None else 'compose',
             'status':'unconfirmed'}
        state['requests'].append(rec)
        save(state)
        result=api(ENDPOINT+'/responses',{'conversation':s['id'],'input':content})
        usage=result.get('usage') or {}
        rec.update(status=result.get('status'),elapsedMs=round((time.monotonic()-start)*1000),
                   inputTokens=usage.get('input_tokens'),outputTokens=usage.get('output_tokens'))
        save(state)
        print(rec,[x['type'] for x in result.get('output',[])],flush=True)
        if answer is None:
            call=digest_call(result)
            s['pending']=dict(question=question,call_id=call['call_id'],arguments=call['arguments'])
            save(state)
            return call['arguments']
        confirm(result,answer)
        s.pop('pending')
        s['last']=question
        save(state)
