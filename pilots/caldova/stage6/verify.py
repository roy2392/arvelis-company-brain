"""Read back the two pilot conversations. Keep no conversation IDs or transcript in the report."""
from datetime import datetime,timezone
import json
import re
from .cloud import session,api,ENDPOINT,guard,HERE,QUESTIONS
from .foundry import current,NAME
from .policy import plan,ONTOLOGY,MANIFEST


def verify_traces(data,spans):
    guard(data['manifest']==MANIFEST and data['ontology']==ONTOLOGY)
    guard(len(data['audit'])==len(data['turns'])==5)
    guard(len(data['modelCalls'])==6 and all(r['status']=='completed' for r in data['modelCalls']))
    calls=[r for r in spans if r['operation']=='gateway.call']
    guard(len(calls)==5)
    parents={r['id']:r for r in spans}
    for turn,audit,call in zip(data['turns'],data['audit'],calls):
        guard(turn['tool']==audit['operation']==call['attributes']['tool'])
        guard(turn['decision']==audit['decision']==call['attributes']['outcome'])
        children=[s['operation'] for s in spans if s['parent']==call['id']]
        guard(children==(['policy.deny'] if turn['decision']=='denied' else ['source.renewals']))
        guard(parents[call['parent']]['operation']=='request')
    guard(calls[0]['trace']==calls[1]['trace']!=calls[3]['trace'])
    for s in spans:
        guard(set(s['attributes'])<={'skill','count','citationCount','required','version','live','simulation',
                                     'model','tool','outcome','resumed','recovered'})
    guard(not re.search(r'Bearer |acct-|conv_|@|\$|Pravora|Beacon',json.dumps(spans)))


def check_conversation(rows,expected):
    guard(not rows.get('has_more'))
    items=list(reversed(rows['data']))
    discarded=0
    for turn in expected:
        user=items.pop(0)
        guard(user['role']=='user' and len(user['content'])==1
              and user['content'][0]['text']==QUESTIONS[turn['question']])
        while items[0].get('role')=='assistant':
            items.pop(0)
            discarded+=1
        call,output,final=items[:3]
        del items[:3]
        for item in (call,final):
            guard(item['agent_reference']==dict(name=NAME,version='1',type='agent_reference')
                  and item['status']=='completed')
        guard(call['type']=='function_call' and call['name']=='lookup_pilot')
        guard(plan(turn['question'],call['arguments'])[0]==turn['skill'])
        guard(output['type']=='function_call_output' and call['call_id']==output['call_id'])
        guard(json.loads(output['output'])=={'approved_answer':turn['answer']})
        guard(final['role']=='assistant' and len(final['content'])==1
              and final['content'][0]['text'].strip()==turn['answer'])
        guard(turn['refs'] and all(ref in turn['answer'] for ref in turn['refs']))
    guard(not items)
    return dict(answersMatched=len(expected),discardedInterimMessages=discarded)


def verify():
    data=json.loads((HERE/'results.json').read_text())
    verify_traces(data,json.loads((HERE/'traces.json').read_text()))
    guard(current()==json.loads((HERE/'agent.json').read_text()))
    state=session()
    guard(state['requests']==data['modelCalls'])
    s=state['sessions']
    guard(s['A']['id']!=s['B']['id'])
    proof={'agent':NAME,'version':'1','distinctConversations':True,'auditMatched':True}
    for p,n in [('A',2),('B',1)]:
        guard(re.fullmatch(r'[A-Za-z0-9_-]+',s[p]['id']))
        rows=api(ENDPOINT+'/conversations/'+s[p]['id']+'/items')
        turns=[t for t in data['turns'] if t['profile']==p and t['verifiedBy']=='Foundry + client']
        guard(len(turns)==n)
        proof[p]=check_conversation(rows,turns)
    proof['verifiedAt']=datetime.now(timezone.utc).isoformat()
    (HERE/'verification.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(proof)


if __name__=='__main__':
    verify()
