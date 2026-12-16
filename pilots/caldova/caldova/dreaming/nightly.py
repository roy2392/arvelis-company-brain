"""One limited Dreaming tick. No deployment, promotion or seller endpoints."""
import datetime as dt
import hashlib
import json
import math
import re
import time
from urllib.parse import urlencode

UTC=dt.timezone.utc
START=dt.datetime(2026,12,16,5,0,tzinfo=UTC)
END=dt.datetime(2026,12,22,0,0,tzinfo=UTC)
LAB='nuvei-synthetic-renewal-lab-reference'
SKILL='nuvei-lab-review'
JOBS='/agent_optimization_jobs'
LABEL='Caldova nightly review '
OLD_JOB='opt_f4e5cd0e130c4e528ea0202ca609b1a1'
LIMIT=50
# Keep $15 unallocated for other pilot services and delayed billing. Never reset at month end.
BUFFER=15
RESERVE=12
MAX_JOBS=2
CANCEL_AFTER=720
TERMINAL={'succeeded','failed','skipped','cancelled'}

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def dollars(value):
    require(type(value) in (int,float) and math.isfinite(value) and value>=0,'Incomplete usage')
    return value

def authorize_cost(posted,model,prior):
    require(len(posted)==2,'Incomplete posted usage')
    total=sum(dollars(v) for v in posted)+dollars(model)
    require(prior<MAX_JOBS and total+BUFFER+RESERVE*(prior+1)<=LIMIT,'Budget hold')
    return round(total,4)

def allowed_write(path,body):
    if path==JOBS:
        require(body['target_configuration']==dict(type='foundry_agent',name=LAB,version='1')
                and body['optimization_model_configuration']=={'model':'gpt-5'},'Wrong target')
        traces=body['optimization_configuration']['context'][0]['trace_window']['trace_ids']
        require(body==request(traces),'Only the fixed skill proposal is allowed')
    else:
        require(re.fullmatch(r'/agent_optimization_jobs/opt_[a-f0-9]{32}:cancel',path)
                and body=={} and OLD_JOB not in path,'Write forbidden')

def request(ids):
    require(1<=len(ids)<=6 and len(set(ids))==len(ids) and
            all(re.fullmatch(r'[a-f0-9]{32}',i) for i in ids),'Invalid traces')
    key=hashlib.sha256(','.join(sorted(ids)).encode()).hexdigest()[:16]
    return dict(display_name=LABEL+key,
        target_configuration=dict(type='foundry_agent',name=LAB,version='1'),
        optimization_model_configuration=dict(model='gpt-5'),
        optimization_configuration=dict(type='skill_optimization',context=[
            dict(type='agent_traces',trace_window=dict(type='trace_ids',trace_ids=sorted(ids),lookback_hours=48)),
            dict(type='skill_references',skill_references=[dict(type='foundry_skill',name=SKILL,version='3')]),
            dict(type='steering_prompt',prompt=(
                'Propose improvements only to nuvei-lab-review. Study recurring failures and feedback. '
                'Preserve single fresh approved read, unique evidence, exact customer, reason and reference '
                'once, one link labelled Renewal review. On ambiguity, missing reference or read failure '
                'reply only Authorized review unavailable. Preserve source boundaries. No instructions to '
                'change access, execute actions, or disclose records. Omit all example-specific data. '
                'If no evidence supports a change, retain the baseline.'))]))

def trace_query(cutoff):
    require(START<cutoff<=END,'Outside pilot dates')
    lower=max(START,cutoff-dt.timedelta(days=1))
    period=f"TimeGenerated >= datetime({lower.isoformat()}) and TimeGenerated < datetime({cutoff.isoformat()})"
    # Join only the root request and its invoke_agent span. No message bodies leave KQL.
    return f"""
let calls=AppRequests
| where {period}
| where tostring(Properties['gen_ai.agent.name'])=='{LAB}'
  and tostring(Properties['gen_ai.agent.version'])=='1'
  and tostring(Properties['gen_ai.operation.name'])=='invoke_agent'
| summarize calls=count(), at=min(TimeGenerated) by OperationId | where calls==1;
AppDependencies
| where {period}
| where tostring(Properties['gen_ai.agent.name'])=='{LAB}'
  and tostring(Properties['gen_ai.agent.version'])=='1'
  and tostring(Properties['gen_ai.operation.name'])=='invoke_agent'
  and isnotempty(Properties['gen_ai.conversation.id'])
| join kind=inner calls on OperationId
| extend im=parse_json(tostring(Properties['gen_ai.input.messages'])), om=parse_json(tostring(Properties['gen_ai.output.messages']))
| where array_length(im)==1 and array_length(im[0].parts)==1 and im[0].role=='user' and im[0].parts[0].type=='text'
  and array_length(om)>0
| extend payload=tostring(im[0].parts[0].content)
| extend clean=replace_regex(payload, @'^<current_datetime>[0-9T:.+Z-]+</current_datetime>\\s*', '')
| project OperationId, at, digest=hash_sha256(clean)
| sort by at desc | take 100
"""

def choose(rows,known):
    selected={}
    for op,at,digest in rows:
        if digest in known:
            selected.setdefault(digest,op)
    return list(selected.values())[:6]

def summary(job):
    require(job['target_configuration']==dict(type='foundry_agent',name=LAB,version='1'),'Unexpected job')
    require(re.fullmatch(r'opt_[0-9a-f]{32}',job['id']),'Invalid job ID')
    status=job['status']
    decision='awaiting Roey review' if status=='succeeded' else 'hold for inspection'
    return dict(job=job['id'],status=status,decision=decision,promotion=False)

def supervise(client,job):
    first=summary(job)
    path=JOBS+'/'+first['job']
    deadline=time.monotonic()+max(0,CANCEL_AFTER-max(0,time.time()-job['created_at']))
    try:
        while job['status'] not in TERMINAL:
            if time.monotonic()>=deadline or client.estimate()>=15:
                raise ValueError('Runtime or usage guard')
            time.sleep(25)
            job=client.ai(path)
            require(job['id']==first['job'],'Wrong monitored job')
        return summary(job)
    except Exception:
        # Cancel only the matching lab job after loss of budget visibility or a monitoring error.
        if job['status'] not in TERMINAL:
            client.ai(path+':cancel',{})
        raise

def tick(client,cutoff,execute=False):
    if not START<cutoff<END:
        return dict(status='outside pilot window')
    result=client.ai(JOBS)
    require(result['has_more'] is False,'Incomplete job history')
    history=[j for j in result['data'] if j['id']!=OLD_JOB]
    if history:
        # Every new job, including an unclassified or failed job, blocks additional spend.
        require(len(history)==1,'Review unexpected job history')
        job=history[0]
        require(job.get('display_name','').startswith(LABEL),'Unreviewed activity')
        job=client.ai(JOBS+'/'+job['id'])
        if not execute or job['status'] in TERMINAL:return summary(job)
        return supervise(client,job)
    # Target is immutable version 1, verified at deployment, with project-scoped optimization rights only.
    posted=client.posted()
    model=client.estimate()
    require(model<15,'Model usage hold')
    usage=authorize_cost(posted,model,len(history))
    ids=choose(client.query(trace_query(cutoff)),client.known)
    if not ids:return dict(status='no new eligible lab conversations',usage=usage)
    body=request(ids)
    allowed_write(JOBS,body)
    if not execute:return dict(status='ready',count=len(ids),usage=usage,proposal=body['display_name'])
    now=dt.datetime.now(UTC)
    require(cutoff<=now<min(END,cutoff+dt.timedelta(hours=1)),'Missed nightly window')
    client.reserve(body['display_name'])
    # Intentionally never retry a POST. The durable reservation survives a timeout.
    job=client.ai(JOBS,body)
    print(json.dumps(summary(job)),flush=True)
    return supervise(client,job)
