"""Recover the verified fifth request without generating a second plan or replaying a tool."""
import asyncio
import fcntl
import json
from datetime import datetime,timezone
from .cloud import Cloud,guard,api,ENDPOINT,QUESTIONS,STATE,save,digest_call,HERE
from .foundry import NAME
from .run import Trace,MeasuredGateway,span,turn,host


def recover(items):
    guard(len(items)==3)
    call,note,prompt=items
    guard(prompt['role']=='user' and len(prompt['content'])==1
          and prompt['content'][0]['text']==QUESTIONS['renewal'])
    guard(call['response_id']==note['response_id'] and call['response_id'])
    for item in (call,note):
        guard(item['agent_reference']==dict(type='agent_reference',name=NAME,version='1')
              and item['status']=='completed')
    guard(note['role']=='assistant' and note['type']=='message')
    return digest_call(dict(status='completed',output=[note,call]))


async def resume():
    cloud=Cloud()
    state=cloud.state
    guard(len(state['requests'])==5 and state['requests'][-1]['status']=='completed')
    a,b=state['sessions']['A'],state['sessions']['B']
    guard(a['id']!=b['id'] and a['last']=='support' and 'pending' not in b)
    rows=api(ENDPOINT+'/conversations/'+b['id']+'/items')
    guard(not rows.get('has_more'))
    call=recover(rows['data'])
    b['pending']=dict(question='renewal',call_id=call['call_id'],arguments=call['arguments'])
    saved=json.loads(STATE.with_name('s6-progress.json').read_text())
    guard([(x['profile'],x['question']) for x in saved['turns']]==[('A','renewal'),('A','support'),('A','margin')])
    old=json.loads(STATE.with_name('s6-traces.json').read_text())
    save(state)
    trace=Trace()
    g=MeasuredGateway(True)
    async with host(g) as url:
        with span(trace.tracer,'simulation.session',recovered=True):
            key=g.issue('B')
            for q in ('renewal','sales'):
                entry=await turn(g,url,'B',key,q,trace.tracer,cloud if q=='renewal' else None)
                saved['turns'].append(dict(profile='B',**entry))
                print(q,entry['decision'],entry['verifiedBy'])
            g.tickets.pop(key)
    saved['audit'].extend(g.audit)
    saved.update(checkedAt=datetime.now(timezone.utc).isoformat(),modelCalls=state['requests'],
                 recovery='Fifth plan recovered from the same stored conversation after an interim message. No model retry.')
    (HERE/'results.json').write_text(json.dumps(saved,indent=2)+'\n')
    (HERE/'traces.json').write_text(json.dumps(old+trace.records(),indent=2)+'\n')


if __name__=='__main__':
    with STATE.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        asyncio.run(resume())
