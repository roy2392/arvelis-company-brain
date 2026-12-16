"""Caldova pilot only. Runbooks are deployed with the setup identity."""
from ..cloud import (ARM, API, BASE, PROJECT, ENDPOINT, ROOT, TAG, SUB, TENANT, HERE,
                     check, call, http, NoRedirect, token, Failure, json, time)
from ..monitor import INS, RG, LOG
from ..capacity import CAP
from .experiment import CASES,fixture
from .nightly import START, END, UTC
import datetime as dt, hashlib, uuid, sys
AUTO=RG+'/providers/Microsoft.Automation/automationAccounts/nuvei-dreaming'
VER='?api-version=2024-10-23'
BOOK='Review-NuveiRenewals'
RB=AUTO+'/runbooks/'+BOOK
SCHEDULE='Nuvei-Nightly-Review'
TAGS={**TAG,'scope':'nightly-proposals-only'}
LOC='swedencentral'
DIR=HERE/'dreaming'
STATE=HERE.parent/'.venv/dream-lab'
def arm(path,body=None,method=None):
    return call(ARM,path+VER,body,method or ('PUT' if body is not None else 'GET'))
def account(create=False):
    old=call(ARM,AUTO+VER,optional=True)
    if old is None and create:
        old=arm(AUTO,dict(location=LOC,tags=TAGS,identity={'type':'SystemAssigned'},
            properties={'sku':{'name':'Basic'},'disableLocalAuth':True}))
    for _ in range(25):
        if old and old.get('identity',{}).get('principalId') and old['properties'].get('state')=='Ok':break
        time.sleep(3)
        old=arm(AUTO)
    check(old and old['id'].lower()==AUTO.lower() and old['location']==LOC and old['tags']==TAGS and
          old['identity']['tenantId']==TENANT and old['identity']['type']=='SystemAssigned','Unexpected automation resource')
    return old
if __name__=='__main__' and sys.argv[1:]==['create']:
    try:
        r=account(True)
        print('Automation',r['properties'].get('state'),r['properties'].get('disableLocalAuth'),bool(r['identity']['principalId']))
        print('Runtimes',[(x['name'],x['properties'].get('runtime')) for x in arm(AUTO+'/runtimeEnvironments')['value']])
    except Failure as e:print(e,e.message[:320]);raise SystemExit(1)

def source():
    from .release import lab_definition, verify, TEST_AGENT, BODY, skill_text
    verify(TEST_AGENT,lab_definition())
    check(skill_text("3").split("---",2)[2].strip()==BODY,"Lab skill drift")
    props=call(ARM,LOG+'?api-version=2023-09-01')['properties']
    check(call(ARM,INS+'?api-version=2020-02-02')['properties']['WorkspaceResourceId'].lower()==LOG.lower(),'Telemetry linkage changed')
    settings=dict(ai='https://ai.azure.com',endpoint=ENDPOINT,account=BASE,component=INS,workspace=props['customerId'],
        groups=[RG,BASE.split('/providers/')[0]],tenant=TENANT,identity=account()['identity']['principalId'],
        prompt=hashlib.sha256(lab_definition()['instructions'].encode()).hexdigest(),
        known=[hashlib.sha256(fixture(c,True)[0].encode()).hexdigest() for c in CASES])
    text=(DIR/'nightly.py').read_text()+'\n'+(DIR/'azure_runner.py').read_text()+'\nmain('+repr(settings)+')\n'
    compile(text,'nightly','exec')
    return text

def content(path,body=None):
    h={'Authorization':'Bearer '+token(ARM+'/'),'Content-Type':'text/plain; charset=utf-8'}
    req=http.Request(ARM+path+VER,body.encode() if body else None,headers=h,method='PUT' if body else 'GET')
    with http.build_opener(NoRedirect).open(req,timeout=75) as r:
        return r.read().decode('utf-8-sig')

def publish():
    account()
    key=AUTO+'/variables/NightlyReservation'
    var=call(ARM,key+VER,optional=True)
    if not var:
        arm(key,dict(properties=dict(isEncrypted=False,value=json.dumps('unused'),description='One submission until independent review')))
    text=source()
    old=call(ARM,RB+VER,optional=True)
    if not old:
        arm(RB,dict(location=LOC,tags=TAGS,properties=dict(runbookType='Python',runtimeEnvironment='Python-3.10',
          logProgress=False,logVerbose=False,description='Caldova lab only. Stop for Roey review. No promotion.',draft={'inEdit':True})))
    else:
        check(old['tags']==TAGS,'Unexpected runbook')
    content(RB+'/draft/content',text)
    check(content(RB+'/draft/content').strip()==text.strip(),'Draft mismatch')
    arm(RB+'/publish',method='POST')
    for _ in range(40):
        time.sleep(3)
        if arm(RB)['properties']['state']=='Published' and content(RB+'/content').strip()==text.strip():
            print('Published and verified',hashlib.sha256(text.encode()).hexdigest())
            return
    raise ValueError('Publication not confirmed')

def smoke():
    now=dt.datetime.now(UTC)
    check(now.date()==START.date(),'Manual execution only on setup day')
    path=AUTO+'/jobs/'+str(uuid.uuid4())
    arm(path,dict(properties=dict(runbook=dict(name=BOOK),parameters={})))
    print('Read-only cloud check',path.split('/')[-1],flush=True)
    for _ in range(45):
        time.sleep(5)
        r=arm(path)['properties']
        if r['status'] in ('Completed','Failed','Stopped','Suspended'):
            print('Job',r['status'],str(r.get('exception') or '')[:140])
            output=content(path+'/output')
            print(output[:750])
            return
    print('Check job status')

if __name__=='__main__' and sys.argv[1:]!=['create']:
    try: {'publish':publish,'smoke':smoke}[sys.argv[1]]()
    except Failure as e:print(e,e.message[:310]);raise SystemExit(1)
