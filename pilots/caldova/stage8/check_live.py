"""Read only. No agent runs, workspace updates or graph refreshes."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from .engineering import HERE,signature,walk
from pilot.semantic import check_model
from pilot.answer import get_scope
from pilot.fabric import query as kql
from stage6.foundry import current
from stage6.cloud import guard
from pilot.fabric import token,WS
import json, urllib.request as url,urllib.error
GRAPH='1a1c5d9a-ad73-44ad-bbc8-f457d1716c03'
PILOT='dde61caf-d0b8-46f5-ad82-5c7a85d561fb'
WALK="""MATCH (c:CustomerAccount)<-[:CaseForCustomer]-(s:SupportCase)-[:CaseEscalatesToIssue]->(i:JiraIssue)<-[:PullRequestImplementsIssue]-(p:PullRequest)<-[:CommitInPullRequest]-(m:`Commit`)
FILTER c.AccountName = 'Lilac Capital'
RETURN c.AccountId AS aid,s.CaseId AS cid,i.IssueKey AS issue,p.PullRequestId AS pr,m.Sha AS sha LIMIT 300"""
def gql(item,query):
 host='https://api.fabric.microsoft.com'
 req=url.Request(f'{host}/v1/workspaces/{WS}/graphModels/{item}/executeQuery?beta=true',data=json.dumps({'query':query}).encode(),headers={'Authorization':'Bearer '+token(host),'x-ms-fabric-skill':'fabriciq-ontology-cli','Content-Type':'application/json'})
 with url.urlopen(req,timeout=100) as resp:return json.load(resp)

def jobs(item):
    host='https://api.fabric.microsoft.com'
    req=url.Request(f'{host}/v1/workspaces/{WS}/items/{item}/jobs/instances',
                    headers={'Authorization':'Bearer '+token(host),'x-ms-fabric-skill':'fabriciq-ontology-cli'})
    with url.urlopen(req,timeout=60) as resp:
        data=json.load(resp)['value']
    return [{'state':r['status'],'end':r.get('endTimeUtc')} for r in data if r['jobType']=='Refresh']


def engineering():
    expected=signature(walk(json.loads((HERE/'engineering.json').read_text())))
    d=gql(GRAPH,WALK)
    guard(d['status']['code']=='00000' and not d.get('continuationToken'))
    actual=signature([(r['aid'],r['cid'],r['issue'],r['pr'],r['sha']) for r in d['result']['data']])
    return dict(**actual,exactMatch=expected==actual,refresh=jobs(GRAPH)[:1])


def projection():
    result={'refresh':jobs(PILOT)[:1]}
    try:
        data=gql(PILOT,'MATCH (c:CustomerAccount) RETURN count(c) AS customers')
        guard(data['status']['code']=='00000')
        result['customers']=data['result']['data'][0]['customers']
        result['state']='queryable'
    except urllib.error.HTTPError as exc:
        if exc.code!=400 or json.load(exc).get('errorCode')!='GraphNotQueryable':
            raise
        result['state']='GraphNotQueryable'
    return result


def verify():
    model=check_model(True)
    guard(model==check_model())
    return dict(sha256=model['sha256'],bindings=len(model['bindings']),joins=len(model['joins']))


def metadata():
    rows=kql('PilotMetadata | summarize Total=count()')
    for p in 'AB':
        guard(get_scope(p,True)==get_scope(p,False))
    guard(kql("PilotLookupSimulated('X') | count")[0]['Count']==0)
    return dict(events=rows[0]['Total'],scopesMatched=2,unknownRows=0)


def foundry():
    agent=current()
    guard(agent==json.loads((HERE.parent/'stage6'/'agent.json').read_text()))
    return dict(version=agent['version'],matches=True)


if __name__=='__main__':
    tasks=[engineering,projection,verify,metadata,foundry]
    with ThreadPoolExecutor(5) as pool:
        futures={f.__name__:pool.submit(f) for f in tasks}
        result={}
        for name,f in futures.items():
            result[name]=f.result()
            print(name,result[name],flush=True)
    result['checkedAt']=datetime.now(timezone.utc).isoformat()
    (HERE/'live.json').write_text(json.dumps(result,indent=2)+'\n')
