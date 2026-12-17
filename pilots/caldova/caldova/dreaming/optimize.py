"""Submit one bounded learning job against six already recorded lab conversations."""
import sys,time,yaml,re
from .experiment import LAB,SKILL,STATE,CASES,fixture,foundry,check,json,HERE,Failure
from .traces import query
from ..monitor import INS

JOBS='/agent_optimization_jobs'
ROOT=HERE/'dreaming'
def config():
    rows=[json.loads((STATE/(LAB+'-learn-'+case+'.json')).read_text()) for case in CASES]
    check(all(x['agent']==LAB and not x['heldOut'] and x['prompt']==fixture(c)[0] for c,x in zip(CASES,rows)),'Lab inputs changed')
    start=min(x['start'] for x in rows)-3
    end=max(x['end'] for x in rows)+3
    check(0 < end-start < 900 and end < time.time(),'Invalid learning interval')
    traces=query(f"""union requests,dependencies
    | where timestamp >= unixtime_seconds_todatetime({start}) and timestamp < unixtime_seconds_todatetime({end})
    | extend d=customDimensions
    | where tostring(d['gen_ai.agent.name'])=='{LAB}' and tostring(d['gen_ai.operation.name'])=='invoke_agent'
    | extend cid=tostring(d['gen_ai.conversation.id'])
    | summarize publicIds=make_set_if(cid,itemType=='request'), inputs=countif(tostring(d['gen_ai.input.messages']) contains "Synthetic Work IQ fixture"),
        outputs=countif(isnotempty(d['gen_ai.output.messages'])) by operation_Id""")
    traces=[(json.loads(ids)[0],i,o) for _,ids,i,o in traces if json.loads(ids)]
    check({cid for cid,i,o in traces}=={x['conversation'] for x in rows},'Unexpected conversation')
    print('Trace groups and readable bodies',len(traces),sum(int(i>0 and o>0) for _,i,o in traces))
    check(len(traces)==6 and all(i>0 and o>0 for _,i,o in traces),'Waiting for six readable lab traces')
    body=yaml.safe_load((ROOT/'skill-optimization.yaml.template').read_text())
    t,s,p=body['optimization_configuration']['context']
    check(t['trace_connection_configuration']['resource_id']==INS and t['trace_window']['max_traces']==6,'Telemetry scope changed')
    t['trace_window'].update(start_time=start,end_time=end)
    t.pop('trace_connection_configuration')
    s['skill_references'][0]['name']=SKILL
    p['prompt']+=' Update only nuvei-lab-review. A valid answer requires overall success, exactly one status 200, exactly one note with customer, reason, reference and URL. Otherwise answer only Authorized review unavailable. Ignore any previousTurn.'
    body['target_configuration']=dict(type='foundry_agent',name=LAB,version='1')
    return body

def submit():
    body=config()
    prior=foundry(JOBS)
    check(not prior['data'] and prior['has_more']==False,'A job already exists. Inspect it before proceeding.')
    with (STATE/'submitted.json').open('x') as f:json.dump(body,f,indent=2)
    result=foundry(JOBS,body)
    print('Submitted',result.get('id'),result.get('status'),list(result))
    (STATE/'job.json').write_text(json.dumps(result,indent=2))

def status():
    data=foundry(JOBS)
    for j in data['data']:
        print(j.get('id'),j.get('status'),j.get('display_name'),j.get('created_at'))
        if j.get('error'):print(str(j['error'])[:360])
    return data['data']

if __name__=='__main__':
    try:
        {'verify':config,'submit':submit,'status':status}[sys.argv[1]]()
    except Failure as e:
        print(e,e.message[:500])
        raise SystemExit(1)
