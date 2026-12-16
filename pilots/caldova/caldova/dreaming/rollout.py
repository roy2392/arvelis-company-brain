"""Promote only the audited body to the two isolated renewal agents."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from zipfile import ZipFile
import json, sys, time
from .. import play_agent as pa
from ..cloud import check, http, NoRedirect, token, AI, HERE, call
from ..delegated import get, profile, FOLDER, QUESTION
from ..check_playground import report
from ..renewal_notes import write
from .release import (bounded, evaluate, BODY, DESC, STATE, TEST_AGENT, CASES,
                      ROOT, skill_text, lab_definition, verify)

SKILL_PATH='/skills/'+pa.SKILL+'/versions'
AGENT_PATH='/agents/'+pa.AGENT

def gate():
    rows=[json.loads((STATE/(TEST_AGENT+'-held-'+case+'.json')).read_text()) for case in CASES]
    outcome=evaluate(rows)
    check(outcome==json.loads((ROOT/'reference-check.json').read_text()) and outcome['passed']==6,
          'All six original checks required')
    verify(TEST_AGENT,lab_definition())
    check(skill_text('3').split('---',2)[2].strip()==BODY,'Different tested skill')
    check(pa.promoted(pa.ALIASES[0])['instructions']==pa.promoted(pa.ALIASES[1])['instructions'],'Seller prompt drift')
    bounded()

def latest(a):
    return pa.api(a,AGENT_PATH)['versions']['latest']

def check_skill(a):
    url=pa.ENDPOINTS[a]+SKILL_PATH+'/2/content?api-version=v1'
    req=http.Request(url,headers={'Authorization':'Bearer '+token(AI),'Foundry-Features':'Skills=V1Preview','Accept':'application/zip'})
    with http.build_opener(NoRedirect).open(req,timeout=40) as resp:
        with ZipFile(BytesIO(resp.read(1024*1024))) as z:
            file,=[i for i in z.infolist() if not i.is_dir()]
            check(file.filename.split('/')[-1]=='SKILL.md' and file.file_size<6000 and
                  z.read(file).decode().split('---',2)[2].strip()==BODY,'Mismatch with tested skill')

def prepare(a):
    pa.ready(a)
    profile(a)
    get(a,AI)
    prior=latest(a)
    version=str(prior['version'])
    pa.verify(a,prior,version)
    versions=pa.api(a,SKILL_PATH)
    check(not versions.get('has_more') and {str(v['version']) for v in versions['data']} in ({'1'},{'1','2'}),'Unexpected seller skill')
    if len(versions['data'])==1:
        check(version=='4','Missing pinned skill')
        (STATE/(a+'-skill-v2.started')).touch(exist_ok=False)
        result=pa.api(a,SKILL_PATH,dict(default=False,inline_content=dict(description=DESC,instructions=BODY)))
        check(str(result['version'])=='2','Version conflict')
    check_skill(a)
    print(a,'verified tested skill body',flush=True)

def activate(a):
    prior=latest(a)
    if str(prior['version'])=='4':
        pa.verify(a,prior)
        (STATE/(a+'-agent-v5.started')).touch(exist_ok=False)
        pa.verify(a,pa.api(a,AGENT_PATH+'/versions',{'definition':pa.promoted(a)}),'5')
    pa.verify(a,latest(a),'5')
    print(a,'verified agent v5',flush=True)

def validate_approval(x):
    check(x['type']=='mcp_approval_request' and x['name']=='workiq___fetch' and x['server_label']=='managed_tools','Unexpected tool')
    args=json.loads(x['arguments'])
    check(args.pop('includeDeveloperCard',False) is False and args==dict(entityUrls=pa.paths()),'Unexpected read scope')

def smoke(a):
    pa.verify(a,latest(a),'5')
    def post(route,body):
        return call(pa.ENDPOINTS[a],AGENT_PATH+'/endpoint/protocols/openai/'+route+'?api-version=v1',
                    body,headers={'Authorization':'Bearer '+get(a,AI)})
    folder=FOLDER/a/'native-v5'
    folder.mkdir(mode=0o700,exist_ok=True)
    check(not folder.is_symlink() and not folder.stat().st_mode & 0o077,'Unsafe transcript directory')
    def once(key,fn):
        path=folder/(key+'.json')
        if not path.exists():
            write(folder/(key+'.started'),dict(at=time.time()))
            write(path,fn())
        return json.loads(path.read_text())
    req=once('request',lambda:dict(cid=post('conversations',{})['id'],question=QUESTION))
    cid=req['cid']
    check(req['question']==QUESTION,'Wrong question')
    pending=once('pending',lambda:post('responses',dict(conversation=cid,input=QUESTION)))
    check(pending['conversation']['id']==cid and pending['status']=='completed' and
          pending['agent_reference']['name']==pa.AGENT and str(pending['agent_reference']['version'])=='5','Unexpected response')
    actions=[x for x in pending['output'] if x['type'] not in ('reasoning','message')]
    print(a,'actions',[x['type'] for x in actions],flush=True)
    fn,done,approval=actions
    check(fn['type']=='function_call' and fn['name']=='skill' and json.loads(fn['arguments'])=={'skill':pa.SKILL}
          and done['type']=='function_call_output' and done['call_id']==fn['call_id'] and done['status']=='completed','Unexpected skill')
    validate_approval(approval)
    decision=dict(type='mcp_approval_response',approval_request_id=approval['id'],approve=True)
    once('result',lambda:post('responses',dict(conversation=cid,input=[decision])))
    report('5',[a])
    print(a,'confirmed own note, reason, exact reference once, citation and no foreign content',flush=True)

if __name__=='__main__':
    stage,=sys.argv[1:]
    check(stage in ('prepare','promote','verify'),'Unknown stage')
    gate()
    with ThreadPoolExecutor(2) as p:
        if stage!='verify':
            list(p.map(prepare,pa.ALIASES))
        if stage=='promote':
            list(p.map(activate,pa.ALIASES))
        if stage!='prepare':
            list(p.map(smoke,pa.ALIASES))
            data=report('5')
            (HERE/'playground-v5.json').write_text(json.dumps(data,indent=2)+'\n')
