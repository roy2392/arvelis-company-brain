"""Create the bounded calendar first. Bind only after a successful read-only Azure run."""
from .scheduler import (AUTO,BOOK,RB,SCHEDULE,START,END,VER,UTC,DIR,arm,account,source,content)
from .permissions import grants
from ..cloud import ARM,call,check,json
import datetime as dt
import sys,uuid,hashlib
CAL=AUTO+'/schedules/'+SCHEDULE
LINK=AUTO+'/jobSchedules/'+str(uuid.uuid5(uuid.NAMESPACE_URL,CAL+'/'+BOOK))
FIRST=dt.datetime(2026,12,17,0,15,tzinfo=UTC)
EXPIRY=END-dt.timedelta(minutes=1)

def utc(s):
    return dt.datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(UTC)

def calendar():
    account()
    cur=call(ARM,CAL+VER,optional=True)
    if cur is None:
        check(dt.datetime.now(UTC)<FIRST-dt.timedelta(minutes=10),'Choose a future first run')
        cur=arm(CAL,dict(name=SCHEDULE,properties=dict(description='Nightly lab proposals for Roey review only. No promotion.',
             startTime=FIRST.isoformat(),expiryTime=EXPIRY.isoformat(),interval=1,frequency='Day',timeZone='UTC')))
    p=cur['properties']
    check(p['isEnabled'] and p['frequency']=='Day' and p['interval']==1 and
          utc(p['startTime'])==FIRST and utc(p['expiryTime'])==EXPIRY and p['timeZone'] in ('UTC','Etc/UTC'),'Calendar mismatch')
    print('Calendar verified',p['nextRun'],p['expiryTime'])
    return p

def bind(job_id):
    job=AUTO+'/jobs/'+str(uuid.UUID(job_id))
    r=arm(job)['properties']
    check(r['runbook']['name']==BOOK and r['status']=='Completed' and
          utc(r['startTime'])>=utc(arm(RB)['properties']['lastModifiedTime']),'Fresh cloud verification needed')
    lines=content(job+'/output').strip().splitlines()
    status=json.loads(lines[-1])
    check(json.loads(lines[0])['mode']=='read-only' and status['status']=='ready' and 1<=status['count']<=6,
          'Read-only cloud validation required')
    grants()
    p=calendar()
    text=source()
    check(content(RB+'/content').strip()==text.strip(),'Published code drift')
    links=arm(AUTO+'/jobSchedules')
    check(not links.get('nextLink') and all(x['id'].lower()==LINK.lower() for x in links['value']),'Unexpected runbook schedules')
    if not links['value']:
        arm(LINK,dict(properties=dict(schedule=dict(name=SCHEDULE),runbook=dict(name=BOOK),parameters={})))
    link=arm(LINK)['properties']
    check(link['schedule']['name']==SCHEDULE and link['runbook']['name']==BOOK,'Wrong scheduled runbook')
    record=dict(account=AUTO.split('/')[-1],runbook=BOOK,schedule=SCHEDULE,linked=True,
         sourceSha256=hashlib.sha256(text.encode()).hexdigest(),firstUtc=p['nextRun'],expiryUtc=p['expiryTime'],
         smokeTest=job_id,readiness=status,autoPromote=False,approval='Explicit Roey approval per skill version')
    (DIR/'schedule-readback.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(record))
if __name__=='__main__':
    if len(sys.argv)==1:calendar()
    else:bind(sys.argv[1])
